"""Build/search a fast, searchable feature index for the blueprint reference corpus."""
import argparse
import json
import os
import re
import sqlite3
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / ".local/factorio-training/v2-reference"
SOURCE = DATA / "reference.jsonl"
DEST = DATA / "features.sqlite"


def build():
    if not SOURCE.is_file():
        raise FileNotFoundError(SOURCE)
    temp = DEST.with_suffix(".sqlite.building")
    if temp.exists():
        raise RuntimeError("Previous build exists; inspect temporary DB first")
    start = time.perf_counter()
    db = sqlite3.connect(temp)
    count = 0
    try:
        db.executescript("""
        PRAGMA synchronous=NORMAL;
        PRAGMA temp_store=MEMORY;
        CREATE TABLE blueprints(
            pk INTEGER PRIMARY KEY,
            id TEXT UNIQUE NOT NULL,
            label TEXT NOT NULL,
            source TEXT NOT NULL,
            split TEXT NOT NULL,
            family_id TEXT NOT NULL,
            game_major INTEGER,
            entity_count INTEGER NOT NULL,
            tile_count INTEGER NOT NULL,
            recipe_count INTEGER NOT NULL,
            prototype_count INTEGER NOT NULL,
            status TEXT NOT NULL,
            training_allowed INTEGER NOT NULL,
            verified_in_game INTEGER NOT NULL,
            offset_bytes INTEGER NOT NULL,
            length_bytes INTEGER NOT NULL
        );
        CREATE VIRTUAL TABLE search USING fts5(label,recipes,prototypes);
        """)
        insert = "INSERT INTO blueprints(id,label,source,split,family_id,game_major,entity_count,tile_count,recipe_count,prototype_count,status,training_allowed,verified_in_game,offset_bytes,length_bytes) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)"
        with SOURCE.open("rb") as source:
            while True:
                offset = source.tell()
                line = source.readline()
                if not line:
                    break
                record = json.loads(line)
                db.execute(insert, (
                    record["blueprint_id"], record["label"], record["source"],
                    record["split"], record["family_id"], record.get("game_major"),
                    record.get("entities", record.get("declared_entities", 0)),
                    record.get("tiles", 0),
                    len(record.get("recipes", {})),
                    len(record.get("prototypes", {})),
                    record["status"], int(record["training_allowed"]),
                    int(record["verified_in_game"]), offset, len(line)
                ))
                pk = db.execute("SELECT last_insert_rowid()").fetchone()[0]
                db.execute("INSERT INTO search(rowid,label,recipes,prototypes) VALUES (?,?,?,?)",
                           (pk, record["label"], " ".join(record.get("recipes", {})),
                            " ".join(record.get("prototypes", {}))))
                count += 1
                if count % 10000 == 0:
                    db.commit()
                    print(f"indexed {count}", flush=True)
        db.executescript("CREATE INDEX by_game ON blueprints(game_major); CREATE INDEX by_family ON blueprints(family_id);")
        db.commit()
        db.close()
        os.replace(temp, DEST)
    except BaseException:
        db.close()
        raise
    return {"indexed": count, "database": str(DEST),
            "bytes": DEST.stat().st_size, "seconds": round(time.perf_counter()-start, 2)}


def search(terms, minimum_entities=0, game_major=None, limit=12):
    tokens = re.findall(r"\w+", terms, re.UNICODE)
    if not tokens:
        raise ValueError("Search terms are required")
    query = " AND ".join('"' + word.replace('"','""') + '"*' for word in tokens)
    with sqlite3.connect(f"{DEST.as_uri()}?mode=ro", uri=True) as db:
        params = [query, minimum_entities]
        condition = ""
        if game_major is not None:
            condition = " AND b.game_major = ?"
            params.append(game_major)
        params.append(max(1, min(100, limit)))
        rows = db.execute(
            "SELECT b.id,b.label,b.entity_count,b.game_major,b.split,"
            "b.source,b.offset_bytes,b.length_bytes "
            "FROM search JOIN blueprints b ON search.rowid=b.pk "
            "WHERE search MATCH ? AND b.entity_count >= ?" + condition +
            " ORDER BY bm25(search) LIMIT ?",
            params
        ).fetchall()
        return [dict(zip(("id","label","entities","game_major","split",
                         "source","offset_bytes","length_bytes"),row)) for row in rows]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["build", "search", "stats"])
    parser.add_argument("terms", nargs="*")
    parser.add_argument("--min-entities", type=int, default=0)
    parser.add_argument("--game-major", type=int)
    args = parser.parse_args()
    if args.action == "build":
        print(json.dumps(build(), indent=2))
    elif args.action == "search":
        print(json.dumps(search(" ".join(args.terms), args.min_entities, args.game_major), indent=2))
    else:
        with sqlite3.connect(f"{DEST.as_uri()}?mode=ro", uri=True) as db:
            print(json.dumps({
                "records": db.execute("SELECT COUNT(*) FROM blueprints").fetchone()[0],
                "training_approved": db.execute("SELECT COUNT(*) FROM blueprints WHERE training_allowed=1").fetchone()[0],
                "game_major": dict(db.execute("SELECT COALESCE(CAST(game_major AS TEXT),'unknown'),COUNT(*) FROM blueprints GROUP BY 1").fetchall()),
            }, indent=2))


if __name__ == "__main__":
    main()

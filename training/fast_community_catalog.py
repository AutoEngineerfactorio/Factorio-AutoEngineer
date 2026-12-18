"""Fast, non-destructive SQLite index for already-decoded community blueprints.

No bulk JSON decoding/copying, no license changes, and no game-save modification.
"""
import argparse
import json
import os
import re
import sqlite3
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LIBRARY = ROOT / ".local" / "factorio-training" / "community-index"
SOURCE = LIBRARY / "index.jsonl"
CATALOG = LIBRARY / "catalog.sqlite"
HEX_ID = re.compile(r"[0-9a-f]{64}\Z")
BATCH_SIZE = 5000


def build(source=SOURCE, dest=CATALOG):
    if not source.is_file():
        raise FileNotFoundError(source)
    temp = dest.with_suffix(".sqlite.building")
    if temp.exists():
        raise RuntimeError(f"Temporary catalog exists; inspect before retry: {temp}")
    start = time.perf_counter()
    db = sqlite3.connect(temp)
    written = 0
    malformed = 0
    try:
        db.executescript("""
            PRAGMA synchronous = NORMAL;
            PRAGMA temp_store = MEMORY;
            CREATE TABLE blueprints (
                pk INTEGER PRIMARY KEY,
                id TEXT NOT NULL UNIQUE,
                label TEXT NOT NULL,
                entity_count INTEGER NOT NULL,
                game_version TEXT,
                source TEXT NOT NULL,
                book_path TEXT NOT NULL,
                license_status TEXT NOT NULL,
                training_allowed INTEGER NOT NULL,
                verified_in_game INTEGER NOT NULL,
                json_path TEXT NOT NULL
            );
        """)
        statement = ("INSERT OR IGNORE INTO blueprints "
                     "(id,label,entity_count,game_version,source,book_path,"
                     "license_status,training_allowed,verified_in_game,json_path) "
                     "VALUES (?,?,?,?,?,?,?,?,?,?)")
        batch = []
        with source.open("r", encoding="utf-8") as stream:
            for line in stream:
                try:
                    row = json.loads(line)
                    key = row["id"]
                    count = row["entity_count"]
                    if not isinstance(key, str) or not HEX_ID.fullmatch(key):
                        raise ValueError("bad blueprint hash")
                    if type(count) is not int or not 0 <= count <= 500000:
                        raise ValueError("bad entity count")
                    batch.append((
                        key, str(row.get("label") or ""),
                        count, str(row.get("version") or ""),
                        str(row.get("source") or ""),
                        json.dumps(row.get("book_path", []), separators=(",", ":")),
                        str(row.get("license_status") or "review_required"),
                        int(row.get("training_allowed") is True),
                        int(row.get("verified_in_game") is True),
                        str(LIBRARY / (key + ".json"))
                    ))
                except (KeyError, TypeError, ValueError, json.JSONDecodeError):
                    malformed += 1
                if len(batch) >= BATCH_SIZE:
                    db.executemany(statement, batch)
                    written += len(batch)
                    batch.clear()
        if batch:
            db.executemany(statement, batch)
            written += len(batch)
        db.executescript("""
            CREATE INDEX blueprints_source ON blueprints(source);
            CREATE INDEX blueprints_entities ON blueprints(entity_count);
            CREATE VIRTUAL TABLE blueprint_fts USING fts5(
                label, source, content='blueprints', content_rowid='pk');
            INSERT INTO blueprint_fts(blueprint_fts) VALUES('rebuild');
        """)
        db.commit()
        actual = db.execute("SELECT COUNT(*) FROM blueprints").fetchone()[0]
        db.close()
        os.replace(temp, dest)
    except BaseException:
        db.close()
        raise
    print(json.dumps({
        "records_read_valid": written, "unique_indexed": actual,
        "malformed": malformed, "catalog": str(dest),
        "catalog_bytes": dest.stat().st_size,
        "seconds": round(time.perf_counter() - start, 2),
        "training_approved": 0
    }, indent=2))


def search(query, limit=20, dest=CATALOG):
    with sqlite3.connect(f"{dest.as_uri()}?mode=ro", uri=True) as db:
        if query.strip():
            # Quote terms so user-provided punctuation can't alter the FTS grammar.
            tokens = re.findall(r"\w+", query, re.UNICODE)
            if not tokens:
                return []
            match = " AND ".join('"' + term.replace('"', '""') + '"*' for term in tokens)
            result = db.execute("""
                SELECT b.id,b.label,b.entity_count,b.source,b.json_path
                FROM blueprint_fts f JOIN blueprints b ON b.pk=f.rowid
                WHERE blueprint_fts MATCH ? ORDER BY bm25(blueprint_fts)
                LIMIT ?
            """, (match, max(1, min(limit, 100))))
        else:
            result = db.execute("""
                SELECT id,label,entity_count,source,json_path
                FROM blueprints LIMIT ?
            """, (max(1, min(limit, 100)),))
        return [dict(zip(("id","label","entity_count","source","json_path"), row))
                for row in result]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("build", "stats", "search"))
    parser.add_argument("terms", nargs="*")
    args = parser.parse_args()
    if args.action == "build":
        build()
    elif args.action == "search":
        print(json.dumps(search(" ".join(args.terms)), ensure_ascii=False, indent=2))
    else:
        with sqlite3.connect(f"{CATALOG.as_uri()}?mode=ro", uri=True) as db:
            print(json.dumps({
                "total": db.execute("SELECT COUNT(*) FROM blueprints").fetchone()[0],
                "training_approved": db.execute(
                    "SELECT COUNT(*) FROM blueprints WHERE training_allowed=1").fetchone()[0],
                "missing_json": "not checked; files loaded lazily",
            }, indent=2))


if __name__ == "__main__":
    main()

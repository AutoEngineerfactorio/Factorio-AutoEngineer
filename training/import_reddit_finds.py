"""Add author-linked Reddit-discovered FactorioBin books to the local reference archive.

Downloads explicitly linked public blueprint books only. Never grants training rights.
"""
import base64
import hashlib
import json
import sqlite3
import urllib.request
import zlib
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INDEX = ROOT / ".local/factorio-training/community-index"
DEST = ROOT / ".local/factorio-training/community-sources/reddit"
ITEMS = [
    ("u1wmtx", "Pyanodons November 2025", "https://www.reddit.com/r/pyanodons/comments/1opuvze",
     "https://factoriobin.com/post/u1wmtx", "https://cdn.factoriobin.com/perma/bp/u/1/u1wmtx-4h9wqb/fbin-u1wmtx-0.txt"),
    ("bcj89e", "Pyanodons older recipes", "https://www.reddit.com/r/pyanodons/comments/1opuvze",
     "https://factoriobin.com/post/bcj89e", "https://cdn.factoriobin.com/perma/bp/b/c/bcj89e-lsnwth/fbin-bcj89e-0.txt"),
    ("ajz0mp", "Tileable base in a book", "https://www.reddit.com/r/factorio/comments/1lkmzep",
     "https://factoriobin.com/post/ajz0mp", "https://cdn.factoriobin.com/perma/bp/a/j/ajz0mp-hm2zfy/fbin-ajz0mp-0.txt"),
]
MAX_COMPRESSED = 12_000_000
MAX_INFLATED = 128_000_000


def expand(document, depth=0):
    if depth > 12 or not isinstance(document, dict):
        return
    bp = document.get("blueprint")
    if isinstance(bp, dict):
        yield bp
    book = document.get("blueprint_book")
    if isinstance(book, dict):
        entries = book.get("blueprints", [])
        if isinstance(entries, list):
            for entry in entries[:5000]:
                yield from expand(entry, depth + 1)


def decode(payload):
    if not payload.startswith("0"):
        raise ValueError("unsupported exchange prefix")
    compressed = base64.b64decode(payload[1:], validate=True)
    if len(compressed) > MAX_COMPRESSED:
        raise ValueError("compressed size limit")
    obj = zlib.decompressobj()
    raw = obj.decompress(compressed, MAX_INFLATED + 1)
    if len(raw) > MAX_INFLATED or not obj.eof:
        raise ValueError("truncated or oversized blueprint data")
    if obj.unused_data:
        raise ValueError("unexpected trailing stream")
    return json.loads(raw)


def main():
    DEST.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(INDEX / "catalog.sqlite")
    report = Counter()
    newrows = []
    for identifier, label, reddit, post, url in ITEMS:
        file = DEST / f"reddit-{identifier}.txt"
        if not file.exists():
            with urllib.request.urlopen(urllib.request.Request(
                url, headers={"User-Agent": "Factorio AutoEngineer public-library/1.0"}
            ), timeout=25) as response:
                payload_bytes = response.read(MAX_COMPRESSED * 2 + 1)
            if len(payload_bytes) > MAX_COMPRESSED * 2:
                raise ValueError("source download too large")
            file.write_bytes(payload_bytes)
        content = file.read_text(encoding="utf-8").strip()
        book = decode(content)
        records = list(expand(book))
        source = str(file.relative_to(ROOT))
        (DEST / f"reddit-{identifier}.source.json").write_text(
            json.dumps({"id": identifier, "label": label, "reddit": reddit,
                        "post": post, "download_url": url,
                        "license_status": "review_required",
                        "training_allowed": False,
                        "decoded_blueprints": len(records)}, indent=2), encoding="utf-8")
        added = 0
        for bp in records:
            if not isinstance(bp.get("entities", []), list):
                continue
            raw = json.dumps(bp, sort_keys=True, separators=(",", ":"))
            key = hashlib.sha256(raw.encode()).hexdigest()
            if con.execute("SELECT 1 FROM blueprints WHERE id=?", (key,)).fetchone():
                report["duplicates"] += 1
                continue
            metadata = {
                "id": key, "label": bp.get("label") or "",
                "entity_count": len(bp.get("entities", [])),
                "version": bp.get("version"), "source": source,
                "book_path": [], "license_status": "review_required",
                "training_allowed": False, "verified_in_game": False
            }
            target = INDEX / f"{key}.json"
            target.write_text(raw, encoding="utf-8")
            cursor = con.execute(
                "INSERT INTO blueprints(id,label,entity_count,game_version,source,book_path,"
                "license_status,training_allowed,verified_in_game,json_path)"
                " VALUES(?,?,?,?,?,?,?,?,?,?)",
                (key, metadata["label"], metadata["entity_count"], str(metadata["version"] or ""),
                 source, "[]", "review_required", 0, 0, str(target)))
            con.execute("INSERT INTO blueprint_fts(rowid,label,source) VALUES(?,?,?)",
                        (cursor.lastrowid, metadata["label"], source))
            newrows.append(metadata)
            report["added"] += 1
            added += 1
        con.commit()
        print(f"{identifier}: {len(records)} decoded pages, {added} new", flush=True)
    with (INDEX / "index.jsonl").open("a", encoding="utf-8") as out:
        for row in newrows:
            out.write(json.dumps(row, ensure_ascii=False) + "\n")
    current = json.loads((INDEX / "manifest.json").read_text(encoding="utf-8"))
    current["unique_blueprints"] = con.execute("SELECT COUNT(*) FROM blueprints").fetchone()[0]
    current["license_review_required"] = current["unique_blueprints"]
    current["duplicates"] = current.get("duplicates", 0) + report["duplicates"]
    current["reddit_new"] = current.get("reddit_new", 0) + report["added"]
    (INDEX / "manifest.json").write_text(json.dumps(current, indent=2), encoding="utf-8")
    con.close()
    print(json.dumps({"report": dict(report), "total": current["unique_blueprints"]}, indent=2))


if __name__ == "__main__":
    main()

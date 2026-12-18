"""Factorio Codex public-source discovery, bounded staging and local dedupe import.

Only GET public Codex blueprint endpoints; no login, writes to Codex or bulk crawl.
Never assumes source blueprints are licensed for model fine-tuning.
"""
import argparse
import base64
import hashlib
import json
import sqlite3
import time
import urllib.error
import urllib.request
import zlib
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / ".local/factorio-training/community-sources/factorio-codex"
STAGE = SOURCE / "staged"
INDEX = ROOT / ".local/factorio-training/community-index"
API = "https://factoriocodex.com/api/v1"
MAX_RESPONSE = 16_000_000
MAX_DECODE = 160_000_000
USER_AGENT = "AutoEngineer-LocalIndex/0.1 (human-directed, limited, attribution-preserving)"


def atomic_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")
    temp.replace(path)


def request_json(path):
    if not path.startswith("/blueprints"):
        raise ValueError("Only public blueprint GET endpoints permitted")
    request = urllib.request.Request(
        API + path, headers={"User-Agent": USER_AGENT, "Accept": "application/json"}
    )
    with urllib.request.urlopen(request, timeout=25) as response:
        raw = response.read(MAX_RESPONSE + 1)
    if len(raw) > MAX_RESPONSE:
        raise ValueError("Response exceeds cautious size limit")
    return json.loads(raw)


def decode_exchange(value):
    if not isinstance(value, str) or not value.startswith("0"):
        raise ValueError("Unsupported or empty exchange string")
    value = "".join(value.split())
    compressed = base64.b64decode(value[1:], validate=True)
    if len(compressed) > 12_000_000:
        raise ValueError("Oversize compressed exchange")
    stream = zlib.decompressobj()
    expanded = stream.decompress(compressed, MAX_DECODE + 1)
    if len(expanded) > MAX_DECODE or not stream.eof or stream.unused_data:
        raise ValueError("Oversize or invalid compressed stream")
    parsed = json.loads(expanded)
    if not isinstance(parsed, dict):
        raise ValueError("Blueprint root is not an object")
    return parsed


def walk_blueprints(root, path=(), depth=0):
    if not isinstance(root, dict) or depth > 12:
        return
    bp = root.get("blueprint")
    if isinstance(bp, dict):
        yield path, bp
    book = root.get("blueprint_book")
    if isinstance(book, dict):
        for index, item in enumerate(book.get("blueprints") or []):
            if index >= 5000:
                break
            if isinstance(item, dict):
                yield from walk_blueprints(item, path + (item.get("index", index),), depth + 1)


def discover():
    first = request_json("/blueprints?page=1&per_page=100")
    count = first.get("total")
    pages = first.get("total_pages")
    if type(count) is not int or not 0 <= count <= 20_000:
        raise ValueError("Unexpected discovery total")
    if type(pages) is not int or not 1 <= pages <= 200:
        raise ValueError("Unexpected page count")
    rows = list(first.get("data", []))
    for page in range(2, pages + 1):
        time.sleep(1.1)
        response = request_json(f"/blueprints?page={page}&per_page=100")
        if not isinstance(response.get("data"), list):
            raise ValueError("Malformed discovery page")
        rows.extend(response["data"])
    by_id = {}
    for row in rows:
        if isinstance(row, dict) and type(row.get("id")) is int and row.get("is_public"):
            by_id[row["id"]] = {
                key: row.get(key) for key in (
                    "id", "title", "description", "user_id", "is_public",
                    "allow_forks", "created_at", "updated_at", "major_version",
                    "game_version", "current_version", "version_count",
                    "favorite_count", "tags"
                )
            }
    results = sorted(by_id.values(), key=lambda x: x["id"], reverse=True)
    SOURCE.mkdir(parents=True, exist_ok=True)
    temp = SOURCE / "discovered.jsonl.tmp"
    with temp.open("w", encoding="utf-8") as out:
        for item in results:
            out.write(json.dumps(item, ensure_ascii=False) + "\n")
    temp.replace(SOURCE / "discovered.jsonl")
    summary = {
        "published_total": count,
        "public_discovered": len(results),
        "page_requests": pages,
        "source": "https://factoriocodex.com/blueprints",
        "rights": "metadata discovery only; individual creator reuse rights unverified",
        "training_approved": False,
    }
    atomic_json(SOURCE / "discovery_summary.json", summary)
    return summary


def ranking(row):
    words = " ".join(str(row.get(f) or "") for f in ("title", "description")).lower()
    tags = row.get("tags") or []
    words += " " + " ".join(str(t.get("name", "")) for t in tags if isinstance(t, dict)).lower()
    score = 0
    for keyword, points in (
        ("pyanodon", 75), ("2.1", 15), ("space age", 20),
        ("platform", 9), ("gleba", 9), ("train", 10),
        ("science", 10), ("circuits", 8), ("quality", 9),
        ("ship", 7), ("factory", 6), ("assembler", 5)
    ):
        if keyword in words:
            score += points
    if str(row.get("game_version", "")).startswith("2.1"):
        score += 12
    if row.get("allow_forks"):
        score += 2
    return score


def fetch(limit):
    discovery = SOURCE / "discovered.jsonl"
    if not discovery.is_file():
        raise FileNotFoundError("Run discover first")
    listed = [json.loads(line) for line in discovery.open(encoding="utf-8")]
    listed.sort(key=lambda r: (-ranking(r), -r["id"]))
    selected = [r for r in listed if not (SOURCE / f"linked-{r['id']}.json").exists()]
    STAGE.mkdir(parents=True, exist_ok=True)
    counts = Counter()
    errors = []
    attempted = 0
    for row in selected:
        id = row["id"]
        if attempted >= limit:
            break
        existing = sorted(STAGE.glob(f"codex-{id}-v*.json"))
        if existing:
            counts["already_staged"] += 1
            continue
        attempted += 1
        try:
            obj = request_json(f"/blueprints/{id}?skip_view=true")
            if obj.get("id") != id or obj.get("is_public") is not True:
                raise ValueError("Not a public matching record")
            versions = obj.get("versions") or []
            version = next(
                (v for v in versions if v.get("version_number") == obj.get("current_version")),
                versions[-1] if versions else None
            )
            if not isinstance(version, dict):
                raise ValueError("No current blueprint version")
            exchange = version.get("blueprint_string")
            root = decode_exchange(exchange)
            leaves = list(walk_blueprints(root))
            if not leaves:
                raise ValueError("No leaf blueprints in exchange")
            revision = version.get("version_number")
            if type(revision) is not int or revision < 1:
                raise ValueError("Invalid revision number")
            staged = {
                "source_id": id, "revision": revision,
                "source_url": f"https://factoriocodex.com/blueprints/{id}",
                "metadata": {**row, "updated_at": obj.get("updated_at")},
                "exchange_sha256": hashlib.sha256(exchange.encode("ascii")).hexdigest(),
                "decoded_blueprint_count": len(leaves),
                "root": root,
                "rights": {"allow_forks_on_site": bool(obj.get("allow_forks")),
                           "license_status": "review_required",
                           "training_allowed": False}
            }
            atomic_json(STAGE / f"codex-{id}-v{revision}.json", staged)
            counts["staged_posts"] += 1
            counts["staged_leaf_blueprints"] += len(leaves)
            print("STAGED", id, "v", revision, "leafs", len(leaves), flush=True)
        except urllib.error.HTTPError as exc:
            errors.append({"id": id, "error": f"HTTP {exc.code}"})
            counts["http_errors"] += 1
            if exc.code in (429, 403):
                print("Access limit hit, stopping to respect source", flush=True)
                break
        except (OSError, ValueError, TypeError, UnicodeError, RecursionError) as exc:
            errors.append({"id": id, "error": str(exc)[:160]})
            counts["review_or_skipped"] += 1
        time.sleep(1.2)
    report = {"attempted_requests": attempted, "counts": dict(counts),
              "sample_errors": errors[:80], "source_rights": "review_required"}
    atomic_json(SOURCE / "fetch_summary.json", report)
    return report


def commit():
    STAGE.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(INDEX / "catalog.sqlite", timeout=15)
    con.execute("PRAGMA busy_timeout=15000")
    total = Counter()
    post_results = []
    try:
        for path in sorted(STAGE.glob("codex-*-v*.json")):
            source = json.loads(path.read_text(encoding="utf-8"))
            id = source["source_id"]
            revision = source["revision"]
            linked_path = SOURCE / f"linked-{id}.json"
            if linked_path.is_file():
                total["already_linked_posts"] += 1
                continue
            url = source["source_url"]
            if url != f"https://factoriocodex.com/blueprints/{id}":
                raise ValueError("Unexpected source URL")
            original_bp = list(walk_blueprints(source["root"]))
            sidecar = SOURCE / f"codex-{id}-v{revision}.source.json"
            sidecar_data = {
                "id": id, "revision": revision, "post": url,
                "title": source["metadata"].get("title"),
                "description": source["metadata"].get("description"),
                "user_id": source["metadata"].get("user_id"),
                "allow_forks": source["rights"]["allow_forks_on_site"],
                "game_version": source["metadata"].get("game_version"),
                "current_version": revision,
                "created_at": source["metadata"].get("created_at"),
                "updated_at": source["metadata"].get("updated_at"),
                "license_status": "review_required",
                "training_allowed": False,
                "exchange_sha256": source["exchange_sha256"],
                "decoded_leaf_count": len(original_bp),
            }
            atomic_json(sidecar, sidecar_data)
            source_file = str(sidecar.relative_to(ROOT)).replace("\\", "/")
            mapping = []
            new_rows = []
            try:
                con.execute("BEGIN IMMEDIATE")
                for book_path, bp in original_bp:
                    entities = bp.get("entities")
                    if not isinstance(entities, list) or not entities:
                        total["skipped_non_entity_pages"] += 1
                        continue
                    if len(entities) > 50_000:
                        total["skipped_oversized_entity_list"] += 1
                        continue
                    payload = json.dumps(bp, ensure_ascii=False, sort_keys=True,
                                         separators=(",", ":"), allow_nan=False).encode("utf-8")
                    if len(payload) > MAX_DECODE:
                        total["skipped_oversized_blueprint"] += 1
                        continue
                    key = hashlib.sha256(payload).hexdigest()
                    row = con.execute(
                        "SELECT id,source FROM blueprints WHERE id=?", (key,)
                    ).fetchone()
                    match = row is not None
                    if not match:
                        target = INDEX / f"{key}.json"
                        if not target.is_file():
                            temp = target.with_suffix(".json.tmp")
                            temp.write_bytes(payload)
                            temp.replace(target)
                        raw_label = bp.get("label") or source["metadata"].get("title") or ""
                        label = str(raw_label)[:300]
                        game_version = bp.get("version")
                        cur = con.execute(
                            "INSERT INTO blueprints(id,label,entity_count,game_version,"
                            "source,book_path,license_status,training_allowed,"
                            "verified_in_game,json_path) VALUES(?,?,?,?,?,?,?,?,?,?)",
                            (key, label, len(entities), str(game_version or ""),
                             source_file, json.dumps(book_path), "review_required", 0, 0,
                             str(target))
                        )
                        con.execute(
                            "INSERT INTO blueprint_fts(rowid,label,source) VALUES(?,?,?)",
                            (cur.lastrowid, label, source_file)
                        )
                        new_rows.append({
                            "id": key, "label": label,
                            "entity_count": len(entities),
                            "version": game_version,
                            "source": source_file,
                            "book_path": list(book_path),
                            "license_status": "review_required",
                            "training_allowed": False,
                            "verified_in_game": False,
                        })
                    mapping.append({
                        "leaf_hash": key, "book_path": list(book_path),
                        "duplicate_of_existing": match,
                        "original_index_source": row[1] if row else None,
                    })
                con.commit()
            except BaseException:
                con.rollback()
                raise
            if new_rows:
                with (INDEX / "index.jsonl").open("a", encoding="utf-8") as out:
                    for record in new_rows:
                        out.write(json.dumps(record, ensure_ascii=False) + "\n")
            atom = {"post": url, "revision": revision, "title": sidecar_data["title"],
                    "leaves": mapping, "new_indexed": len(new_rows),
                    "duplicate_or_existing": sum(x["duplicate_of_existing"] for x in mapping),
                    "rights_review_required": True, "training_allowed": False}
            atomic_json(linked_path, atom)
            post_results.append(atom)
            total["linked_posts"] += 1
            total["new_indexed"] += len(new_rows)
            total["duplicates_or_existing"] += atom["duplicate_or_existing"]
            print("LINKED", id, "new", len(new_rows), "existing",
                  atom["duplicate_or_existing"], flush=True)
        current = json.loads((INDEX / "manifest.json").read_text(encoding="utf-8"))
        current["unique_blueprints"] = con.execute(
            "SELECT COUNT(*) FROM blueprints"
        ).fetchone()[0]
        current["license_review_required"] = current["unique_blueprints"]
        current["codex_new"] = current.get("codex_new", 0) + total["new_indexed"]
        current["codex_existing_links"] = current.get("codex_existing_links", 0) + total[
            "duplicates_or_existing"
        ]
        current["duplicates"] = current.get("duplicates", 0) + total[
            "duplicates_or_existing"
        ]
        atomic_json(INDEX / "manifest.json", current)
        report = {
            "counts": dict(total),
            "indexed_library_total": current["unique_blueprints"],
            "linked_posts": [x["post"] for x in post_results],
            "site_author_allow_forks_not_training_permission": True,
        }
        atomic_json(SOURCE / "import_summary.json", report)
        return report
    finally:
        con.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("discover", "fetch", "commit"))
    parser.add_argument("--limit", type=int, default=40)
    args = parser.parse_args()
    if not 1 <= args.limit <= 500:
        parser.error("Per run fetch limit must be 1..500")
    if args.action == "discover":
        result = discover()
    elif args.action == "fetch":
        result = fetch(args.limit)
    else:
        result = commit()
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()

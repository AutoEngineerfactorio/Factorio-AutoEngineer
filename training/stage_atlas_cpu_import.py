"""Stage only blueprint designs absent by source from the Atlas mirror import.

Parallel CPU checks; no changes to the Atlas DB or source files.
"""
import argparse
import hashlib
import json
import math
import os
import sqlite3
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INDEX = ROOT / ".local/factorio-training/community-index"
ATLAS_ROOT = Path(r"D:\AI\Factorio-Atlas")
STAGE = ROOT / ".local/factorio-training/atlas-cpu-stage"


def atlas_ids():
    root = ATLAS_ROOT / ".wrangler/state/v3/d1"
    databases = [p for p in root.rglob("*.sqlite") if p.name != "metadata.sqlite"]
    if len(databases) != 1:
        raise RuntimeError(f"Expected one Atlas SQLite DB, found {len(databases)}")
    with sqlite3.connect(databases[0]) as db:
        return {r[0] for r in db.execute("SELECT id FROM prints")}


def validate(row):
    key = row["id"]
    path = INDEX / f"{key}.json"
    result = {"id": key, "source": row["source"], "label": row.get("label", ""),
              "json_path": str(path), "atlas_db_imported": False,
              "license_status": row.get("license_status", "review_required"),
              "training_allowed": False}
    try:
        if path.stat().st_size > 32_000_000:
            raise ValueError("Too large for staged validator (>32MB)")
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != key:
            raise ValueError("SHA256 differs from index")
        blueprint = json.loads(raw)
        if not isinstance(blueprint, dict):
            raise ValueError("Blueprint JSON root not object")
        entities = blueprint.get("entities", [])
        if not isinstance(entities, list):
            raise ValueError("Missing/invalid entities list")
        numbers = set()
        for item in entities:
            if not isinstance(item, dict) or not isinstance(item.get("name"), str):
                raise ValueError("Invalid entity")
            pos = item.get("position")
            if not isinstance(pos, dict):
                raise ValueError("Missing position")
            if not all(type(pos.get(c)) in (float, int) and math.isfinite(pos[c])
                       for c in ("x", "y")):
                raise ValueError("Non-finite or invalid position")
            number = item.get("entity_number")
            if not isinstance(number, int) or number in numbers:
                raise ValueError("Missing or duplicate entity_number")
            numbers.add(number)
        packed = blueprint.get("version")
        major = (packed >> 48) & 65535 if type(packed) is int else None
        result.update(status="validated_source_candidate",
                      entity_count=len(entities), game_major=major,
                      blueprint_bytes=len(raw))
    except (OSError, ValueError, TypeError, RecursionError) as error:
        result.update(status="needs_review", reason=str(error)[:200])
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--workers", type=int, default=6)
    args = parser.parse_args()
    if args.workers < 1 or args.workers > 12:
        parser.error("Choose 1–12 workers")
    existing = atlas_ids()
    rows = []
    with (INDEX / "index.jsonl").open(encoding="utf-8") as f:
        for line in f:
            row = json.loads(line)
            source = row["source"]
            if "factorio-prints-mirror" not in source or (
                Path(source.replace("\\", "/")).stem not in existing
            ):
                rows.append(row)
    STAGE.mkdir(parents=True, exist_ok=True)
    summary = Counter()
    by_version = Counter()
    temp = STAGE / "manifest.jsonl.building"
    with ProcessPoolExecutor(max_workers=args.workers) as pool, temp.open(
        "w", encoding="utf-8"
    ) as output:
        for item in pool.map(validate, rows, chunksize=8):
            output.write(json.dumps(item, ensure_ascii=False) + "\n")
            summary[item["status"]] += 1
            if item["status"] == "validated_source_candidate":
                by_version[str(item["game_major"])] += 1
    os.replace(temp, STAGE / "manifest.jsonl")
    info = {"candidate_blueprints": len(rows), "cpu_workers": args.workers,
            "status": dict(summary), "game_major": dict(by_version),
            "actual_atlas_ingestion": False,
            "reason": "Atlas needs a provenance-preserving importer for non-Factorio Prints sources"}
    (STAGE / "summary.json").write_text(json.dumps(info, indent=2), encoding="utf-8")
    print(json.dumps(info, indent=2))


if __name__ == "__main__":
    main()

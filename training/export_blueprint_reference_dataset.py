"""Build a source-grouped, rights-aware reference dataset from community blueprints.

This is reference/retrieval/evaluation-candidate data, NOT automatically licensed
training data. Never executes content, modifies original blueprints, or starts Factorio.
"""
import argparse
import hashlib
import json
import math
import os
import re
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INDEX = ROOT / ".local/factorio-training/community-index"
DEST = ROOT / ".local/factorio-training/v2-reference"
MAX_FILE_BYTES = 64_000_000
BAD_TEXT = re.compile(r"[\x00-\x1f]")


def family(row):
    # All pages from the same book / source file must share one split.
    return str(row.get("source", "")).replace("\\", "/").lower()


def split_for(group):
    n = int(hashlib.sha256(group.encode("utf-8")).hexdigest()[:12], 16) % 100
    return "train_candidate" if n < 80 else "validation_candidate" if n < 90 else "test_candidate"


def finite_position(obj):
    if not isinstance(obj, dict):
        return None
    x, y = obj.get("x"), obj.get("y")
    if type(x) not in (int, float) or type(y) not in (int, float):
        return None
    if not math.isfinite(x) or not math.isfinite(y) or abs(x) > 1_000_000 or abs(y) > 1_000_000:
        return None
    return x, y


def summarise(row):
    result = {
        "blueprint_id": row["id"],
        "source": row.get("source", ""),
        "family_id": hashlib.sha256(family(row).encode()).hexdigest()[:24],
        "split": split_for(family(row)),
        "label": str(row.get("label") or "")[:350],
        "declared_entities": row.get("entity_count"),
        "source_game_version": row.get("version"),
        "license_status": row.get("license_status", "review_required"),
        "training_allowed": bool(row.get("training_allowed") is True),
        "verified_in_game": bool(row.get("verified_in_game") is True),
        "outcome_verified": False,
        "expert_reviewed": False,
        "target_rate_verified": False,
        "file": str(INDEX / (row["id"] + ".json")),
    }
    if result["license_status"] != "approved":
        result["training_allowed"] = False
    file = INDEX / (row["id"] + ".json")
    try:
        size = file.stat().st_size
        result["source_bytes"] = size
        if size > MAX_FILE_BYTES:
            raise ValueError("size_limit")
        raw = file.read_bytes()
        if hashlib.sha256(raw).hexdigest() != row["id"]:
            raise ValueError("hash_mismatch")
        bp = json.loads(raw)
        if not isinstance(bp, dict):
            raise ValueError("blueprint_not_object")
        entities = bp.get("entities", [])
        if not isinstance(entities, list):
            raise ValueError("entities_not_array")
        if len(entities) != row.get("entity_count"):
            raise ValueError("entity_count_mismatch")
        prototypes = Counter()
        recipes = Counter()
        modules = Counter()
        quality = Counter()
        circuit_links = 0
        positions = []
        bad_positions = 0
        missing_entity_numbers = 0
        for entity in entities:
            if not isinstance(entity, dict):
                raise ValueError("entity_not_object")
            name = entity.get("name")
            if not isinstance(name, str) or len(name) > 300 or BAD_TEXT.search(name):
                raise ValueError("invalid_entity_name")
            prototypes[name] += 1
            recipe = entity.get("recipe")
            if isinstance(recipe, str) and len(recipe) < 300:
                recipes[recipe] += 1
            if "entity_number" not in entity:
                missing_entity_numbers += 1
            pos = finite_position(entity.get("position"))
            if pos is None:
                bad_positions += 1
            else:
                positions.append(pos)
            for module, count in (entity.get("items") or {}).items() if isinstance(entity.get("items"), dict) else ():
                if isinstance(module, str) and type(count) is int and count >= 0:
                    modules[module] += count
            if isinstance(entity.get("quality"), str):
                quality[entity["quality"]] += 1
            connections = entity.get("connections")
            if isinstance(connections, dict):
                for connector in connections.values():
                    if not isinstance(connector, dict):
                        continue
                    for wire in connector.values():
                        if isinstance(wire, list):
                            circuit_links += sum(
                                1 for x in wire if isinstance(x, dict) and "entity_id" in x
                            )
        tile_count = len(bp.get("tiles", [])) if isinstance(bp.get("tiles", []), list) else 0
        version = bp.get("version")
        major = (version >> 48) & 65535 if type(version) is int and version >= 0 else None
        if positions:
            x0 = min(p[0] for p in positions)
            x1 = max(p[0] for p in positions)
            y0 = min(p[1] for p in positions)
            y1 = max(p[1] for p in positions)
            area = (x1 - x0 + 1) * (y1 - y0 + 1)
            bounds = [round(x0, 3), round(y0, 3), round(x1, 3), round(y1, 3)]
        else:
            area = None
            bounds = None
        result.update(
            status="extracted",
            entities=len(entities),
            tiles=tile_count,
            game_major=major,
            position_bounds=bounds,
            approximate_bounding_area=round(area, 2) if area is not None else None,
            number_of_prototypes=len(prototypes),
            prototypes=dict(prototypes.most_common()),
            recipes=dict(recipes.most_common()),
            modules=dict(modules.most_common()),
            quality=dict(quality.most_common()),
            circuit_link_endpoints=circuit_links,
            missing_entity_numbers=missing_entity_numbers,
            missing_or_invalid_positions=bad_positions,
            analysis_grade="structural_only",
            physical_factory_verified=False,
        )
    except (OSError, ValueError, TypeError, UnicodeError, OverflowError, RecursionError) as error:
        result.update(status="rejected", reason=str(error)[:180])
    return result


def build(workers, limit, destination):
    destination.mkdir(parents=True, exist_ok=True)
    index_rows = []
    with (INDEX / "index.jsonl").open(encoding="utf-8") as stream:
        for line in stream:
            index_rows.append(json.loads(line))
            if limit and len(index_rows) >= limit:
                break
    tmp = destination / "reference.jsonl.building"
    if tmp.exists():
        raise RuntimeError("Temporary dataset already exists; inspect before overwriting")
    start = time.monotonic()
    counters = Counter()
    splits = Counter()
    groups = set()
    with ProcessPoolExecutor(max_workers=workers) as pool, tmp.open("w", encoding="utf-8") as out:
        for n, result in enumerate(pool.map(summarise, index_rows, chunksize=32), 1):
            out.write(json.dumps(result, separators=(",", ":"), ensure_ascii=False) + "\n")
            counters[result["status"]] += 1
            splits[result["split"]] += 1
            groups.add(result["family_id"])
            if n % 10000 == 0:
                print(f"features extracted {n}/{len(index_rows)}", flush=True)
    os.replace(tmp, destination / "reference.jsonl")
    manifest = {
        "schema": "autoengineer-blueprint-reference-v2",
        "total": len(index_rows),
        "statuses": dict(counters),
        "splits": dict(splits),
        "source_groups": len(groups),
        "split_method": "SHA256 of normalized source file, grouped by book",
        "reference_only": True,
        "training_examples_approved": 0,
        "target_rate_verified": 0,
        "expert_rated": 0,
        "features": "entity prototype counts, recipes, modules, circuit link endpoints, bounds",
        "not_claimed": "logistical connectivity, production rates, game 2.1 compatibility, expert quality",
        "seconds": round(time.monotonic() - start, 2),
        "data": str(destination / "reference.jsonl"),
    }
    (destination / "manifest.json").write_text(
        json.dumps(manifest, indent=2), encoding="utf-8"
    )
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--destination", type=Path, default=DEST)
    args = parser.parse_args()
    if args.workers < 1 or args.workers > 12 or args.limit < 0:
        parser.error("workers must be 1..12; limit must be nonnegative")
    print(json.dumps(build(args.workers, args.limit, args.destination), indent=2))


if __name__ == "__main__":
    main()

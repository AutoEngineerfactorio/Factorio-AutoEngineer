"""Read-only preflight over every benchmark candidate, using a captured 2.1.23 catalog."""
import collections
import gzip
import hashlib
import json
import math
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INDEX = ROOT / ".local/factorio-training/community-index"
QUEUE = ROOT / ".local/factorio-training/v3-expert/benchmark_queue.jsonl"
CATALOG = ROOT / ".local/catalog-cache/9464-519638285/g16.json.gz"
OUTPUT = ROOT / ".local/factorio-training/v3-benchmarks"


def valid_position(entity):
    pos = entity.get("position", {}) if isinstance(entity, dict) else {}
    return (isinstance(pos, dict) and all(
        type(pos.get(axis)) in (int, float)
        and math.isfinite(pos[axis]) and abs(pos[axis]) < 100000
        for axis in ("x","y")))


def inspect(item, known, recipes):
    key = item["blueprint_id"]
    output = {"id":item["id"], "blueprint_id":key,
              "split":item["split"],"game_major_claimed":item["game_major_claimed"],
              "catalog_source":str(CATALOG.relative_to(ROOT)),
              "catalog_match_is_not_live_confirmation":True,
              "source":item.get("source"),"status":"uninspected"}
    try:
        path = INDEX / (key + ".json")
        if path.stat().st_size > 18_000_000:
            raise ValueError("oversize source")
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != key:
            raise ValueError("original hash does not match")
        blueprint = json.loads(data)
        entities = blueprint.get("entities")
        if not isinstance(entities,list) or len(entities) > 20000:
            raise ValueError("invalid entity list/count")
        names = collections.Counter()
        count_by_recipe = collections.Counter()
        nonfinite = 0
        badnumbers = 0
        numbers = set()
        for entity in entities:
            if not isinstance(entity, dict) or not isinstance(entity.get("name"),str):
                raise ValueError("invalid entity")
            names[entity["name"]] += 1
            if not valid_position(entity):
                nonfinite += 1
            number = entity.get("entity_number")
            if type(number) is not int or number <= 0 or number in numbers:
                badnumbers += 1
            else:
                numbers.add(number)
            recipe = entity.get("recipe")
            if isinstance(recipe,str):
                count_by_recipe[recipe] += 1
        tiles = blueprint.get("tiles",[])
        unknown_prototypes = sorted(set(names)-known)
        unknown_recipes = sorted(set(count_by_recipe)-recipes)
        output.update(status="structural_preflight_finished",
                      entity_count=len(entities),tile_count=len(tiles) if isinstance(tiles,list) else None,
                      entity_types=dict(names),
                      unknown_vs_cached_machine_infrastructure=unknown_prototypes,
                      unknown_recipe_names_vs_snapshot=unknown_recipes,
                      invalid_positions=nonfinite,invalid_numbers=badnumbers,
                      wire_count=len(blueprint.get("wires",[])) if isinstance(blueprint.get("wires",[]),list) else None,
                      potential_live_candidate=nonfinite==0 and badnumbers==0 and
                          len(unknown_prototypes)==0 and len(unknown_recipes)==0 and
                          1 <= len(entities) <= 1500)
    except (OSError,ValueError,TypeError,OverflowError,RecursionError) as exc:
        output.update(status="source_error",error=str(exc)[:250],
                      potential_live_candidate=False)
    return output


def main():
    OUTPUT.mkdir(parents=True,exist_ok=True)
    with gzip.open(CATALOG,"rt",encoding="utf-8") as stream:
        captured=json.load(stream)["capabilities"]
    known={e["name"] for e in captured["machines"]+captured.get("infrastructure",[])
           if isinstance(e,dict) and isinstance(e.get("name"),str)}
    known_recipes={r["name"] for r in captured["recipes"]}
    counts=collections.Counter()
    output=OUTPUT / "preflight_500.jsonl"
    if output.exists():
        raise RuntimeError("Preflight already exists; refusing overwrite")
    with QUEUE.open(encoding="utf-8") as src, output.open("w",encoding="utf-8") as dst:
        for line in src:
            row=inspect(json.loads(line),known,known_recipes)
            counts[row["status"]]+=1
            if row.get("potential_live_candidate"):
                counts["cached_catalog_candidates"]+=1
            if row.get("invalid_numbers"):
                counts["invalid_number_records"]+=1
            if row.get("invalid_positions"):
                counts["invalid_position_records"]+=1
            dst.write(json.dumps(row,ensure_ascii=False,separators=(",",":"))+"\n")
    manifest={"created_utc":datetime.now(timezone.utc).isoformat(),
              "queue_count":sum(v for k,v in counts.items() if k in
                                ("structural_preflight_finished","source_error")),
              "counts":dict(counts),
              "game_version_snapshot":captured["game_version"],
              "source_fingerprint":captured["source_fingerprint"],
              "scope":"offline only; cached infrastructure list is incomplete",
              "live_prototype_validation_count":0,"live_production_verified":0,
              "source_file":str(output)}
    (OUTPUT/"preflight_manifest.json").write_text(json.dumps(manifest,indent=2),encoding="utf-8")
    print(json.dumps(manifest,indent=2))


if __name__=="__main__":
    main()

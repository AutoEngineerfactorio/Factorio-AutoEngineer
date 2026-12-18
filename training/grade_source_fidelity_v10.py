"""Regrade 500 benchmark records by source entity fidelity (not just import success)."""
import collections
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/".local/factorio-training/v3-benchmarks"
BLUEPRINTS=ROOT/".local/factorio-training/community-index"
PRIOR=BASE/"benchmark_500_placement_v9.jsonl"
LIVE=BASE/"live-v9-20261101-124304/placements.jsonl"
DEST=BASE/"benchmark_500_source_fidelity_v10.jsonl"
MANIFEST=BASE/"benchmark_500_source_fidelity_v10_manifest.json"


def read(file):
    with file.open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream]


def main():
    if DEST.exists() or MANIFEST.exists():
        raise RuntimeError("V10 report already exists; refusing overwrite")
    prior=read(PRIOR)
    live=read(LIVE)
    groups=collections.defaultdict(list)
    for obs in live:
        if obs["id"] != "synthetic-control":
            groups[obs["id"]].append(obs)
    counts=collections.Counter()
    missing_by_name=collections.Counter()
    unique=0
    with DEST.open("x",encoding="utf-8") as out:
        for old in prior:
            key=old["blueprint_id"]
            record=dict(old)
            record["source_name_census_preserved"]=None
            record["source_blueprint_file_hash_verified"]=None
            record["source_entities_dropped_by_import"]=None
            record["source_missing_entity_names"]=None
            record["source_faithful_revival"]=False
            record["tier"]="untested"
            if key in groups:
                unique+=1
                observations=groups[key]
                best=next((r for r in observations if r.get("resource_patch")),None)
                if best is None:
                    best=observations[0]
                path=BLUEPRINTS/(key+".json")
                raw=path.read_bytes()
                if hashlib.sha256(raw).hexdigest()!=key:
                    raise RuntimeError("Original source SHA256 mismatch: "+key)
                source=json.loads(raw)
                names=collections.Counter(e["name"] for e in source["entities"])
                accepted=collections.Counter(best["expected_names"])
                missing=names-accepted
                extra=accepted-names
                preserved=not missing and not extra
                revived=best["revived"]==best["expected"]
                ghosts=(best["ghost_valid"]==best["expected"]
                        and best["ghost_names"]==best["expected_names"])
                exact=preserved and revived and ghosts
                if not preserved:
                    status="import_dropped_or_changed_source_entities"
                elif not revived or not ghosts:
                    status="source_entities_not_fully_revived"
                elif best.get("resource_patch"):
                    status="source_census_revived_with_artificial_ore"
                else:
                    status="source_census_revived_on_flat_ground"
                record.update(
                    status=status,
                    tier="source_entity_census_checked",
                    source_name_census_preserved=preserved,
                    source_blueprint_file_hash_verified=True,
                    source_entities_dropped_by_import=sum(missing.values()),
                    source_missing_entity_names=dict(missing),
                    source_added_entity_names=dict(extra),
                    source_faithful_revival=exact,
                    game_imported_entities=best["expected"],
                    source_entities=len(source["entities"]),
                    game_import_retained_entity_names=best["expected_names"],
                    game_fog_or_tile_ghosts_excluded=True,
                    resource_patch_used=bool(best.get("resource_patch")),
                    evidence_file=str(LIVE.relative_to(ROOT)),
                    geometric_and_recipe_fidelity_verified=False,
                    physical_production_verified=False,
                    items_per_second_measured=None,
                    power_watts_measured=None,
                    per_design_ups_measured=None
                )
                missing_by_name.update(missing)
            counts[record["status"]]+=1
            out.write(json.dumps(record,ensure_ascii=False,separators=(",",":"))+"\n")
    if len(prior)!=500 or unique!=98:
        raise RuntimeError(f"Expected 500 prior cases and 98 tested, got {len(prior)} {unique}")
    manifest={
        "schema":"autoengineer-community-source-fidelity-v10",
        "generated_utc":datetime.now(timezone.utc).isoformat(),
        "total_queue":500,
        "tested_small_unique":unique,
        "status_counts":dict(counts),
        "source_entities_lost_by_prototype":dict(missing_by_name.most_common()),
        "primary_criterion":"all original source entity prototype counts preserved AND every imported entity ghost revived",
        "more_strict_than_v9":True,
        "unverified":["geometry","recipe configuration","module contents",
                      "circuit and wire fidelity","fluid routing","sustained output",
                      "energy consumption","factory UPS"],
        "modset":"isolated Pyanodons Factorio 2.1.23",
        "test_surfaces":"artificial flat grass-1; iron-ore patch for one mining layout",
        "original_source_blueprints_changed":False,
        "original_game_save_changed":False,
        "physical_production_verified_count":0,
        "source":str(LIVE.relative_to(ROOT)),
        "results":str(DEST.relative_to(ROOT)),
    }
    MANIFEST.write_text(json.dumps(manifest,indent=2),encoding="utf-8")
    print(json.dumps(manifest,indent=2))


if __name__=="__main__":
    main()

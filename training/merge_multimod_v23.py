"""V23 unified 500-record multi-profile blueprint placement evidence dataset."""
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/".local/factorio-training/v3-benchmarks"
PYANODONS=BASE/"benchmark_500_placement_v20.jsonl"
SPACE=BASE/"spaceage-v21-20261101-131112/prototype_results_500.jsonl"
SA_RUNS=[
    BASE/"spaceage-place-v22-20261101-131422/source_placement.jsonl",
    BASE/"spaceage-place-v22-20261101-131445/source_placement.jsonl",
    BASE/"spaceage-place-v22-20261101-131451/source_placement.jsonl",
    BASE/"spaceage-place-v22-20261101-131457/source_placement.jsonl",
]
DATA=BASE/"benchmark_500_multimod_v23.jsonl"
MANIFEST=BASE/"benchmark_500_multimod_v23_manifest.json"


def load(path):
    with path.open(encoding="utf-8") as src:
        return [json.loads(s) for s in src]


def main():
    if DATA.exists() or MANIFEST.exists():
        raise RuntimeError("V23 output exists; never overwrite historical evidence")
    pY=load(PYANODONS)
    space={x["blueprint_id"]:x for x in load(SPACE)}
    sa_rows=[r for path in SA_RUNS for r in load(path)]
    sa={r["blueprint_id"]:r for r in sa_rows}
    if len(pY)!=500 or len(space)!=500 or len(sa)!=135:
        raise RuntimeError("Missing full benchmark evidence")
    if len(sa)!=len(sa_rows):
        raise RuntimeError("Space Age physical cases duplicated")
    counts=Counter()
    profile_passes=Counter()
    availability=Counter()
    with DATA.open("x",encoding="utf-8") as output:
        for old in pY:
            key=old["blueprint_id"]
            space_record=space[key]
            tested_sa=sa.get(key)
            py_status=old["diagnostic_class"]
            py_pass=bool(old["source_faithful_revival"])
            sa_pass=bool(tested_sa and tested_sa["status"]=="strict_pass")
            # v22 chooses only designs whose prototypes were unavailable in Py.
            if py_pass and sa_pass:
                raise RuntimeError("Overlapping passing data expected to be disjoint")
            profiles_passed=(
                (["Pyanodons_2.1.23"] if py_pass else [])
                +(["SpaceAge_2.1.23"] if sa_pass else []))
            py_missing=bool(old["live_entity_prototype_absence"])
            sa_missing=bool(space_record["missing_entity_prototypes"])
            availability[(py_missing,sa_missing)]+=1
            was_placed=bool(old["ghost_entity_revival_tested"]
                            or (tested_sa is not None))
            if profiles_passed:
                status="source_entity_census_revived_in_live_game"
            elif was_placed:
                status="placed_or_imported_but_source_fidelity_failed"
            elif not py_missing or not sa_missing:
                status="prototype_available_but_no_full_physical_test"
            else:
                status="prototypes_absent_from_both_test_modsets"
            counts[status]+=1
            for profile in profiles_passed:
                profile_passes[profile]+=1
            result={
                "blueprint_id":key,
                "split":old["split"],
                "source":old["source"],
                "game_version":"2.1.23",
                "pyanodons":{
                    "missing_prototypes":old["live_entity_prototype_absence"],
                    "diagnostic_class":py_status,
                    "source_entity_census_revived":py_pass,
                    "physical_tested":old["ghost_entity_revival_tested"],
                    "evidence":old.get("evidence_file"),
                },
                "space_age":{
                    "missing_prototypes":space_record["missing_entity_prototypes"],
                    "physical_tested":tested_sa is not None,
                    "source_entity_census_revived":sa_pass,
                    "imported_entity_count":tested_sa.get("expected") if tested_sa else None,
                    "revived_count":tested_sa.get("revived") if tested_sa else None,
                    "failure_reason":tested_sa.get("status") if tested_sa else None,
                },
                "test_category":status,
                "passing_profiles":profiles_passed,
                "original_source_entity_count":old["entity_count"],
                "geometry_and_metadata_exact_parity_verified":False,
                "recipe_and_circuit_behavior_verified":False,
                "production_rate_items_per_second":None,
                "power_watts_measured":None,
                "per_design_ups_measured":None,
                "actual_factory_production_verified":False,
                "training_approved":False,
                "source_unchanged":True,
                "original_game_save_unchanged":True,
            }
            output.write(json.dumps(result,ensure_ascii=False,separators=(",",":"))+"\n")
    manifest={
        "schema":"autoengineer-multimod-benchmark-v23",
        "date_utc":datetime.now(timezone.utc).isoformat(),
        "blueprints":500,
        "profiles":["Pyanodons_2.1.23","SpaceAge_2.1.23"],
        "classifications":dict(counts),
        "strict_source_entity_revive_passes_by_profile":dict(profile_passes),
        "combined_unique_strict_source_entity_revive_passes":
            sum(profile_passes.values()),
        "prototype_availability_pair_counts":{
            f"pY_missing={a},SA_missing={b}":v
            for (a,b),v in availability.items()
        },
        "tested_space_age_small_unique":len(sa),
        "physically_verified_production_blueprints":0,
        "source_item_or_wire_metadata_equivalence_untested":True,
        "mod_profiles_cannot_be_interchanged_without_testing":True,
        "saves_or_original_sources_modified":False,
        "results":str(DATA.relative_to(ROOT)),
        "Space_Age_game_evidence":[str(p.relative_to(ROOT)) for p in SA_RUNS],
    }
    MANIFEST.write_text(json.dumps(manifest,indent=2),encoding="utf-8")
    print(json.dumps(manifest,indent=2))


if __name__=="__main__":
    main()

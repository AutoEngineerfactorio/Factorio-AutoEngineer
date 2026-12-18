"""Create corrected, evidence-linked outcomes for all 500 benchmark candidates.

Original v3 result and game saves remain intact. Only observed entity-ghosts
(not auxiliary tile ghosts) count toward blueprint construction.
"""
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / ".local/factorio-training/v3-benchmarks"
SOURCE = BASE / "benchmark_500_results.jsonl"
OUTPUT = BASE / "benchmark_500_placement_v9.jsonl"
MANIFEST = BASE / "benchmark_500_placement_v9_manifest.json"


def read_lines(file):
    with file.open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream]


def complete(row):
    return (row["status"] == "observed"
            and row["expected"] == row["ghost_valid"]
            and row["ghost_names"] == row["expected_names"]
            and row["revived"] == row["expected"])


def main():
    if OUTPUT.exists() or MANIFEST.exists():
        raise RuntimeError("Corrected report already exists; do not overwrite")
    past = read_lines(SOURCE)
    runs = sorted(BASE.glob("live-v9-*/placements.jsonl"))
    if not runs:
        raise RuntimeError("No corrected flat-ground live evidence")
    run = runs[-1]
    observations = read_lines(run)
    groups = {}
    controls = []
    for row in observations:
        if row["id"] == "synthetic-control":
            controls.append(row)
        else:
            groups.setdefault(row["id"], []).append(row)
    if len(past) != 500 or len(groups) != 98:
        raise RuntimeError(f"Expected 500 cases and 98 tested; got {len(past)}, {len(groups)}")
    counters = Counter()
    details = Counter()
    with OUTPUT.open("x", encoding="utf-8") as output:
        for old in past:
            key = old["blueprint_id"]
            result = {
                "task_id": old["task_id"],
                "blueprint_id": key,
                "split": old["split"],
                "source": old["original_source"],
                "game_version": "2.1.23",
                "modset": "isolated Pyanodons testing profile",
                "source_integrity_passed": old["source_data_integrity_passed"],
                "missing_entity_prototypes": old["missing_live_entity_prototypes"],
                "missing_recipe_prototypes": old["missing_live_recipe_prototypes"],
                "entity_count": old["entity_count"],
                "invalid_entity_number_count": old["invalid_entity_numbers"],
                "status": "awaiting_suitable_mod_profile" if old["missing_live_entity_prototypes"]
                          else "not_selected_for_small_placement_test",
                "flat_ground_prepared": False,
                "ghost_entity_revival_tested": False,
                "game_entity_ghosts_created": None,
                "game_entities_revived": None,
                "auxiliary_ghosts_reported": None,
                "complete_source_entity_revival": False,
                "power_watts_measured": None,
                "items_per_second_measured": None,
                "per_design_ups_measured": None,
                "physical_production_verified": False,
                "training_approved": False,
                "evidence_file": str((BASE/"preflight_500.jsonl").relative_to(ROOT))
            }
            if key in groups:
                rows = groups[key]
                supplied = next((x for x in rows if x.get("resource_patch")),None)
                no_ore = next((x for x in rows if not x.get("resource_patch")),None)
                evaluated = supplied or no_ore
                assert evaluated is not None
                verified = complete(evaluated)
                label = ("full_entity_revival_with_supplied_ore" if verified and supplied
                         else "full_entity_revival_flat_ground" if verified
                         else "incomplete_entity_revival")
                result.update(
                    status=label,
                    flat_ground_prepared=True,
                    artificial_ore_patch=bool(supplied),
                    ghost_entity_revival_tested=True,
                    game_entity_ghosts_created=evaluated["ghost_valid"],
                    game_entities_revived=evaluated["revived"],
                    auxiliary_ghosts_reported=(
                        evaluated["ghost_returned"]-evaluated["ghost_valid"]),
                    complete_source_entity_revival=verified,
                    missing_source_ghost_names=evaluated["missing_from_ghosts"],
                    failed_ghost_revive_names=evaluated["failed_revives"],
                    no_ore_placement_complete=complete(no_ore) if no_ore else None,
                    evidence_file=str(run.relative_to(ROOT))
                )
                details["auxiliary_ghosts"]+=result["auxiliary_ghosts_reported"]
                details["tested_unique"]+=1
                details["completed_unique"]+=verified
            counters[result["status"]]+=1
            output.write(json.dumps(result,ensure_ascii=False,separators=(",",":"))+"\n")
    if len(controls)!=2 or not all(complete(x) for x in controls):
        raise RuntimeError("The four-entity synthetic control did not pass twice")
    manifest={
        "date_utc":datetime.now(timezone.utc).isoformat(),
        "schema":"autoengineer-community-500-placement-v9",
        "total_queued":500,
        "test_profile":"isolated Factorio 2.1.23 Pyanodons",
        "flat_ground_tiles_written":37249,
        "synthetic_controls_verified":len(controls),
        "source_entity_ghosts_only_scored":True,
        "source_blueprints_preserved":True,
        "original_game_saves_preserved":True,
        "status_counts":dict(counters),
        "additional_counts":dict(details),
        "source_results":str(OUTPUT.relative_to(ROOT)),
        "evidence_run":str(run.relative_to(ROOT)),
        "verified_production_blueprints":0,
        "measured_watts_or_sustained_ups":0,
        "not_guaranteed":"connection functionality, recipe throughput, belts, fluids, circuit logic, surface-specific survival, power consumption",
        "previous_0_of_40_result":"superseded for small layouts by validated flat-ground test; source tiles included empty-space"
    }
    MANIFEST.write_text(json.dumps(manifest,indent=2),encoding="utf-8")
    print(json.dumps(manifest,indent=2))


if __name__=="__main__":
    main()

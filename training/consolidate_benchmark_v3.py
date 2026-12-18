"""Consolidate 500 case prototype preflight and physically observed placement/production results.

Never assigns throughput, watts or UPS to blueprints without measurements.
"""
import collections
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / ".local/factorio-training/v3-benchmarks"
SMOKE = ROOT / ".local/phase-d-physical-smoke"


def load_lines(path):
    return [json.loads(line) for line in path.open(encoding="utf-8")]


def main():
    sources = load_lines(OUT / "preflight_500.jsonl")
    runs = sorted(x for x in OUT.glob("live-*")
                  if (x / "summary.json").is_file() and
                  (x / "live_placements.jsonl").is_file())
    if not runs:
        raise RuntimeError("No finished live benchmark found")
    run = runs[-1]
    game_manifest = json.loads((run / "summary.json").read_text(encoding="utf-8"))
    live = {row["blueprint_id"]:row
            for row in load_lines(run / "live_prototype_checks.jsonl")}
    placed = {row["source_blueprint_id"]:row
              for row in load_lines(run / "live_placements.jsonl")}
    assert len(sources)==500 and len(live)==500 and len(placed)==40
    control = SMOKE / "20261101-070458" / "result.json"
    if not control.is_file():
        raise FileNotFoundError(control)
    control_data = json.loads(control.read_text(encoding="utf-8"))
    counters = collections.Counter()
    invalid_position = 0
    out = OUT / "benchmark_500_results.jsonl"
    if out.exists():
        raise RuntimeError("Benchmark dataset already exists, refusing overwrite")
    with out.open("w",encoding="utf-8") as output:
        for row in sources:
            key=row["blueprint_id"]
            proto = live[key]
            absent=proto["missing_prototypes_in_actual_game"]
            outcome={
                "task_id":row["id"],"blueprint_id":key,
                "split":row["split"],"original_source":row["source"],
                "source_data_integrity_passed":row["status"]=="structural_preflight_finished",
                "entity_count":row.get("entity_count"),
                "factorio_executable_version":"2.1.23",
                "mod_profile":"isolated_pyanodons_test_modset",
                "status":"prototype_unsupported" if absent else "not_yet_physically_tested",
                "missing_live_entity_prototypes":absent,
                "missing_live_recipe_prototypes":proto.get("missing_recipes_in_actual_game",[]),
                "invalid_entity_numbers":row.get("invalid_numbers",0),
                "invalid_positions":row.get("invalid_positions",0),
                "physical_placement_attempted":False,
                "production_verified":False,
                "measured_items_per_second":None,
                "measured_power_watts":None,
                "measured_per_design_ups":None,
                "training_approved":False,
                "evidence_file":str((run / "live_prototype_checks.jsonl").relative_to(ROOT))
            }
            counters["prototype_present"]+=not bool(absent)
            counters["prototype_missing"]+=bool(absent)
            invalid_position+=bool(row.get("invalid_positions"))
            if key in placed:
                attempt=placed[key]
                imported=attempt.get("imported")
                revived=attempt.get("revived")
                complete=isinstance(imported,int) and imported>0 and imported==revived
                legal=attempt.get("can_place_true")==imported
                outcome.update(
                    status="ghost_placement_complete" if complete else "ghost_partial",
                    physical_placement_attempted=True,
                    game_blueprint_entities_imported=imported,
                    game_ghosts_created=attempt.get("ghosts"),
                    game_ghosts_revived=revived,
                    normal_can_place_true=attempt.get("can_place_true"),
                    normal_can_place_false=attempt.get("can_place_false"),
                    normal_can_place_error=attempt.get("can_place_error"),
                    entire_layout_can_place_by_direct_order=legal,
                    direct_engine_entities_created=attempt.get("direct_created"),
                    direct_creation_does_not_prove_buildability=True,
                    measured_placement_runtime_seconds=attempt.get("runtime_seconds"),
                    evidence_file=str((run / "live_placements.jsonl").relative_to(ROOT))
                )
                counters["placement_attempted"]+=1
                counters["ghost_complete"]+=complete
                counters["all_can_place"]+=bool(legal)
                counters["game_can_place_rejections"]+=attempt.get("can_place_false",0)
            output.write(json.dumps(outcome,ensure_ascii=False,separators=(",",":"))+"\n")
    gear=control_data.get("live_production",{})
    py=control_data.get("observed_multi_production",{})
    evidence={
       "origin":str(control.relative_to(ROOT)),
       "game_version":control_data.get("game_version"),
       "no_steam_save_modified":control_data.get("steam_session_modified") is False,
       "generated_gear_factory":{
          "generated_blueprint_placement_complete":control_data.get(
              "generated_blueprint",{}).get("placement_complete"),
          "physical_blueprint_entities":control_data.get("generated_blueprint",{}).get("expected"),
          "output_gears_on_belts_at_observation":gear.get("observation",{}).get(
              "output_gear_observed"),
          "observation_seconds":gear.get("elapsed_seconds"),
          "observed_ticks_per_second":gear.get("observed_ticks_per_second"),
          "sustained_target_rate_verified":gear.get("verified_target_rate",False)
       },
       "pyanodons_multi_material":{
          "physical_blueprint_placement_complete":control_data.get(
              "observed_multi_material",{}).get("placement_complete"),
          "recipe":py.get("observation",{}).get("recipe"),
          "coke_stored_at_observation":py.get("observation",{}).get(
              "storage",{}).get("coke"),
          "phenol_stored_at_observation":py.get("observation",{}).get(
              "storage",{}).get("phenol"),
          "observation_seconds":py.get("elapsed_seconds"),
          "observed_ticks_per_second":py.get("ticks_per_second"),
          "product_stored":py.get("product_stored"),
          "byproduct_stored":py.get("byproduct_stored"),
          "steady_state_rate_verified":False
       },
       "actual_watts_measured":False,
       "not_attributable_to_500_third_party_blueprints":True
    }
    (OUT/"production_controls.json").write_text(json.dumps(evidence,indent=2),
                                                   encoding="utf-8")
    manifest={
      "generated_utc":datetime.now(timezone.utc).isoformat(),
      "game_version":"2.1.23",
      "source_disposable_save":str(game_manifest.get("disposable_copy")),
      "source_queue_total":len(sources),
      "counters":dict(counters),
      "invalid_position_records":invalid_position,
      "invalid_number_records":sum(bool(row.get("invalid_numbers")) for row in sources),
      "physical_attempted":len(placed),
      "unattempted_placement":500-len(placed),
      "unverified_third_party_production_cases":500,
      "verified_full_community_factories":0,
      "measured_circuit_and_fluid_network_rates":0,
      "measured_factory_power_watts":0,
      "server_idle_sample":game_manifest.get("isolated_server_tick_rate_sample"),
      "control_evidence_file":str((OUT/"production_controls.json").relative_to(ROOT)),
      "per_blueprint_evidence_file":str(out.relative_to(ROOT)),
      "live_source_run":str(run.relative_to(ROOT)),
      "caution":"A successful direct-entity spawn ignores normal blueprint collision rules. "
          "Ghost revival and can_place_entity are distinct checks. "
          "The standalone generated controls are not community blueprint benchmarks.",
      "validation":"benchmark case counts reconciled; no changes to originals",
    }
    (OUT/"benchmark_manifest.json").write_text(json.dumps(manifest,indent=2),
                                                encoding="utf-8")
    print(json.dumps(manifest,indent=2))


if __name__=="__main__":
    main()

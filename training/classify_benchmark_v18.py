"""V18 evidence-aware classification of 500 community blueprint benchmark records."""
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/".local/factorio-training/v3-benchmarks"
PRIOR=BASE/"benchmark_500_source_fidelity_v10.jsonl"
PLACEABILITY=BASE/"placeability-v13-20261101-125826/500_placeability.jsonl"
PROTOTYPES=BASE/"placeability-v13-20261101-125826/prototypes.json"
METADATA=BASE/"minimal-fields-v16-20261101-130139/summary.json"
REVIVAL=BASE/"collision-v17-20261101-130250/revive_order.jsonl"
DEST=BASE/"benchmark_500_diagnostic_v18.jsonl"
MANIFEST=BASE/"benchmark_500_diagnostic_v18_manifest.json"

def lines(path):
    return [json.loads(s) for s in path.open(encoding="utf-8")]


def main():
    if DEST.exists() or MANIFEST.exists():
        raise RuntimeError("Refusing to overwrite previous v18 report")
    old=lines(PRIOR)
    place={r["blueprint_id"]:r for r in lines(PLACEABILITY)}
    protos=json.loads(PROTOTYPES.read_text(encoding="utf-8"))
    metadata=json.loads(METADATA.read_text(encoding="utf-8"))
    revival=lines(REVIVAL)
    assert len(old)==500 and len(place)==500 and len(revival)==2
    reasons=Counter()
    with DEST.open("x",encoding="utf-8") as file:
        for r in old:
            record=dict(r)
            identity=r["blueprint_id"]
            compatibility=place[identity]
            names=r.get("source_missing_entity_names") or {}
            reason=None
            notes=[]
            if r["status"]=="import_dropped_or_changed_source_entities":
                if "beacon" in names:
                    reason="legacy_beacon_alias_incompatible_with_active_modset"
                    notes.append("Hidden 'beacon' entity; item beacon places 'beacon-AM1-FM1'.")
                    notes.append("Do not silently substitute, the beacon behavior may differ.")
                elif names and set(names)<={"assembling-machine-2","assembling-machine-3",
                                            "requester-chest","constant-combinator"}:
                    reason="import_rejected_source_entity_configuration"
                    notes.append("Controlled A/B tests restored entity counts by removing selected metadata.")
                    notes.append("Removing recipe, modules or control behavior changes factory semantics.")
                else:
                    reason="unknown_import_loss"
            elif r["status"]=="source_entities_not_fully_revived":
                reason="ghost_invalidation_during_revival"
                notes.append("Forward revival 8/12, reverse 9/12 in disposable save.")
                notes.append("Geometry/prototype collisions suspected; no layout rewrite performed.")
            elif r["status"].startswith("source_census_revived"):
                reason="entity_count_only_revival_pass"
                notes.append("Entity count and prototype names preserved, not verified production.")
            elif r["status"]=="awaiting_suitable_mod_profile":
                reason="entity_prototype_absent_in_active_test_modset"
                notes.append("Other active mods or DLC may contain missing prototypes.")
            else:
                reason="requires_larger_layout_test"
            candidate_place=[
                {"entity":name,
                 "entity_prototype_hidden":protos[name].get("hidden"),
                 "place_items":protos[name].get("item_names",[]),
                 "item_named_like_entity_places":protos[name].get("same_named_item_places")}
                for name in compatibility["known_unplaceable_entities"]
            ]
            record.update(
                diagnostic_class=reason,
                diagnosed_against_game_version="2.1.23",
                live_entity_prototype_absence=compatibility["missing_entity_prototypes"],
                unplaceable_or_multi_variant_prototype_names=candidate_place,
                entity_item_mapping_checked=True,
                missing_entity_item_mapping_means_unsafe_to_reuse_without_review=True,
                is_fully_verified_factory=False,
                production_rate_measured=None,
                rated_training_example=False,
                recommended_action={
                    "legacy_beacon_alias_incompatible_with_active_modset":
                        "route to matching mod profile or seek explicit conversion review",
                    "import_rejected_source_entity_configuration":
                        "preserve source; compare mod support for controls, modules, recipes and quality",
                    "ghost_invalidation_during_revival":
                        "diagnose collisions using native entity footprint, do not overwrite",
                    "entity_count_only_revival_pass":
                        "verify recipe modules wires logistics and sustained output",
                    "entity_prototype_absent_in_active_test_modset":
                        "route to alternate vanilla or Space Age mod profile",
                    "requires_larger_layout_test":
                        "expand bounded flat-surface test area"
                }.get(reason),
                notes=notes,
                source_blueprint_unchanged=True,
            )
            reasons[reason]+=1
            file.write(json.dumps(record,ensure_ascii=False,separators=(",",":"))+"\n")
    manifest={
        "schema":"autoengineer-benchmark-v18-diagnostic",
        "timestamp_utc":datetime.now(timezone.utc).isoformat(),
        "count":500,
        "reason_counts":dict(reasons),
        "beacon_source_compatibility":{
            "entity_prototype_exists":protos["beacon"]["prototype_exists"],
            "source_entity_hidden":protos["beacon"]["hidden"],
            "source_entity_has_matching_place_item":
                protos["beacon"]["placeable_as_named_entity"],
            "beacon_item_places":protos["beacon"].get("same_named_item_places")
        },
        "source_entity_configuration_tests":{
            key:metadata[key] for key in
            ("quality-template-a","quality-template-b","modded-control")
        },
        "physical_revival_comparison":{
            row["order"]:{"revived":row["revived"],"expected":row["expected"]}
            for row in revival
        },
        "live_profile":"Factorio 2.1.23 isolated Pyanodons",
        "full_factory_steadi_state_benchmarks":0,
        "source_files_changed":False,
        "saved_game_changed":False,
        "warning":"Diagnostic classes are mod-profile specific; source entity census is not full semantics"
    }
    MANIFEST.write_text(json.dumps(manifest,indent=2),encoding="utf-8")
    print(json.dumps(manifest,indent=2))


if __name__=="__main__":
    main()

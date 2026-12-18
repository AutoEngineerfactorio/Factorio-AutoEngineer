"""V20 merge all 500 source-aware benchmark records with larger-design live tests."""
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/".local/factorio-training/v3-benchmarks"
PREVIOUS=BASE/"benchmark_500_diagnostic_v18.jsonl"
BATCHES=[
    BASE/"large-v19-20261101-130602/large_placements.jsonl",
    BASE/"large-v19-20261101-130642/large_placements.jsonl",
    BASE/"large-v19-20261101-130718/large_placements.jsonl",
]
RESULTS=BASE/"benchmark_500_placement_v20.jsonl"
MANIFEST=BASE/"benchmark_500_placement_v20_manifest.json"


def load(file):
    with file.open(encoding="utf-8") as src:
        return [json.loads(x) for x in src]


def main():
    if RESULTS.exists() or MANIFEST.exists():
        raise RuntimeError("Output exists: do not replace previous scoring evidence")
    base=load(PREVIOUS)
    large=[row for path in BATCHES for row in load(path)]
    if len(large)!=78 or len({x["blueprint_id"] for x in large})!=78:
        raise RuntimeError("Large benchmark evidence incomplete or duplicated")
    by_id={r["blueprint_id"]:r for r in large}
    counts=Counter()
    lost=Counter()
    with RESULTS.open("x",encoding="utf-8") as out:
        for current in base:
            row=dict(current)
            row["evidence_level"]="live_small_entity_census" if row["ghost_entity_revival_tested"] else "prototype_observation"
            if row["blueprint_id"] in by_id:
                observed=by_id[row["blueprint_id"]]
                if row["diagnostic_class"]!="requires_larger_layout_test":
                    raise ValueError("Unexpected re-test of selected blueprint")
                status=observed["status"]
                label={
                    "source_census_revived":"source_census_revived_on_flat_ground",
                    "source_import_loss":"source_entity_import_loss",
                    "ghost_revival_incomplete":"entity_revival_incomplete",
                    "invalid_source_numbering_unmodified":"invalid_entity_numbering"
                }.get(status,"benchmark_execution_error")
                missing=observed.get("missing_original_names") or {}
                row.update(
                    diagnostic_class=label,
                    evidence_level="live_larger_entity_census",
                    ghost_entity_revival_tested=status not in
                        ("invalid_source_numbering_unmodified","exception"),
                    complete_source_entity_revival=status=="source_census_revived",
                    source_faithful_revival=status=="source_census_revived",
                    source_name_census_preserved=observed.get("source_name_census_preserved"),
                    game_imported_entities=observed.get("expected"),
                    game_entity_ghosts_created=observed.get("ghost_valid"),
                    game_entities_revived=observed.get("revived"),
                    source_entities=observed.get("source_ent_count"),
                    source_missing_entity_names=missing,
                    source_entities_dropped_by_import=sum(missing.values()),
                    source_blueprint_file_hash_verified=(
                        status!="invalid_source_numbering_unmodified"),
                    source_game_config_metadata_preserved=None,
                    game_auxiliary_ghosts_reported=(
                        (observed["ghost_returned"]-observed["ghost_valid"])
                        if observed.get("ghost_returned") is not None
                        and observed.get("ghost_valid") is not None else None),
                    physical_production_verified=False,
                    items_per_second_measured=None,
                    power_watts_measured=None,
                    per_design_ups_measured=None,
                    training_approved=False,
                    evidence_file=next(
                        str(path.relative_to(ROOT)) for path in BATCHES
                        if observed in load(path))
                )
                lost.update(missing)
            counts[row["diagnostic_class"]]+=1
            out.write(json.dumps(row,ensure_ascii=False,separators=(",",":"))+"\n")
    if sum(counts.values())!=500:
        raise RuntimeError("500 result records were not produced")
    manifest={
        "schema":"autoengineer-benchmark-source-census-v20",
        "created_utc":datetime.now(timezone.utc).isoformat(),
        "source_count":500,
        "game_version":"2.1.23",
        "mod_profile":"isolated Pyanodons disposable copies",
        "small_unique_tested":98,
        "large_unique_evaluated":78,
        "physical_placement_attempted_unique":174,
        "source_numbering_invalid_not_placed":2,
        "prototype_absent_in_profile":324,
        "classification":dict(counts),
        "large_blueprint_entity_losses_by_type":dict(lost.most_common()),
        "strict_fidelity_rule":"original entity prototype counts retained and all entity ghosts revived",
        "geometry_recipe_wire_power_function_verified":False,
        "sustained_items_per_second_measured":0,
        "measured_watts":0,
        "per_blueprint_ups_measured":0,
        "training_examples_approved":0,
        "original_sources_modified":False,
        "original_saves_modified":False,
        "results":str(RESULTS.relative_to(ROOT)),
        "large_live_evidence":[str(path.relative_to(ROOT)) for path in BATCHES]
    }
    MANIFEST.write_text(json.dumps(manifest,indent=2),encoding="utf-8")
    print(json.dumps(manifest,indent=2))


if __name__=="__main__":
    main()

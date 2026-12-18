# AutoEngineer Blueprint Dataset v2 — Reference Corpus

Generated 2026-11-01 from the local community index.
- 78,759 blueprint records; 78,759 structural extractions succeeded.
- 17,643 source families, kept together in a deterministic source-group split.
- 64,145 train candidates / 7,228 validation candidates / 7,386 test candidates.
- No designs automatically designated expert, throughput verified, or approved for training.
- Preserve all original JSON files, provenance, external URLs where known, and any author's rights/restrictions.

## Files

- `.local/factorio-training/v2-reference/reference.jsonl`: source-aware structural feature records, one line per unique blueprint; includes prototype/recipe/module counts, bounding positions and circuit link endpoint counts.
- `.local/factorio-training/v2-reference/features.sqlite`: 58.5 MB fast FTS search database with source family, version and file offsets.
- `.local/factorio-training/v2-reference/manifest.json`: counts, extraction outcomes and explicit limitations.
- `.local/factorio-training/community-index/{sha256}.json`: unmodified blueprint JSON source targets (~6.9 GB).
- `.local/factorio-training/community-index/catalog.sqlite`: original catalog.
- `training/export_blueprint_reference_dataset.py`: reproducible CPU feature exporter.
- `training/search_blueprint_reference_dataset.py`: build and search feature index.

## Commands from D:\\AI\\Factorio-AutoEngineer-Source

```powershell
python training/export_blueprint_reference_dataset.py --workers 6
python training/search_blueprint_reference_dataset.py build
python training/search_blueprint_reference_dataset.py stats
python training/search_blueprint_reference_dataset.py search green circuits --game-major 2
python -m unittest training.test_blueprint_reference_dataset -v
```

## From references to useful AI tasks

1. **Retrieval now:** given a requested item, recipe, entity family and active mod catalog, retrieve candidate layouts by label, recipe and prototypes. Return source, claimed version, dimensions and unknown compatibility; never claim observed throughput.
2. **Offline acceptance:** decode and validate geometry, entity numbers, wires, placement and current prototype availability. Always check against *the game's actual active 2.1.x mod catalog*, not the blueprint's historic major version alone.
3. **Physical acceptance:** in disposable test saves only, place layouts, connect resources, fluids and power, collect at least 10-minute-equivalent production and UPS telemetry where useful. Never change the Steam save.
4. **Training prompts:** for rights-cleared examples and verified synthetic/AutoEngineer-owned constructions, capture target product and item/s, inputs, unlocked tech/machines, permitted mods, size/power/resource constraints, and actual blueprint target. Do not infer objectives from a casual title alone.
5. **Preference training:** generate multiple solutions under the same recipe/mod/version constraints; score validated throughput, resource efficiency, footprint, wiring/routing, power, stability, and 60 UPS. Produce pairwise ranked preference examples with reproducible test logs.
6. **Evaluation:** split by source/lineage and then detect near-duplicates across *different* sources using layout hashes. Hold out entire scenarios/mod combinations and validate live, not just textual similarity.

Example **future** fully evidenced training record (only after rights and live measurements are verified):

```json
{
  "task": "design_blueprint",
  "input": {
    "game_version": "2.1.x",
    "active_mod_signature": "<from-live-catalog>",
    "target_product": "<from-user-or-solver>",
    "target_rate_items_per_second": "<requested>",
    "unlocked_machine_prototypes": ["<observed>"],
    "resource_and_footprint_limits": {}
  },
  "output": {
    "blueprint_json_path": "<verified-generated-layout>"
  },
  "metrics": {
    "sustained_measured_rate": "<live-evidence>",
    "power_watts": "<live-evidence>",
    "ups": "<live-evidence>"
  },
  "provenance": {
    "creator": "<known>",
    "license_evidence": "<recorded>",
    "test_log": "<path>"
  },
  "verified_in_game": true
}
```

Those placeholder fields are **schema illustrations**, not measurements.

## Constraints and cautions

- Factorio Wiki says a blueprint can be used unlimited times **in game**. This is not a blanket assertion that every third-party blueprint is in the public domain or can be freely republished as a commercial training corpus.
- For the local reference corpus, preserve `training_allowed=false` until a source's rights terms or creator approval are documented. No source has been automatically marked approved.
- Older 0.x/1.x plans can teach arrangements but are not thereby compatible with Factorio 2.1. Unknown mod entities, recipe unlocks, Space Age mechanics and parameterized blueprints need actual tests.
- Entity counts and prototype names are structural observations, not a complete logistic or circuit graph; circuit-link counts are link endpoints, not verified connectivity.
- Published labels/rates are unverified claims. The same source-book family stays in one split, but near-duplicate plans from separate sources may still require grouping.
- Never execute untrusted blueprint Lua, use unbounded decompression or import raw user text into system prompts.

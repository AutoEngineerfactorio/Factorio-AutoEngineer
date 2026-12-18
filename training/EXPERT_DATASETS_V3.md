# AutoEngineer Expert Dataset v3 — Build and Validation Report

**Generated:** 2026-11-01 on Windows PC DESKTOP-QH3ADGJ.
**Status:** structural/derived/synthetic/reference data available, with evidence-separated smoke reports.
**Not a completed expert demonstration corpus.** No new game save was opened or altered.

## Location

`D:\AI\Factorio-AutoEngineer-Source\.local\factorio-training\v3-expert\`

Each name below corresponds to a newline-delimited JSON file. The `manifest.json` records sizes, split totals, observed source snapshots, and limitations.

| File | Records | Evidence level |
| --- | ---: | --- |
| mechanics_catalog.jsonl | 20,174 | Actual cached recipe/machine prototype observations from 3 mod-profile snapshots |
| production_math.jsonl | 10,000 | Deterministic theoretical outputs from observed recipes (no verified throughput) |
| routing_geometry.jsonl | 10,000 | Original synthetic grid shortest-path examples; algorithmically checked |
| blueprint_problem_tasks.jsonl | 5,000 | Third-party blueprint *retrieval* cases, not proven solved build objectives |
| repair_cases.jsonl | 5,000 | Original synthetic routing failures with reversible corrections |
| research_progression.jsonl | 5,000 | Observed recipe unlock states; not a complete prerequisite graph |
| advanced_logistics.jsonl | 5,000 | Presence/feature labels for retrieved third-party designs; network topology not validated |
| space_age_modded.jsonl | 5,000 | Cached modded/Space Age candidate recipes, not verified placement |
| autonomous_trajectories.jsonl | 2,000 | Synthetic observe/plan/place/verify sequence on abstract grids, not real tool traces |
| optimization_preferences.jsonl | 2,000 | Theoretical active-power comparisons only (not UPS or real output performance) |
| benchmark_queue.jsonl | 500 | Pending disposable-save tests; **0 newly executed** |
| physical_validation_evidence.jsonl | 35 | Summaries of historical physical smoke-test reports; 17 report clean placement, no verified target rates |

**Total: 69,709 records.** The separate blueprint-reference library has 78,759 records (v2).

## Source snapshots

- `2.1.24` mod-catalog snapshot: 5,414 recipes, 128 machines.
- `2.1.24` mod-catalog snapshot: 4,373 recipes, 121 machines.
- `2.1.23` large mod-catalog snapshot: 9,487 recipes, 648 machines.

These snapshots describe what was observed at capture time, not a live guaranteed catalog or universal Pyanodons/Space Age compatibility claim. Their source paths, fingerprint IDs, and enabled mod names are retained.

## Dataset splits and safety

The records contain `split` and `group_id`. Blueprint-derived task splits follow the existing v2 reference library, ensuring an identical blueprint does not cross train/validation/test split through the 3 blueprint-derived task files. Recipe math and prototype examples share profile+recipe grouping. Synthetic paths and repairs share route-family groups. Near-duplicate blueprints from distinct source families have *not* yet been fully clustered across source boundaries.

Training approval is **false** for all records. This does not prevent local reference lookup, algorithm testing or evaluation; it reflects the need to verify permission/terms for third-party designs and to separate synthetic algorithm examples from actual expert game traces. No user-submitted community layout has been designated expert solely by being in the dataset.

## Rebuild and QA

From `D:\AI\Factorio-AutoEngineer-Source`:

```powershell
python -m unittest training.test_expert_datasets_v3 -v
python -m ruff check training/dataset_v3_core.py training/build_expert_datasets.py training/test_expert_datasets_v3.py
python training/build_expert_datasets.py --output .local/factorio-training/v3-expert-new
```

The builder refuses to replace any directory already containing generated JSONL files. It does not edit Factorio saves or the 78,759 canonical source JSON files.

## What is still required to make a strong autonomous Factorio player

1. **Actual game acceptance:** run the 500 queued designs in disposable 2.1.23 test saves, observing source/mod signatures, placement, power, fluids, belts, circuit links and sustained output. The generator did not do this.
2. **Solver-calibrated training pairs:** combine each user objective, active prototype catalog and research state with a generated, *verified* production blueprint. The 5,000 reference tasks alone are retrieval exercises, not this verified paired dataset.
3. **Real autonomous trajectories:** capture game observations, legal tool calls, results, corrective actions, no-cheat compliance and live progress using the AutoEngineer command mod.
4. **Physical ranking:** compare multiple generated factories under identical test supplies and mod state; score output, resource draw, energy, footprint and UPS. The current 2,000 comparisons rank only theoretical active power.
5. **License and lineage audit:** preserve creator attribution, original sources, distinct game versions and near-duplicate clustering; only train on examples whose rights are established.
6. **Mod universality:** re-export live catalogs from the user's active 2.1.23 Vanilla and Pyanodons configurations, and build target/counterfactual cases across recipes, catalysts, probability distributions and alternate machine unlock paths.

## Validation performed

- Ruff: clean.
- Five test checks passed: numeric recipe arithmetic, 250 deterministic path puzzles, unique identifiers and split consistency across all 12 datasets, preservation of the 78,759 original v2 references, and exact split alignment for blueprint-derived tasks.
- No new physical tests performed; no measured factory-rate or UPS guarantees.

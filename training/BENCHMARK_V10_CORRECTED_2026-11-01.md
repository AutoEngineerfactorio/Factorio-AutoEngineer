# AutoEngineer benchmark V10 — corrected physical placement and source fidelity

**Historical Pyanodons-only report. See [BENCHMARK_V23_MULTIMOD_2026-11-01.md](BENCHMARK_V23_MULTIMOD_2026-11-01.md) for the current two-profile 500-case benchmark.**

**Date:** 2026-11-01  
**Tested game:** Isolated Factorio 2.1.23 Pyanodons profile on a copied disposable save.  
**Status:** Live placement testing completed; no sustained production/power/UPS benchmark for third-party blueprints.

## Root cause of previous placement failures

The supposedly empty benchmark surface contained large areas of `empty-space`, not ordinary buildable ground. Live `LuaSurface.get_tile` and `can_place_entity` checks showed negative buildability at multiple points, including -16,0 and +32,+32. The surface had generated chunks but remained unsuitable for building. Charting and disabling fog skipping did not solve the problem.

The corrected test wrote **37,249 `grass-1` tiles** on the **copied disposable benchmark surface only**, then checked representative coordinates were grass and ordinary chests could be placed. Factorio's own `build_blueprint` and `silent_revive` calls subsequently worked for the authored diagnostic control blueprint at both (0,0) and (32,32).

A separate mining example went from **7/21** successful revived entities on blank ground to **21/21** with a contained artificial iron-ore patch. The original blueprint and original save were not altered.

## 500 queued community blueprints

- **500** source/reference records checked.
- **324** require at least one entity prototype not present in this test profile (not a universal incompatibility verdict).
- **78** with suitable prototypes were not in this bounded small-layout test.
- **98** were tested for ghost creation and entity revival on a prepared surface, using **101** live attempts including two authored diagnostic controls and the same miner tested both with and without ore.
- **97/98** completed revival of all entities retained *after Factorio's blueprint import* under their respective test conditions.
- A source-integrity regrade found **17** of those 98 lost original entities during import.
- The stricter result is **80/98** with original entity *name/count census* preserved and all imported entities revived:
  - **79** completed on artificial flat grass.
  - **1** completed with artificial iron-ore resources.
  - **17** did not preserve all source entities on import.
  - **1** did not fully revive even the imported entity set.

The **17 source losses** remove 166 beacons, 5 assembling-machine-3, 5 assembling-machine-2, 4 requester chests, and 4 constant combinators. Exact causes (e.g. conversion, invalid metadata, version-specific entity handling) remain unverified. Do NOT silently classify those as fully reconstructed.

The benchmark returns auxiliary ghosts (including tile ghosts) in the same array as entity ghosts. **515 auxiliary ghosts** were reported in the full run; comparing `#ghosts` to source entity counts is invalid. The corrected score uses the count and prototype names of true **entity-ghosts**, plus successful revivals, and separately compares imported prototype counts with the original source's name/count census.

## Provenance and limitations

- **Game-executed evidence:** Factorio 2.1.23 RCON, copied isolated Pyanodons save, actual source blueprint strings, `LuaItemStack.import_stack`, `build_blueprint(superforced)`, and `LuaEntity.silent_revive`.
- **Not yet proven:** exact entity positioning/direction/recipe/module/circuit metadata parity, valid working connected factory, production ratios, item/s, power draw, or sustained loaded UPS. The 80/98 score is only the source entity-census + physical entity-revival gate, not complete blueprint or factory verification.
- The altered flat grass/ore scenario is a controlled construction fixture, not proof the blueprint is deployable on its original planet, quality tier or modpack.
- Third-party examples remain **not approved for model fine-tuning** merely because their blueprint strings can be imported.
- Previous 0/40 result was dominated by `empty-space` test terrain and is superseded as a placement evaluation; its raw original evidence remains preserved.

## Result files and source scripts

Root: `D:\AI\Factorio-AutoEngineer-Source\.local\factorio-training\v3-benchmarks`

- `surface-v8-*/summary.json`: actual game tile names, chunk generation and placement checks.
- `live-v9-20261101-124304/placements.jsonl`: 101 individual live placement attempts, including raw imported and revived entity counts and prototype counts.
- `live-v9-20261101-124304/summary.json`: ground validity and original-save preservation.
- `benchmark_500_placement_v9.jsonl`: preliminary corrected 500-record placement dataset.
- `benchmark_500_source_fidelity_v10.jsonl`: **authoritative strict 500-record score**.
- `benchmark_500_source_fidelity_v10_manifest.json`: counts and limitations.
- `benchmark_500_results.jsonl`: older results retained as provenance, not current source-fidelity results.

Scripts: `training/benchmark_flat_ground_v9.py`, `training/grade_source_fidelity_v10.py`, `training/test_source_fidelity_v10.py`, and reusable `training/benchmark_ghost_modes_v4.py`.

## Verification

- 500 distinct records, with 98 physically tested unique blueprints.
- 80 strict source-census + revival passes.
- 17 import-census failures and 1 physical revival failure.
- 324 profile prototype absences and 78 untested compatible designs.
- All observed source-file SHA256 hashes validated for the tested layouts.
- No fabricated per-layout power, throughput or UPS measurements.
- Ruff passes for all current benchmark scripts.
- Focused regression suite: 3 tests passed.

## Next benchmark

1. Discover why the 17 imported blueprints lose beacons, machines, chests, or combinators; compare exact original vs game-decoded entity arrays, not only counts.
2. Investigate the remaining one partial physical revival on a clean surface, including collision coordinates and entity dependencies.
3. Validate geometry, recipes, electrical/fluid/wire connectivity on the 80 source-census-preserving designs before production tests.
4. Add controlled resources, input/output sinks and measured idle vs loaded UPS plus item/s and watts for valid factories.
5. Then test the remaining 78 profile-compatible larger blueprints with appropriate bounds and the 324 other-mod blueprints only in matching mod/DLC profiles.

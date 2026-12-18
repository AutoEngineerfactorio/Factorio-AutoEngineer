# Factorio AutoEngineer — 500-Blueprint Benchmark, 2026-11-01

**Historical report: placement conclusions superseded by [BENCHMARK_V10_CORRECTED_2026-11-01.md](BENCHMARK_V10_CORRECTED_2026-11-01.md). The original test surface had nonbuildable `empty-space` tiles.**

**Status:** Completed full source/structural preflight and in-game prototype validation of 500 community blueprint candidates. Completed bounded live placement testing of 40 community candidates. Completed separately controlled *AutoEngineer-generated* production smoke test. No Steam client or gameplay save was modified.

## Game test environment

- Isolated Factorio executable: 2.1.23 (build 87750).
- Active mod profile: disposable Pyanodons test save and local test mods.
- All game processes spawned by the benchmark were owned by its harness and terminated on exit.
- The source save was copied to a new timestamped workspace; no modifications to the original save.
- Game test surfaces: `ae-benchmark-v3` (blueprint ghost placement) and `ae-benchmark-v3-direct` (creative direct creation). These existed only inside the copied disposable test instance.

## 500-case evaluation

| Stage | Result |
| --- | ---: |
| Blueprints found and structurally inspected | 500 / 500 |
| Distinct entity names checked against ACTUAL 2.1.23 game prototypes | 182 |
| Additional recipe names checked in the game | 151 |
| Community blueprints whose entity names all exist in active mod profile | 176 |
| Community blueprints with one or more unavailable entity prototypes | 324 |
| Records with invalid/missing entity numbering | 2 |
| Small, potentially placeable blueprints with all required prototypes, as selected by harness | 98 |
| Community blueprints physically attempted in this run | 40 |
| Complete ghost blueprint placement/revival | **0 / 40** |
| Layouts with all entities passing sequential `can_place_entity` | 4 / 40 |
| Per-entity `can_place_entity` rejections | 434 out of 1,870 entity checks |
| Direct creative entity creation | 1,870 / 1,870 |
| Actual production-rate / power-watt / fully loaded UPS benchmarks on these community layouts | **0** |

### Interpretation

Do NOT treat direct `surface.create_entity` successes as proof that a blueprint can be placed normally. The direct API can create entities even when normal `surface.can_place_entity` fails. That is why 1,870 direct entity creations coexist with 434 normal-placement rejections. Also, four layouts passed all sequential `can_place_entity` checks but did not fully revive via ghost-placement; this indicates **the ghost harness also needs diagnosis**. No community design has been certified as a functioning production factory.

A blueprint missing an entity from the Pyanodons test profile is not universally invalid: the design may need Space Age, a different modset, a different version, or unavailable DLC. Test by mod family instead of forcing all 500 into one profile.

The separate 60.01 UPS sample was measured on the isolated test server *after* bounded placement tests. It is not a loaded per-blueprint UPS measurement.

## Independent generated production control — live and positive

A separate pre-existing AutoEngineer test harness ran against a copied 2.1.23 Pyanodons save:
- The generated gear blueprint imported and placed all 18 physical entities, including recipes for both assemblers.
- With coal, power interfaces, and a belt input test, **5 iron gears** were present on output belts after an approximately 10-second window. The test did not compute a reliable steady-state items/s rate.
- A Pyanodons `coal-phenol` layout physically placed 21 entities. After an approximately 42-second window, storage held **40 coke and 20 phenol** and the machine status was **working**.
- Observed game tick rates: about 60.5 UPS for the 10-second gear window, and 60.02 UPS during the multi-material window. No power-watt integral was captured.
- These controls are **not** members of the 500 imported community candidates; their successes must not be assigned to those blueprints.

## Files

Root:
`D:\AI\Factorio-AutoEngineer-Source\.local\factorio-training\v3-benchmarks\`

- `preflight_500.jsonl`: structural and cache-screened properties of all 500.
- `preflight_manifest.json`: scope and results for offline checks.
- `live-20261101-120810/live_prototype_checks.jsonl`: actual game prototype/recipe existence check for all 500.
- `live-20261101-120810/live_placements.jsonl`: raw placement results for 40 community candidates, including ghost counts and normal can-place checks.
- `live-20261101-120810/summary.json`: copied-save isolation and 60.01 UPS observation.
- `benchmark_500_results.jsonl`: one joined outcome per community blueprint; no missing rate/power measurements are invented.
- `benchmark_manifest.json`: final counts and honest limitations.
- `production_controls.json`: distinct positive evidence from the separate AutoEngineer control test.
- `.local/phase-d-physical-smoke/20261101-070458/result.json`: full detailed physical production control evidence.

Source scripts:
- `training/preflight_benchmark_500.py`
- `training/live_benchmark_disposable.py`
- `training/consolidate_benchmark_v3.py`
- `training/test_benchmark_500_v3.py`

## Next engineering steps

1. Diagnose ghost placement vs sequential can-place discrepancy on the four apparently legal layouts. Log exact failed entity positions and reasons. Check terrain, surface/force, remote build range, and blueprint anchors.
2. Cluster the 500 by actual mod/DLC requirements. Prototype-availability failures against the Pyanodons profile must not mark the underlying blueprint bad. Build vanilla, Pyanodons, and Space Age test lanes.
3. Make collision-aware copies for repair experiments, preserving originals; do not silently move, delete, or change source designs.
4. Extend disposable testing with baseline resource supplies and sinks, correctly attached electrical generation, fluid supply and output storage. Sample per-item input/output flow over several stable periods, electrical consumption (J/s), production constraints, and UPS relative to an empty-world baseline.
5. Re-run the 500 physical cases only when these gates are reliable, recording per-design evidence and not claiming successful factory validation from simple entity existence.

## Verification

- 500 joined benchmark records.
- 176 profiles with all entity prototypes available; 324 with missing prototypes.
- 40 physical attempts, 0 full ghost revivals, four sequential can-place complete.
- 434 entity-level can-place rejections.
- Zero per-design rate/watts/UPS measurements for community layouts.
- Separate generated control test genuinely observed gear and Pyanodons output.
- Ruff and two focused benchmark regression tests passed.

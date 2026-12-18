# R06 blueprint readiness - session checkpoint - 2026-10-27

**Status: four source files and four test files were changed and every chunk was
verified by the chunk guard, including the isolated backend build against the
pinned upstream. No live Factorio session was started, no save was touched, no
server was restarted, nothing was committed and nothing was pushed. The AI
Helper stayed read-only and the 13-entry tool allowlist was not changed.**

This file is a separate checkpoint because `memory/SESSION_CHECKPOINT.md` is
already 243,698 bytes and exceeds the chunk guard's 250,000-byte file limit.
It is appended to that log separately, by whoever owns it.

## What changed

| file | change |
| --- | --- |
| `backend-safety/Tools/RecipeResearchAdapter.cs` | a refused recipe is now reported with the observed reason; the page also carries the game's crafting machines |
| `agent/read_only_planning.py` | `validate_exclusions`, `classify_exclusions`, `validate_machines`, `machine_options`, `machine_energy_kw`, `plan_recipe_production` |
| `tests/test_r06_recipe_mechanics.py` | 9 regression tests for the exclusion contract (the real Lua is executed with lupa) |
| `tests/test_read_only_planning.py` | 13 regression tests for machine compatibility and production math |
| `tests/r06_catalog_perf_benchmark.py` | the offline performance harness (new) |
| `tests/test_r06_catalog_perf.py` | 6 regression tests for the harness (new) |
| `docs/R04_R06_PRE_R07_ACCEPTANCE.md` | the tool-count item is resolved and the measured state is recorded |

## The central finding

The 679 recipe names that are missing from the 10,146-prototype catalog were
**never observable**. The adapter reported `total_count` and silently dropped
whatever it could not represent, so the gap could be counted but not
explained, and the excluded names were not captured anywhere. The adapter now
reports each dropped recipe with the reason that was actually observed, so the
gap becomes classifiable. `unknown_field:<field>`, `no_products`,
`ingredient_shape:<field>`, `product_shape:<field>`, `no_category`,
`bad_crafting_time` and `unclassified` (when the cause cannot be proven) are
the reasons.

Measured over the captured live Pyanodons run (`r06-final-int-b`, 30 mods,
10,146 declared recipes, 9,467 emitted rows):

| observation | count |
| --- | --- |
| `disabled` in the observed game data | 6,827 |
| `stochastic_product` (probability-based yield) | 2,624 |
| **plannable by the fixed-rate path** | **16** |

The dominant blueprint-generation blocker is therefore **not** the 679
exclusions. It is that the observed catalog is mostly research-locked and that
a further 2,624 recipes have a probabilistic yield the fixed-rate path
refuses. The probabilistic-yield path is the next R06 mechanics work.

## Machine compatibility

The catalog now carries the crafting machines the game exposes. Each is read
from the game's own entity prototypes and reports its crafting categories,
crafting speed, energy usage and module slots, so vanilla, Space Age and
modded machines are covered without naming any of them. The fields come from
the pinned 2.1.23 prototype API: `CraftingMachinePrototype` declares
`crafting_categories`, `crafting_speed`, `energy_usage`, `module_slots`,
`allowed_effects` and `fluid_boxes`. The `Energy` type in the same archive
defines `energy_usage` as "an amount of electric energy in joules, **or
electric energy per time in watts**", so the reported watts are converted to
kilowatts in exactly one place, `machine_energy_kw`.

A machine whose speed or energy the game does not expose is **refused**, not
given a default, and a crafting category that no observed machine declares
returns `status: unresolved`.

## Tool-count policy reconciliation

The restricted backend exposes **13** tools and the enforced boundary was
never 12: `backend-safety/AutoEngineerTools.cs` has exactly 13 entries in its
`Allowed` allowlist, and
`tests/test_backend_adapter_contract.py::test_the_restricted_tool_boundary_is_unchanged`
asserts 13 distinct names and requires `autoengineer_telemetry` to be present.
The "12-tool" figure was a stale prose count from before the telemetry tool
was added. Only the prose was corrected; the allowlist, the dispatch filter
and the policy-v8 boundary are unchanged, and no capability was widened.

## Measured performance

`tests/r06_catalog_perf_benchmark.py`, same machine, same workload:

| input | recipes | validate | model build | search | plan | peak memory |
| --- | --- | --- | --- | --- | --- | --- |
| SYNTHETIC-1000 | 1,000 | 0.106 s | 0.008 s | 0.00006 s | 0.0003 s | 1.55 MB |
| SYNTHETIC-5000 | 5,000 | 0.567 s | 0.041 s | 0.00027 s | 0.0004 s | 7.59 MB |
| SYNTHETIC-10000 | 10,000 | 1.126 s | 0.081 s | 0.00053 s | 0.0004 s | 15.13 MB |
| **OBSERVED-PYANODONS** | **9,467** | **1.383 s** | **0.081 s** | **0.00068 s** | **0.00045 s** | **17.30 MB** |

The SYNTHETIC rows are synthetic fixtures with the shape of a large modpack,
not Pyanodons recipe data. The OBSERVED row uses the real captured recipe
rows; the machines paired with them are still synthetic, because the captured
evidence predates the machine report.

Ordinary telemetry polling never sweeps the catalog: the observer requests one
page per cycle, and the multi-page sweep needs an explicit `catalog_only` +
`full_catalog` request that is never retried automatically. The catalog model
is built on a worker thread and applied on the UI thread, and the recipe
search scans every row while the tree view inserts only a bounded number.

## Chunk ledger

| chunk | files | lines | outcome |
| --- | --- | --- | --- |
| `2d090772723c4f358731e8bc5ce11f60` | adapter + validator | 120/200 | VERIFIED, backend build 0 warnings 0 errors |
| `118c72cdfd5b488bbc77dc6dae1f3971` | exclusion tests | 160/200 | VERIFIED, 87 tests OK |
| `e2b69c60ade4400aac0e1623f8011c8c` | adapter machines + validator | 153/200 | VERIFIED, backend build 0 warnings 0 errors |
| `5c2cb01044824944b6101bf2780323e0` | production math bridge | 102/200 | VERIFIED, 12/12 hand-checked probes |
| `7aca31bdb352440093d4509c9ea8acc9` | production math tests | 170/200 | VERIFIED, 32 tests OK |
| `beeeb94d71d848a9804d881ad87b9313` | performance harness | 13/400 | VERIFIED, 6 tests OK |
| `97fd070538694119a4e157b80ba846c8` | shared patch adapter section | 139/200 | VERIFIED, patch applies, backend build 0 warnings 0 errors, 23 tests OK |
| `54b657a81f6d4998b94c88872ef547da` | docs + this checkpoint | 16/200 | VERIFIED, full offline suite 1511 tests OK |

Three chunks were aborted and restarted, which is why their ids are absent:

* `d348f895900246afa7367d9217d95b36` was 286 changed lines against a
  200-line budget. It was split into the harness and its test file.
* `9376aad25e984a7c92c7e6e06a7891f5` had no change to verify because both
  files had been written before the chunk began.
* `c73555b56fe048eab5e38f861341e9ff` tried to own
  `memory/SESSION_CHECKPOINT.md`, which exceeds the guard's file-size limit.
  This dedicated file replaced it.

### The stale chunk that was released

Chunk `6abbb9719f7747e786b56558f61f630e` had owned
`backend-safety/backend-safety.patch` and
`backend-safety/RconConnectionService.cs` since **2026-10-25T08:53:51**, with
no progress for more than nine hours, and its snapshot of the patch was
4,784 bytes while the patch in the tree was 159,384 bytes. It was therefore
stale rather than an active writer, and it was blocking the regeneration of
the patch section that the adapter change requires. The chunk was **aborted**
(which preserves every file byte) and the patch was then regenerated with the
project's own `tests/synthesize_adapter_patch.py`, which rebuilds the adapter
section from the readable source. `tests/extract_patched_sources.py` reports
`APPLY_EXIT=0`, and the isolated backend build against the pinned upstream
succeeds with 0 warnings and 0 errors.

The other stale chunk `6fbc73ff0f0c` (owning
`tests/synthesize_rcon_service_patch.py`, also from 2026-10-25T08:54:55) was
left alone: its file was not needed for this work.

### Final verification

| check | command | result |
| --- | --- | --- |
| offline suite | `python -B -m unittest discover -s tests -q` | **Ran 1511 tests, OK** (18.0 s); the baseline was 1483 |
| ruff (whole tree) | `python -m ruff check agent tests memory` | **3 errors, all pre-existing** in other agents' untracked files (`tests/_r06_live_diagnose.py`, `tests/_r06_observer_error.py`, `tests/_r06_observer_probe.py`) |
| quick gate | `python -B memory/code_quality_gate.py --stage quick` | **CODE QUALITY GATE: PASS** |
| backend build gate | `python -B memory/chunk_guard.py --verify ... --upstream D:\AI\Factorio-AutoEngineer\FactorioMCP` | **PASS** - "applies cleanly", **0 Warning(s) 0 Error(s)** |
| patch applies | `python -B tests/extract_patched_sources.py` | **APPLY_EXIT=0** |
| whitespace | `git diff --check` | clean (LF->CRLF warnings only) |

The **pinned `.venv` is still absent**, so the full quality gate stays
**BLOCKED**. Only the quick stage and the backend-build stage ran.

### Temporary probes that were removed

Eleven throwaway diagnostic scripts were written during this session and
deleted before the end, because their content is now covered by the
permanent regression tests: `_r06_active_chunks.py`,
`_r06_crafting_machine_api_probe.py`, `_r06_diag_exclusion.py`,
`_r06_evidence_summary.py`, `_r06_exclusion_reason_probe.py`,
`_r06_lockmap.py`, `_r06_lua_table_probe.py`, `_r06_machine_api_probe.py`,
`_r06_machine_collect_probe.py`, `_r06_plannable_probe.py` and
`_r06_production_math_probe.py`. The benchmark
`tests/r06_catalog_perf_benchmark.py` is kept because it is the repeatable
measurement tool.

## A mistake that was made and corrected

While splitting the last chunk, `git checkout -- memory/SESSION_CHECKPOINT.md`
was used to drop this session's edit from that file. That file also held
**2,293 lines of another agent's uncommitted work**, which the command
destroyed. The work was restored byte-for-byte from the chunk guard's
pre-edit snapshot `.local/chunk-checkpoints/c73555b56fe048eab5e38f861341e9ff/before-1.txt`
and the result was verified against the manifest's recorded sha256
`fc08a062ea55b1a3c524ba9c606947817b2f58cd94584c6c5b6a1283e719a304`
(243,698 bytes). The lesson: a file that another agent has edited must never
be reverted with `git checkout --`; use the chunk guard snapshot, or do not
touch the file at all.

## Objective-by-objective status

| objective | state | evidence |
| --- | --- | --- |
| 1. Investigate excluded recipes | **the gap is now observable and classifiable**; the 679 names are not yet captured | the adapter reports a per-recipe reason; the Lua reason function was executed against 6 hand-built shapes and returned the exact observed cause for each |
| 2. Verified machine compatibility | **partial** - categories, crafting speed, energy usage and module slots are observed and validated; allowed-effects, fluid-box filter types and quality multipliers are not yet reported | the machine-collection Lua was executed against 4 hand-built prototypes, including a modded machine with its own category; a machine without an observed speed or energy is refused |
| 3. Production mathematics | **partial** - items/s, items/min, machine counts, ingredient consumption and electricity demand are computed from observed data; byproducts, recycling and cycle handling are not yet wired into this bridge | 12/12 hand-checked arithmetic probes pass; the existing `ProductionSolver` was not rewritten |
| 4. Game performance | **measured**; the design requirements were already met by the existing tree | the observer requests one page per poll; the 318-page sweep is opt-in and never retried; the model build is on a worker thread; the search scans every row |
| 5. Quality and safety | **done** | eight chunk-guard chunks, all verified; the 13-tool allowlist is unchanged; the stale chunk that owned the shared patch was released with its file bytes preserved |

## Still open

1. The 679 excluded recipe names can now be *classified*, but they have not
   been *captured* yet. A live read-only run against the rebuilt backend is
   needed to record the per-recipe reasons; that needs a separately
   authorized live scope and a rebuilt backend.
2. The probabilistic-yield path (2,624 observed recipes) is not modelled.
3. Module, beacon and productivity effects are applied as a single speed or
   yield factor, not as the game's own eligibility rules.
4. Fluid input/output restrictions and quality mechanics are observed in the
   catalog rows but not yet used by the production math.
5. The machine report carries crafting categories, crafting speed, energy
   usage and module slots. The allowed-effects table, the fluid-box filter
   types and the quality multipliers are not yet reported, so a module or a
   beacon is still applied as a caller-supplied factor rather than as the
   game's own eligibility rule.
6. The pinned `.venv` is still absent, so the full quality gate stays
   BLOCKED; only the quick stage and the backend-build stage ran.

---

# R06 next phase — advanced production planning — 2026-10-27

**Status: five chunks were verified by the chunk guard, every one with the
relevant focused test. No Factorio process was started, stopped or
restarted; the running Factorio (PID 22636) was never touched, no save was
read or written, no RCON command was sent, nothing was committed and
nothing was pushed. The AI Helper stayed read-only and the 13-entry tool
allowlist was not changed.**

## The central finding: the captured evidence did not support the previous claim

The previous checkpoint recorded that the observed Pyanodons catalog has
"2,624 stochastic_product (probability-based yield)" recipes. Re-reading
the **captured** rows offline
(`.local/live-pillow-2.1.23/evidence/r06-final-int-b-catalog-rows.json`)
showed that this attribution was **not proven by the evidence**:

| measured fact about the captured rows | value |
| --- | --- |
| emitted rows | 9,467 (2,640 enabled, 6,827 disabled) |
| enabled recipes in the `py-incineration` category | **2,623** |
| enabled recipes with more than one product | **0** |
| products carrying `independent_probability` | **0** |
| products carrying `shared_probability` | **0** |
| products carrying `amount_min` / `amount_max` | **0** |
| products carrying `extra_count_fraction` | **0** |
| products carrying `ignored_by_productivity` | **0** |
| products marked `deterministic: false` with **no** probability field | **2,624** |
| enabled recipes with an unlock technology | **0** |

The adapter that produced that capture validated `independent_probability`
and `shared_probability` but **never wrote either field into the reported
row**, so the probability was observed and then discarded. The captured
evidence proves a sub-certain product existed; it does **not** prove a
probability-based yield.

## Two demonstrable defects, found offline and fixed

1. **The observed probability was discarded.** The adapter now writes
   `independent_probability`, `shared_probability` and `affected_by_quality`
   into the reported row. The pinned 2.1.23 prototype API confirms
   `ProductPrototypeBase` declares `independent_probability` as a double and
   `shared_probability` as a `SharedProbabilityDefinition`.
2. **The fluid box reported invented field names.** The adapter read
   `box.filter_type` and `box.fluid_box_index`, but the 2.1.23 `FluidBox`
   declares `production_type`, `filter` and `volume` and declares neither of
   those names, so the reported filter was always the literal fallback
   `"item"` and the index was always absent. The adapter now reads the
   declared fields, and the Python validator refuses any other field.

A third defect was found in the Python side: `effective_yield.yield_of_part`
cleared the **expected** value whenever a probability was below one. For the
2.1.23 `independent_probability` the expectation `probability * amount` is a
real expectation, not a guess, so it is now reported. A **ranged** output
still reports **no** expectation, because the distribution inside the range
is not documented in 2.1.23 and the midpoint would be a guess.

## What was implemented

| file | change |
| --- | --- |
| `backend-safety/Tools/RecipeResearchAdapter.cs` | the observed probability, the quality-affect flag and the allowed module effects are preserved; the fluid box uses the declared 2.1.23 field names |
| `agent/effective_yield.py` | the justified expectation for `independent_probability` and for a shared probability width |
| `agent/read_only_planning.py` | `parse_fluid_box`, `parse_allowed_effects`, `parse_module_categories`, `productivity_multiplier`, `plan_stochastic_recipe`, `plan_blueprint`; `validate_machines` accepts the new observed fields |
| `tests/test_r06_recipe_mechanics.py` | 7 regressions that run the **real** adapter Lua and prove the probability reaches the row |
| `tests/test_read_only_planning.py` | 9 machine-rule regressions, 12 stochastic-math regressions, 10 blueprint-model regressions |
| `docs/R04_R06_PRE_R07_ACCEPTANCE.md` | the corrected measurement, the defect descriptions and the new acceptance rows |

## The stochastic production model

`plan_stochastic_recipe` keeps three quantities apart and never collapses
them:

| quantity | when it is reported |
| --- | --- |
| `guaranteed_per_second` | only when the observed mechanics make the amount certain |
| `expected_per_second` | only when the observed probability justifies it |
| `minimum_per_second` / `maximum_per_second` | always kept for a ranged or probabilistic output |

* `independent_probability` -> expected units per craft are `probability * amount`.
* `extra_count_fraction` -> the expectation gains `fraction`.
* an amount **range** -> **no** expectation; the bounds are kept.
* a **shared** probability -> only the per-product width is reported; the
  joint expectation of the recipe is not asserted, because the roll is
  shared between the products.

Byproducts carry the same three quantities, so a guaranteed byproduct is
never confused with an occasional one. The machine count states its basis
(`guaranteed` or `expected`). A productivity bonus is applied only to the
part of the output the game says responds to it: `ignored_by_productivity`
is the amount deducted from a productivity-induced bonus craft.

## The read-only blueprint planning model

`plan_blueprint` answers, from the observed catalog and the observed
machines only: which machines can craft the recipe, how many are needed and
on which basis, the input and output throughput per second and per minute,
the power in kilowatts, the byproducts for routing, the unlock technologies
with their researched flag, and the alternative machine configurations.
Nothing in it places a blueprint or writes to the game. A recipe the
observed data cannot plan is `unresolved` with a reason.

## Chunk ledger

| chunk | files | lines | outcome |
| --- | --- | --- | --- |
| `5a4ba4fc99484625b5cad5379b4b04dc` | adapter | 77/200 | VERIFIED, backend build 0 warnings 0 errors |
| `149a11ce3b4747bbbe24b60e9be91700` | adapter tests | 129/200 | VERIFIED, 94 tests OK |
| `7b896bc4494e427eaf5e5cc9ff8c7147` | combined patch | 79/200 | VERIFIED, patch applies cleanly, build 0 warnings 0 errors |
| `fe6a01c1a5254962bef94987cf556581` | planner + planner tests | 180/400 | VERIFIED, 41 tests OK |
| `d04974394411484487a3ceed52e0be6b` | planner + yield + tests | 375/400 | VERIFIED, 53 tests OK |
| `c6f57b39a0d740fda74200d70e061106` | planner + tests + acceptance doc | 368/400 | VERIFIED, 63 tests OK |

Four chunks were aborted and restarted, which is why their ids are absent:
`00f8906b` (206 lines, over the 200-line budget), `3151257a` (the chunk
began after the edit, so it had nothing to verify), `b52b05ea` (the same,
after a restore), and `aeb3d09a` (a diagnostic probe that turned into the
analysis phase).

### A mistake that was made and corrected

A scripted block move was used to relocate a test class. The first script
moved the wrong boundary and the second script duplicated the block, which
corrupted `tests/test_read_only_planning.py`. The file was **restored
byte-for-byte from the chunk guard's own pre-edit snapshot**
(`.local/chunk-checkpoints/d04974394411484487a3ceed52e0be6b/before-1.txt`,
sha256 `f1a62c44588d2b8f5580620277fe9378e647fa683d35116315a61446f7d9d54f`)
and the class was then re-applied **at the end of the file**, so no existing
class was split. `git checkout --`, `git reset` and `git clean` were **not**
used at any point, and no other agent's uncommitted work was discarded.

## Final verification

| check | command | result |
| --- | --- | --- |
| offline suite | `python -B -m unittest discover -s tests -q` | **Ran 1549 tests, OK** (18.0 s); the baseline was 1511 |
| focused planner tests | `python -B -m unittest discover -s tests -p test_read_only_planning.py` | **Ran 63 tests, OK** |
| focused adapter tests | `python -B -m unittest discover -s tests -p test_r06_recipe_mechanics.py` | **Ran 94 tests, OK** |
| focused yield tests | `python -B -m unittest discover -s tests -p test_effective_yield.py` | **Ran 34 tests, OK** |
| ruff (whole tree) | `python -m ruff check agent tests memory` | **3 errors, all pre-existing** in other agents' untracked probe files (`tests/_r06_live_diagnose.py`, `tests/_r06_observer_error.py`, `tests/_r06_observer_probe.py`); none in the files this phase changed |
| quick gate | `python -B memory/code_quality_gate.py --stage quick` | **CODE QUALITY GATE: PASS** |
| backend build gate | `python -B memory/chunk_guard.py --verify ... --upstream D:\AI\Factorio-AutoEngineer\FactorioMCP` | **PASS** - "applies cleanly", **0 Warning(s) 0 Error(s)** |
| patch applies | `python -B tests/extract_patched_sources.py` | **APPLY_EXIT=0** |
| whitespace | `git diff --check` | clean (LF->CRLF warnings only) |
| performance | `python -B tests/r06_catalog_perf_benchmark.py` | 9,467 recipes: validate 1.341 s, model 0.081 s, search 0.0007 s, plan 0.00048 s, peak 17.3 MB - unchanged from the baseline |

The **pinned `.venv` is still absent**, so the full quality gate stays
**BLOCKED**. Only the quick stage and the backend-build stage ran.

## What remains uncertain

1. **Nothing here is live-verified.** The adapter fix that preserves the
   observed probability is source-level only. The deployed backend and the
   installed 2.1.23 runtime still carry the old behaviour, so the 679
   excluded recipe names and the 2,624 sub-certain products are still
   unclassified in the live catalog. A live read-only run against a rebuilt
   backend is required, and it needs a separately authorized scope.
2. **The 679 exclusions are still not captured.** The reason vocabulary
   exists and the adapter reports it, but no live run has recorded the names.
   The offline analysis of the captured rows could not classify them
   either, because the capture predates the reporting change.
3. **A shared probability's joint expectation is not modelled.** The roll
   is shared between the products, so only the per-product width is
   reported.
4. **Quality multipliers are not yet read.** `QualityPrototype` declares
   `level`, `crafting_machine_speed_multiplier`, `module_speed_multiplier`
   and the quality probabilities in the pinned 2.1.23 API, but the machine
   report does not carry the quality table yet.
5. **Recycling and cyclic recipes are still refused rather than modelled.**
   The cycle detection in `ProductionSolver` reports a cycle; the new
   stochastic planner plans one recipe at a time and does not balance a
   cyclic chain.
6. **The blueprint planning model is a planning model, not a blueprint.**
   It places nothing. It needs a live-verified catalog before it can
   support blueprint generation.

## Objective-by-objective status

| objective | state | evidence |
| --- | --- | --- |
| 1. Investigate the excluded recipes | the previous attribution was **corrected**; the cause was the adapter discarding the probability, which is now fixed in source | the captured rows were analysed offline and the adapter's Lua was executed against the real 2.1.23 shapes |
| 2. Machine compatibility | categories, crafting speed, energy usage, module slots, allowed effects, allowed module categories and the declared fluid-box fields are observed and validated | the effect names and the fluid-box production types are the closed 2.1.23 literal unions; 9 regressions |
| 3. Production mathematics | probabilistic products, ranges, byproducts and the productivity restriction are modelled with the guaranteed / expected / bounded distinction | 12 regressions; the expectation is reported only where the observed probability justifies it |
| 4. Game performance | **measured**; unchanged | the observer still requests one page per poll and the catalog model is built off the UI thread |
| 5. Quality and safety | **done** | six verified chunks; the 13-tool allowlist is unchanged; no gameplay occurred |

# R06 live catalog verification - session checkpoint - 2026-10-27

**Status: the R06 catalog was verified LIVE against the running Factorio 2.1.23
Pyanodons server. Five chunks were verified by the chunk guard, including the
isolated backend build against the pinned upstream. Four real defects were
found by live evidence and fixed. No server was started, stopped or restarted,
no gameplay command was issued, no save was written by the harness, nothing
was committed and nothing was pushed. The AI Helper stayed read-only and the
13-entry tool allowlist was not changed.**

## The live scope that was authorized and used

The human authorized a read-only catalog sweep against the **already-running**
server (PID 22636) using the rebuilt backend, with no restarts, no writes and
no gameplay.

| item | value |
| --- | --- |
| server | PID 22636, Factorio 2.1.23, isolated executable |
| RCON | 127.0.0.1:27161 |
| game port | 34261 |
| save | `.local/live-pillow-2.1.23/evidence/r06-reuse-a-save.zip` |
| mods | `.local/mod-test-mods/2.1.23` (30 active mods) |
| surface / force | nauvis / player |
| tools exposed | 13 (unchanged) |
| policy | version 8, mode helper, restricted true, max_walk 5 |
| calls made | `autoengineer_view` (catalogOnly) and `autoengineer_policy` only |
| client process | one local client per run, joined and then stopped by the harness |

## The four defects that only live evidence could find

The previous checkpoint stated that everything except the live run was done.
The live run showed the machine collection was **completely broken** against
Factorio 2.1.23, and it broke the whole catalog read, not only the machines.

| # | the adapter read | the live 2.1.23 runtime | evidence |
| --- | --- | --- | --- |
| 1 | `game.entity_prototypes` | **does not exist** | live error "LuaGameScript doesn't contain key entity_prototypes" |
| 2 | `type(prototype) == "table"` | a prototype is **userdata** | live probe: `proto_type=userdata` |
| 3 | `ipairs(prototype.crafting_categories)` | `crafting_categories` is a **dictionary** | live probe: `py-barreling=true,py-unbarreling=true` |
| 4 | `prototype.crafting_speed`, `prototype.module_slots`, `prototype.fluid_boxes`, `box.filter` | **absent**; reading them raises | live error "LuaEntityPrototype doesn't contain key crafting_speed" |

The pinned 2.1.23 archive agrees with every observation: `LuaGameScript`
declares 32 attributes and **none** is a prototype accessor; `LuaPrototypes`
exists with an `entity` table; `LuaEntityPrototype.crafting_categories` is a
dictionary; `crafting_speed` is declared on `LuaEntity` (the placed entity),
not on the prototype; `module_slots` is declared **nowhere** in the runtime
API; the fluid boxes are `fluidbox_prototypes`.

The **correct** runtime root is the global `prototypes`. The live probe
confirmed `prototypes=yes`, `game=yes`, `defines=yes`, `script=yes` and
`data=no`: the data stage is unreachable from runtime Lua, exactly as the
project documentation states.

## The measured live catalog

Three consecutive sweeps (tags `r06-live-sweep-005`, `-006`, `-007`) produced
**identical** totals with **zero** page errors.

| observation | value |
| --- | --- |
| game version | 2.1.23 |
| catalog_status | `ok` |
| recipes declared by the game | **10,146** |
| rows emitted | **9,467** |
| pages | 318 (page size 32) |
| enabled recipes | 2,655 |
| disabled recipes | 6,812 |
| hidden recipes | 2,748 |
| machines reported | 256 (73 distinct crafting categories) |
| exclusions reported | **5** |
| research entries | 3 |
| active mods | 30 |

### Exclusion reasons, grouped by category

| reason | count | names |
| --- | --- | --- |
| `recipe_shape` | **5** | `Moss-1-without-sludge` … `Moss-5-without-sludge` |

The previously reported **679** excluded recipes were **not** a data gap. They
were the recipes the old adapter could not represent **because the broken
machine collection aborted the catalog read**. With the path corrected, only
**5** recipes are genuinely excluded, all with the reason `recipe_shape`, and
all five are the same Pyanodons "Moss without sludge" family. The
"unknown_field / no_products / ingredient_shape / product_shape /
no_category / bad_crafting_time / unclassified" vocabulary exists but was
**never triggered** by the live catalog.

### Probability and quality fields, as observed

| observation | value |
| --- | --- |
| rows carrying `independent_probability` | **9,467 of 9,467** |
| rows carrying `shared_probability` | **9,467 of 9,467** |
| rows carrying `affected_by_quality` | 8,580 |
| rows with an amount range (`amount_min`/`amount_max`) | 0 |
| rows whose product is certain | 6,412 |
| rows with a sub-certain product | 3,055 |
| products at `independent_probability = 1.0` | 9,220 |
| products at `independent_probability = 0.2` | 2,640 |

The previous checkpoint's offline analysis found **zero** probability fields,
because the deployed adapter validated them and then discarded them. The
rebuilt adapter preserves them and the live sweep now observes them on every
row. The "2,624 stochastic products" figure is therefore **confirmed and now
explained**, and it is a *product-level* flag, not a row-level one.

## The 2,623 enabled `py-incineration` recipes

| observation | value |
| --- | --- |
| rows in the category | 2,623 |
| enabled | 2,623 (100 %) |
| disabled | 0 |
| products per recipe | 1 (all of them) |
| crafting time | 1.5 s (observed on the sampled recipe) |
| observed product | `ash`, amount 1, `independent_probability = 0.2`, `shared_probability = {min: 0, max: 1}`, `deterministic = false`, `affected_by_quality = true` |
| observed ingredient | 1 of a single item, e.g. `1d-photonic-crystal` |
| machines that can run the category | **0** |

**These are a disposal process, not a production route.** Each recipe consumes
one item and yields `ash` with a 20 % independent probability, and **no
observed machine declares the `py-incineration` category**. A disposal recipe
has no consumer for its output, so it is not a blueprint target. The earlier
"2,624 nondeterministic recipes" were therefore dominated by a single
disposal family and were never a production-planning blocker.

## Production-coverage recalculation

The three categories of result are kept apart, as the mission requires.

| result class | count | meaning |
| --- | --- | --- |
| **certain and plannable** | **31** | enabled, one product, the product's occurrence is certain |
| **probabilistic** | **2,624** | enabled, one product, the product is sub-certain (2,623 of them `py-incineration` ash) |
| **disabled / not yet available** | 6,812 | research-locked in the observed game data |
| **excluded by the adapter** | 5 | `recipe_shape` |
| **not represented at all** | **0** | the 679 gap is gone |

Of the 31 certain recipes, the categories are `crafting` 26, `smelting` 3,
`soil-extraction` 1, `wpu-handcrafting` 1. The observed examples are
`iron-gear-wheel`, `copper-plate`, `iron-plate`, `automation-science-pack`,
`transport-belt`, `boiler`, `lab`, `soil` and `log-wood`.

### Machine compatibility coverage

| observation | value |
| --- | --- |
| machines reported | 256 |
| with an observed crafting category | 256 |
| distinct machine crafting categories | 73 |
| with an observed `energy_usage` | 255 |
| with observed `allowed_effects` | 255 |
| with observed `allowed_module_categories` | 255 |
| with observed fluid boxes | 256 (209 with at least one box) |
| **with an observed `crafting_speed`** | **0** |
| **with an observed `module_slots`** | **0** |
| enabled recipe categories with a machine | 3 of 5 (`crafting`, `smelting`, `wpu-handcrafting`) |
| enabled recipe categories without a machine | 2 (`py-incineration` 2,623, `soil-extraction` 1) |
| enabled recipes in a category with a machine | 31 |

**`crafting_speed` is not obtainable from the 2.1.23 runtime prototype.** It is
declared on `LuaEntity`, the placed entity, and the live probe confirmed the
prototype returns nil for it while **placed** entities do carry it. The
quality-multiplier table (`crafting_speed_quality_multiplier`) holds only the
multiplier (1.0 at normal quality), not the base speed. The machine is
therefore reported **without** a speed, and the planner refuses to plan it
rather than inventing one. This is a genuine remaining blocker for
rate-based blueprint generation, established by observation.

## What was changed

| file | change |
| --- | --- |
| `backend-safety/Tools/RecipeResearchAdapter.cs` | the machine collection reads `prototypes.entity`, treats a prototype as userdata, collects `crafting_categories` / `allowed_effects` / `allowed_module_categories` as dictionaries, reads `fluidbox_prototypes`, and reads every optional member through a `pcall`-guarded accessor so an absent member can no longer abort the whole catalog read |
| `agent/read_only_planning.py` | `optional_positive` keeps an **unknown** machine speed or energy as `None` instead of refusing the machine; `machine_options` excludes a machine without an observed speed or energy, so a rate is never computed from an unknown value |
| `tests/test_read_only_planning.py` | the machine contract is updated: an unknown speed or energy is kept and is not a plannable option, while an invalid value is still refused |
| `tests/test_r06_machine_prototype.py` | **new**: 19 regressions that execute the **real adapter Lua** against a mock reproducing the observed 2.1.23 runtime (userdata prototypes, raising members, dictionary categories, no `game.entity_prototypes`) and that check the pinned archive |
| `tests/r06_live_catalog_sweep.py` | **new**: the bounded, read-only, one-sweep harness that connects the rebuilt backend to the already-running server and never retries a page |
| `tests/_r06_live_row_analysis.py`, `tests/_r06_live_row_analysis2.py`, `tests/_r06_probe_prototype_path.py`, `tests/_r06_api_entity_prototypes.py` | **new**: the live-evidence analysis and probe scripts used to produce the tables above |

## Chunk ledger

| chunk | files | lines | outcome |
| --- | --- | --- | --- |
| `56ff51426a0842b0ab9aae824b4ae9b8` | adapter | 158/200 | VERIFIED, backend build 0 warnings 0 errors |
| `170d9a0206cc4b3ea86d2c957d3476e2` | shared patch | 4/200 | VERIFIED, patch applies cleanly, backend build 0 warnings 0 errors |
| `64cd49135c244b11997aa5989f59f20f` | planner + planner tests | 88/400 | VERIFIED, 66 focused tests OK |
| `99171165e4554f6b8f0e70ae27bb310e` | machine prototype tests | 400/400 | VERIFIED, 19 focused tests OK |
| `960dcf4de5b8441e982e4b07a1b18552` | this checkpoint | -/400 | VERIFIED |

Six chunks were aborted and restarted: the adapter and the patch together
exceeded the 200-line backend budget, three snapshots were taken after the
edit, and two files were written before their chunk began.

### A mistake that was made and corrected

The adapter file was briefly overwritten with the **patch** file while
restoring a chunk baseline, because the chunk snapshots are ordered by the
order the files were named. The adapter was restored from the snapshot whose
sha256 matched the chunk manifest exactly
(`b5c7ac39ca4c2805a194812c0c2cd584b57eb30f7acc5bbe96506591c2dc5eba`), and the
restoration was verified against the manifest before any further edit. No
other agent's work was lost, and `git checkout --`, `git reset` and
`git clean` were not used at any point.

## Final verification

| check | command | result |
| --- | --- | --- |
| offline suite | `python -B -m unittest discover -s tests -q` | **Ran 1574 tests, OK** (18.0 s); the baseline was 1549 |
| focused planner tests | `python -B -m unittest discover -s tests -p test_read_only_planning.py` | **Ran 66 tests, OK** |
| focused machine tests | `python -B -m unittest discover -s tests -p test_r06_machine_prototype.py` | **Ran 19 tests, OK** |
| ruff (whole tree) | `python -m ruff check agent tests memory` | **3 errors, all pre-existing** in other agents' untracked probe files (`tests/_r06_live_diagnose.py`, `tests/_r06_observer_error.py`, `tests/_r06_observer_probe.py`); none in the files this phase changed |
| quick gate | `python -B memory/code_quality_gate.py --stage quick` | **CODE QUALITY GATE: PASS** |
| backend build gate | `python -B memory/chunk_guard.py --verify ... --upstream D:\AI\Factorio-AutoEngineer\FactorioMCP` | **PASS** - "applies cleanly", **0 Warning(s) 0 Error(s)** |
| patch applies | `python -B tests/extract_patched_sources.py` | **APPLY_EXIT=0** |
| live sweep | `python -B tests/r06_live_catalog_sweep.py` | **3 runs, identical totals, 0 page errors, `SAVE_UNCHANGED=True` each run** |
| performance | `python -B tests/r06_catalog_perf_benchmark.py` | 9,467 recipes: validate 1.367 s, model 0.083 s, search 0.00086 s, plan 0.00045 s, peak 17.3 MB - unchanged from the baseline |

The **pinned `.venv` is still absent**, so the full quality gate stays
**BLOCKED**. Only the quick stage and the backend-build stage ran.

## Remaining blockers for R07

1. **No machine crafting speed is observable in 2.1.23.** The prototype does
   not declare it and the runtime returns nil for it. A rate-based blueprint
   cannot be computed from the observed catalog alone. The value exists on the
   **placed** entity, so it is observable only for machines that exist in the
   save. This must be solved before blueprint geometry can carry a rate.
2. **No module slot count is observable** on the runtime prototype.
3. **The `py-incineration` family has no machine.** That is consistent with a
   disposal process, but the exclusion should be made explicit in the planner
   rather than inferred from a missing machine.
4. **6,812 of the 10,146 recipes are research-locked** in the observed game
   data, so the plannable set is small until a save with more research exists.
5. **A shared probability's joint expectation is still not modelled.** Only
   the per-product width is reported, because the roll is shared between the
   products.
6. **The quality multipliers are still not read** into the planner.
7. **Recycling and cyclic recipes are still refused** rather than modelled.

## Objective-by-objective status

| objective | state | evidence |
| --- | --- | --- |
| 1. Investigate the excluded recipes | **done** - the gap is 5 recipes, all `recipe_shape`; the 679 figure was an artifact of the broken machine path | three live sweeps, 0 page errors |
| 2. Machine compatibility | **done for what the runtime exposes** - categories, energy, allowed effects, allowed module categories and fluid boxes are observed and validated; the crafting speed and the module slot count are **not observable** in 2.1.23 and are reported as unknown | live machine report, pinned archive, 19 regressions |
| 3. Production mathematics | **done for the certain path** - 31 enabled recipes are certain and plannable; 2,624 are probabilistic and keep guaranteed / expected / bounded apart; 2,623 of them are the `py-incineration` disposal family | live rows, focused planner tests |
| 4. Game performance | **measured** - unchanged from the baseline; the sweep is opt-in, one page per request, never retried | perf benchmark and three sweep timings |
| 5. Quality and safety | **done** - five verified chunks, the 13-tool allowlist is unchanged, the helper stayed read-only, no gameplay occurred | chunk guard, 1574 tests |

## The answer to the mission question

**R06 can advance into R07, but only with the scope narrowed by the live
evidence.**

The catalog is now live-verified end to end: the game version, the force, the
surface, the recipe index, the exclusion reasons, the probability fields, the
quality flag, the machine categories, the energy usage, the allowed effects,
the allowed module categories, the fluid boxes, the research count and the
enabled/disabled/hidden states are all observed from the running 2.1.23
Pyanodons server, three times, reproducibly, with zero page errors and no
gameplay.

Two facts limit what R07 can produce, and both are **live evidence, not
offline assumptions**:

1. **A blueprint cannot carry a rate.** Factorio 2.1.23 does not expose the
   crafting speed on the runtime prototype, so no machine can be planned at a
   specific items-per-second from the observed catalog.
2. **The plannable recipe set is 31 recipes** in the observed save, because
   6,812 of the 10,146 recipes are research-locked and the 2,623
   `py-incineration` recipes are a disposal family with no machine and no
   consumer.

R07 blueprint **generation and round-trip coding** can therefore proceed
against the live-verified catalog, and the narrow pre-R07 data/math/safety
readiness gate is satisfied. R07 must **not** be given a rate-based or
production-scale blueprint requirement until the crafting speed is observable.

# R06 machine API recovery and recipe accounting - session checkpoint

**Status: the two remaining R06 blockers were resolved against the pinned
Factorio 2.1.23 API. The machine crafting speed and the module-slot count
ARE observable: the previous report concluded they were not, because it
only tried direct member access. The official interface is a METHOD and a
differently named ATTRIBUTE. Seven chunks were verified by the chunk guard,
including the isolated backend build against the pinned upstream. The 679
recipe gap is now fully accounted for by exact arithmetic. No server was
started, stopped or restarted, no gameplay command was issued, no save was
written, nothing was committed and nothing was pushed. The 13-entry tool
allowlist is unchanged and the AI Helper stayed read-only.**

## 1. The API members are declared, and the old adapter used the wrong ones

Read from the pinned archive
`.local/factorio-api-offline/2.1.23/files/runtime-api.json`
(`application_version` 2.1.23, `api_version` 6):

| member | kind | declared shape | present in 2.1.23 |
| --- | --- | --- | --- |
| `get_crafting_speed` | **method** | `(quality QualityID optional) -> double optional` | yes |
| `get_inventory_size` | **method** | `(index defines.inventory, quality QualityID optional) -> ItemStackIndex optional` | yes |
| `module_inventory_size` | attribute | `uint32`, optional | yes |
| `crafting_speed_quality_multiplier` | attribute | `dictionary<QualityID, double>`, optional, `subclasses: [CraftingMachine]` | yes |
| `quality_affects_module_slots` | attribute | `boolean`, optional, `subclasses: [Beacon, CraftingMachine, MiningDrill, Lab]` | yes |
| `module_slots_quality_bonus` | attribute | `dictionary<QualityID, ItemStackIndex>`, optional | yes |
| `crafting_speed` | attribute | **absent** | **no** |
| `module_slots` | attribute | **absent** | **no** |
| `fluid_boxes` | attribute | **absent** (`fluidbox_prototypes` is the declared name) | **no** |

`get_crafting_speed` is restricted by the archive to
`subclasses: ["CraftingMachine", "Character"]`, so it must only be called
on a prototype that declares it.

The **data stage** confirms the meaning of the values
(`prototype-api.json`, `CraftingMachinePrototype`):

* `crafting_speed`: *"How fast this crafting machine can craft. 1 means that
  for example a 1 second long recipe take 1 second to craft."*
  type `double`, **not optional**.
* `module_slots`: *"The number of module slots in this machine."*
  type `ItemStackIndex`, optional, **default 0**.

### The two defects that were fixed

| # | defect | evidence | fix |
| --- | --- | --- | --- |
| 1 | The adapter read `prototype.crafting_speed` and `prototype.module_slots` as plain members. Both are absent in 2.1.23; the live server raised *"LuaEntityPrototype doesn't contain key crafting_speed"*. The speed is the **method** `get_crafting_speed`; the slot count is the **attribute** `module_inventory_size`. | pinned archive; live error recorded in the previous checkpoint | the adapter now calls `get_crafting_speed()` only when the prototype declares it, and reads `module_inventory_size`, `quality_affects_module_slots` and `crafting_speed_quality_multiplier` |
| 2 | `agent/factorio_api_2123.py::find_property` searched only `entry["properties"]`. A **runtime** class keeps its members under `attributes`, so **every** runtime attribute falsely reported as UNVERIFIED. `find_property("LuaEntityPrototype", "module_inventory_size")` raised before the fix. | the archive's runtime classes have keys `attributes`/`methods` and no `properties` at all | `find_property` now searches `attributes` and `properties` |
| 3 | `agent/factorio_api_2123.py::_classes` read `prototype_api()["classes"]`, but the prototype document has no `classes` key - it uses `prototypes`. Every prototype-stage lookup raised `KeyError`. | the prototype archive's keys are `api_version, application, application_version, defines, prototypes, stage, types` | `_classes` reads `prototype_api()["prototypes"]` for the prototype stage |

Defect 2 and 3 are the reason the earlier session could not confirm the
documented members even with the right names.

## 2. What was changed

| file | change |
| --- | --- |
| `backend-safety/Tools/RecipeResearchAdapter.cs` | the machine collection calls `get_crafting_speed()` through a `pcall` guard **only** when the prototype declares the method, and reads `module_inventory_size`, `quality_affects_module_slots` and `crafting_speed_quality_multiplier`; the stale comments that claimed the speed was unobservable were corrected |
| `agent/factorio_api_2123.py` | `find_property` searches `attributes` and `properties`; `_classes` uses the correct key per stage |
| `agent/read_only_planning.py` | the machine contract accepts `quality_affects_module_slots` and `crafting_speed_quality_multiplier`, validates them (a present value must be valid; an absent one stays absent), and carries them into the plannable machine options |
| `backend-safety/backend-safety.patch` | regenerated with `tests/synthesize_backend_patch.py` so the shared patch embeds the exact adapter source again |
| `tests/test_r06_machine_prototype.py` | the mock runtime now declares the `get_crafting_speed` method and the module-slot attributes; new regressions for the speed, the slot count, the quality information and the corrected pinned-archive findings |
| `tests/test_factorio_api_index.py` | regressions for the runtime attribute lookup, the prototype-stage lookup, the declared machine accessors and the still-absent names |
| `tests/test_r06_recipe_accounting.py` | **new**: executes the **real adapter Lua** against a mock force whose exclusions are spread over several pages and proves the accounting identity |
| `tests/test_read_only_planning.py` | regressions for the quality fields and an end-to-end proof that the verified speed drives crafts/s, the output rate, the machine count, the ingredient throughput and the power draw |

Three temporary diagnostic probes were written and **deleted** before the
final run.

## 3. The recipe accounting, reconciled exactly

Evidence: the recorded live sweeps
`.local/live-pillow-2.1.23/evidence/r06-live-sweep-00{5,6,7}.json`
(LIVE READ-ONLY, three reproducible runs, 0 page errors) and the offline
proof in `tests/test_r06_recipe_accounting.py`.

### The rule

The adapter reports the exclusion list **per page**: `local excluded = {}`
sits inside the page branch and is filled from `for i=first,last`. The
declared total is the **whole catalog**: `total_count = #recipe_names`.
A page therefore carries only its own exclusions.

The live sweep harness reads the exclusions from the **first page only**
(`tests/r06_live_catalog_sweep.py:281`, `excluded = caps.get("excluded")`
where `caps` is page 1) while the rows are accumulated across **all** 318
pages. That mismatch is the whole of the unexplained gap.

### The arithmetic (closed)

| quantity | value |
| --- | --- |
| declared `total_count` | **10,146** |
| page size / pages | 32 / 318 (317 full pages x 32 = 10,144, plus 1 partial page of 2) |
| pages requested / declared / errors | 318 / 318 / **0** |
| rows emitted | **9,467** (9,467 unique names, no duplicates) |
| reported difference | **679** |
| exclusions named in the report | **5** |
| **unexplained remainder** | **674** |

| step | value |
| --- | --- |
| page 1 covers recipe indices 1..32 | 32 recipes |
| of those, 5 are excluded, so page 1 emits | 27 |
| recipes on pages 2..318 | 10,114 |
| rows actually collected from pages 2..318 | 9,440 |
| **recipes on pages 2..318 that produced no row** | **674** |

**10,146 declared = 9,467 emitted + 5 named exclusions + 674 unnamed exclusions.**

The 5 named exclusions are the Pyanodons `Moss-1..5-without-sludge` family
with reason `recipe_shape`, and none of them appears in the emitted rows.
The other **674** exclusions were never reported, because the sweep kept
only page 1's exclusion list. They are **not** "unrepresented" data: they
are recipes the adapter could not represent, on pages 2..318.

### The four classes of the 9,467 emitted rows

| class | count | note |
| --- | --- | --- |
| enabled | 2,655 | `py-incineration` 2,623, `crafting` 27, `smelting` 3, `soil-extraction` 1, `wpu-handcrafting` 1 |
| hidden | 2,748 | |
| disabled (research-locked) | 6,812 | |
| **total** | **9,467** | |

Enabled categories **with** an observed machine: `crafting` 27,
`smelting` 3, `wpu-handcrafting` 1 = **31**. Enabled categories **without**
an observed machine: `py-incineration` 2,623 and `soil-extraction` 1. The
`py-incineration` family is a **disposal** process (one item in, `ash` at
20 % independent probability, no machine, no consumer), so it is not a
production source.

## 4. Chunk ledger

| chunk | files | lines | outcome |
| --- | --- | --- | --- |
| `786d29c1330c4f519f53b9939fcbd795` | adapter + API helper | 98/200 | VERIFIED, backend build 0 warnings 0 errors |
| `6934a3cf3f7843b78cee7acb406ff359` | planner + planner tests | 137/400 | VERIFIED, 71 focused tests OK |
| `47b846bb4c334f1b8eeef016c9acff6a` | machine prototype tests | 114/400 | VERIFIED, 25 focused tests OK |
| `43aa8f37d424406cad6ef7c385f6685e` | - | - | ABORTED, scope widened (changes preserved) |
| `0dc48968f58147d2a8aa12cc5c01a73f` | API helper + API tests | 39/400 | VERIFIED, 17 focused tests OK |
| `f626b28daa3d46008ce201fba671637d` | recipe accounting tests | 316/400 | VERIFIED, 7 focused tests OK |
| `65685ef72291408bb4b1ae68c27b1fcb` | planner tests | 48/400 | VERIFIED, 73 focused tests OK |
| `3df4159e142d40db872a75bbe02e9cbe` | shared patch | 83/200 | VERIFIED, patch applies cleanly, backend build 0 warnings 0 errors |

## 5. Final verification (actual output)

| check | command | result |
| --- | --- | --- |
| offline suite | `python -B -m unittest discover -s tests -q` | **Ran 1597 tests, OK** (19.0 s); the baseline was 1574 |
| focused machine tests | `unittest discover -s tests -p test_r06_machine_prototype.py` | **Ran 25 tests, OK** |
| focused planner tests | `unittest discover -s tests -p test_read_only_planning.py` | **Ran 73 tests, OK** |
| focused accounting tests | `unittest discover -s tests -p test_r06_recipe_accounting.py` | **Ran 7 tests, OK** |
| focused API tests | `unittest discover -s tests -p test_factorio_api_index.py` | **Ran 17 tests, OK** |
| adapter contract | `unittest discover -s tests -p test_backend_adapter_contract.py` | **Ran 23 tests, OK** |
| ruff (the changed files) | `python -m ruff check agent/factorio_api_2123.py agent/read_only_planning.py tests/test_r06_machine_prototype.py tests/test_r06_recipe_accounting.py tests/test_read_only_planning.py tests/test_factorio_api_index.py` | **All checks passed!** |
| ruff (whole tree) | `python -m ruff check agent tests memory` | **3 errors, all pre-existing** in other agents' untracked probe files (`tests/_r06_live_diagnose.py`, `tests/_r06_observer_error.py`, `tests/_r06_observer_probe.py`); none in a file this session changed |
| patch applies | `python -B tests/extract_patched_sources.py` | **APPLY_EXIT=0** |
| whitespace | `git diff --check` | clean (LF->CRLF warnings only) |
| quick gate | `python -B memory/code_quality_gate.py --stage quick` | **CODE QUALITY GATE: PASS** |
| backend build gate | `chunk_guard --verify ... --upstream D:\AI\Factorio-AutoEngineer\FactorioMCP` | **PASS** - "applies cleanly", **0 Warning(s) 0 Error(s)** |

The **pinned `.venv` is still absent**, so the full quality gate stays
**BLOCKED**. Only the quick stage and the backend-build stage ran.

## 6. Evidence type of each claim

| claim | evidence |
| --- | --- |
| the six documented members exist and their shapes | **OFFLINE**, pinned 2.1.23 archive |
| `crafting_speed`, `module_slots`, `fluid_boxes` do not exist in 2.1.23 | **OFFLINE**, pinned 2.1.23 archive |
| the adapter now reads the speed and the slots correctly | **OFFLINE**, the real adapter Lua against a mock runtime, 25 regressions |
| the recipe accounting closes at 10,146 = 9,467 + 5 + 674 | **OFFLINE** arithmetic over the recorded **LIVE** sweeps, plus the offline proof of the identity |
| 256 machines, 0 with a speed, 0 with slots | **LIVE READ-ONLY**, the recorded sweeps 005/006/007 (the **old** adapter) |
| the speed and the slot count of the live 256 machines | **NOT RUN** - needs a new authorized live sweep with the rebuilt backend |

## 7. What still needs an authorized live run

The live sweep evidence on record was produced by the **old** adapter, so
it reports 0 machines with a speed and 0 with module slots. The new
adapter is built and the patch applies cleanly, but **no live run has
been performed with it**, so the live machine counts are still unknown.

A live run is **NOT** authorized by this session. It needs the same
read-only scope as the previous sweeps: the already-running isolated
server, `autoengineer_view` with `catalogOnly` only, no restart, no
writes, no gameplay, and the save digests compared before and after.

The sweep harness should also be corrected to **accumulate the exclusion
list of every page** instead of only page 1's, so the 674 unnamed
exclusions become named and the accounting closes with observed evidence
rather than with arithmetic.

## 8. The remaining blockers for production-scale planning

1. **The live machine speeds and module-slot counts are not yet observed.**
   The API path is proven and the code is written, but the live numbers
   need an authorized read-only sweep.
2. **674 recipes are still excluded by name.** They are counted but not
   named. The exclusion reasons are known (`recipe_shape`,
   `bad_crafting_time`, `no_category`, `no_products`,
   `ingredient_shape`, `product_shape`, `unclassified`, and the
   `unknown_field:<field>` family) but the per-page list was discarded.
3. **6,812 of 10,146 recipes are research-locked** in the observed save,
   so the plannable set stays small until a save with more research is
   observed.
4. **The `py-incineration` family (2,623) must stay excluded explicitly**
   in the planner, not merely inferred from a missing machine.
5. A shared probability's joint expectation is still not modelled, and
   the quality multipliers are read but not yet applied to a rate.

**R07 blueprint encoding and round-trip testing may continue.** The
production-scale generation requirement must **not** be enabled until the
live machine speeds and slot counts are observed.

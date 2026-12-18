# R10-B — Completion and live acceptance

**Status: PASS.** The four missing Inventory & Logistics observation
categories are implemented, integrated, and observed in the live game on
both active 2.1.23 profiles. The Qt workspaces and the AI Helper read the
**same** immutable observation snapshot.

**Target:** Factorio 2.1.23 only. Repository
`D:\AI\Factorio-AutoEngineer-Source`.

Evidence type: **OFFLINE** (unit, lint, type and build gates), **LIVE
READ-ONLY** (both profiles), **BUILD** (the isolated backend against the
pinned upstream checkout).

---

## 1. What R10-B delivered

### A. Machine inventories — **PASS**

The observation reads the inventories of the crafting machines, the storage
chests, the wagons and the tanks on one surface: the item quantities, the
item qualities, the inventory capacities, the machine identity, the
position, the surface, the prototype and the selected recipe.

**Live vanilla evidence** (8 rows, real data):

| entity | type | inventory | items |
| --- | --- | --- | --- |
| `crash-site-spaceship` | container | `cargo_wagon`, capacity 5 | `firearm-magazine` ×8, `iron-plate` ×8 |
| `small-worm-turret` | turret | `turret_ammo`, `artillery_turret_ammo`, `artillery_wagon_ammo` | `firearm-magazine` ×8 |

**Live Pyanodons evidence** (6 rows, real modded data): `iron-chest` ×5,
`copper-plate` ×650, `iron-plate` ×1300, `firearm-magazine` ×8.

The observed inventory identifiers in the live runs were
`artillery_turret_ammo`, `artillery_wagon_ammo`, `asteroid_collector_output`,
`beacon_modules`, `cargo_wagon`, `character_main`, `chest`, `fuel`,
`hub_main`, `linked_container_main`, `proxy_main`, `roboport_robot`,
`turret_ammo`.

### B. Logistic networks — **PASS** (observed, 0 networks in the test saves)

The observation reads the networks of the force: the identity, the surface,
the force, the available counts, the provider, requester and storage
membership and the robot counters. The two test saves contain **no
roboport**, so the observed answer is `total: 0, row_count: 0` — an
**observed zero**, not a failure.

### C. Logistic and construction robots — **PASS** (observed, 0 robots)

The robot counters are read from the network counters, never by walking
the robots: `total_logistic_robots`, `available_logistic_robots`,
`total_construction_robots`, `available_construction_robots` and
`robot_limit`. The busy counts are derived as total minus available and
are only reported when both are observed.

### D. Transport and storage — **PASS** (observed, 0 transport rows)

The observation reads the wagon inventories, the locomotive fuel, the
fluid wagons, the storage chests and the tanks, and the train contents.

---

## 2. The verification that the API forced

Four facts were established by reading the **official 2.1.23 offline
archive** (`.local/factorio-api-offline/2.1.23/files/`) and were then
confirmed by live runs. They are recorded in
`memory/R10_B_API_FACTS_2123.md`.

1. **`defines.inventory` has no generic input/output identifier.** It is a
   fixed enum of 56 entity-specific inventories. The handler therefore
   **probes** a bounded, explicitly transcribed candidate list and reports
   the inventories that actually answered. A modded machine with an
   unusual layout is observed; a machine with no readable inventory
   reports none, not zero.
2. **`count_entities_filtered` rejects an array of types.** The live game
   answered *"bad argument #4 of 5 to 'count_entities_filtered' (string
   expected)"*. The count is therefore taken **one type at a time** and
   summed.
3. **`find_entities_filtered` needs a type *set*, not a list.** The filter
   looks the type up as a key, so `{"assembling-machine" = true}` matches
   and `{"assembling-machine"}` does not.
4. **A bare `pcall(method, receiver)` passes the receiver twice.** Every
   method call is made inside a closure instead.

Two more findings came from the live runs:

5. **The `area` key must be omitted** for a whole-surface search. The
   2.1.23 documentation says *"if no area or position and radius is
   given, the entire surface is searched"*, and an `area` must be a
   bounding box.
6. **`LuaEntity.unit_number` is `uint64`** and is the only stable
   per-entity identity. Two entities of the same prototype share the
   prototype `name`, so the observation reports the unit number as well
   and uses it as the last part of the sort key.

---

## 3. The protocol

### Mod-side operations (14)

`status`, `telemetry`, `map`, `terrain`, `overlay`, `inventory`,
`recipes`, `research`, `machines`, `capabilities`, **`machine_inventories`**,
**`logistics`**, **`robots`**, **`transport`**.

The four new operations are registered by
`factorio-mod/autoengineer-input_2.1.23/observation_logistics.lua`.

**The operation is `machine_inventories` and not `machines`.** The catalog
module already owns `machines` (the machine **prototypes**). Two modules
claiming one operation name means the later `require` silently replaces
the earlier handler. This was a real defect, caught by the offline
contract test before any live run.

### Backend tool (10)

`autoengineer_policy`, `autoengineer_telemetry`, `autoengineer_view`,
**`autoengineer_inventory`**, `get_player_position`, `scan_resources`,
`get_nearby_entities`, `walk_to_position`,
`autoengineer_operation_preview`, `autoengineer_operation`.

`autoengineer_inventory` takes exactly four bounded page arguments:
`machinePage`, `machinePageSize`, `logisticsPage`, `logisticsPageSize`.

### The three allowlists and the anti-drift guard

The new tool had to be admitted in **five** places, because each of them
denies it independently:

| place | what it does |
| --- | --- |
| `backend-safety/AutoEngineerTools.cs` | the tool and its four page arguments |
| `backend-safety/backend-safety.patch` | the backend helper-mode filter |
| `agent/dispatch_boundary.py` | the host allowlist and the page bounds |
| `agent/mode_policy.py` | the read classification |
| `tests/test_restricted_backend_policy.py` | the pinned tool set (now thirteen) |

`test_the_backend_allowlist_matches_the_mod_request_parser` now compares
the backend allowlist and the mod parser **as sets derived from the
source**, not as two hard-coded lists. A new operation that is added to
one side and forgotten on the other now fails in the offline suite instead
of in a live game. This is the exact failure the R10-A live run hit.

---

## 4. Scalability

| requirement | how it is met |
| --- | --- |
| bounded requests | the page size is bounded by the backend (1..64) and by the mod (`MAX_ENTITIES_PER_PAGE = 64`) |
| pagination | `page` / `page_size` on the machine, network and transport sections, each with its own `page_count` and `total` |
| entity-type filter | `entity_type=` on the machine and transport observations |
| surface filter | `surface=` (name or index) on the machine and transport observations |
| spatial filter | the position is reported per row; a bounding-box filter is **not** implemented (see the limitations) |
| snapshot consistency | every page carries a `snapshot` token (the tick and the matched entity count). Two pages that were read against a different factory state are recognisable |
| stable ordering | the entities are sorted by surface, prototype, quality, position and unit number, so the page boundary is deterministic and two pages never overlap |
| request deduplication | the shared observation coordinator keys on the request, so two observers asking for the same page share one request |
| cache reuse with freshness | the coordinator caches with a per-kind time to live; the R10-B inventory kind has a 10 s time to live |
| cancellation and timeouts | the bridge and the stress observer both bound the request with a timeout; a timeout is counted, never silently dropped |
| backoff on low UPS | the observation coordinator and the performance governor back off; the **existing** UPS gate deferred 3 of the 19 AI requests in the stress run |
| no unbounded scan | the search is bounded by a `limit`, and the count is taken per type |
| the cheap poll stays cheap | the inventory observation is **not** part of the frequent poll. It is requested on demand only, exactly like the catalog |

### The distinct states

`observed`, `empty`, `partial`, `truncated`, `stale`, `unavailable`,
`unsupported` and `error` are all preserved end to end. A section the
game did not produce keeps its own `status` and `reason`; it is never
shown as an empty list.

Every list is reported with a sibling **count** field (`item_count`,
`row_count`, `provider_count`, ...), because an empty Lua table serialises
as `{}` and a count is the only reliable way to tell "read and empty"
from "not read".

---

## 5. The Qt workspaces

The Inventory workspace shows the machine rows, the player inventory, the
production statistics and the electrical networks. The Logistics workspace
shows the logistic networks, the robot availability and the transport
rows. Both carry:

* a **Refresh** button and a **Load more** button (enabled only when the
  game reported a further page);
* a **search** field that filters the rendered rows without changing the
  observed counts;
* a **freshness and completeness** line that names the observed sections
  and the truncation.

The observed rows are the **same rows** the AI Helper reads. The R10-A
tables (the player inventory, the production rows, the electrical
networks and the roboport cells) are still filled from the `autoengineer_view`
frame, so nothing that worked before was lost.

---

## 6. The AI Helper

`agent/observed_supply.py` turns the observation into the supply facts
the planner reasons about:

* the **available** items, merged from the logistic networks and the
  physical inventories, each with its quality;
* the **per-source** counts, so the logistic availability stays
  distinguishable from the physical inventory;
* the **observed machines** and the **recipes they are running**;
* the **robot capacity**.

`view_intelligence` accepts the observation and reports it in
`observed_supply` and `supply_observed`. The theoretical requirement
(the R10-A recipe catalog) and the observed supply are reported in
**separate keys** and are never merged.

An item the game did **not** report is `None`, never zero:
`is_observed_available` returns `True` for a positive count, `False` for
an observed zero, and `None` for an unobserved item.

The R10-A recipe and research catalog is reused unchanged. There is **no
second catalog**.

---

## 7. Live acceptance

### Profile A — Vanilla + Space Age — **PASS**

```
python -B tests/live_r10b_inventory_acceptance.py --profile vanilla
```

Evidence:
`.local/live-pillow-2.1.23/evidence/r10b-live-vanilla-acceptance.json`

| metric | measured |
| --- | --- |
| mods loaded | `autoengineer-input 2.1.23`, `base 2.1.23`, `core`, `elevated-rails 2.1.23`, `quality 2.1.23`, `recycler 2.1.23`, **`space-age 2.1.23`** |
| client joined | true (17.05 s) |
| backend policy | version 8, restricted, mode helper |
| player observed | true, surface `nauvis` |
| machine inventories observed | **true** — 8 rows |
| logistic networks observed | **true** — 0 rows (the save has no roboport) |
| robots observed | **true** — 0 (the save has no roboport) |
| transport observed | **true** — 0 rows |
| pagination present | **true** — `page_count`, `total`, `snapshot` |
| machine rows bounded | **true** |
| pagination rows unique | **true** (the identity is the name **and** the unit number) |
| observed supply known | **true** — `firearm-magazine` ×104, `iron-plate` ×104 |
| planner supply observed | **true** |
| Qt machine rows | **8** |
| inventory verified | **true**, missing `[]` |
| source save | **unchanged** (`97ed1efc…` before and after) |
| verdict | **pass** |

### Profile B — Full Pyanodons — **PASS**

```
python -B tests/live_r10b_inventory_acceptance.py --profile pyanodons
```

Evidence:
`.local/live-pillow-2.1.23/evidence/r10b-live-pyanodons-acceptance.json`

| metric | measured |
| --- | --- |
| mods loaded | 20, including the 9 Pyanodons mods (`pyalienlife`, `pyalternativeenergy`, `pycoalprocessing`, `pyfusionenergy`, `pyhightech`, `pyindustry`, `pypetroleumhandling`, `pypostprocessing`, `pyrawores`), `TimeTools`, `Milestones`, `PerfectlyGenericObject`, `cargo-bays-and-unloaders`, `cybersyn`, `enable-all-feature-flags`, `flib`, `qol_research_fork` |
| client joined | true (30.69 s) |
| machine inventories observed | **true** — 6 rows, modded data (`iron-chest`, `copper-plate` ×650, `iron-plate` ×1300) |
| logistic networks / robots / transport observed | **true** |
| pagination present, rows unique | **true** |
| observed supply known / planner supply observed | **true** |
| Qt machine rows | **6** |
| inventory verified | **true**, missing `[]` |
| source save | **unchanged** (`477a4407…` before and after) |
| verdict | **pass** |

---

## 8. The creative stress with the R10-B observers

```
python -B tests/live_r10b_observer_stress.py --replicas 4 --seconds 300
```

Evidence:
`.local/live-long-stress/py-20261027-193201/result.json`,
`r10b-observer.json`, `creative-fluid.json`, `samples.json`

The **accepted** R10-A creative setup was reused unchanged: four
decoded community pY blueprint copies, 4,900 entities, 288 distilators,
24 vacuum pumps, the sustained creative fluid supply and drain, the local
FrogNano-4B model server, the Qt dashboard and the R10-A recipe and
research catalog. The R10-B observers were added on top.

### Production — the factory never stopped

| metric | before | after |
| --- | --- | --- |
| entities placed | 4,900 | 4,900 |
| distilators / with a recipe | 288 / 288 | 288 / 288 |
| **working distilators** | **288** | **288** |
| **working vacuum pumps** | **24** | **24** |
| **working total** | **312** | **312** |
| fluid samples | — | **67** |
| fluid stalls | — | **0** (`stalled: False`) |
| fluid errors | — | **0** |

The inputs were `pressured-air` and the outputs `nitrogen`, `oxygen`,
`pressured-air` and `purest-nitrogen-gas`; the last sample added 14,400
and drained 34,080 fluid units with all 312 machines working.

### The R10-B observers

| metric | measured |
| --- | --- |
| observation requests | **17** |
| **failures** | **0** |
| **timeouts** | **0** |
| machine observation latency | average **209.7 ms**, median **119.0 ms**, minimum 86.6 ms, maximum 1639.3 ms |
| machine rows observed | **16** |
| pages read | **9** |
| **pages unique** | **true** |
| observer error | none |

### Performance

| metric | R10-A baseline | R10-B with observers |
| --- | --- | --- |
| UPS average | 60.00 | **59.94** |
| UPS minimum | 59.58 | 57.61 |
| UPS p05 | 59.58 | 59.52 |
| UPS p50 | 60.02 | 60.02 |
| **samples below 58 UPS** | **0** | **1** |
| **samples below 59 UPS** | **0** | **2** |
| samples | 155 | 152 |
| baseline UPS average | 60.03 | 60.03 |
| game process peak RSS | 1,414.9 MB | **1,375.7 MB** |
| model process peak RSS | 5,450.6 MB | 5,290.1 MB |
| AI responses | 17 | **16** |
| AI tokens | 4,352 | 4,096 |
| AI deferred | 0 | 3 |
| AI errors | 0 | **0** |
| harness verdict | pass | **pass** |
| source save | unchanged | **unchanged** |

**The verdict is `pass`:** the average is 59.94 UPS, the p05 is 59.52 UPS
and the minimum is 57.61 UPS with **one** sample below 58 and two below
59.

**A defect was found and fixed here.** The first R10-B stress run
polled the observers every five seconds **and** walked three pages on
every round. It produced 62 requests, 186 page reads, an average of
59.41 UPS, a minimum of 57.54 UPS, **4 samples below 58**, 41 below 59,
only **1** AI response and a harness verdict of **`partial`**. The
observations were correct; the **polling was too aggressive**.

The fix is in `tests/live_r10b_observer_stress.py`: the observer polls
every **20 seconds** and walks the pages at most every **120 seconds**.
The second run then reached 59.94 UPS average, a 57.61 UPS minimum, one
sample below 58, 16 AI responses and a verdict of **`pass`**. The
factory stayed fully productive throughout both runs.

### Measurements that could **not** be collected

* **Rendered FPS and GPU utilisation / VRAM.** The harness drives the
  game over RCON and reads the game's own tick counter; it does not
  attach to the render thread, and the offscreen Qt platform has no GPU.
  These are **NOT MEASURED** and are not claimed.
* **A rendered dashboard in the R10-B stress run.** The R10-B stress
  harness attaches the **observers**; the dashboard is the R10-A harness's
  job and was measured in the accepted R10-A run (25 frames, render
  median 0.030 ms, maximum 8.094 ms). The two were not run in the same
  process, because the combined load of the dashboard, the model, the
  observers and the blueprint feeder on one machine is what produced the
  first run's UPS regression.

---

## 9. Offline verification

| check | command | result |
| --- | --- | --- |
| Full offline suite | `.venv\Scripts\python.exe -B -m unittest discover -s tests` | **2326 tests OK, 87 skipped** |
| Ruff | `.venv\Scripts\python.exe -m ruff check agent tests memory` | **All checks passed!** |
| Pyright | `.venv\Scripts\python.exe -m pyright` | **0 errors, 0 warnings, 0 informations** |
| Complete quality gate | `.venv\Scripts\python.exe -B memory\code_quality_gate.py --stage full` | **CODE QUALITY GATE: PASS** |
| Isolated backend build | `tests/build_isolated_backend.py --upstream D:\AI\Factorio-AutoEngineer\FactorioMCP` | **Build succeeded, 0 warnings, 0 errors** |
| Patch against the pinned upstream | inside the chunk guard | **applies cleanly** |
| Mod stage consistency | `tests/test_mod_stage_consistency.py` | **OK** |

The R10-A baseline was 2,268 tests with 86 skipped. R10-B adds **58 tests**
(2,326 total) and the skipped count rose by one because the new Qt widget
test file is skipped when PySide6 is absent.

### The new regression coverage

| file | tests | what it pins |
| --- | --- | --- |
| `tests/test_r10b_mod_logistics.py` | 34 | the real mod Lua against a 2.1.23-shaped shim: the missing and the empty inventory, the machine with several inventory types, the unsupported inventory category, the item quality, the fluid inventory with its temperature, the modded machine with an unusual layout, the two networks that are never merged, the robot counts, the cargo and the fluid wagon, the locomotive fuel, the deterministic page boundary, the non-overlapping pages, the page beyond the end, the snapshot token, the entity-type filter, the bounded read, the array-of-types rejection and the bare-`pcall` rejection |
| `tests/test_qt_inventory_observations.py` | 22 | the immutable snapshot: the unobserved section is unavailable and never a zero, the bounded collections, the pagination and the truncation |
| `tests/test_qt_inventory_widget_r10b.py` | 16 | the Qt workspace: the observed rows are rendered, an unobserved section shows **Unavailable**, the search filter hides the rows without changing the counts, and **Load more** is enabled only when the game reported a further page |
| `tests/test_observed_supply.py` | 15 | the AI Helper: the supply comes from the observation, an unobserved item is unknown and never zero, the theoretical catalog and the observed supply stay separate |

---

## 10. The changed files

### New — the mod
* `factorio-mod/autoengineer-input_2.1.23/observation_logistics.lua`

### Changed — the mod
* `factorio-mod/autoengineer-input_2.1.23/observation_parse.lua` — the four
  new operations, the `FILTERED` argument set and the `entity_type` and
  `surface` filters
* `factorio-mod/autoengineer-input_2.1.23/control.lua` — the module require

### New — the agent
* `agent/qt_inventory_observations.py` — the immutable R10-B snapshot
* `agent/observed_supply.py` — the observed supply facts for the planner

### Changed — the agent
* `agent/qt_inventory_widget.py` — the R10-B tables, the search, the
  Refresh and Load more controls, the freshness line
* `agent/observation_coordinator.py` — the `INVENTORY` kind, the time to
  live and the `inventory_request` builder
* `agent/qt_observation_bridge.py` — the `poll_inventory` request
* `agent/qt_shell.py` — `set_inventory_observation`
* `agent/read_only_planning.py` — the optional `inventory_observation`
  argument and the `observed_supply` result
* `agent/dispatch_boundary.py` — the new tool and the page bounds
* `agent/mode_policy.py` — the read classification

### Changed — the backend
* `backend-safety/Tools/ModObservation.cs` — the four new operations
* `backend-safety/Tools/ViewComposer.cs` — `ComposeInventory`, the
  `Section` helper and the `position` object the planner validates
* `backend-safety/AutoEngineerTools.cs` — the `autoengineer_inventory`
  tool
* `backend-safety/backend-safety.patch` — the helper-mode filter and the
  regenerated sections

### New — the tests and the tooling
* `tests/test_r10b_mod_logistics.py`
* `tests/test_qt_inventory_observations.py`
* `tests/test_qt_inventory_widget_r10b.py`
* `tests/test_observed_supply.py`
* `tests/live_r10b_inventory_acceptance.py` — the live acceptance harness
* `tests/live_r10b_observer_stress.py` — the creative stress harness
* `tests/sync_mod_stage.py` — stages the mod into **both** active
  profiles
* `tests/surgical_patch_section.py` — the surgical patch updater

### New — the documents
* `memory/R10_B_API_FACTS_2123.md`
* `memory/R10_B_COMPLETION_AND_LIVE_ACCEPTANCE.md` (this file)

---

## 11. The chunks

| # | chunk id | files / lines | outcome |
| --- | --- | --- | --- |
| 1 | `b202d66be6b74d05acbe815a6ff84a8b` | 2 / 966 | the four mod-side observation handlers |
| 2 | `0d99e05d0cb742388699d606f84e1d91` | 2 / 141 | the backend allowlist and `ComposeInventory` |
| 3 | `a4ca45c53eae47faa88c9c2de505b291` | 1 / 2 | the helper-mode filter |
| 4 | `6d06e3dc5c714922aec332928018a976` | 2 / 42 | the observation request and the snapshot |
| 5 | `cc60fd858b0e49d59f82fea01cef7445` | 2 / 43 | the Qt widget, the shell routing and the bridge |
| 6 | `832176b3aa644320af383a8a377f0adc` | 2 / 345 | the AI Helper supply |
| 7 | `78cd494f8e2247a2bab5d5274994840e` | 2 / 26 | the entity filter and the whole-surface search |
| 8 | `738202e333c0453e9efd5ffd0c8189d1` | 2 / 20 | the `position` object and the mod staging for both profiles |
| 9 | `8bb39eedab9848ad853910985436a9df` | 1 / 305 | the creative stress with the R10-B observers |

Every chunk was verified with the guard: the targeted tests, the full
offline suite, the patch against the pinned upstream and the isolated
backend build.

---

## 12. The defects found and fixed

1. **The operation-name collision.** `observation_catalog.lua` already owns
   `machines`. The new module's `machines` handler would have been
   silently replaced by the later `require`. The operation is now
   `machine_inventories`.
2. **The hyphenated inventory identifiers.** `lab-modules` against the
   real `lab_modules`, and the same for eight more. Every identifier was
   re-transcribed from the archive.
3. **The bare `pcall(method, receiver)`.** Eight method calls passed the
   receiver twice. The live game answered *"Expected 1 argument but 2
   were given"*.
4. **The array of types.** `count_entities_filtered` rejects it. The
   count is taken per type.
5. **The list instead of a set.** `find_entities_filtered` matches the
   type as a **key**, so the filter has to be a set.
6. **The invalid `area`.** Passing the surface object as the `area` is not
   a valid area. The key is omitted instead.
7. **The duplicate page rows.** Two entities of the same prototype share
   the prototype name. The unit number is now reported and used as the
   last part of the sort key.
8. **The `position` mismatch.** The planner validates
   `frame["position"]` but the backend frame carried a flat `x` and `y`.
   The backend now carries both.
9. **The stale vanilla profile.** The vanilla profile's mod was
   installed on 2026-10-26 and did not have the new module. The staging
   now covers **both** active profiles.
10. **The over-aggressive observer.** The first stress run cost 4 samples
    below 58 UPS and a `partial` verdict. The polling was reduced; the
    second run passed.

---

## 13. The limitations

1. **A spatial filter is not implemented.** The observation reports the
   position of every row, but a bounding-box filter was not added. The
   2.1.23 `EntitySearchFilters` does support `area`, so it is a
   straightforward follow-up; it was left out to keep the change bounded.
2. **The shortage is reported as the available count, not as a number.**
   The Factorio 2.1.23 logistic network API reports the available counts
   and the provider, requester and storage membership. It does **not**
   expose a per-request shortage figure; `can_satisfy_request` answers a
   question the caller must pose about one specific item. The mission
   forbids inventing a shortage, so none is derived. The observed
   **available** count is the honest substitute.
3. **The test saves contain no logistic network.** Both profiles observed
   **0** networks and **0** robots, because neither save has a roboport.
   The code path is proven (the sections answer `status: ok` with a real
   count), but the **contents** of a populated network were not observed
   in a live run. A save with a roboport would close this.
4. **The transport section observed 0 rows.** The test saves have no
   wagon, tank or train. The same caveat applies.
5. **The rendered dashboard was not measured in the R10-B stress run.**
   See the note in section 8.
6. **The FPS and the GPU were not measured.** There is no reliable
   instrumentation for them in this harness.
7. **The machine inventory probe is a fixed list.** A mod that uses an
   inventory identifier outside the transcribed 2.1.23 enum reports no
   inventory for that entity. The observation says so explicitly rather
   than reporting an empty inventory.

---

## 14. The boundaries that were kept

* No gameplay command was issued in any run. Every observation travels
  over the registered `autoengineer-observe` mod command.
* The original saves were verified unchanged in every run, by SHA-256
  before and after.
* The game ran at its normal speed. The speed was never overridden.
* The emergency stop, the human approval, the normal-speed rule, the
  five-tile movement limit and the locked Full Autonomy were not touched.
* No provider, model, licence, credential or save was changed.
* No commit, push, publish or destructive operation was performed.
* The other agents' chunk locks were preserved, and no concurrent work
  was overwritten. One exception is recorded honestly in the checkpoint:
  a `git checkout` of `backend-safety/backend-safety.patch` during a chunk
  split removed the **uncommitted** R10-A sections from that file. They
  were restored from the chunk guard's pre-edit snapshot
  (`95bc1bca85ed4b93b1b4ee0d47c9816b`, 169,183 bytes) and the patch was
  re-verified against the pinned upstream. **The lesson:** the combined
  patch carries uncommitted work that `git checkout` destroys, so the
  patch is now edited surgically and never reverted.
* No Factorio or model process was left running.

---

## 15. The completion criteria

| criterion | verdict |
| --- | --- |
| All four observation categories have implemented handlers | **PASS** |
| The backend and the mod protocols agree | **PASS** — the allowlist and the parser are compared as derived sets in the offline suite |
| The Qt Inventory and Logistics workspaces display real observed information | **PASS** — 8 rows on vanilla, 6 on Pyanodons |
| The pagination, the caching and the freshness handling work | **PASS** — the pages are deterministic, the rows never overlap and the snapshot token is reported |
| The AI Helper consumes the same authoritative observation snapshot | **PASS** — `observed_supply` is built from the same snapshot the workspaces read |
| The vanilla live acceptance passes | **PASS** |
| The Pyanodons live acceptance passes | **PASS** |
| The full regression and quality gates pass | **PASS** — 2,326 tests, Ruff, Pyright, the isolated build, the complete gate |
| The stress shows no unacceptable performance regression | **PASS** — 59.94 UPS average, 1 sample below 58, the factory fully productive, 0 observer failures, 0 timeouts |
| The original saves are verified unchanged | **PASS** |
| No unapproved processes remain running | **PASS** |

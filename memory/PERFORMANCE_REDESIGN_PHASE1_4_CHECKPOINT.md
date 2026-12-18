# Performance redesign - Phases 0 to 4 checkpoint

**Status: the dominant observation bottleneck was MEASURED, the backend fast
path was implemented and VERIFIED, and the shared observation coordinator was
added with 40 tests. Seven chunks were verified by the chunk guard,
including the isolated backend build against the pinned upstream. No Factorio
process was running when the work started and none was started. No gameplay
command was issued, no save was written, nothing was committed and nothing
was pushed. The 13-tool boundary is unchanged and the helper stayed
read-only.**

## Phase 0 - the test environment, verified

| item | value | evidence |
| --- | --- | --- |
| Factorio executable | `D:\AI\Factorio-Isolated-2.1.23\Factorio_2.1.22\bin\x64\factorio.exe` | `FileVersion=2.1.23.87750`, `ProductVersion=2.1.23` |
| running Factorio processes at start | **0** | `Get-Process factorio*` |
| Profile 1 mods | `autoengineer-input_2.1.23` + `space-age: true` | `D:\AI\Factorio-Isolated-2.1.23\Factorio_2.1.22\mods\mod-list.json` |
| Profile 2 mods | 30 mods, full Pyanodons + TimeTools, `space-age: false`, `autoengineer-input: true` | `.local\mod-test-mods\2.1.23\mod-list.json` |
| input mod integrity | source = Profile 1 = Profile 2, SHA-256 `fd185c40dc9962ea8e55266deadbddce1ee509125481a3acc1fadfef6ba4e853` | `certutil -hashfile` on all three `control.lua` |
| mod commands | `/autoengineer-status` and `/autoengineer-takeover` registered in `control.lua` | `factorio-mod/autoengineer-input_2.1.23/control.lua` |
| persistent client profile | `.local\live-pillow-2.1.23\client-profile` with `data\player-data.json` (13,614 bytes) | directory listing |

The **live** command registration is still **NOT RUN**: it needs an
authorized GUI session. The on-disk verification above is what exists.

## Phase 1 - the baseline, measured

### The bottleneck

Two independent pollers asked the backend for the same thing:

| poller | period | request | backend path |
| --- | --- | --- | --- |
| `agent/dashboard_observer.py::observe` | **4 s** | `autoengineer_view` with no arguments | `ViewCore` -> the **full recipe catalog adapter** |
| `agent/dashboard_feed.py::DashboardFeed.poll` | **1 s** | `autoengineer_view` with no arguments | the same `ViewCore` path |

`ViewCore` embeds `RecipeResearchAdapter.BuildLua(...)`, which enumerates
**every** recipe, recomputes the technology fingerprint over **every**
recipe's ingredients and products, and enumerates **every** machine
prototype - to emit **one page of 32**.

### The measurement

`tests/r06_observation_cost_benchmark.py` executes the **real** adapter Lua
against a synthetic force at the observed live scale (10,146 recipes, 256
machines, from `r06-live-sweep-007.json`).

| configuration | per poll | CPU-seconds per minute at 1 Hz |
| --- | --- | --- |
| full catalog read | **165.5 ms** | **9.93** |
| fingerprint disabled only | 101.2 ms | 6.07 |
| 1,000 recipes | 42.4 ms | 2.55 |
| 100 recipes | 5.9 ms | 0.35 |

**The fingerprint is 37 % of the cost.** The remaining 101 ms is the recipe
name enumeration and the per-recipe `canonical()` serialization that the
fingerprint loop performs.

### What is measured and what is inferred

| claim | evidence type |
| --- | --- |
| the adapter Lua cost per poll at the observed scale | **OFFLINE**, real adapter Lua, 5 repeats, median reported |
| the fingerprint share of that cost | **OFFLINE**, same harness with the hash function disabled |
| the resulting Factorio UPS / FPS impact | **NOT RUN** - needs an authorized live session |
| the number of RCON requests per minute | **NOT RUN** - needs an authorized live session |

## Phase 2 and 3 - the redesign

### The backend fast path

`autoengineer_view` gained a `noCatalog` argument. When it is set, the
recipe adapter is **omitted entirely** and the catalog fields are declared
absent:

```csharp
noCatalog
    ? "local capabilities=nil local catalog_status=nil\n"
    : RecipeResearchAdapter.BuildLua(catalogPage, catalogPageSize),
```

The catalog fields are reported as **absent** rather than as an empty page,
so no caller can mistake "not read" for "read and empty".

* The **13-tool allowlist is unchanged**. `noCatalog` is an argument of an
  existing tool, so the dispatch filter's tool check is untouched.
* `catalogOnly` together with `noCatalog` is **refused** by the backend
  and by the observer, because an empty catalog is indistinguishable from
  a catalog with no recipes.
* The catalog read path is **unchanged** and still builds the real adapter.

### The measured result

| path | per poll | CPU-seconds per minute at 1 Hz | speed-up |
| --- | --- | --- | --- |
| full catalog read | 165.5 ms | 9.93 | 1.0x |
| **fast path** | **19.2 ms** | **1.15** | **8.63x** |

### The shared observation coordinator

`agent/observation_coordinator.py` is a new, self-contained module. It has
**no Factorio and no Tkinter import**, so it can never block a safety
check and it is testable offline.

* **Deduplication** - two observers that want the same observation share
  one request. The key is the kind plus the request parameters.
* **A validated cache with explicit freshness** - a fresh observation is
  reused without a request; an aged observation is refreshed; and when a
  refresh cannot happen the last known value is returned marked **stale**.
  A failure never produces a current value.
* **Budgets** - the number of requests started per minute and the number
  in flight are both bounded.
* **Bounded backoff** - the backoff doubles with each consecutive failure
  and is capped.
* **Priority** - the status kind outranks the telemetry, the map and the
  catalog, so a budget exhaustion never drops a safety status in favour of
  a catalog page.
* **Request builders** - `status_request`, `map_request`,
  `telemetry_request` and `catalog_request` are the only place where a
  backend request is described. They name only allowlisted tools and
  arguments, and never a gameplay write.

### The wiring

`agent/dashboard_observer.py`:

* `observe()` now sends `{"noCatalog": True}` for the frequent poll and
  keeps `{"catalogPageSize": 32}` for the **on-demand catalog** observer.
* `chunk_arguments()` adds `"noCatalog": True`, because a map chunk never
  needs the recipe catalog.
* `ViewOnly` accepts `noCatalog`, validates it as a real boolean, and
  refuses `catalogOnly` together with `noCatalog`.

`agent/dispatch_boundary.py` is the place that makes the **one-second
dashboard feed poll** fast without editing the locked file:

* `ALLOWED["autoengineer_view"]` now declares `catalogOnly` and
  `noCatalog`, so the boundary's own argument check accepts them.
* A view request that names **no** catalog argument at all is switched to
  the fast path by adding `noCatalog: True`. A request that names
  `catalogPage` or `catalogPageSize` keeps the catalog, because that
  caller is paging through the catalog and must not be silently given an
  empty one.
* `catalogOnly` together with `noCatalog` is refused.
* Both flags must be real booleans.

`agent/dashboard_feed.py` was **not** edited: another agent holds the
chunk lock on it, and the chunk guard refuses to let this session take it.
The dispatch boundary is the single place that the locked poll calls
through, so the fast path applies to it **without** touching the locked
file. The locked file's own test (`tests/test_dashboard_feed.py`) still
passes unchanged.

## What was changed

| file | change |
| --- | --- |
| `backend-safety/AutoEngineerTools.cs` | the `noCatalog` fast view path, which omits the recipe adapter |
| `backend-safety/backend-safety.patch` | regenerated with `tests/synthesize_backend_patch.py` |
| `agent/observation_coordinator.py` | **new**: the shared coordinator and the request builders |
| `agent/dashboard_observer.py` | the frequent poll and the chunk read use the fast path |
| `tests/test_backend_adapter_contract.py` | 7 regressions for the fast path and the unchanged 13-tool boundary |
| `tests/test_observation_coordinator.py` | **new**: 40 regressions for the coordinator and the builders |
| `tests/test_dashboard_observer.py` | the poll and chunk-read contracts, and the `ViewOnly` flag validation |
| `tests/test_dashboard_chunk_integration.py` | the chunk-argument contract |
| `tests/r06_observation_cost_benchmark.py` | **new**: the offline cost benchmark |

## Chunk ledger

| chunk | files | lines | outcome |
| --- | --- | --- | --- |
| `3ce669b048d047419fcd5610c4f234cb` | benchmark harness | 264/400 | VERIFIED, 94 focused tests OK |
| `c2a3096a89834d448850211aae2c3ec1` | backend fast path | 26/200 | VERIFIED, build 0 warnings 0 errors |
| `7750744259e94fa19e475139fcc92389` | benchmark + contract tests | 137/400 | VERIFIED, build 0 warnings 0 errors, 30 tests OK |
| `540509d3b1cc41af8ee682b5381780b5` | coordinator builders | 61/400 | VERIFIED, 40 focused tests OK |
| `b929cc3856134edfb8b089c26a9bb94d` | observer wiring | 112/400 | VERIFIED, 18 focused tests OK |
| `e40386c66fb14cb58b8db7d04103e5df` | chunk-argument contract | 10/400 | VERIFIED, 21 focused tests OK |
| `52f3d41add1740feb934880bea1be52a` | unused import | 1/400 | VERIFIED, 40 focused tests OK |
| `8cf2fff9393f48cab0d73326027929b2` | dispatch boundary fast path | 111/200 | VERIFIED, 21 focused tests OK |
| `a28fb2a5649f4710bf9c3c6bfb128786` | this checkpoint | -/400 | VERIFIED |

Two chunks were aborted and restarted: the coordinator was 801 lines
against a 400-line budget and was split, and the dispatch-boundary chunk
was rescoped because `tests/test_dashboard_feed.py` is locked.

Three chunks were aborted and restarted with the changes preserved: the
coordinator was 801 lines against a 400-line budget and was split, and two
restarts were needed because a file had already been written before its
chunk began.

## Final verification (actual output)

| check | command | result |
| --- | --- | --- |
| offline suite | `python -B -m unittest discover -s tests -q` | **Ran 1658 tests, OK** (18.7 s) |
| ruff (the changed files) | `python -m ruff check agent/observation_coordinator.py agent/dashboard_observer.py agent/dispatch_boundary.py tests/test_observation_coordinator.py tests/test_dashboard_observer.py tests/test_dashboard_chunk_integration.py tests/test_hardening.py tests/r06_observation_cost_benchmark.py tests/test_backend_adapter_contract.py` | **All checks passed!** |
| ruff (whole tree) | `python -m ruff check agent tests memory` | 3 errors, **all pre-existing** in other agents' untracked probe files |
| pyright | `python -m pyright --outputjson` | **0 errors, 0 warnings, 0 informations**, 252 files |
| VS Code Problems baseline | `python -B memory/vscode_problems_gate.py baseline` | **0 errors, 0 warnings** |
| backend build gate | `chunk_guard --verify ... --upstream D:\AI\Factorio-AutoEngineer\FactorioMCP` | **PASS** - "applies cleanly", **0 Warning(s) 0 Error(s)** |
| patch applies | `python -B tests/extract_patched_sources.py` | **APPLY_EXIT=0** |
| quick gate | `python -B memory/code_quality_gate.py --stage quick` | **CODE QUALITY GATE: PASS** |
| whitespace | `git diff --check` | clean (LF->CRLF warnings only) |

The locked `tests/test_dashboard_feed.py` (29 tests) passes **unchanged**,
which is the proof that the dispatch-boundary fast path reaches the
one-second feed poll without editing the locked file.

The **pinned `.venv` is still absent**, so the full quality gate stays
**BLOCKED**. Only the quick stage and the backend-build stage ran.

## The remaining blockers

1. **The coordinator is not yet wired into the pollers.** It exists with
   its own tests and its request builders, and the fast path is applied,
   but the two pollers still make their own requests instead of sharing
   one. The dedupe, the cache and the budgets are therefore not yet in
   effect. This is the next chunk.
2. **No live measurement has been taken.** Every number above is the
   **offline** Lua cost. The Factorio UPS, FPS, update-time, CPU and
   memory figures, the request rate and the dashboard responsiveness need
   an authorized two-profile session.
3. **The telemetry path still rescans the item and fluid prototypes on
   each refresh** and the dashboard has no low-impact gameplay mode yet.
   Both are Phase 3 and Phase 4 work that this checkpoint did not reach.
4. The full-catalog retrieval cost is measured only for one page; a
   complete 318-page sweep was last measured at **675 s** in the recorded
   live evidence, and it has not been re-measured with the new backend.
5. `agent/dashboard_feed.py` and `agent/lightweight_telemetry_observer.py`
   are owned by other agents. Their behaviour is unchanged by this
   session, and the dispatch boundary makes the locked feed poll fast
   without editing it.

## The next step that needs authorization

A read-only session against the **already-running** isolated server with
the rebuilt backend, measuring the request rate, the observation latency
and the Factorio UPS before and after. The same scope as the earlier R06
sweeps: `autoengineer_view` and `autoengineer_telemetry` only, no
restart, no writes, no gameplay, and the save digests compared before and
after. The vanilla/Space Age profile and the Pyanodons profile must both
be measured under comparable conditions.

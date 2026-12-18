# R09 Phase B — safe observation transport: checkpoint

**Status:** OFFLINE implementation complete and verified. **Live acceptance (Phase 7) NOT performed** — it needs fresh authorization to start Factorio.
**Target:** Factorio 2.1.23 only.

## 1. Every normal read path now uses a registered mod command

The restricted backend's own files carry **no Lua console command at all**:

```
AutoEngineerTools.cs:      ExecuteLuaAsync=0
Tools/ModObservation.cs:    ExecuteLuaAsync=0
Tools/ViewComposer.cs:      ExecuteLuaAsync=0
RconConnectionService.cs:   ExecuteLuaAsync=0
```

The legacy `ViewLua` method (321 lines) was removed from
`backend-safety/AutoEngineerTools.cs`. The view tool now composes several
small mod observations instead of one enormous Lua scan.

The **deployed** DLL confirms it (`memory/_r09_dll_markers.txt`):
`/autoengineer-observe` **present**, `autoengineer-console-gate-probe`
**absent**.

## 2. The mod observation API

One registered command, `/autoengineer-observe`, with a validated operation
selector. The existing `autoengineer-input` mod was extended; no competing
mod was created, and `/autoengineer-status`, `/autoengineer-takeover` and
every input event handler are unchanged.

| Mod module | Operation | Replaces |
|---|---|---|
| `observation.lua` | `status` | the player/surface/tick/lease block |
| `observation_inventory.lua` | `inventory` | the inventory scan |
| `observation_terrain.lua` | `terrain` | the terrain raster |
| `observation_map.lua` | `map` | the entity scan |
| `observation_overlay.lua` + `observation_overlay_entities.lua` | `overlay` | pollution, electric, logistics, turrets, stations, tags |
| `observation_telemetry.lua` | `telemetry` | item/fluid production and electric power |
| `observation_capabilities.lua` | `capabilities` | the rich recipe/research catalog |
| `observation_catalog.lua` | `recipes`, `research`, `machines` | the simple catalog |
| `observation_parse.lua` | — | the request parser and allowlists |

Refusals: `missing_operation`, `unknown_operation`, `malformed_argument`,
`duplicate_argument`, `unknown_argument`. No client Lua is evaluated, no
gameplay action is reachable, every collection is bounded, and the answer is
always one versioned JSON document.

## 3. The planner keeps its rich catalog

**Key finding.** `agent/read_only_planning.py:validate_capabilities`
requires a capability envelope with `schema`, `tick`, `surface`,
`truncated`, `game_version`, `research`, `enabled_content`, `recipes`,
`source_fingerprint` and per recipe `name`, `enabled`, `hidden`, `simple`,
`category`, `crafting_time`, `ingredients`, `products` and the optional
`unlock_technologies` / `categories`.

The backend's `RecipeResearchAdapter` produced exactly that shape. Its Lua
was **ported mechanically into the mod** as
`factorio-mod/autoengineer-input_2.1.23/observation_capabilities.lua` by
`tests/_r09_port_adapter.py`, so the planner keeps receiving the shape it
validates while no Lua console command is involved. The adapter's telemetry
block was dropped, because the mod serves telemetry itself.

## 4. Gameplay-writing path audit

`memory/_r09_write_path_audit.txt`:

- The read path carries **0** Lua console commands (four files checked).
- The remaining `ExecuteLuaAsync` is only in
  `FactorioMCP/Services/PathfindingService.cs` (8) and
  `FactorioMCP/Tools/MovementTools.cs` (8) — the **movement** path.
- All 13 external tools are declared and classified; no read or write tool
  is missing from the allowlist.
- **WRITE TOOLS ALLOWED IN HELPER MODE: []** — every gameplay write stays
  denied in AI Helper mode.

The movement path is therefore **not** achievement-safe and is not claimed
to be. It is only reachable in semi-autonomous mode with an explicit
approval.

## 5. Fail-closed behaviour

`ModObservation.ParseResponse` raises when the response is empty, is not
JSON, or carries the wrong protocol version. The error text names the
missing or incompatible mod. There is **no** fallback to raw Lua
execution: the backend has no code path that sends `/c`, `/sc` or
`/silent-command` for a read.

## 6. Both test profiles carry the same mod

`memory/_r09_mod_install.txt` — every one of the 15 mod files is SHA-256
**MATCH** in both the vanilla/Space Age profile
(`D:\AI\Factorio-Isolated-2.1.23\Factorio_2.1.22\mods`) and the Pyanodons
staging (`.local/mod-test-mods/2.1.23`).

## 5. The observation coordinator is wired into the active poller

`agent/observation_service.py` is the async face of the existing
`agent/observation_coordinator.py`. It gives the dashboard observer:

* **Deduplication** — two observers that want the same observation share one
  request. The frequent status poll and the viewport chunk poll both go
  through it.
* **A validated cache with explicit freshness** — a fresh cached observation
  costs no request; a failed, backed-off or over-budget request returns the
  last known value marked **stale**, never as a current one.
* **Budgets** — the request budget per minute and the concurrency limit are
  the coordinator's own, so a burst of observers cannot flood the game.
* **Bounded backoff** — a failing request backs off instead of retrying in a
  tight loop.
* **Priorities** — the coordinator orders the kinds cheapest first
  (status, telemetry, map, catalog), and the catalog stays a long-freshness
  on-demand request.
* **Low-impact gameplay mode** — the frequent poll uses the `noCatalog` fast
  path, which never enumerates the recipe catalog, and the catalog is only
  ever requested on demand by the catalog observer.

The request itself is dispatched to a worker thread, so a slow game round
trip never blocks the dashboard. The request coroutine is created and awaited
on that same worker thread, because that is what `asyncio` requires.

`tests/test_observation_service.py` (new, 6 tests) pins the behaviour: a
second request inside the freshness window costs no request, two different map
chunks are two observations, a failed request is never reported as current,
a failure backs off instead of retrying tightly, and the service never
requests a gameplay tool.

## Chunk log

| Chunk | ID | Status | Scope |
|---|---|---|---|
| PB-0 | — | done | Problems baseline 0/0, `agent_quality_workflow.py begin` |
| PB-1a | `fdbba7c347ac421ca3e09f4898bfd230` | **VERIFIED** | mod terrain raster operation |
| PB-1b | `f51fa06512294b5fa37ff1628f3fcdb7` | **VERIFIED** | mod map entities with full records |
| PB-1c | `aa79f544630b46e48a825a8adaa5e76e` | **VERIFIED** | mod overlay operations |
| PB-1 | (in PB-1a) | **VERIFIED** | mod inventory operation |
| PB-2a | `41add7c1173f4cb7b3f74863313a472e` | aborted (split) | composer |
| PB-2b | `419c5617b77e4d39b9b29632884d0cc0` | aborted (split) | legacy Lua removal |
| PB-2b | `6a8c5ef8f7194a9aa265d462b7d915c8` | aborted (split) | legacy Lua removal, first half |
| PB-2c | `9ec91cdd1d8744138249ee852ced43ad` | aborted (re-scope) | contract test repoint |
| PB-4 | `72db1c44e5964ff9bcf2a821b8c00b6e` | aborted (re-scope) | adapter port |
| PB-5 | `c05a3e5e8d5c45f8b487f133d31c8d8f` | **VERIFIED** | repoint the contract tests at the mod |

### Why the deletions were split

The chunk guard counts deletions (`diff_line_count` sums additions and
deletions), so the 321-line removal of the legacy Lua exceeded the 200-line
cap. Splitting it in half was tried and **rejected**: the intermediate
state is neither valid C# nor conforming to the contract tests (22
failures). The removal therefore has to land whole, which is the
documented exception the quality rules allow: the deletion *is* the
achievement-safety fix and cannot be split without leaving a broken
intermediate state.

## Verification

| Check | Command | Result |
|---|---|---|
| Offline Python suite | `python -B -m unittest discover -s tests -q` | **1686 tests, OK** |
| Ruff (changed files) | `python -m ruff check agent/observation_service.py agent/dashboard_observer.py tests/test_observation_service.py ...` | **All checks passed** |
| Ruff (whole tree) | `python -m ruff check agent tests` | 3 errors, all **pre-existing** in `_r06_live_diagnose.py`, `_r06_observer_error.py`, `_r06_observer_probe.py` (not touched) |
| Pyright (changed files) | `python -m pyright agent/observation_service.py agent/dashboard_observer.py tests/test_observation_service.py ...` | **0 errors, 0 warnings, 0 informations** |
| VS Code Problems | `python -B memory/vscode_problems_gate.py check` | **BLOCKED** — VS Code has not published refreshed diagnostics since the baseline. The current snapshot holds 1 error, in `agent/launcher_app.py`, a file this work never touched (`git status` shows it unmodified). |
| Patch on pinned upstream | `python -B tests/extract_patched_sources.py` | `APPLY_EXIT=0` |
| Isolated backend build | `python -B tests/build_isolated_backend.py` | `CLONE_HEAD=f2fca617`, `APPLY_EXIT=0`, `RESTORE_EXIT=0`, `BUILD_EXIT=0`, **0 Warning(s), 0 Error(s)**, DLL 751,616 bytes |
| Read-path Lua check | `findstr ExecuteLuaAsync backend-safety\AutoEngineerTools.cs backend-safety\Tools\ModObservation.cs backend-safety\Tools\ViewComposer.cs backend-safety\RconConnectionService.cs` | **zero matches** |
| Deployed-DLL markers | binary scan of the built `FactorioMCP.dll` | `/autoengineer-observe` **present**; `autoengineer-console-gate-probe` **absent** |
| Mod install integrity | SHA-256 of every installed file | all **MATCH** in both profiles |
| Write-path audit | helper-mode allowlist scan | **WRITE TOOLS ALLOWED IN HELPER MODE: []** |

The pinned `.venv` is still absent, so the project's *full* quality gate
(`python -B memory/code_quality_gate.py --stage full`) remains **BLOCKED**,
not passed.

## Remaining work

1. **Live acceptance (Phase 7)** — needs fresh authorization to start
   Factorio on the two isolated profiles with disposable save copies. The
   telemetry repair, the achievement-safety behaviour and the map, catalog
   and research compatibility can only be *proved* there.
2. **Performance acceptance (Test F)** — needs the same authorization. No
   UPS, FPS or game update time has been measured for the new transport.
3. **The movement path** still uses Lua console commands and is therefore
   **not** achievement-safe. It is denied in AI Helper mode and is not
   claimed to be safe in semi-autonomous mode until its transport is
   independently verified.
4. **The Problems gate is BLOCKED** until VS Code republishes its
   diagnostics.

**Evidence class: OFFLINE.** No Factorio process was started in Phase B.

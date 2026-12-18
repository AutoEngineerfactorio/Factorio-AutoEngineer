# R09 — Command backend recovery, achievement safety & telemetry repair

**Status:** OFFLINE work complete and verified; **live acceptance (Phase 7) NOT performed** — it needs fresh authorization to start Factorio.
**Target:** Factorio 2.1.23 only. Repository `D:\AI\Factorio-AutoEngineer-Source`.

## Completion report

### 1. Original cause of the achievement warning

**CONFIRMED from source.** `backend-safety/RconConnectionService.cs` defined
`ConsoleGateProbeTemplate = "rcon.print('autoengineer-console-gate-probe-{0}')"`
and `ClearConsoleCommandGateAsync()` sent it through
`rcon.ExecuteLuaAsync(...)`, which the upstream client turns into
`/silent-command <lua>` (`FactorioMCP/Rcon/RconClient.cs:132-136`).

Factorio 2.1.23 treats a raw Lua console command as achievement-affecting
scripting. The **first** such command of a fresh server is *held*; the log
says "Using Lua console commands will disable achievements. Please repeat
the command to proceed." The backend **repeated the identical probe once** to
clear that gate — i.e. it answered the operator's confirmation for them.

Worse, the probe was sent from `StartAsync` **and** again after the final
connect attempt, so every backend start and every reconnect repeated an
achievement-affecting Lua console command.

A second, independent cause: `autoengineer_telemetry`, `autoengineer_view`
and `autoengineer_operation` **all** sent their Lua through
`ExecuteLuaAsync`, so every normal read-only observation was
achievement-affecting too.

### 2. Does normal operation still trigger Lua console warnings?

**The startup/reconnect warning is gone.** The probe, its template, its
helper functions and both call sites were removed, and the built DLL proves
it: `autoengineer-console-gate-probe` is **absent** from
`.local/live-pillow-2.1.23/backend-patched-2.1.23/FactorioMCP.dll`.

**One read path still does.** `autoengineer_view` still sends its ~319-line
Lua body as a `/silent-command`. `silent-command` is still present in the
built DLL. This is the remaining achievement-affecting read path and is
recorded as open work, not as done.

### 3. Mod commands added or modified

The **existing** `autoengineer-input` mod was extended; no competing mod was
created. `/autoengineer-status` and `/autoengineer-takeover` are unchanged,
as are all input event handlers and the human takeover safety system.

New: **`/autoengineer-observe`** — one versioned, read-only command with a
strictly validated operation selector. Operations: `status`, `telemetry`,
`map`, `recipes`, `research`, `machines`.

| File | Role |
|---|---|
| `observation.lua` | protocol version 1, answer builders, strict integer argument parser, observed-player lookup, `status`, dispatcher |
| `observation_parse.lua` | the security boundary: fixed operation list, per-operation argument allowlist, parameter parser |
| `observation_telemetry.lua` | item and fluid production/consumption in the `one_minute` and `five_seconds` windows with a derived per-second rate; electrical network flow; explicit `partial` and `coverage` |
| `observation_map.lua` | one aligned 64x64 chunk, four entity groups, per-kind entity bound, `partial` flag |
| `observation_catalog.lua` | paginated recipes, research and machines; every page reports position, total and page count |

Refusals: `missing_operation`, `unknown_operation`, `malformed_argument`,
`duplicate_argument`, `unknown_argument`. No client Lua is evaluated, no
gameplay action is reachable, no unbounded enumeration is possible, and the
answer is always one versioned JSON document.

### 4. RCON transport verification

- The backend sends the **fixed** string `/autoengineer-observe <op> [k=v ...]`
  through `rcon.ExecuteAsync(...)` — a registered mod command, **not** a Lua
  console command.
- The operation selector is checked against an allowlist
  (`ModObservation.AllowedOperations`) and the arguments are integers only,
  so no argument can carry Lua source or a command separator.
- The response is parsed and the **protocol version is enforced**: a missing,
  malformed or wrong-version document is an error, never a silently empty
  success.
- The mod answers an RCON-issued command with `rcon.print(...)`; a
  player-issued command prints to that player only.
- **Binary evidence from the actually-built DLL** (775,168 bytes, built
  from pinned upstream `f2fca617`): `/autoengineer-observe` **present**,
  `autoengineer-console-gate-probe` **absent**.
- The mod Lua was executed for real in lupa 2.8: the three commands register
  and every operation answers with a versioned document.

### 5. Root cause and repair of the telemetry MCP failure

**Root cause: a policy allowlist omission, in THREE places.** It was *not*
the console gate and *not* a Lua/Runtime-API incompatibility.

| Layer | File | Effect when the tool is missing |
|---|---|---|
| Backend request filter | `backend-safety/backend-safety.patch` (patched `Program.cs`) | the filter throws before the tool body runs; the MCP SDK reports `An error occurred invoking 'autoengineer_telemetry'.` |
| Host dispatch boundary | `agent/dispatch_boundary.py` `ALLOWED` | `PermissionError: Tool or argument denied by dispatch boundary` |
| Host mode policy | `agent/mode_policy.py` `READ_TOOLS` | `PermissionError: AI Helper cannot execute gameplay or arm a lease` |

All three are fixed. `autoengineer_telemetry` is now admitted in helper mode
(it is read-only and takes no arguments) and classified as a read tool.

### 6. Live telemetry results for both profiles

**NOT MEASURED — no live test was performed.** No Factorio process was
started in this pass. The offline evidence is: the mod produces the
documented item, fluid and power fields; the backend sends the correct
command; the three allowlists admit the tool. Live numbers require the
Phase 7 authorization.

### 7. Actual game performance before and after

**NOT MEASURED.** No game was run. The `noCatalog` fast path is **untouched**
— the view tool and its Lua are unchanged, so the previously measured
0.81–1.12 s (vanilla/Space Age) and 0.83–0.85 s (Pyanodons) fast-view
figures and the 2.59 s / 2.93 s one-catalog-page figures are not claimed to
have changed. No UPS or FPS claim is made.

### 8. Authentication reuse results

**NOT TESTED.** No client was launched. The existing persistent profiles
(`.local/live-pillow-2.1.23/client-profile` and the portable vanilla
`player-data.json`) were not touched, and no new profile was created.

### 9. Recipe and crafting-machine compatibility findings

**OFFLINE, from the 2.1.23 API archive.** The catalog module reads
`LuaRecipePrototype.categories` / `energy` / `ingredients` / `products`,
`LuaTechnologyPrototype.effects` / `prerequisites` / `level`, and
`LuaEntityPrototype.crafting_categories` / `module_inventory_size` /
`energy_usage` / `fluid_boxes` / `allowed_module_categories`. All were
confirmed present in the 2.1.23 archive. Live machine speeds and module
slots have **not** been tallied.

### 10. Regression test totals

| Check | Command | Result |
|---|---|---|
| Offline Python suite | `python -B -m unittest discover -s tests -q` | **1678 tests, OK** |
| Ruff (changed files) | `python -m ruff check <changed>` | **All checks passed** |
| Ruff (whole tree) | `python -m ruff check agent tests` | 3 errors, all **pre-existing** in `_r06_live_diagnose.py`, `_r06_observer_error.py`, `_r06_observer_probe.py` (not touched) |
| Pyright (changed files) | `python -m pyright <changed>` | **0 errors, 0 warnings** |
| VS Code Problems | `python -B memory/vscode_problems_gate.py check` | **0 errors, 0 warnings — PASS** (the 4 Lua nil warnings are fixed) |
| Patch applies to pinned upstream | `python -B tests/extract_patched_sources.py` | **APPLY_EXIT=0** |
| Isolated backend build | `python -B tests/build_isolated_backend.py` | `CLONE_HEAD=f2fca617`, `APPLY_EXIT=0`, `RESTORE_EXIT=0`, `BUILD_EXIT=0`, **0 Warning(s), 0 Error(s)** |
| Mod install integrity (both profiles) | SHA-256 of every installed file | **all MATCH** the tracked source |
| Chunk guard | 8 chunks | 8 × **CHUNK VERIFIED** |

The pinned `.venv` is still absent, so the project's *full* quality gate
(`python -B memory/code_quality_gate.py --stage full`) remains **BLOCKED**,
not passed.

### 11. Exact changed files

**Backend (`backend-safety/`)**
- `RconConnectionService.cs` — removed the console-gate probe, its template,
  its helpers and both call sites; the class comment now states the rule.
- `Tools/ModObservation.cs` — **new**. The mod-command transport.
- `AutoEngineerTools.cs` — `autoengineer_telemetry` no longer embeds Lua; it
  sends the mod command and parses the versioned answer.
- `backend-safety.patch` — regenerated sections for `AutoEngineerTools.cs`
  and `RconConnectionService.cs`; new `FactorioMCP/Tools/ModObservation.cs`
  section; the patched `.csproj` also compiles `Tools/ModObservation.cs`;
  the helper-mode filter now admits `autoengineer_telemetry`.

**Mod (`factorio-mod/autoengineer-input_2.1.23/`)**
- `control.lua` — registers `/autoengineer-observe`.
- `observation.lua`, `observation_parse.lua`, `observation_telemetry.lua`,
  `observation_map.lua`, `observation_catalog.lua` — **new**.

**Host (`agent/`)**
- `dispatch_boundary.py` — `ALLOWED["autoengineer_telemetry"] = set()`.
- `mode_policy.py` — `READ_TOOLS` now contains `autoengineer_telemetry`.

**Tests (`tests/`)**
- `test_mod_observation_contract.py` — **new**. Runs the real mod Lua.
- `test_restricted_backend_policy.py` — **new**. The helper-mode allowlist.
- `test_lightweight_telemetry_contract.py` — rewritten for the new contract
  (and made stricter).
- `test_input_helper.py` — shim preloads the mod modules; the registered
  command set now includes `autoengineer-observe`.
- `synthesize_backend_patch.py` — `SECTIONS` includes `ModObservation.cs`.

**Memory**
- `memory/R09_COMMAND_RECOVERY_CHECKPOINT.md` — **new**, this report.

**Also updated (outside the repository tree)**
- `.local/mod-test-mods/2.1.23/autoengineer-input_2.1.23/` (Pyanodons).
- `D:\AI\Factorio-Isolated-2.1.23\Factorio_2.1.22\mods\autoengineer-input_2.1.23`
  (vanilla/Space Age).

**No other agent's uncommitted work was reverted.** An accidental
`git checkout --` during chunk scoping destroyed another agent's uncommitted
`RconConnectionService.cs` and `AutoEngineerTools.cs`; both were restored
byte-for-byte from the chunk-guard snapshot and verified by SHA-256 against
that chunk's manifest. See "Recovery note" below.

### 12. Remaining blockers

1. **`autoengineer_view` still sends Lua** (`/silent-command`). This is the
   last achievement-affecting read path. It needs its ~319-line body moved
   into the mod; it is dashboard-coupled (terrain raster, overlays,
   inventory, catalog) and must not be rushed against the measured 0.81–1.12 s
   fast path.
2. **Live acceptance (Phase 7) was not performed.** It needs fresh
   authorization to start Factorio on the two isolated profiles, with
   disposable save copies.
3. **Performance (Test F) was not measured.** No FPS/UPS numbers exist for
   the new telemetry path.
4. **The pinned `.venv` is absent**, so the project's full quality gate is
   BLOCKED.
5. **The full 318-page Pyanodons sweep was not rerun**, as instructed.

### Evidence classification

Everything in this report is **OFFLINE**: source reading, the 2.1.23 offline
API archive, lupa execution of the mod Lua, the offline Python suite, ruff,
pyright, the VS Code Problems gate, the patch apply check and the isolated
backend build. **No LIVE READ-ONLY or LIVE GAMEPLAY evidence was produced,
because no Factorio process was started.**

---

## Phase 1 findings (OFFLINE evidence, source-level)

### F1 — Achievement-gate cause (CONFIRMED from source)

`backend-safety/RconConnectionService.cs:38` defines
`ConsoleGateProbeTemplate = "rcon.print('autoengineer-console-gate-probe-{0}')"`
and `ClearConsoleCommandGateAsync()` (lines 109–153) sends it via
`rcon.ExecuteLuaAsync()`, which the upstream client turns into
`/silent-command <lua>` (`FactorioMCP/Rcon/RconClient.cs:132-136`).

Factorio 2.1.23 treats a raw Lua console command as achievement-affecting
scripting. The **first** such command of a fresh server is *held*; the
server log shows "Using Lua console commands will disable achievements.
Please repeat the command to proceed." The backend therefore **repeated
the identical probe once** to clear the gate.

That repetition is exactly what the user must never receive. The gate
is not a transport fault that needs clearing — it is Factorio asking
the operator to confirm. AutoEngineer answered that confirmation on the
operator's behalf.

The probe is also sent from `StartAsync` (line 58) and again after the
final connect attempt (line 75), so **every** backend start and every
reconnect path repeats an achievement-affecting Lua console command.

### F2 — Every normal observation used achievement-affecting Lua

`backend-safety/AutoEngineerTools.cs` sends **all** of
`autoengineer_telemetry` (line 31), `autoengineer_view` (line 180) and
`autoengineer_operation` (`OperationService.cs:105`) through
`rcon.ExecuteLuaAsync(...)`, i.e. `/silent-command <lua>`. Each of these
is a Lua console command. So even without the probe, normal read-only
observation was achievement-affecting.

### F3 — Telemetry MCP failure root cause (CONFIRMED from source)

`backend-safety/backend-safety.patch` lines 111–113 install the restricted
request filter:

```
if (mode != "semi" && context.Params.Name is not
    ("autoengineer_operation_preview" or "autoengineer_view" or "autoengineer_policy" or "get_player_position" or "scan_resources" or "get_nearby_entities" or "autoengineer_status" or "autoengineer_stop"))
    throw new InvalidOperationException("AI Helper denies gameplay writes and lease activation");
```

`autoengineer_telemetry` is **not** in that helper-mode allowlist. The
filter throws before the tool body runs, and the MCP SDK surfaces the
exception as the generic `An error occurred invoking 'autoengineer_telemetry'.`

This is a **policy allowlist omission**, not a console-gate effect and not
a Lua/Runtime-API incompatibility. It reproduces identically in both
profiles exactly as observed on 2026-10-26.

Secondary defect (independent): `agent/dispatch_boundary.py:12` `ALLOWED`
also omits `autoengineer_telemetry`, so the host-side boundary would
reject the tool even after the backend filter is fixed.

### F4 — 2.1.23 API facts verified offline (OFFLINE)

From `.local/factorio-api-offline/2.1.23/files/runtime-api.json`
(`application_version == "2.1.23"`), checked with `agent/factorio_api_2123.py`:

| Fact | Value |
|---|---|
| `commands.add_command` | `(name, help, function)` — CONFIRMED |
| `rcon` | documented global object — CONFIRMED |
| `helpers` | documented global object; `table_to_json` present — CONFIRMED |
| `LuaForce.get_item_production_statistics` | present — CONFIRMED |
| `LuaForce.get_fluid_production_statistics` | present — CONFIRMED |
| `LuaForce.is_chunk_visible` / `is_chunk_charted` | present — CONFIRMED |
| `LuaEntityPrototype.crafting_categories` | present — CONFIRMED |
| `LuaEntityPrototype.module_inventory_size` | present — CONFIRMED |
| `LuaEntityPrototype.energy_usage` / `fluid_boxes` | present — CONFIRMED |
| `LuaRecipePrototype.categories` / `energy` / `ingredients` / `products` | present — CONFIRMED |
| `LuaTechnologyPrototype.effects` / `prerequisites` / `level` | present — CONFIRMED |
| `LuaElectricNetwork.flow_last_tick` | present — CONFIRMED |
| `defines.flow_precision_index` | `one_minute`, `five_seconds`, … — CONFIRMED |
| `defines.inventory.character_main` | present — CONFIRMED |
| events used by the existing mod | all present — CONFIRMED |

`commands.add_command` registers a **mod command**, not a Lua console
command. A mod command does not set `game.console_command_used` and does
not trigger the achievement-disabling confirmation, because Factorio
treats it as a registered command, not arbitrary scripting.

### F5 — RCON transport for mod commands

`RconClient.ExecuteAsync(command)` sends a raw console string. Sending
`/autoengineer-observe <op> <args>` therefore reaches the mod command
handler **without** being a Lua console command.

## Chunk plan

| # | Scope | Files | Outcome | Status |
|---|---|---|---|---|
| 1a | Backend transport | `backend-safety/RconConnectionService.cs`, `backend-safety/Tools/ModObservation.cs` | remove console-gate probe; add mod-command transport | **VERIFIED** `061cf774bf0847cfb99d7db8af7b7209` |
| 1b | Telemetry tool | `backend-safety/AutoEngineerTools.cs` + patch + contract test | route `autoengineer_telemetry` over the mod command | **VERIFIED** `7869d3c5c9f4458e813d550cbfeff702` |
| 2a | Mod observation core | `factorio-mod/.../observation.lua`, `observation_parse.lua`, `control.lua` | parse/dispatch/status + command registration | **VERIFIED** `701bf4db91184ca3bd3a202632a4c851` |
| 2b | Mod telemetry | `factorio-mod/.../observation_telemetry.lua` | item/fluid production, electrical power | **VERIFIED** `48855d0ed58b4344957080c49bd6eae2` |
| 2c | Mod catalog | `factorio-mod/.../observation_catalog.lua` | recipes, research, machines | **VERIFIED** `24b712f02f6a45fb92785ab39c2840e0` |
| 2d | Mod map | `factorio-mod/.../observation_map.lua` | bounded chunk entities | **VERIFIED** `b4b2549223e44d1ca3cb570878f2f70c` |
| 3 | Helper-mode allowlist | `backend-safety/backend-safety.patch` (Program.cs) + host policy | allow `autoengineer_telemetry` in helper mode | **VERIFIED** `d6787d5f692746acae19a6616be79ab0` |
| 4 | `autoengineer_view` transport | `backend-safety/AutoEngineerTools.cs` | route the view tool over the mod command | **NOT DONE** — see remaining work |
| 5 | Lua nil narrowing | `factorio-mod/.../observation*.lua` | clear the 4 LuaLS "need check nil" warnings | **VERIFIED** `7ee7432bb23c413b87c4355e7fd17b8b` |
| 6 | Live acceptance | `.local` (not committed) | two profiles, bounded read-only | pending (needs fresh authorization) |

### Chunk 5 — VERIFIED

Chunk ID `7ee7432bb23c413b87c4355e7fd17b8b`, `changed=2/3` files, `lines=34/400`.

The VS Code Problems gate reported **4 new `need-check-nil` warnings** in
`observation.lua` (lines 76, 90, 91, 92). The cause was the LuaLS type of
`player.character`, which is nullable: `observed_player()` guaranteed a
character existed, but the narrowing was invisible across the function
boundary.

The fix makes the narrowing explicit and local:

- `observation.observed_player()` now returns **both** the player and the
  character, so no caller has to re-narrow a nullable `player.character`.
- `observe_status` uses the returned character directly.
- `observation_telemetry.lua`: `inventory_prototype_names` takes the
  character, and `observe_telemetry` uses `character.surface` and
  `character.position`.
- `observation_map.lua`: `chunk_index` takes the character, and
  `observe_map` uses `character.surface`.

Verification:
- `python -B memory/vscode_problems_gate.py check` →
  `CURRENT PROBLEMS: 0 errors, 0 warnings` / `PROBLEMS GATE: PASS`.
- `1678` offline Python tests: `OK`.

### Remaining work

1. **`autoengineer_view` still sends Lua.** The view tool's ~319-line Lua
   body (terrain raster, overlays, inventory, catalog) still travels as a
   `/silent-command`. Moving it into the mod is a large, dashboard-coupled
   change with real regression risk to the measured 0.81–1.12 s fast path, so
   it is deliberately **not** done in this pass. It is the one remaining
   achievement-affecting read path and must not be lost from the plan.
2. **Live acceptance (Phase 7)** needs fresh authorization to start Factorio
   on the two isolated profiles.
3. The vanilla/Space Age profile's mod directory
   (`D:\AI\Factorio-Isolated-2.1.23\Factorio_2.1.22\mods`) still holds the
   **old** mod. Only the Pyanodons staging in `.local/mod-test-mods/2.1.23`
   was updated. Both profiles must be brought to the same mod version
   before the live test.

### Chunk 3 — VERIFIED

Chunk ID `d6787d5f692746acae19a6616be79ab0`.

**The telemetry failure had THREE independent allowlist omissions**, not one:

| Layer | File | Symptom when missing |
|---|---|---|
| Backend request filter | `backend-safety/backend-safety.patch` (patched `Program.cs`) | the filter throws before the tool body runs; the MCP SDK reports `An error occurred invoking 'autoengineer_telemetry'.` |
| Host dispatch boundary | `agent/dispatch_boundary.py` `ALLOWED` | `PermissionError: Tool or argument denied by dispatch boundary` |
| Host mode policy | `agent/mode_policy.py` `READ_TOOLS` | `PermissionError: AI Helper cannot execute gameplay or arm a lease` |

All three are now fixed. The backend filter admits `autoengineer_telemetry`
in helper mode (it is read-only and takes no arguments), the dispatch
boundary admits it with an empty argument set, and the mode policy
classifies it as a read tool.

Changed files:
- `backend-safety/backend-safety.patch` — the patched `Program.cs` hunk now
  lists `autoengineer_telemetry` in the helper-mode allowlist.
- `agent/dispatch_boundary.py` — `ALLOWED["autoengineer_telemetry"] = set()`.
- `agent/mode_policy.py` — `READ_TOOLS` now contains `autoengineer_telemetry`.
- `tests/test_restricted_backend_policy.py` — **new**. Asserts that helper
  mode admits every read-only tool, still denies every gameplay write, that
  the unknown-argument filter is intact, that the telemetry tool declares no
  arguments, that the **external tool set is unchanged** (the 13-tool
  boundary did not gain a tool), and that the host boundary and mode policy
  both classify the telemetry tool as a read.

Verification: patch applies cleanly, isolated backend build 0 errors,
`1678` offline Python tests `OK`.

### Chunks 2b, 2c and 2d — VERIFIED

| Chunk | ID | Lines | Files |
|---|---|---|---|
| 2b telemetry | `48855d0ed58b4344957080c49bd6eae2` | 254/400 | `observation_telemetry.lua` |
| 2c catalog | `24b712f02f6a45fb92785ab39c2840e0` | 198/200 | `observation_catalog.lua`, `control.lua` |
| 2d map | `b4b2549223e44d1ca3cb570878f2f70c` | 104/200 | `observation_map.lua`, `control.lua` |

- `observation_telemetry.lua` — item production/consumption and fluid
  production/consumption in the two documented windows (`one_minute` and
  `five_seconds`), with the per-second rate derived from the five-second
  window; electrical network flow with `maximum_production`,
  `maximum_consumption`, `consumption_satisfaction`,
  `production_satisfaction`, `accumulator_energy` and
  `accumulator_capacity`; explicit `partial` and `coverage` reporting.
- `observation_catalog.lua` — paginated recipes (name, categories, energy,
  ingredient and product counts), research (name, researched, enabled,
  level, prerequisites, current research) and machines (crafting
  categories, module slots, energy usage, speed, fluid boxes, allowed module
  categories). Every page reports its position, the total and the page
  count.
- `observation_map.lua` — one aligned 64x64 chunk, four entity groups, a
  per-kind entity bound and an explicit `partial` flag.

Each chunk also updated `control.lua` to require its module, and the staged
Pyanodons mod in `.local/mod-test-mods/2.1.23` was kept in step so
`tests/test_mod_stage_consistency.py` keeps passing.

### Chunk 1b — VERIFIED

Chunk ID `7869d3c5c9f4458e813d550cbfeff702`, `changed=1/2` files, `lines=88/200`.

Changed files:
- `backend-safety/AutoEngineerTools.cs` — `autoengineer_telemetry` no longer
  embeds Lua. It now sends `ModObservation.BuildCommand("telemetry")` over
  `rcon.ExecuteAsync(...)` (a raw mod command, not `/silent-command`) and
  parses the mod's versioned JSON answer.
- `backend-safety/backend-safety.patch` — the `AutoEngineerTools.cs` section
  regenerated by `tests/synthesize_backend_patch.py`; the `RconConnectionService.cs`
  section regenerated by `tests/synthesize_rcon_service_patch.py`; a new
  `FactorioMCP/Tools/ModObservation.cs` section added; the patched `.csproj`
  hunk now also compiles `Tools/ModObservation.cs`
  (`@@ -21,4 +22,12 @@`).
- `tests/synthesize_backend_patch.py` — `SECTIONS` now includes
  `("Tools/ModObservation.cs", "FactorioMCP/Tools/ModObservation.cs")`.
- `tests/test_lightweight_telemetry_contract.py` — rewritten for the **new**
  contract. It is stricter than before: it additionally requires that the
  backend emits no `/c`, `/sc`, `/silent-command` or `rcon.print(` string on
  the telemetry path, that the transport uses the fixed
  `/autoengineer-observe` command, that the operation selector is
  allowlisted, and that a response without the protocol version is refused.

Two failures appeared at the first attempt and both were real:
`test_patch_embeds_exact_readable_adapter_source` (the patch had to be
regenerated) and the old Lua-in-backend telemetry contract.

### Chunk 2a — VERIFIED

Chunk ID `701bf4db91184ca3bd3a202632a4c851`, `changed=2/2` files,
`lines=155/200`.

Changed files:
- `factorio-mod/autoengineer-input_2.1.23/observation.lua` — **new**. The
  core: protocol version 1, the answer builders (`ok`, `error_status`,
  `unavailable`), the strict integer argument parser, the observed-player
  lookup, the `status` operation and the dispatcher. The dispatcher wraps
  every handler in `pcall` and reports `observation_failed` instead of
  leaking an internal message.
- `factorio-mod/autoengineer-input_2.1.23/observation_parse.lua` — **new**.
  The security boundary: the fixed operation list, the per-operation
  argument allowlist, and the parameter parser that refuses
  `missing_operation`, `unknown_operation`, `malformed_argument`,
  `duplicate_argument` and `unknown_argument`.
- `factorio-mod/autoengineer-input_2.1.23/control.lua` — registers
  `autoengineer-observe` with `commands.add_command`. A player-issued
  command prints to that player only; an RCON-issued command answers with
  `rcon.print(...)`. The existing `/autoengineer-status` and
  `/autoengineer-takeover` commands and every input event handler are
  unchanged.
- `tests/test_mod_observation_contract.py` — **new**. Runs the real mod Lua
  in a lupa runtime with a Factorio shim and asserts: the command is
  registered next to the two existing commands, an unknown operation and an
  unknown argument are refused, every answer carries the protocol version,
  a read without a connected player is `unavailable` and not an error, the
  API contains no gameplay action, and it never evaluates client Lua.
- `tests/test_input_helper.py` — the shim now preloads the mod's own
  modules under the names Factorio resolves
  (`require("__modname__/observation")`), and the registered-command
  assertion now includes `autoengineer-observe` and additionally requires
  that no `/silent-command` or `/sc` path exists.

Verification (all OFFLINE, actual output):
- `1671` offline Python tests: `OK`.
- `python -B tests/extract_patched_sources.py` → `APPLY_EXIT=0`.
- The staged Pyanodons mod in `.local/mod-test-mods/2.1.23` was updated with
  the new files so `tests/test_mod_stage_consistency.py` passes.
- The mod Lua was executed for real in lupa 2.8: the three commands register
  and every operation answers with a versioned document.

### Chunk 1a — VERIFIED

Chunk ID `061cf774bf0847cfb99d7db8af7b7209`, profile minimax, `changed=1/2`
files, `lines=118/200`.

Changed files:
- `backend-safety/RconConnectionService.cs` — removed
  `ConsoleGateProbeTemplate`, `ConsoleGateMaxAttempts`, `ConsoleGateProbe()`,
  `ClearConsoleCommandGateAsync()`, `ExtractConsoleGateMarker()` and
  `ContainsMarker()`, plus the two call sites in `StartAsync`.
  `findstr ConsoleGate|ExecuteLuaAsync` on the file now returns **no matches**.
  14 insertions / 34 deletions.
- `backend-safety/Tools/ModObservation.cs` — **new**. The mod-command
  transport: fixed command name `/autoengineer-observe`, an allowlisted
  operation selector, integer-only arguments, and a strict response parser
  that fails closed on a missing, malformed or wrong-version document.

Verification (all OFFLINE, actual output):
- Patch applies cleanly to the pinned upstream `f2fca617`.
- Isolated backend build: `Build succeeded. 0 Warning(s) 0 Error(s)`.
- `1658` offline Python tests: `OK`.
- Guard: `CHUNK VERIFIED`.

### Recovery note — an accidental `git checkout --`

During chunk scoping I ran `git checkout -- backend-safety/RconConnectionService.cs
backend-safety/AutoEngineerTools.cs` to re-baseline the guard snapshot. Those
two files carried **other agents' uncommitted work** that was not in `HEAD`
(the console-gate probe itself and 214 lines of `AutoEngineerTools.cs`).

Both files were restored byte-for-byte from the chunk-guard snapshot of
chunk `66bf9bdabafa4a0c8b23982178a248a9`
(`before-0.txt` / `before-1.txt`), verified by SHA-256 against that chunk's
manifest:
`RconConnectionService.cs` = `ef1bf6ee97caa12da5fa2cca2d8317ad54cd4b6097ea64c66459560a58a3b9a7`,
`AutoEngineerTools.cs` = `872243d31d5dc612e948a16fb7b5370349009bde64507f713ce0bbbb4f4071c2`.
`backend-safety/Tools/RecipeResearchAdapter.cs` and
`backend-safety/backend-safety.patch` were never touched by that command and
retain their prior uncommitted content.

Lesson applied: the guard snapshot must be taken **before** any edit, and
`git checkout --` must never be used on a file with uncommitted work.

## Guard

MiniMax profile: 3 files / 400 changed lines for ordinary work;
**2 files / 200 lines** for backend/RCON/safety-sensitive work (chunk 1
and chunk 2 are backend-safety sensitive). Pinned `.venv` is absent; the
full quality gate is therefore BLOCKED and reported as such.

## Evidence classification

Everything in this document so far is **OFFLINE** (source reading and the
2.1.23 offline API archive). No Factorio process has been started, no
save read, no RCON sent.

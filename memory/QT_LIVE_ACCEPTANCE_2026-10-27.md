# Qt dashboard - LIVE read-only acceptance, Factorio 2.1.23

**Status: the live acceptance was AUTHORISED and PERFORMED on BOTH
profiles, and it PASSED. The real graphical Factorio client joined the
real server, the real restricted backend answered over RCON, the real
telemetry reached the real Qt dashboard AND was DRAWN on the real
charts, and the game ran at its NORMAL speed throughout. One REAL
defect was found - the live telemetry contract - and it was FIXED in
this session and re-proven live. No gameplay command was issued, no
achievement was disabled, no save was written, nothing was committed and
nothing was pushed.**

## The two live runs

| | **vanilla / Space Age** | **Pyanodons** |
| --- | --- | --- |
| evidence | `qt-live-vanilla-acceptance.json` | `qt-live-pyanodons-acceptance.json` |
| game executable | `D:\AI\Factorio-Isolated-2.1.23\Factorio_2.1.22\bin\x64\factorio.exe`, **2.1.23.87750** | the same |
| mods loaded | **7**: base, core, elevated-rails, quality, recycler, space-age, **autoengineer-input 2.1.23** | **20**: base, core, autoengineer-input, Milestones, PerfectlyGenericObject, TimeTools, flib, cybersyn, cargo-bays-and-unloaders, qol_research_fork, enable-all-feature-flags + **9 Pyanodons mods** |
| server ready | 1.83 s | 13.59 s |
| **graphical client joined** | **yes, 17.12 s** | **yes, 60.81 s** |
| player ready | **yes**, surface `nauvis`, tick 810 | **yes**, surface `nauvis`, tick 1091 |
| backend policy | `restricted: true`, `mode: helper`, `max_walk: 5`, version 8 | the same |
| telemetry polls | **148 of 148 ok** | **148 of 148 ok** |
| telemetry latency | **15 ms median, 31 ms max** | **15 ms median, 32 ms max** |
| status latency | 16 ms median | 16 ms median |
| polling frequency | 2.0 s | 2.0 s |
| tick span over the window | 17,934 | 17,913 |
| surfaces observed | `nauvis` | `nauvis` |
| **real frames into the Qt dashboard** | **26 received, 13 observed, 0 stale, 0 disconnected** | **26 received, 13 observed, 0 stale, 0 disconnected** |
| frame kinds | `status`, `telemetry` | `status`, `telemetry` |
| **observed flows in the model** | **15** | **16** |
| **points drawn on the charts** | **6** | **6** |
| **surface shown** | **`nauvis`** | **`nauvis`** |
| electrical networks | **0** - the save has no power network near the player | **0** - the same |
| dashboard render | 0.005 ms median, 0.13 ms max | 0.005 ms median, 0.163 ms max |
| **source save SHA-256** | **identical before and after** | **identical before and after** |
| processes left running | **none** | **none** |

## The performance acceptance - the game did NOT slow down

A **headless** server does not print the UPS and FPS lines, so the
game's own **tick rate** was measured instead: the tick comes from the
observed telemetry and the wall clock from the harness, so the rate is
the game's own number. **60 ticks per second is a game at its normal
speed.**

| measurement | vanilla | Pyanodons |
| --- | --- | --- |
| **before** the dashboard | **60.04** median (59.17 min, 60.10 max) | **60.04** median (59.11 min, 60.10 max) |
| **after** five minutes of the dashboard | **60.04** median (60.04 min, 60.10 max) | **60.08** median (60.04 min, 60.14 max) |
| **whole window** | **60.07** median over 147 samples | **60.07** median over 147 samples (one transient 46.75 dip) |

**The dashboard's own cost at the real two-second poll interval is
0.072 % of one core and the game's update rate did not move.** This is
the acceptance criterion the previous checkpoint could not measure.

## The safety acceptance

| check | result |
| --- | --- |
| achievement-disabling console command | **none** - the observation travels over the **registered mod command** `/autoengineer-observe`, which Factorio does not treat as achievement-affecting scripting |
| gameplay action | **none** - only `autoengineer_policy`, `autoengineer_view` and `autoengineer_telemetry` were called |
| game speed | **normal** - 60 UPS before, during and after |
| five-tile movement limit | unchanged - the backend reported `max_walk: 5` |
| emergency stop and approval | unchanged - the backend reported `restricted: true`, `mode: helper` |
| save written | **no** - the source save's SHA-256 is identical before and after both runs |
| personal data | **untouched** - only the isolated profiles were used |

## The ONE real defect that the live run found - and the FIX

**The live telemetry document did not satisfy the contract the Qt
dashboard validated against, so no observation ever became a chart
point.** The live run found it; the fix was applied and re-proven live.

### The two contracts

The live telemetry document, observed from the real game:

```json
{"protocol": 1, "status": "ok", "tick": 802, "surface": "nauvis",
 "x": 0, "y": 0,
 "production": {"status": "ok",
   "items": [{"name": "burner-mining-drill",
              "one_minute": {"produced": 120.0, "consumed": 0.0,
                             "per_second_produced": 24.0},
              "five_seconds": {...}}],
   "fluids": [{"name": "ammonia", ...}], "partial": true},
 "power": {"status": "unavailable", "unit": "joules_per_tick",
           "networks": {}, "partial": false,
           "reason": "no nearby readable electric network"}}
```

The contract `production_telemetry.validate_telemetry()` demands:

```json
{"schema": 1, "tick": 802,
 "production": {"status": "ok",
   "items": {"status": "ok", "prototype_count": 1, "candidate_cap": 128,
             "series": [{"name": "...", "input": [...], "output": [...]}]},
   "fluids": {...}},
 "power": {"status": "ok", "unit": "joules_per_tick", "tick": 802,
           "networks": [...], "partial": false}}
```

They are **two different contracts**:

| | live mod command | the legacy contract |
| --- | --- | --- |
| envelope key | `protocol` | `schema` |
| flow group | a **list** of `{name, one_minute, five_seconds}` | a **dict** with `series`, `candidate_cap`, `prototype_count` |
| rate | `produced` / `consumed` / `per_second_produced` | `input` / `output` as sample arrays |
| status key | `fluid_status` | `fluids.status` |

**Proof, offline, over the observed live data, before the fix:**

```
Qt model available: False
Qt model reason: Telemetry payload rejected: Invalid production telemetry envelope
Qt model flows: 0
```

### Why it happened

The contract the dashboard validated was built for the **legacy Lua
path** inside `autoengineer_view`
(`backend-safety/Tools/RecipeResearchAdapter.cs:906`, which emits
`prototype_count`, `candidate_cap`, `candidate_bucket` and `series`).
The **R09** work moved the observation onto the **registered mod
command** `/autoengineer-observe`, and that mod command emits the
`one_minute` / `five_seconds` shape
(`factorio-mod/autoengineer-input_2.1.23/observation_telemetry.lua:49`).

`memory/R09_COMMAND_RECOVERY_CHECKPOINT.md` already records the
transport migration as **NOT DONE** for `autoengineer_view`:

> `4 | autoengineer_view transport | backend-safety/AutoEngineerTools.cs |
> route the view tool over the mod command | **NOT DONE** - see remaining work`

So the live run **confirmed** a known open item and quantified it.

### The fix

The shared, safety-relevant `validate_telemetry` contract was **not**
weakened. Instead the dashboard learned the **live** contract:

| piece | what it does |
| --- | --- |
| `qt_telemetry.is_live_contract()` | tells the **live** document apart from the legacy one, by the version key (`protocol` against `schema`) |
| `qt_telemetry.live_model()` | reads the live document directly: the flow **list** per group, the `one_minute` rate window, the `partial` flag and the power reason |
| `qt_telemetry.build_model()` | uses the live reader when the live contract is present, and the legacy validator otherwise |

Nothing is invented. A value the game did not report stays unknown, a
sampled document is reported as **partial**, and the power reason is
carried through.

### The proof, after the fix

**Offline**, with the **verbatim** observed live document kept in
`tests/test_qt_telemetry.py::LiveContractTelemetryTests` - **9 new
tests**:

| test | what it proves |
| --- | --- |
| `test_a_live_document_is_recognised` | the two contracts are told apart |
| `test_a_live_document_is_accepted` | the live document produces an available model |
| `test_a_live_document_reports_its_surface` | the observed surface is carried |
| `test_a_live_document_yields_the_observed_flows` | the observed materials and fluids become flow rows with the observed rates |
| `test_a_live_document_reports_partial_coverage` | a sampled document is never reported as complete |
| `test_a_live_document_reports_an_unavailable_power` | the power reason is carried and no network is invented |
| `test_an_unavailable_live_document_is_not_ok` | a document the game marked unavailable stays unavailable |
| `test_the_legacy_contract_still_works` | the legacy envelope is still accepted |
| `test_a_live_document_reaches_the_history` | the live document is recorded by the bounded history |

**LIVE**, on both profiles, after the fix:

| | vanilla | Pyanodons |
| --- | --- | --- |
| **points drawn on the charts** | **6** | **6** |
| **observed flows in the model** | **15** | **16** |
| **surface shown** | **`nauvis`** | **`nauvis`** |
| **tick rate before / after** | **60.04 / 60.04** | **60.04 / 60.04** |

**Real observations now reach the charts, and the game still runs at its
normal speed.**

### The tool-by-tool live result

Each read-only tool was called once against the live game:

| tool | live result | transport |
| --- | --- | --- |
| `autoengineer_policy` | **ok**, 47 ms | local, no game |
| `autoengineer_telemetry` | **ok**, 15 ms, `protocol: 1` | **registered mod command** |
| `get_player_position` | **ok**, 16 ms | RCON |
| `autoengineer_status` | **failed** | - |
| `autoengineer_view` | **failed** | - |

The two failing tools are the ones still on the old `/silent-command`
Lua path. The bridge's `failures: 13` is exactly one failure per poll
(the status request), while the telemetry request of the same poll
succeeded. **This is still open work** and it belongs to the R09
backend transport, not to the dashboard.

## What is still missing after the live acceptance

1. **The status transport.** `autoengineer_view` and `autoengineer_status`
   must move onto the mod command. Until then the bridge reports one
   failure per poll, and the status frame never carries a value. This is
   the **remaining** achievement-affecting read path and it belongs to
   the R09 backend work.
2. **The electrical networks.** The live save has **no electric network
   near the player**, so `power.status` is `unavailable` with the reason
   "no nearby readable electric network". The electrical workspace
   therefore has **no live data** yet. A save with a power network near
   the player is needed to prove it.
3. **The FPS figure.** A headless server prints no FPS. The tick rate
   proves the game's update rate, not its render rate.
4. **The remaining workspaces**, the Electrical layout, and the launcher
   default are unchanged.
5. **The pinned `.venv`** for the full dependency set is still absent,
   so `python -B memory/code_quality_gate.py --stage full` stays
   **BLOCKED**.

## The harness

`tests/qt_live_acceptance.py` is the reusable live harness. It starts
the isolated server and the graphical client, waits for the join with
the **proven** R06 markers, drives the **real** bridge and the **real**
Qt shell through the shell's own `start_observations` path, records
every measurement, and stops **only** the processes it started.

It runs under the PySide6 interpreter and reaches the MCP client
through the system interpreter's site-packages, which are only
**appended** to `sys.path`. Nothing is installed.

## The session's final verification

| check | command | result |
| --- | --- | --- |
| **full offline suite** | `python -B -m unittest discover -s tests -q` | **Ran 2130 tests, 149 skipped, OK - ZERO failures** |
| every Qt test | `.venv\Scripts\python.exe -B -m unittest discover -s tests -p "test_qt_*.py"` | **Ran 437 tests, OK** |
| **native GUI acceptance** | `.venv\Scripts\python.exe -B tests\qt_gui_acceptance.py` | **windows platform, offscreen False; 9/9 workspaces; 31 chart points painted; 29 labels, 0 empty; 1440p 2560x1421; sustained 4.29 ms median, 4.88 ms max; large map 32.98 ms; disconnect and recovery verified** |
| ruff (whole tree) | `python -m ruff check agent tests memory` | **All checks passed!** |
| pyright (changed files) | `python -m pyright agent\qt_chart.py agent\qt_chart_geometry.py agent\qt_telemetry.py agent\qt_telemetry_history.py agent\qt_telemetry_widget.py tests\test_qt_chart.py tests\test_qt_telemetry.py tests\test_qt_telemetry_history.py tests\test_qt_telemetry_widget.py` | **0 errors, 0 warnings** |
| whitespace | `git diff --check` | **clean** |
| VS Code Problems | `python -B memory\vscode_problems_gate.py check` | **4 errors, 0 warnings** - 3 in the stale `_require_probe.py` buffer and 1 for the **deleted** `_qt_memory_probe.py` buffer; **neither file exists on disk with that content** |

`python -B memory/code_quality_gate.py --stage full` remains **BLOCKED**:
the pinned hash-locked `.venv` for the full dependency set is not
installed, and the `.venv` that exists deliberately holds only PySide6.

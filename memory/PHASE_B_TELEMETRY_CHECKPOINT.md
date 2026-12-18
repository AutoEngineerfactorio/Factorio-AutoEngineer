# Phase B — Production and power telemetry checkpoint

**Date:** 2026-10-29
**Scope:** Roadmap priority 3 (telemetry), Phase B of the AI Helper mission.
**Target:** Factorio 2.1.23 only. Profiles: `vanilla-2-1-23`,
`pyanodons-2-1-23`.

## Baseline

Established at the start of the phase, before any edit:

| | Tests | Errors | Failures | Skipped |
|---|---|---|---|---|
| Baseline | 3 115 | 63 | 3 | 341 |

The 63 errors and 3 failures are **pre-existing** and were confirmed by
`git stash`-ing the Phase B work and re-running the same tests.

## Root causes found

The telemetry pipeline was broken in **four** independent places. Each was
found by reading the actual source against the 2.1.23 offline API archive
and by running the **live captured** telemetry document, not by guessing.

### 1. `get_flow_count` was called with the wrong signature

`factorio-mod/autoengineer-input_2.1.23/observation_telemetry.lua` called:

```lua
statistics.get_flow_count({name = ..., category = ..., precision_index = ...})
```

The 2.1.23 archive declares:

```
get_flow_count(name:FlowStatisticsID, category:string,
               precision_index:defines.flow_precision_index,
               sample_index?:uint16, count?:boolean)
```

**Four positional arguments, not one table.** The `pcall` around the call
swallowed the argument error and `flow_count` returned `nil` for every
material, so every rate read as zero while the factory ran.

### 2. `input` and `output` were swapped

The old code read `input` as *produced* and `output` as *consumed*, with
the comment *"Factorio production GUI uses input=produced and
output=consumed"*. The 2.1.23 archive says the opposite:

> `input_counts`: "Represents the data that is shown on the **left** side of
> the GUI for the given statistics."
> `output_counts`: "...shown ... on the **right** side for all other
> statistics types."

In Factorio's production statistics the left column is the **consumed**
column and the right column is the **produced** column. So `input` is
consumption and `output` is production. The Production table therefore
showed production in the "In" column and consumption in the "Out" column.

### 3. The materials were selected alphabetically

The observer sorted every observed material name and took the **first 24**.
In the live Pyanodons capture that produced `ash`, `boiler`, `bolts`,
`burner-inserter`, ... and cut off before the materials that actually move.
The live capture's own `item_names_sampled` was 23 with
`item_names_truncated: false`, which hid the fact that a large modpack has
far more than 24 materials.

### 4. The dashboard could not receive telemetry without a finished catalog

`agent/qt_shell.py::_check_singleplayer_telemetry` required the **catalog
marker** to exist before it would show the telemetry:

```python
catalog = profile.root / ".../catalog/current.json"
if not catalog.is_file():
    return
```

The recipe catalog and the telemetry observation are independent. While the
catalog was still being generated the telemetry was **dropped**, which is
exactly the reported symptom: *"the game is producing items but the
Production tab remains empty"*. The read also happened on the **Qt UI
thread**, and a transient read error was swallowed, so the dashboard kept
the previous sample instead of reporting that the observation was gone.

### 5. The telemetry export was paced on the simulated clock

`pacing_ticks(4)` scales the interval with `game.speed`, so the telemetry
document was written every `4 / speed` **real** seconds: 16 writes per
second at 64x. The export now uses the wall clock, so the write rate is
the same at 1x, 4x, 16x and 64x.

## What was changed

### `factorio-mod/autoengineer-input_2.1.23/observation_telemetry.lua`

| Change | Detail |
|---|---|
| `get_flow_count` signature | `statistics.get_flow_count(name, category, precision)` — positional, as the archive declares |
| Flow direction | `input` is consumption, `output` is production |
| Material selection | `rank_by_flow` orders the names by the largest observed flow, with a stable tie-break; the alphabetical cut is gone |
| Per-second rate | `SECONDS_PER_MINUTE = 60`, because the archive states every non-electric flow count is normalised to **per-minute** |
| Network identity | the **parent** network carries `flow_last_tick`, so the parent is the unit of observation and a parent is counted once |
| Power coverage | `partial` is true when the pole survey hit its bound **or** more networks were seen than could be reported |
| Speed context | the **requested** speed (`game.speed`) and the **achieved** speed (measured from the tick delta and the wall clock) are reported apart |
| Safety | a network that does not report all six measured fields is **unknown**, never zero watts |

### `factorio-mod/autoengineer-input_2.1.23/observation_singleplayer_export.lua`

The research snapshot was moved into its own `research_snapshot(force)`
function (Phase A) and the telemetry export is now paced on the **wall
clock** (`TELEMETRY_SECONDS = 4`), so the number of file writes per real
second does not grow with the game speed. The heavy **catalog** export keeps
its speed-aware simulated-clock pacing.

### `agent/telemetry_observation.py` (new)

The read-only reader for the telemetry export. It validates the save
identifier, the mod signature, the observation age and the size bound, and
it **fails closed**: a missing, stale, broken or oversized document is
reported as an error, never as an empty successful reading. The catalog is
explicitly **not** a precondition.

### `agent/qt_shell.py`

* `_check_singleplayer_telemetry` reads the document **off the UI thread**
  on a single named worker, so the probes never overlap and the interface
  never waits for the file.
* The catalog marker is no longer required; the observation's own save and
  mod signature are validated instead.
* A failed or missing observation emits `None`, which clears the workspace
  and shows the observation as unavailable instead of keeping a stale
  reading on screen.
* The same sample is not shown twice.

### `agent/qt_telemetry.py`

* `FlowRow` documents and applies the corrected direction:
  `input_per_minute` is consumption, `output_per_minute` is production.
* `FlowRow.imbalanced` now reports a **supply gap** (consumed faster than
  produced) instead of overproduction.
* `FlowRow.consumed_per_minute` / `produced_per_minute` are explicit
  aliases, and `net_per_minute` is production minus consumption.
* `PowerRow.accumulator_charge_fraction` is **unknown** for a network
  without an accumulator, and `PowerRow.is_short` names a shortage.
* `TelemetryModel.requested_speed`, `achieved_ups` and `ticks_per_second`
  carry the Time Tools context. The per-tick electric flow is scaled with
  the **observed** tick rate, so the watt figure is right at 4x, 16x and
  64x instead of assuming 60 ticks per second.
* `network_display` converts the watt figure back with the same rate and
  adds the accumulator column.

### `agent/production_telemetry.py`

* The bottleneck recommendation now compares **consumption** against
  **production**, so a supply constraint is reported and an overproduction
  is not.
* `format_accumulator` shows the stored energy, the capacity and the charge
  percentage, and says *no accumulator* when the capacity is zero.
* `format_power` and `format_energy` choose W/kW/MW/GW and J/kJ/MJ/GJ by
  magnitude.

### `agent/qt_telemetry_widget.py`

* The production columns are now `Consumed /min`, `Produced /min`,
  `Consumed /s`, `Produced /s`, `Net /min`.
* A **search box** filters the material table by name.
* The electrical table gained an **Accumulator** column.
* A **Game speed** line shows the requested and the achieved speed apart,
  and says *not reported* when neither was observed.

## 2.1.23 API verification

Every name was looked up in
`.local/factorio-api-offline/2.1.23/files/` through
`agent/factorio_api_2123.py`. An absent name raises `UnknownApiError` and
was reported as UNVERIFIED rather than guessed.

| Name | Stage | Verdict |
|---|---|---|
| `LuaFlowStatistics.get_flow_count(name, category, precision_index, sample_index?, count?)` | runtime | VERIFIED — four positional arguments |
| `LuaFlowStatistics.input_counts` | runtime | VERIFIED — dictionary, name → count |
| `LuaFlowStatistics.output_counts` | runtime | VERIFIED — dictionary, name → count |
| `LuaForce.get_item_production_statistics(surface)` | runtime | VERIFIED |
| `LuaForce.get_fluid_production_statistics(surface)` | runtime | VERIFIED |
| `defines.flow_precision_index` | runtime | VERIFIED — `five_seconds`(0), `one_minute`(1), `ten_minutes`(2), `one_hour`(3), `ten_hours`(4), `fifty_hours`(5), `two_hundred_fifty_hours`(6), `one_thousand_hours`(7) |
| `LuaElectricNetwork.flow_last_tick` | runtime | VERIFIED — a table with `maximum_production`, `maximum_consumption`, `consumption_satisfaction`, `production_satisfaction`, `accumulator_energy`, `accumulator_capacity` and the demand/output fields, all `double` |
| `LuaElectricSubNetwork.id` / `.parent_network` | runtime | VERIFIED |
| `LuaGameScript.speed` | runtime | VERIFIED — `float` |
| `LuaGameScript.tick` | runtime | VERIFIED — `MapTick` |

The archive's own wording is the authority for the flow direction and the
unit: *"All return values are normalized to be per-tick for electric networks
and per-minute for all other types."*

## Tests

| Suite | Tests | Result |
|---|---|---|
| `tests/test_telemetry_lua.py` (new) | 14 | OK — **executes the mod's own Lua** in a real Lua runtime (`lupa 2.8`) against a strict 2.1.23 mock |
| `tests/test_telemetry_model.py` (new) | 26 | OK |
| `tests/test_telemetry_observation.py` (new) | 16 | OK |
| `tests/test_time_tools_export_pacing.py` | 18 | OK |
| `tests/test_qt_telemetry_widget.py` | 35 | OK (with PySide6 6.9.1 from the project `.venv`) |
| `tests/test_qt_telemetry.py` | 43 | OK |
| `tests/test_production_telemetry.py` | 16 | OK |

The Lua execution tests found **two real defects** that reading the source
did not:

1. A Lua **local does not cross a chunk boundary**, so the constants and the
   functions must be executed in one chunk for the mod's own `WINDOWS`
   table to be visible.
2. The first mock used a *map* for `research_unit_ingredients` and
   `prototype.effects`. The runtime exposes **arrays** of objects.

The Lua execution also proved the corrected direction: a technology that is
produced 60/min and consumed 48/min now reports exactly that.

## Deliberate contract changes

Two existing tests encoded the **old, inverted** flow semantics and were
corrected rather than worked around:

* `tests/test_qt_telemetry.py::test_an_imbalanced_flow_is_reported` — now
  `test_a_supply_gap_is_reported`, and it asserts that the fixture's
  overproduction is **not** a supply gap.
* `tests/test_production_telemetry.py` — the fixture's `input`/`output`
  values were swapped so the fixture matches the test's own stated intent
  (*"consumption averaged 10.00/min versus production 2.00/min"*).

## Performance

* The telemetry document is read and parsed **off the UI thread**.
* The read is bounded: a document above 4 MB is refused.
* The probe runs at most once every 2 seconds and only one worker runs at
  a time, so the probes never overlap.
* The telemetry export writes once every **4 real seconds** at any game
  speed, instead of 16 times per second at 64x.
* The material table renders at most 200 rows and the technology table at
  most 600 rows; both are bounded independently of the observation size.
* The charts keep a bounded history.

**No UPS measurement was taken**: that needs a live Factorio run, which is
not authorized in this phase.

## Not done

* **Live acceptance was not performed.** Everything above is offline
  evidence against the 2.1.23 archive and the captured Pyanodons
  observation. A live run against the actual game is still required, and it
  needs separate authorization.
* The **item-to-placeable-entity** and **entity-to-item** mapping for the
  bottleneck candidates is not part of Phase B; the candidates stay at the
  level of the observed flow imbalance, which is what the game's own
  statistics can prove.
* The production page shows the **largest observed flows**. A full
  force-wide table would need a paged material enumeration in the mod,
  which is a larger change than Phase B allows.

## Commands run

```
python -B -m unittest discover -s tests -q
python -B -m unittest discover -s tests -p test_telemetry_lua.py -q
python -B -m unittest discover -s tests -p test_telemetry_model.py -q
python -B -m unittest discover -s tests -p test_telemetry_observation.py -q
python -B -m unittest discover -s tests -p test_qt_telemetry_widget.py -q
python -m ruff check agent tests memory
python -B memory/chunk_guard.py --verify <chunk> --test-file <test>
python -B tests/sync_mod_stage.py
```

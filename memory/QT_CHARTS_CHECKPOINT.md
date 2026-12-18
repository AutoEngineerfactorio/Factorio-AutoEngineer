# Qt telemetry charts - implementation checkpoint

**Status: the historical telemetry charts exist, are drawn by native
PySide6, and were verified with the real graphical interface on Windows.
Two real visual defects were found by inspecting the screenshots and were
fixed. The full offline suite is green. No Factorio process was running,
none was started, no gameplay command was issued, no save was written,
nothing was committed and nothing was pushed. The helper stayed
read-only.**

## What was built

### `agent/qt_chart_geometry.py` (new)

The **pure** half of the chart: where every point goes and how the axes
read. It contains **no Qt import**, so the whole of it is verifiable
offline without the optional PySide6 dependency.

| function | what it decides |
| --- | --- |
| `build_geometry` | the observed samples and the honest scale |
| `layout_geometry` | the pixel position of every observed point |
| `axis_ticks` | the grid lines, including the exact minimum and maximum |
| `axis_decimals` | the precision the grid lines need |
| `format_axis_tick` | one value-axis label |
| `format_axis_time` | one time-axis label |

### `agent/qt_chart.py` (new)

The **drawing** half: `ChartSpec` (the cache key) and
`TelemetryChartWidget` (the `QPainter`).

* the geometry is **cached** and only recomputed when the data or the
  size changed;
* `set_spec` returns whether a repaint was scheduled, so a repeated
  observation costs no repaint;
* every chart draws its own series name.

### `agent/qt_telemetry_widget.py` (extended)

The widget now owns a bounded `TelemetryHistory`, feeds it through
`set_telemetry`, and draws the charts in a **two-column grid** so a chart
keeps a readable width on a 1440p display.

| role | charts |
| --- | --- |
| `ROLE_PRODUCTION` | the output and the input of the selected material |
| `ROLE_ELECTRICAL` | the generation, the consumption and the satisfaction of the selected network |

`chart_values()` reports the observed values the chart is bound to draw.
`painted_values()` reports the values it actually painted, which is the
stronger proof and needs a paint to have happened.

### `agent/qt_shell.py` (extended)

`TELEMETRY_ROLES` gives the Production and the Electrical workspace their
own role, so each keeps its own bounded history and the two charts never
mix their subjects.

## The two real defects the screenshots found

Rendering "succeeded" in both cases. Only **looking** at the images
found them.

1. **The value axis read a different scale than the one that was drawn.**
   The ticks 0, 3.33, 6.67 and 10 printed as "0", "3", "7" and "10".
   `axis_decimals` now keeps the fewest decimals for which the rounded
   step still matches the real step, so the axis reads "0.0", "3.3",
   "6.7", "10.0".

2. **The time axis read the absolute wall-clock moment.** It showed
   "83.3m", "83.8m", "84.3m" - the user would have to do arithmetic to
   know how long ago something happened. The axis now shows the
   **elapsed** time since the first sample: "0s", "30s", "59s", "88s",
   "118s".

A third defect was fixed at the same time: the charts were stretched
across the whole window, which made a rate change impossible to see. The
grid layout and the per-chart title fixed it.

## The observer bounds the benchmark found

The modded performance benchmark had to be written **against the real
validated telemetry contract**, and the contract turned out to bound
every observation:

| bound | value | where |
| --- | --- | --- |
| prototypes per item bucket | 128 | `production_telemetry._production_group` |
| series per item bucket | 4 | the same |
| prototypes per fluid bucket | 64 | the same |
| series per fluid bucket | 2 | the same |
| electrical networks per observation | 8 | `production_telemetry` power envelope |

So a factory bigger than that is observed over **several frames**, one
bucket at a time. This is the mechanism that protects Factorio's UPS,
and the dashboard sees exactly that traffic.

The first version of the benchmark generated payloads outside those
bounds. Every payload was **rejected**, so it measured the rejection
instead of the work: `history_series: 0`, `history_points: 0`,
`charts: 0`. The benchmark now **raises** when nothing was recorded, so
it can never report a clean-looking number for a payload that was
refused.

## The benchmark result

`.local/qt_gui/modded_performance.json`

| profile | materials | networks | groups | model build | chart geometry | history series |
| --- | --- | --- | --- | --- | --- | --- |
| vanilla | 24 | 2 | 1 | 0.384 ms | 0.052 ms | 14 |
| space-age | 90 | 4 | 1 | 0.321 ms | 0.039 ms | 20 |
| pyanodons | 900 | 24 | 8 | 0.302 ms | 0.040 ms | 32 |
| unknown-modpack | 5000 | 64 | 40 | 0.308 ms | 0.041 ms | 32 |

The dashboard's cost is **flat** regardless of the factory size, because
the observer bounds each observation. The history stays bounded
(`history_bounded: True` for every profile) and the sample memory stays
under 1 KB per profile.

## The native GUI acceptance

`tests/qt_gui_acceptance.py` drives the **real** graphical interface on
the native Windows platform plugin, not the offscreen renderer.

| check | result |
| --- | --- |
| platform | `windows`, `is_offscreen: False` |
| workspaces navigable | 9/9 |
| production chart widgets / points | 2 / 31 |
| electrical chart widgets / points | 3 / 31 |
| the selector really switches the chart | `True` |
| the chart really painted | 31 points |
| sustained update (60 observations) | 4.2 ms median, 4.9 ms max |
| resize to the 1440p work area | 2560x1392 reached exactly |
| fonts / labels | Segoe UI 9pt, 27 labels, 0 empty |
| large map (16384 primitives) | 32.99 ms |
| memory | **not measured** - `psutil` is not installed |

The screenshots are in `.local/qt_gui/`: `gui_overview.png`,
`gui_factory_map.png`, `gui_production.png`, `gui_electrical.png`. They
were **inspected**, not merely produced.

## The chunk ledger

| chunk | profile | files | lines | outcome |
| --- | --- | --- | --- | --- |
| `632e3bfc79994def8a4769de6725fd6c` | minimax | `agent/qt_chart.py`, `agent/qt_telemetry_widget.py`, `tests/test_qt_chart.py` | 993/1000 | **ABORTED** - the geometry had to be Qt-free |
| `573fd4db96aa4f8a82f9a28299510080` | minimax | `agent/qt_shell.py`, `agent/qt_telemetry_widget.py`, `tests/test_qt_telemetry_widget.py` | 166/1000 | **VERIFIED** |
| `d73e8fe842e343cf89acaddf779588b0` | minimax | `tests/qt_gui_acceptance.py`, `tests/qt_telemetry_performance.py` | 424/1000 | **VERIFIED** |
| `77ee23e5aa584669ac5a300014483bbf` | minimax | `tests/test_qt_telemetry_integration.py`, `memory/QT_CHARTS_CHECKPOINT.md` | (this file) | in progress |

The stale chunk `6df575864023458db395940ba29942b0` from the previous
session was **aborted** before the GUI probe could be edited: it still
held the lock on `tests/qt_gui_acceptance.py` and had been left "in
progress". The abort never reverted any bytes.

## The final verification

| check | command | result |
| --- | --- | --- |
| **full offline suite** | `python -B -m unittest discover -s tests -q` | **Ran 2084 tests, 127 skipped, OK - ZERO failures** |
| Qt tests | `.venv\Scripts\python.exe -B -m unittest discover -s tests -p "test_qt_*.py"` | **Ran 391 tests, OK** |
| chart tests (venv) | `.venv\Scripts\python.exe -B -m unittest discover -s tests -p test_qt_chart.py` | **Ran 31 tests, OK** |
| chart tests (system python) | `python -B -m unittest discover -s tests -p test_qt_chart.py` | **Ran 31 tests, OK (skipped=6)** - the geometry is Qt-free, so it is tested everywhere |
| observation bridge | `python -B -m unittest tests.test_qt_observation_bridge tests.test_observation_coordinator tests.test_observation_service` | **Ran 80 tests, OK** |
| end-to-end integration | `.venv\Scripts\python.exe -B -m unittest discover -s tests -p test_qt_telemetry_integration.py` | **Ran 14 tests, OK** |
| native GUI | `.venv\Scripts\python.exe -B tests\qt_gui_acceptance.py` | every check passed, 4 screenshots |
| modded benchmark | `.venv\Scripts\python.exe -B tests\qt_telemetry_performance.py` | 4 profiles, observations accepted |
| ruff (this session's files) | `python -m ruff check agent\qt_chart*.py agent\qt_telemetry_widget.py agent\qt_shell.py tests\test_qt_*.py tests\qt_*.py` | **All checks passed!** |
| pyright (this session's files) | `python -m pyright agent\qt_chart*.py agent\qt_telemetry_widget.py agent\qt_shell.py tests\test_qt_*.py tests\qt_*.py` | **0 errors, 0 warnings** |

`python -B memory/code_quality_gate.py --stage full` remains **BLOCKED**:
the pinned hash-locked `.venv` for the full dependency set is not
installed, and the `.venv` that exists deliberately holds only PySide6.

## The two residual diagnostics, and what they really are

### The three Pylance errors in `.local/_require_probe.py`

The previous session recorded that this file "no longer exists on disk".
**That was wrong.** The file **does** exist:

```
10/27/2026  05:27 AM                91 _require_probe.py
```

91 bytes, one comment line, and it is **gitignored** (`.gitignore:55`).
`python -m pyright .local\_require_probe.py` reports **0 errors, 0
warnings** for the file's real content.

So the source is clean and the three errors are an **editor-state
artefact**: VS Code holds an unsaved in-memory buffer of an older
revision of the file and Pylance analyses the buffer, not the disk.
Nothing in the project source is affected. The buffer is closed by
discarding the editor tab; **no file needs to change** and none was
changed.

### The three Ruff errors in the R06 diagnostic scripts

`python -m ruff check agent tests memory` reports exactly **3** errors,
all of them in another agent's **untracked** diagnostic scripts:

| file | error |
| --- | --- |
| `tests/_r06_live_diagnose.py:22` | `I001` the import block is un-sorted |
| `tests/_r06_observer_error.py:15` | `F401` `re` imported but unused |
| `tests/_r06_observer_probe.py:16` | `F401` `time` imported but unused |

All three are **mechanical** and would be fixed by
`ruff check --fix`. They were **not** fixed in this session because:

* the files are **untracked work of another agent** that this session
  did not touch;
* the fix touches files outside this session's declared scope, and the
  chunk guard would (correctly) refuse the edit;
* `ruff --fix` on another agent's file can race with that agent's own
  edit.

They are reported here rather than hidden. Ruff over **every** file this
session changed passes cleanly.

## What is still missing

1. **No live Factorio observation.** The path from the mod to the
   charts is wired and unit-tested, but no live session was run. Whether
   a **real** Factorio 2.1.23 observation reaches the charts is **not**
   yet proven. The live test needs the approved isolated profile and the
   human's explicit authorisation.
2. **The memory figure was not measured**, because `psutil` is not
   installed in the `.venv`.
3. **The remaining workspaces** - Recipes & Research, Logistics, Inventory
   and Blueprint Studio - still say that they are not implemented.
4. **The Electrical workspace still shows the production table.** The
   tables are shared between the two telemetry workspaces; only the
   charts differ. That is a presentation question, not a correctness
   one, but it is not finished.
5. **The launcher's default is unchanged.** The Tkinter dashboard remains
   the default.

## What is required before retiring Tkinter

* the chart widgets must exist and be verified - **done**;
* a live Factorio 2.1.23 session must show real observations in the Qt
  dashboard, with the game at its normal speed - **not done**;
* the observed dashboard must not measurably change the game's UPS or
  FPS - **not measured**;
* the remaining workspaces must be brought to parity, or explicitly
  deferred with the human's agreement - **not done**;
* the launcher default may only be switched after the parity result is
  measured, and the switch itself needs the human's approval.

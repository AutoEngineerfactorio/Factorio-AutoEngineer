# Qt dashboard - chart cache fix and diagnostics resolution

**Status: the confirmed chart-cache defect is FIXED and proven by
regression tests. The three Ruff errors are FIXED. The three Pylance
errors are CONFIRMED to be an editor-buffer artefact and were correctly
left alone. The full offline suite is green. No Factorio process was
started, no gameplay command was issued, no save was written, nothing was
committed and nothing was pushed. The helper stayed read-only.**

## Phase 1 - the chart cache defect

### The root cause

`ChartSpec.signature()` was the cache key of the drawn chart. It compared:

```python
(self.key, self.title, self.unit, len(self.values),
 self.values[-1] if self.values else None,
 self.stamps[-1] if self.stamps else None,
 self.stale, self.unavailable)
```

It therefore looked at the **final sample only**. A correction to an
**intermediate** sample produced the same signature, so `set_spec()`
returned `False` and the chart kept drawing the **old** line.

The reproduction from the task, proven directly:

| series | old signature | new signature |
| --- | --- | --- |
| `(1, 5, 3)` -> `(1, 9, 3)` | **equal - the bug** | **different - fixed** |

### The fix

The cache key is now a **content digest** of everything that affects the
drawing. `ChartSpec` moved to the **Qt-free** module
`agent/qt_chart_geometry.py`, so the cache key is verifiable offline
without the optional PySide6 dependency. `agent/qt_chart.py` re-exports
it, so every existing import keeps working.

| requirement | how it is met |
| --- | --- |
| 1. detect a change to any sample, timestamp or display property | the digest covers **every** value, **every** stamp, the colour and both display flags |
| 2. efficient no-change detection | the digest is a fixed **16 bytes**; comparing two digests is constant time |
| 3. no expensive repeated full-history processing | the digest is computed **once per spec**, in `set_spec()`; `_compute()` reuses the stored signature |
| 4. bounded history | unchanged - the history is bounded by `TelemetryHistory` (240 points, 15 minutes) |
| 5. detect corrections to older observations | the digest covers the **whole** series, not only the newest sample |
| 6. changed data repaints, identical data does not | proven by `ChartRepaintRegressionTests` |
| 7. regression tests | `tests/test_qt_chart.py` |

The samples are packed with `struct` as exact IEEE-754 doubles, so the
digest covers the **exact bit pattern** of every observed number. The
values and the timestamps are packed in **separate blocks**, so a series
whose values and timestamps were exchanged cannot collide with the
original.

### The measured cost

`tests/_qt_chart_digest_probe.py` (written, run, then deleted):

| samples | digest | fresh spec | digest bytes |
| --- | --- | --- | --- |
| 240 (the bounded limit) | 44.3 us | 44.0 us | 16 |
| 1000 | 199.0 us | 194.5 us | 16 |
| 10000 | 1772.7 us | 1750.4 us | 16 |

The cache key is a **constant 16 bytes** at every size, and at the real
bounded history of 240 samples the whole signature costs about **44
microseconds** - far below one frame.

### The new tests

`tests/test_qt_chart.py` gained two classes:

* `ChartSpecSignatureTests` - **8 tests**, pure Python, no PySide6
  needed: an unchanged series keeps its key; a changed **intermediate**,
  **first** or **last** sample changes it; a changed timestamp, colour,
  stale flag or unavailable flag changes it; exchanged values and
  timestamps differ; an emptied series changes it.
* `ChartRepaintRegressionTests` - **3 tests**, need PySide6: a corrected
  intermediate sample really repaints and the chart shows the corrected
  value; an identical series still costs no repaint; the correction
  reaches the screen and not only the widget state.

## Phase 2 - the remaining diagnostics

### The three Pylance errors are an editor-buffer artefact - CONFIRMED

The live VS Code Problems snapshot
(`.zoo-diagnostics/vscode-problems.json`) reports the three errors at
**lines 12, 19 and 46** of `.local/_require_probe.py`.

The file **on disk** is:

* **91 bytes**,
* **one comment line**, and
* contains **no** `ROOT`, no `LuaRuntime` and no `sys`.

`python -m pyright .local/_require_probe.py` reports **0 errors, 0
warnings** for the real content. A file with one line cannot have an
error on line 46.

**So the diagnostics describe an unsaved in-memory editor buffer whose
content differs from the disk.** This confirms the previous session's
diagnosis with direct evidence rather than inference.

The file is **gitignored** (`.gitignore:55`) and is scratch space. It was
therefore **not** modified, and **no project diagnostic severity was
changed** and Pylance was **not** suppressed. The buffer is disposed by
closing the editor tab in VS Code, which is a human action because the
buffer may hold unsaved work.

**Current Problems count: 3 errors, 0 warnings** - unchanged from
before this session and provably not caused by any source file.

### The three Ruff errors are FIXED

`python -m ruff check agent tests memory` reported exactly three errors,
all in **untracked** diagnostic scripts of another agent:

| file | error | fix |
| --- | --- | --- |
| `tests/_r06_live_diagnose.py:22` | `I001` un-sorted import block | the local import moved above the `mcp` imports |
| `tests/_r06_observer_error.py:15` | `F401` `re` imported but unused | removed |
| `tests/_r06_observer_probe.py:16` | `F401` `time` imported but unused | removed |

**Ownership was checked first.** The chunk-guard lock files were mapped
back to their source paths, and **all three scripts were free** - the
eleven live locks belong to other sessions on entirely different files
(`agent/lightweight_telemetry_observer.py`, `agent/dashboard_feed.py`,
`tests/test_dashboard_feed.py`, `tests/r06_live_catalog_sweep.py`,
`tests/_r06_gui_acceptance.py`,
`factorio-mod/.../observation_capabilities.lua`,
`factorio-mod/.../control.lua`, `factorio-mod/.../observation.lua`,
`tests/synthesize_rcon_service_patch.py`,
`tests/_r09_port_adapter.py`).

`re` was checked before removal: it is **still used** in
`tests/_r06_observer_probe.py` (line 43) and was correctly kept there.

**Ruff now passes across the whole tree: "All checks passed!"**

## Phase 3 - the observation pipeline review

### What is already correct

| check | result |
| --- | --- |
| direct RCON access from a Qt widget | **none** - the only occurrences of "RCON" or "Lua" in `agent/qt_*.py` are in docstrings that state their **absence** |
| unrestricted Lua evaluation | **none** - the bridge names only `autoengineer_view` and `autoengineer_telemetry`, both read-only |
| gameplay writes in Helper mode | **none** - the bridge has no command, no operation and no write path |
| duplicated observation loops | **none** - the bridge is the single poller; the shell owns one bridge and refuses a second |
| request caching and rate limiting | **in the coordinator** - the bridge reuses `ObservationService`, so the budgets, the cache and the bounded backoff stay in effect |
| full-catalog polling on every telemetry update | **none** - `POLLED_KINDS` is `(STATUS, TELEMETRY)`; the catalog is requested on demand only |
| UI-thread signal delivery | **correct** - `frameArrived` is a `qt_core.Signal(object)`, so Qt delivers it queued on the UI thread |
| missing / partial / stale / disconnected observations | each has its own state, and the tests cover all four |
| safe shutdown and worker cleanup | covered - `stop()` joins the worker and closes the borrowed service |
| stale observations overwriting newer ones | prevented twice - `accept_tick()` in the bridge and the metric state in the shell |

### One real gap was found - and FIXED

**The telemetry history did not know the surface.**

The mod emits the surface
(`factorio-mod/autoengineer-input_2.1.23/observation_telemetry.lua:237`,
`surface = surface.name`) and the Tkinter path preserves it
(`agent/autoengineer_dashboard.py:449`), but `agent/qt_telemetry.py` and
`agent/qt_telemetry_history.py` never read it.

The reason was a **contract**: `validate_telemetry()` in
`agent/production_telemetry.py:134` demands an envelope of **exactly**
`{"schema", "tick", "production", "power"}`. The surface therefore lives
in the **outer** frame, next to the envelope.

The consequence was real: a surface change in Factorio does **not** reset
the tick, so the tick-ordered history would join two surfaces into one
chart line.

**The fix**, in two bounded chunks:

| piece | what it does |
| --- | --- |
| `payload_surface()` in `agent/qt_telemetry.py` | reads the surface from the payload, on its own terms; a missing or malformed surface yields the **empty** string, which is not "nauvis" |
| `envelope_of()` in `agent/qt_telemetry.py` | takes the surface **off** the payload before validation, so the four-key envelope contract is **not** widened |
| `TelemetryModel.surface` | carries the observed surface |
| `TelemetryHistory.observe()` | **resets** the history when the surface changes, and counts the reset |
| `TelemetryWidget.surface` | names the surface in the panel, or says "Surface: not reported" |

The **empty** surface is deliberate: a payload that reports no surface
must never trigger a reset on its own, and must never be shown as a
surface that was not observed.

### A mistake that the GUI acceptance caught

The first version of the surface label left the widget **blank** when no
surface was reported. The native GUI acceptance reported
`labels_empty: 2` where it had been `0`.

That is exactly what the visual acceptance exists for, and the label now
reads "Surface: not reported" instead. `labels_empty` is back to **0**.

### The new tests

| file | tests | what they prove |
| --- | --- | --- |
| `tests/test_qt_telemetry_history.py` | 7 (`SurfaceAwareHistoryTests`) | the model reports the observed surface; a missing or malformed surface reports none; a surface change **resets** the history; the same surface does not; an unreported surface never resets; clearing forgets the surface |
| `tests/test_qt_telemetry_widget.py` | 4 (`TelemetrySurfaceTests`) | the panel names the surface; an unreported surface is never claimed; a surface change clears the chart line; the new surface's samples are really drawn |

## Phase 4 - the read-only live-test preflight

**No Factorio process was running and none was started.** `tasklist`
reported no `factorio.exe`, no `factorio-debug.exe` and no
`FactorioMCP.exe`. No save was read or written, no credential value was
printed, and nothing was installed.

| check | result |
| --- | --- |
| **exact game version** | **2.1.23.87750** (`FileVersion`), `ProductVersion 2.1.23` |
| **vanilla / Space Age profile** | 6 mods, **all enabled**: base, elevated-rails, quality, recycler, **space-age**, **autoengineer-input** |
| **separate Pyanodons profile** | 30 enabled of 34; 20 Pyanodons mods; **space-age disabled**; **autoengineer-input enabled** |
| **the AutoEngineer input mod** | **byte-identical** to the source in the vanilla profile: 15 files, 0 missing, 0 extra, 0 differing |
| **Pyanodons mod** | all 15 source files present and **none differing**; the only extra file is a pre-existing `control.lua...bak` from an earlier session, which mentions **no** console command |
| **restricted backend** | `.local\live-pillow-2.1.23\backend-patched-2.1.23\FactorioMCP.dll`, 751,616 bytes, sha256 `efd93d34...671b6ff8` |
| **the combined patch** | `backend-safety\backend-safety.patch`, 169,263 bytes, sha256 `edd29e24...effce4b` |
| **backend tools present** | `autoengineer_view`, `autoengineer_telemetry`, `autoengineer_status`, `ModObservation`, `ViewComposer` - **all five found** in the deployed binary |
| **profile and port routing** | `127.0.0.1:27109`, password present, **no** speed override (so the game runs at its normal speed) |
| **disposable saves** | `autoengineer-test.zip` (828,341 bytes) and `autoengineer-test modded.zip` (1,665,705 bytes) are **files** in the profile's `data\saves` |
| **no interference with personal data** | both profiles keep their own `player-data.json`; only the **presence** of the token was checked and no value was printed |
| **Qt dashboard dependencies** | PySide6 **6.9.1** in the `.venv`; `mcp 2.3.0`, `psutil 7.2.2` and `pydantic 2.14.1` in the system interpreter |
| **existing live-test scripts** | `tests/qt_gui_acceptance.py`, `tests/qt_telemetry_performance.py`, `tests/live_r08d_*.py` and the R06/R08 checkpoints are present |
| **recorded baselines** | `.local\qt_gui\gui_acceptance.json` and the R08D live evidence are present |

### The performance figures that were missing

The previous checkpoint recorded "the memory figure was not measured,
because `psutil` is not installed in the `.venv`". That gap is now
**closed** with a dependency-free probe using the Windows API.

| figure | value |
| --- | --- |
| **dashboard memory before** | **59.6 MB** |
| **dashboard memory after 600 telemetry updates** | **61.8 MB** |
| **memory growth** | **2.2 MB** |
| **per telemetry update** | **1.43 ms** |
| **CPU at the real 2-second poll interval** | **0.072 % of one core** |
| **CPU in a saturated loop** | 100 % of one core - the synthetic worst case, not the real cadence |
| **history after 600 updates** | 5 series, 1200 points, **0 rejections** |

The probe was written, run and then **deleted**. It installed nothing.


## The chunk ledger

| chunk | profile | files | lines | outcome |
| --- | --- | --- | --- | --- |
| `549ca2eee69842768c31338c1a2c4b7b` | minimax | `agent/qt_chart.py`, `agent/qt_chart_geometry.py`, `tests/test_qt_chart.py` | 176/1000 | **VERIFIED** |
| `a13b1f48a8674a6dbf50e0bb8216c9e3` | minimax | `tests/_r06_live_diagnose.py`, `tests/_r06_observer_error.py`, `tests/_r06_observer_probe.py` | 5/1000 | **VERIFIED** |
| `c4800b4ad1cb49ae8174e2b335af6ce2` | minimax | `agent/qt_telemetry.py`, `agent/qt_telemetry_history.py`, `tests/test_qt_telemetry_history.py` | 168/1000 | **VERIFIED** |
| `d5dfc53367944a868ab0a3f786e90b3f` | minimax | `agent/qt_telemetry_widget.py`, `tests/test_qt_telemetry_widget.py` | 69/1000 | **VERIFIED** |
| `6dba753b912d430d8884291c5533daa5` | minimax | - | 0 | **ABORTED** - the label fix had already been made before this chunk began, so it had nothing to measure |

One verification failure occurred and was fixed within the same chunk: a
zero-byte `memory/_qt_chart_digest_probe.py` was left by a rejected
`write_to_file` and tripped the empty-patch check. The empty file was
removed and the same chunk verified. It was **not** a project file.

The **label fix** (an empty surface label, caught by the GUI acceptance)
was made *after* chunk `d5dfc533...` was verified, so it could not be
re-verified under that chunk. The empty chunk `6dba753b...` was
**aborted** rather than falsely claimed, and the fix was proved instead
by the **full Qt suite**, the **native GUI acceptance**
(`labels_empty: 0`), **Ruff** and **Pyright**.


## The verification

| check | command | result |
| --- | --- | --- |
| chart tests (system python) | `python -B -m unittest discover -s tests -p test_qt_chart.py` | **Ran 43 tests, OK (skipped=9)** |
| chart tests (venv, PySide6) | `.venv\Scripts\python.exe -B -m unittest discover -s tests -p test_qt_chart.py` | **Ran 43 tests, OK** |
| every Qt test (venv) | `.venv\Scripts\python.exe -B -m unittest discover -s tests -p "test_qt_*.py"` | **Ran 428 tests, OK** |
| telemetry tests (venv) | `.venv\Scripts\python.exe -B -m unittest discover -s tests -p "test_qt_telemetry*.py"` | **Ran 104 tests, OK** |
| **full offline suite** | `python -B -m unittest discover -s tests -q` | **Ran 2121 tests, 148 skipped, OK - ZERO failures** |
| **native GUI acceptance** | `.venv\Scripts\python.exe -B tests\qt_gui_acceptance.py` | **windows platform, is_offscreen False; 9/9 workspaces; 5 charts / 31 points; sustained 4.38 ms median, 5.12 ms max; 1440p 2560x1392; Segoe UI 9pt; 29 labels, 0 empty; large map 32.9 ms** |
| ruff (whole tree) | `python -m ruff check agent tests memory` | **All checks passed!** |
| pyright (changed files) | `python -m pyright agent\qt_chart.py agent\qt_chart_geometry.py agent\qt_telemetry.py agent\qt_telemetry_history.py agent\qt_telemetry_widget.py tests\test_qt_chart.py tests\test_qt_telemetry_history.py tests\test_qt_telemetry_widget.py` | **0 errors, 0 warnings** |
| whitespace | `git diff --check` | **clean** - only pre-existing LF/CRLF warnings on files this session did not touch |
| VS Code Problems | `python -B memory\vscode_problems_gate.py check` | **3 errors, 0 warnings - PASS, no new errors** |

`python -B memory/code_quality_gate.py --stage full` remains **BLOCKED**:
the pinned hash-locked `.venv` for the full dependency set is not
installed, and the `.venv` that exists deliberately holds only PySide6.

## What is still missing

1. **The remaining workspaces** - Recipes & Research, Logistics, Inventory
   and Blueprint Studio - still say that they are not implemented.
2. **The Electrical workspace still shows the production table.**
3. **The launcher's default is unchanged.** The Tkinter dashboard remains
   the default.
4. **The stale `_require_probe.py` editor buffer** is still open in VS
   Code. Closing that tab is a human action.
5. **The game-side FPS** was not measured, because a headless server
   prints no FPS. The game's **tick rate** was measured instead and it
   held at **60 UPS** before, during and after the dashboard.

**The live acceptance has since been authorised and performed.** See
`memory/QT_LIVE_ACCEPTANCE_2026-10-27.md` for the full live evidence,
and note that it also found and fixed the **live telemetry contract**,
which was the reason no observation ever became a chart point.

## The next milestone

The **status transport**: `autoengineer_view` and `autoengineer_status`
must move onto the registered mod command `/autoengineer-observe`, the
way `autoengineer_telemetry` already has. Until then the bridge reports
one failure per poll and the status frame never carries a value. It is
also the last achievement-affecting read path.

After that, the **Electrical workspace layout**, the **remaining
workspaces**, and the **launcher default** decision.



The surface-aware telemetry contract: carry the observed surface from the
outer frame into the validated telemetry model, reset the bounded history
when the surface changes, and prove it with a regression test. It belongs
in its own chunk, because it touches the telemetry contract that the
backend and the Tkinter path share.

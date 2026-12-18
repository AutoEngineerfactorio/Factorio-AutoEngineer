# Phases 3 and 4 checkpoint — dashboard integration, tests and documentation (2026-10-28)

## Phase 3 — the dashboard now shows the real thing

### `agent/qt_profile_bar.py` (new)

The strip between the header and the workspace. It carries the selected
profile, its game version, the **real** state of the game and the launch
and stop controls.

The button states follow the **verified** process state:

| state | Launch | Stop |
| --- | --- | --- |
| no profile | disabled | disabled |
| profile selected, game not running | enabled | disabled |
| game running, started by AutoEngineer | disabled | enabled |
| game running, started by the user | disabled | disabled |

Both actions need a confirmation, and the default confirmation answers
**no**, so a bar that was wired without one never starts or stops a game.

**The bug the tests found in my own code.** `reload()` created a **new**
session every time. That would have thrown away the owned process of a
running game, and the bar would then have reported a game it no longer
controlled — and the Stop button would have been wrongly disabled. The
session is now reused for the profile it belongs to and is only replaced
when the profile changes.

### `agent/qt_shell.py`

* the Settings page now builds the **real**
  `qt_settings_workspace.SettingsWorkspace` instead of the placeholder;
* the profile bar is added below the header, above the workspace stack;
* the profile bar's Settings button opens the Settings workspace.

All twelve existing workspaces are untouched: Overview, Recipes, Blueprint
Studio, Production, Research, Inventory, Electrical, Factory Map,
Logistics, Diagnostics, Saves and Settings.

### `agent/qt_desktop_entry.py`

The window opens with the **stored** width and height and honors the
stored "start maximized" preference. A broken settings file falls back to
the defaults instead of stopping the application from starting.

### The `.cmd`

`Launch AutoEngineer.cmd` was already correct and was **not** changed: it
starts the pinned `.venv` and runs `agent/qt_desktop_entry.py`. The `.venv`
**is present** (Python 3.12.10, PySide6 6.9.1), so the script works. The
old tkinter launcher was not switched off; the Qt shell is the entry
point, and the tkinter launcher remains for the isolated test host.

## Phase 4 — the evidence

| command | result |
| --- | --- |
| `python -B -m unittest discover -s tests -q` | **Ran 2697 tests, OK (skipped=97)** |
| `python -m ruff check agent tests memory` | **All checks passed!** |
| `python -m pyright` on the seven changed modules | **0 errors, 0 warnings, 0 informations** |
| `code_quality_gate.py --stage backend-build --upstream D:\AI\Factorio-AutoEngineer\FactorioMCP` | **CODE QUALITY GATE: PASS** — patch applies cleanly, build 0 warnings / 0 errors |
| `chunk_guard --verify` on all five chunks | **CHUNK VERIFIED** for each |

The test count grew from 2598 to 2697. The skip count fell from 254 to 97
because the pinned `.venv` provides PySide6 and lupa, so the Qt and the
Lua contract tests now actually run instead of being skipped.

### The chunks

| chunk | files / lines | outcome |
| --- | --- | --- |
| `3ce09095788d4beb848a41064fd12e7a` | 2 / 1323 | the profile manager |
| `bcf1f07e2cb34998a2d3ed3a9a65d047` | 2 / 612 | the game session |
| `eff357bebe8145058e1e6b3519acebc8` | 2 / 784 | the settings store |
| `b3e2a198163441b790137f88f31fcfeb` | 2 / 696 | the Qt Settings workspace |
| `b323d54a72a349c8bcf1b371b880420c` | 4 / 520 | the profile bar and the shell wiring |

## The changed files

### New

| file | what it is |
| --- | --- |
| `agent/factorio_profiles.py` | the universal profile manager |
| `agent/factorio_session.py` | the game session: launch, stop, restart, save |
| `agent/settings_store.py` | the persistent, validated, non-secret settings |
| `agent/qt_settings_workspace.py` | the Qt Settings screen |
| `agent/qt_profile_bar.py` | the profile selector and the game controls |
| `tests/test_factorio_profiles.py` | 44 tests |
| `tests/test_factorio_session.py` | 18 tests |
| `tests/test_settings_store.py` | 35 tests |
| `tests/test_qt_settings_workspace.py` | 21 tests |
| `tests/test_qt_profile_bar.py` | 14 tests |
| `tests/test_qt_launcher_integration.py` | 12 tests |
| `docs/UNIVERSAL_LAUNCHER_AND_SETTINGS.md` | the user documentation |

### Modified

| file | the change |
| --- | --- |
| `agent/qt_shell.py` | the real Settings workspace, the profile bar, the navigation |
| `agent/qt_desktop_entry.py` | the stored window size and the maximized preference |

`agent/qt_settings.py`, the placeholder, is **left in place** but is no
longer used by the shell. It should be removed once no other importer
needs it.

## The four bugs my own tests found

Every one of them was fixed, not hidden.

1. **The profile manager refused a usable installation.** It required the
   game version to be readable, so a user could never create a profile
   for an installation whose version the file resource does not expose.
   `usable` and `valid` are now separate facts.
2. **The secret check refused a token limit.** The marker `"token"` was
   matched as a substring, so `llm_context_tokens` and
   `llm_max_output_tokens` were treated as credentials — and the whole
   Settings screen then refused to save **anything**. The check now
   matches whole words, with an explicit allowance list.
3. **The Settings workspace wrote to the wrong file.** `reload()` called
   `effective_settings()` without a path, so the screen silently switched
   to the default settings file. The workspace now keeps its own path.
4. **The profile bar replaced its session on every reload**, which would
   have lost the owned process of a running game.

## The limitations — read this before trusting the screens

* **No live acceptance was run.** No Factorio was started, no save was
  touched, no observation was made. The evidence is offline: unit tests
  with a substituted process, the offscreen Qt interface and the isolated
  backend build. A real launch, a real save and a real observation still
  need a separately authorised live step.
* The **UPS thresholds** are stored as settings but the guard still uses
  the hardcoded constants in `agent/performance_governor.py`
  (`DEGRADE_UPS = 58.0`, `RECOVER_UPS = 59.5`, `CRITICAL_UPS = 52.0`).
  Making them configurable is a safety-sensitive change and needs its own
  guarded chunk.
* The **observation intervals, the cache limits and the history
  retention** are stored but not yet read by the observer services.
* The **model endpoint** is stored, but `autoengineer_config.get_settings()`
  still reads its own `config.local.json`. The two have to be connected.
* The **per-profile `config.ini`** is not written. The profile owns the
  folder, but the file itself is a game-side decision that needs its own
  verification.
* **Fully Autonomous stays locked.** The Settings show the real
  permission mode and cannot unlock it.
* The **full quality gate** (`--stage full`) was not run; the `quick`
  and `backend-build` stages were. The `.venv` is present, so the `full`
  stage can now run and should be added to the next pass.
* A **Windows shortcut** was not created. Creating one writes outside the
  project, which needs a separate authorisation.
* `agent/qt_settings.py`, the placeholder, is now unused and should be
  removed.

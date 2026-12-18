# Phase 2 checkpoint — persistent Settings store and the Qt Settings workspace (2026-10-28)

## What replaced the placeholder

`agent/qt_settings.py` held one preference (`start_maximized`) and four
honest "not connected" labels. The Settings screen is now a real
workspace with seven sections, every control wired to a real service.

## `agent/settings_store.py` — the single place the settings live

A field is described once, and both the store and the screen are built
from that description, so the two cannot drift apart.

| section | fields |
| --- | --- |
| General | start maximized, default workspace, window size, theme, scale |
| Factorio and Profiles | default profile, extra installation, launch/stop confirmation |
| AI Models | provider, endpoint, model, context tokens, output tokens, timeout, parallelism |
| AI Helper and Blueprints | production units, spacing, columns, machine limit, library root, catalog requirement, research restriction |
| Performance and Telemetry | UPS target and the three thresholds, observation intervals and budget, cache limits, history retention, catalog pacing, CPU and memory limits |
| Safety | read-only helper, action approval, emergency stop, supervisor timeout |
| Diagnostics | the live state, not a setting |

Every field has a type, bounds and a **description**. The test
`test_every_field_has_a_description` enforces that, and it found five
undocumented fields when it was written.

### The rules the store enforces

* **No secret is ever stored.** A setting whose name looks like a
  credential is refused on the way in and ignored on the way out. The
  credential's *presence* is reported by `credential_status()`; its value
  is never read, printed or written.
* **Every value is validated** on the way in and on the way out. An
  invalid value in the file does not crash the application: the problem
  is collected and the default is used.
* **Every write is atomic** — a temporary file in the same directory,
  then a rename.
* **A rejected change leaves the file untouched.**
* **The environment wins** over the file, because that is how the
  launcher already configures the backend and the model. An invalid
  environment value is reported with the **name of the variable** so the
  user knows what to fix.

### The bug the tests found in my own secret check

The first secret check matched the marker `"token"` as a **substring**, so
`llm_context_tokens` and `llm_max_output_tokens` were refused as
credentials. The whole Settings screen then failed to save anything. The
check now matches whole words, with an explicit allowance list, and
`test_a_token_limit_is_not_a_credential` locks the behaviour in.

## `agent/qt_settings_workspace.py` — the Settings screen

* The seven sections are tabs; each field gets a row with its
  description as the help text.
* The right widget is built per type: a check box, a combo box, a spin
  box or a line edit.
* The **Profiles** card drives the real `ProfileManager`: it lists every
  profile with its game version, its enabled mod count and its problems,
  and offers Select, Rename, Duplicate and Delete. Delete asks for
  confirmation and only then calls `delete(..., confirm=True)`.
* The **Diagnostics** card reports the **real** state: whether the
  compiled backend DLL exists, the configured model endpoint, whether the
  RCON credential is present, and the real permission mode from
  `mode_policy`. It never offers Fully Autonomous.
* Saving validates every value first, then writes through the store. A
  rejected value leaves the file untouched and is reported in the
  feedback line.
* A control whose backend is missing is **disabled with a reason**, in
  the style the approved dashboard already uses.

### The bug the tests found in my own workspace

`reload()` called `effective_settings()` **without a path**, so the
screen silently switched to the default settings file and every save went
to the wrong place. The workspace now keeps `self.settings_path` and uses
it for both the reload and the save.

`QVBoxLayout` has no `clear()` in PySide6, so `clear_layout()` removes
the children one by one.

## Evidence

| command | result |
| --- | --- |
| `python -B -m unittest tests.test_settings_store` | **Ran 35 tests, OK** |
| `python -B -m unittest tests.test_qt_settings_workspace` | **Ran 21 tests, OK** |
| `python -B -m unittest discover -s tests -q` | **Ran 2671 tests, OK (skipped=97)** |
| `python -m ruff check` on the eight new files | **All checks passed!** |
| `python -m pyright` on the four new modules | **0 errors, 0 warnings, 0 informations** |
| `chunk_guard --verify eff357be…` (settings store) | **CHUNK VERIFIED** — changed=2/5, lines=784/2000 |
| `chunk_guard --verify b3e2a198…` (Qt workspace) | **CHUNK VERIFIED** — changed=2/5, lines=696/2000 |

The skip count fell from 254 to 97 because the pinned `.venv` provides
PySide6 and lupa, so the Qt and the Lua contract tests now actually run.

## Changed files

* `agent/settings_store.py` — **new**
* `agent/qt_settings_workspace.py` — **new**
* `tests/test_settings_store.py` — **new**
* `tests/test_qt_settings_workspace.py` — **new**

`agent/qt_settings.py` was **not** changed in this phase; the shell still
imports `SettingsWorkspace` from it, and wiring the new workspace into
the shell is Phase 3.

## Still open

* **Phase 3** — the new workspace is not yet the one the shell shows.
  The shell still builds the placeholder `qt_settings.SettingsWorkspace`.
* The UPS thresholds are still **hardcoded constants** in
  `agent/performance_governor.py` (`DEGRADE_UPS = 58.0`,
  `RECOVER_UPS = 59.5`, `CRITICAL_UPS = 52.0`). The store carries them as
  settings, but the guard does not read them yet. That is a
  safety-sensitive change and needs its own guarded chunk.
* The observation intervals and the cache limits are stored but not yet
  read by the observer services.
* The model endpoint is stored, but `autoengineer_config.get_settings()`
  still reads its own `config.local.json`. The two have to be connected.
* The Settings screen does not yet start or stop the game; that belongs
  with the Phase 3 integration, where the launch controls have to reflect
  the verified process state.

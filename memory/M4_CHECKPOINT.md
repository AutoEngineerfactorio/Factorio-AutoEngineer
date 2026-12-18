# M4 checkpoint — the Settings reach the runtime services (2026-10-28)

**M4 is not declared complete.** The offline phases are done and
verified; the live acceptance is still blocked on one prerequisite that
the preflight names exactly.

## The state of the phases

| phase | state |
| --- | --- |
| 0 — inspect and baseline | **done** |
| 1 — Settings to the real services | **done** (model, telemetry, cache budget, UPS) |
| 2 — universal profile integration | **done** (config.ini, fingerprint refresh, cache invalidation, isolation) |
| 3 — Qt Settings workflows | **done** (Apply, Discard, Restore Defaults, restart hint, unsaved protection) |
| 4 — full offline verification | **done** |
| 5 — live acceptance preflight | **written and run**; the live run itself is **not authorised** |

## What was wrong before this increment

The M2 checkpoint listed the settings that were stored but never read.
The deeper problem was that four modules read the model endpoint at
**import time**:

```python
API = get_settings()["llm_api_url"]
```

The value was frozen when the module was first imported, so **no**
Settings change could ever reach a running request. The three hardcoded
timeouts had the same problem.

## What the increment changed

### `agent/runtime_settings.py` (new)

One place where a stored setting becomes a runtime value. Every value is
clamped to its safe range, so a wrong setting can never make a service
unbounded. A remote model endpoint, an endpoint with credentials, a
query or a fragment is refused; the safe default is used and the reason
is reported. No credential is ever read, returned or logged.

### `agent/autoengineer_config.py`

`get_settings()` overlays the Settings screen onto `config.local.json`,
so **every** service that reads its configuration through that one
function picks up the change.

### The live endpoint

`agent/ai_movement.py`, `agent/live_planner.py`,
`agent/supervised_agent.py` and `agent/main.py` now read the endpoint at
the moment of the call.

### The telemetry services

The observation interval, the per-minute request budget and the
concurrency limit reach `ObservationBridge` and `ObservationService`. The
budget is the rounds per minute times the requests per round, because the
coordinator counts per minute while the Settings describe one round.

### The UPS thresholds

`agent/performance_governor.py` gained `UPSThresholds`. An unordered set,
a recover level above the target, a target below 30, a band narrower than
0.5 and a non-finite value are all **refused**, and the protective
defaults are used instead. The three thresholds became floats so the
store's defaults carry the guard's exact values (58.0 / 59.5 / 52.0) —
a default installation behaves exactly as it did before.

### The profiles

`agent/factorio_profiles.py` gained the per-profile `config.ini`, the
mod refresh, the fingerprint and the cache invalidation. Switching a
profile invalidates the caches of the profile that is being left, so a
stale observation can never be carried into another profile.

### The Settings screen

`agent/qt_settings_workspace.py` gained Apply, Discard changes, Restore
Defaults, the restart-required hint and the unsaved-changes state.

## The security regression I nearly shipped

The first version of the overlay **replaced** the base configuration's
model endpoint with the Settings' endpoint *before* validating it. That
masked an invalid base configuration, and the two existing security tests
failed:

* `test_url_credentials_are_rejected_without_echo`
* `test_nonlocal_endpoints_rejected`

The fix is the **order**: the base is validated first, then the overlay
is applied, then the result is validated again. The base validation is
what makes an invalid base always refused.
`OverlaySecurityTests` in `tests/test_model_settings_propagation.py`
locks the behaviour in.

## The defects the tests found in my own code

Every one was fixed, not hidden.

1. The overlay masked an invalid base configuration (above).
2. The flow of the Settings did not scale — no, the earlier finding: the
   **flow did not scale with the machine count** and the **power figure
   was always `0.0`**, both from the R07 spatial layout work.
3. The Settings screen wrote the float threshold `59.5` back as `59`,
   because `write()` truncated with `int(value)`. Every fresh screen
   therefore reported one unsaved change.
4. The `QDoubleSpinBox` had a step of one, which snapped a half value
   down.
5. `llm_endpoint` was a plain text field, so a remote endpoint could be
   **stored**. It is now a `url` field with the loopback rule.

## The evidence

| command | result |
| --- | --- |
| `python -B -m unittest discover -s tests -q` | **Ran 2814 tests, OK (skipped=97)** — was 2697 at the start of M4 |
| `python -m ruff check agent tests memory` | **All checks passed!** |
| `python -m pyright` on the fourteen changed modules | **0 errors, 0 warnings, 0 informations** |
| `git diff --check` | clean |
| `code_quality_gate.py --stage backend-build --upstream …\FactorioMCP` | **CODE QUALITY GATE: PASS** — 0 warnings, 0 errors |
| `code_quality_gate.py --stage full` | **CODE QUALITY GATE: PASS** — the stage that was previously BLOCKED on the missing `.venv` now runs and passes |
| `chunk_guard --verify` on every chunk | **CHUNK VERIFIED** for each |

New tests: 27 runtime-settings, 16 governor-threshold, 18 model
propagation, 17 telemetry propagation, 19 profile Phase 2, 5 session
config, 12 Settings workflow.

## The live acceptance preflight

`tests/live_m4_acceptance_preflight.py` checks everything that can be
checked **before** a game process starts. It never launches Factorio and
never touches a save.

The run on this machine:

```
PASS  installation D:\AI\Factorio-Isolated-2.1.23\Factorio_2.1.22: version=2.1.23 supported=True
PASS  installation C:\Program Files (x86)\Steam\steamapps\common\Factorio: version=2.1.23 supported=True
PASS  a usable installation was found: 2 installation(s) are ready to use
PASS  the profile root is ready: …\.local\factorio-profiles holds 0 profile(s)
FAIL  a profile exists: no profile has been created yet; create one in Settings before the live acceptance
PASS  no Factorio instance is running: no Factorio process was found
PASS  the settings have no problem: none
PASS  the UPS target is 60: 60
PASS  the AI Helper stays read-only: True
PASS  the permission mode is not fully autonomous: helper
```

**9 checks passed, 1 failed.** The one failure is the real prerequisite:
**no profile has been created yet.** Two Factorio 2.1.23 installations are
present and usable, no game is running, the settings are sound, the UPS
target is 60, the AI Helper is read-only and the permission mode is
`helper`.

## The exact requirements for the live acceptance

1. **Create a profile** in Settings for one of the two detected
   installations. Nothing else is missing.
2. **Authorisation** to start Factorio and to write to a disposable save.
   The preflight never does either.
3. The disposable save must be a **copy**: the profile's own `saves`
   directory, never the user's own Factorio profile.
4. After the run: confirm the game's UPS, confirm the dashboard shows
   the observed state, confirm the save was written **into the
   profile's** directory, and confirm the game was stopped by
   AutoEngineer (owned) rather than left running.

## The changed files

### New

* `agent/runtime_settings.py` — the bridge from the settings to the
  services.
* `tests/test_runtime_settings.py` — 27 tests.
* `tests/test_performance_governor_settings.py` — 16 tests.
* `tests/test_model_settings_propagation.py` — 18 tests.
* `tests/test_telemetry_settings_propagation.py` — 17 tests.
* `tests/live_m4_acceptance_preflight.py` — the preflight.

### Modified

* `agent/autoengineer_config.py` — the overlay and the validation order.
* `agent/performance_governor.py` — the configurable thresholds.
* `agent/settings_store.py` — the `url` field kind, the float thresholds,
  `needs_restart()`.
* `agent/qt_settings_workspace.py` — the workflows, the float spin box, the
  `url` field.
* `agent/factorio_profiles.py` — the config.ini, the mod refresh, the
  fingerprint, the cache invalidation, the switch isolation, the
  installation discovery filter.
* `agent/factorio_session.py` — the profile's own `config.ini` on launch.
* `agent/ups_inference.py`, `agent/qt_observation_bridge.py`,
  `agent/observation_service.py` — the configured guard, interval and
  budget.
* `agent/ai_movement.py`, `agent/live_planner.py`,
  `agent/supervised_agent.py`, `agent/main.py` — the live endpoint and
  timeout.
* `tests/test_qt_observation_bridge.py` — two tests pin the interval.
* `tests/test_factorio_profiles.py`, `tests/test_factorio_session.py`,
  `tests/test_qt_settings_workspace.py`,
  `tests/test_model_settings_propagation.py` — the new coverage.

## What is still open

* **`agent/qt_settings.py` was removed.** It had **zero** importers — the
  shell uses `qt_settings_workspace` and the desktop entry uses
  `settings_store` — and the mission forbids a second, conflicting
  settings system. The file was backed up first, removed, and the full
  suite was re-run: **2814 tests still pass**, which proves it was dead
  code. The backup is in `memory/_qt_settings_backup.py`.
* The **model connection test** and the **safe reconfiguration of a
  running model** are not implemented. The Settings report the configured
  endpoint; they do not yet test the connection, and they do not yet
  restart a running model.
* The **model provider** is a label: every supported provider speaks the
  same OpenAI-compatible API, so no separate client exists.
* The **cache limits** and the **history retention** are read by
  `runtime_settings` but are not yet consumed by the chunk cache and the
  telemetry history themselves.
* The **CPU and memory limits** are stored but not applied to the model
  process.
* The **Windows shortcut** was not created; it writes outside the project.
* The **default launcher was not switched**. The tkinter launcher is
  untouched and the Qt application is reached through
  `Launch AutoEngineer.cmd`, exactly as before.
* The **game launch** has never been exercised against a real Factorio.
  Every game-side test used a substituted process.

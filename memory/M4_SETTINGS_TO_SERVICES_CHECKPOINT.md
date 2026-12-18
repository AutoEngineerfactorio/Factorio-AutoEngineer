# M4 checkpoint — Settings connected to the runtime services (2026-10-28)

## What this increment achieved

The M2 checkpoint listed the settings that were **stored but not read**.
This increment connects them to the services that use them, and it fixes
the defect that made them unreachable in the first place.

## The defect that made every model setting unreachable

Four modules read the model endpoint at **import time**:

```python
API = get_settings()["llm_api_url"]     # agent/ai_movement.py
API = get_settings()["llm_api_url"]     # agent/live_planner.py
API = get_settings()["llm_api_url"]     # agent/supervised_agent.py
API = get_settings()["llm_api_url"]     # agent/main.py
```

The value was frozen when the module was first imported, so a change made
in the Settings screen could **never** reach a running request. The three
hardcoded timeouts (`timeout=120`, `timeout=180`, `timeout=120`) had the
same problem.

All four are now **functions** (`api_base()`) and all the timeouts come
from the configuration. The regression test
`test_the_inference_services_read_the_endpoint_at_call_time` writes two
different endpoints and proves that the second one is used.

## `agent/runtime_settings.py` — the bridge

One place where a stored setting becomes a runtime value.

* `model_runtime()` — provider, endpoint, model, context and output
  tokens, timeout, parallelism. A **remote** endpoint, an endpoint with
  credentials, a query or a fragment is refused; the safe default is used
  and the reason is reported.
* `telemetry_runtime()` — the observation intervals, the request budget,
  the cache limits and the history retention.
* `requests_per_minute_budget()` — the coordinator counts requests per
  **minute** while the Settings describe the requests of **one round** and
  how often a round happens, so the budget is the rounds per minute times
  the requests per round, with a floor of one and a ceiling of 600.
* `max_in_flight_limit()` — never more than the request budget.
* Every value is **clamped** to its safe range, so a wrong setting can
  never make a service unbounded.

No credential is ever read, returned or logged. The credential's
*presence* is reported; the value stays in the environment.

## `agent/autoengineer_config.py` — the overlay

`get_settings()` now overlays the Settings screen onto the base
`config.local.json`, so **every** service that reads its configuration
through that one function picks up the change. The overlay is applied to
the model endpoint and the model name only, which are the values the
Settings own.

### The security property, and the regression I nearly broke

The order of the steps is a security property:

1. the **base** configuration is validated first;
2. the overlay is applied;
3. the result is validated again.

The first validation is what makes an invalid base configuration always
refused. Without it, the overlay would have **replaced** the offending
value with a valid one and the error would have disappeared.

That is exactly what happened in my first version: the two existing
security tests `test_url_credentials_are_rejected_without_echo` and
`test_nonlocal_endpoints_rejected` failed, because a credential-bearing
URL in the base file was masked by the overlay. The fix restores the
order, and `OverlaySecurityTests` in
`tests/test_model_settings_propagation.py` locks the behaviour in:
a credential in the base URL is still refused, a remote base endpoint is
still refused, and a valid base endpoint **is** replaced by the Settings.

## `agent/performance_governor.py` — the UPS thresholds

The thresholds were hardcoded constants. They are now configurable, with
the protection kept:

* `UPSThresholds.validated()` refuses an unordered set, a recover level
  above the target, a target below 30, a band narrower than 0.5 and a
  non-finite value. A refused configuration yields the **protective
  defaults**, so a wrong setting can never disable the protection.
* The three thresholds became **floats** so the store's defaults carry the
  guard's exact values (58.0 / 59.5 / 52.0). A default installation
  therefore behaves exactly as it did before.
* `guard_from_settings()` builds the guard from the store, and both
  construction sites use it: `agent/ups_inference.py` and
  `agent/qt_observation_bridge.py`.

## The observation services

* `agent/qt_observation_bridge.py` — the poll interval now comes from the
  Settings when the caller does not pass one, and the guard uses the
  configured thresholds.
* `agent/observation_service.py` — the coordinator is built with the
  configured per-minute budget and the concurrency limit.

Two existing bridge tests asserted the *old* default interval of two
seconds. They now pin the interval explicitly, so they check the
**behaviour** (a conservative interval after a transport failure; an
inventory poll slower than the telemetry poll) rather than the default.

## The evidence

| command | result |
| --- | --- |
| `python -B -m unittest discover -s tests -q` | **Ran 2778 tests, OK (skipped=97)** — was 2697 |
| `python -m ruff check agent tests memory` | **All checks passed!** |
| `python -m pyright` on the twelve changed modules | **0 errors, 0 warnings, 0 informations** |
| `chunk_guard --verify` on all four chunks | **CHUNK VERIFIED** for each |

New tests: 27 runtime-settings, 16 governor-threshold, 18 model
propagation, 17 telemetry propagation. Every one writes a **real**
settings file and then reads the value **from the service**.

### The chunks

| chunk | files / lines | outcome |
| --- | --- | --- |
| `82da4c461edb43b296a6ef54a7926898` | 2 / 292 | the configurable UPS thresholds |
| `5d6938a374554b9db8be15dc3384be6c` | 3 / 627 | the runtime bridge and the configuration overlay |
| `62499974593942629c024f2bbe29521a` | 2 / 421 | the propagation regression tests |

## Changed files

### New

* `agent/runtime_settings.py` — the bridge between the settings and the
  services.
* `tests/test_runtime_settings.py` — 27 tests.
* `tests/test_performance_governor_settings.py` — 16 tests.
* `tests/test_model_settings_propagation.py` — 18 tests.
* `tests/test_telemetry_settings_propagation.py` — 17 tests.

### Modified

* `agent/autoengineer_config.py` — the overlay and the validation order.
* `agent/performance_governor.py` — the configurable thresholds.
* `agent/settings_store.py` — the thresholds became floats; the Qt screen
  builds a double spin box for a float field.
* `agent/qt_settings_workspace.py` — the float spin box.
* `agent/ups_inference.py`, `agent/qt_observation_bridge.py`,
  `agent/observation_service.py` — the configured guard, interval and
  budget.
* `agent/ai_movement.py`, `agent/live_planner.py`,
  `agent/supervised_agent.py`, `agent/main.py` — the live endpoint and the
  live timeout.
* `tests/test_qt_observation_bridge.py` — two tests now pin the interval.

## What is still open

* **Phase 2** — the per-profile `config.ini` is still not written, the
  mod fingerprint is not refreshed on a mod change, and the recipe,
  machine, research and blueprint caches are not invalidated when the
  profile changes.
* **Phase 3** — the Settings screen has no Apply / Cancel / Restore
  Defaults, no restart-required indicator and no unsaved-changes
  protection. `agent/qt_settings.py` is still in place.
* **Phase 4** — the full verification and the backend build have not been
  re-run since the last change; the `full` stage of the quality gate has
  still not been run.
* **Phase 5** — the live acceptance preflight has not been written.
* The **model connection test** and the **safe reconfiguration of a
  running model** are not implemented. The Settings screen reports the
  configured endpoint, but it does not yet *test* the connection.
* The **model provider** is recorded, but every supported provider speaks
  the same OpenAI-compatible API, so the provider is a label rather than a
  different client.
* The **cache limits** and the **history retention** are read by
  `runtime_settings` but are not yet consumed by the cache and the
  history service themselves.
* The **`max_ai_cpu_percent`** and **`max_ai_memory_mb`** limits are
  stored but not applied to the model process.

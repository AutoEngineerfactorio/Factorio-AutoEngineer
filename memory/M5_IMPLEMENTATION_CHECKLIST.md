# M5 implementation checklist (Phase 0 baseline, 2026-10-28)

Baseline: **2814 tests OK (97 skipped)**, Ruff clean, Pyright clean,
`code_quality_gate --stage full` PASS, backend build PASS.

## Working — already implemented and verified

| area | evidence |
| --- | --- |
| the model endpoint reaches the inference services at call time | `test_the_inference_services_read_the_endpoint_at_call_time` |
| the observation interval reaches the bridge | `test_the_interval_reaches_the_bridge` |
| the request budget and the concurrency limit reach the coordinator | `test_the_budget_reaches_the_coordinator` |
| the UPS thresholds reach the guard, with protective validation | `test_performance_governor_settings.py` (16) |
| the catalog pager invalidates on a **content** fingerprint change | `qt_catalog_pages.py` `_remember` |
| the telemetry history is bounded, resets honestly on a tick reset, and isolates by surface | `test_qt_telemetry_history.py` (30) |
| the chunk cache is bounded and surface-scoped | `dashboard_chunk_cache.py` |
| the per-profile `config.ini`, the mod refresh, the fingerprint and the cache invalidation | `test_factorio_profiles.py` (63) |
| the Settings workflows (Apply / Discard / Restore Defaults / restart hint) | `test_qt_settings_workspace.py` (33) |
| the profile bar shows the verified process state and owns the session across refreshes | `test_qt_profile_bar.py` (14) |
| the base configuration is always validated before the overlay | `OverlaySecurityTests` |

## Partially implemented — the setting exists, the consumer does not use it

| setting | current state | the gap |
| --- | --- | --- |
| `cache_max_entries` | `runtime_settings.cache_limits()` returns it | the chunk cache, the catalog pager and the observation coordinator still use their **hardcoded** defaults |
| `cache_ttl_seconds` | same | same |
| `history_retention_samples` | `runtime_settings.history_retention()` returns it | `TelemetryHistory` uses `DEFAULT_MAXIMUM_POINTS = 240` |
| `llm_max_output_tokens` | stored | `live_planner` and `ai_movement` send a hardcoded `max_tokens` |
| `llm_context_tokens` | stored | nothing consumes it; the request payload does not carry it |
| `llm_max_parallel_requests` | stored | `ups_inference._model_lock` serialises **all** inference unconditionally |
| `max_ai_cpu_percent` | stored | nothing consumes it; it cannot be enforced from Python |
| `max_ai_memory_mb` | stored | nothing consumes it; it cannot be enforced from Python |
| `observation_page_interval_seconds` | `runtime_settings` returns it | the bridge's catalog walk interval is a fixed `1.5` second poll |
| `catalog_capture_page_seconds` | stored | the catalog auto-walk does not pause between the pages |
| `blueprint_library_root` | stored | the library root is the module constant `LIBRARY_HOME` |
| `default_profile` | stored | the profile manager's own `selected.json` decides, the setting is not consulted |
| `factorio_install_root` | stored | the extra installation root is not used by the discovery |

## Missing — no implementation at all

| feature | note |
| --- | --- |
| model endpoint **connection test** | the Settings report the configured endpoint; nothing tests it |
| **model discovery** | the available models of an endpoint are never listed |
| **tool-calling capability check** | nothing verifies that a model can call tools |
| **readiness status** | there is no "endpoint reachable / model discovered / inference successful / tool calling verified / compatible" status |
| **safe model reconfiguration** | changing the endpoint while a model runs is not coordinated |
| the connection status in the **Settings screen** | the Diagnostics card shows the configured endpoint, not a tested one |
| **profile change guard** while a session is active | a profile can be switched while its game runs |
| a **cache key that includes the profile and the mod fingerprint** | the catalog pager keys on the content fingerprint only |
| a **shared observation stream** | the bridge polls; there is no second poller, but the guard is not centralised either |
| **CPU / memory** enforcement | cannot be enforced from Python; it must be reported as advisory |

## The rule that shapes the implementation

A control without an implemented consumer must be **visibly disabled and
must say why**. The Settings screen therefore needs a registry that maps
each field to the service that consumes it, so a field with no consumer
is disabled instead of silently doing nothing.

## The order

1. **Phase 1** — the cache: the limits, the profile-aware key and the
   invalidation.
2. **Phase 2** — the telemetry history.
3. **Phase 3** — the workers and the concurrency.
4. **Phase 4** — the model diagnostics.
5. **Phase 5** — the launcher and the Settings hardening.
6. **Phase 6** — the reliability.
7. **Phase 7** — the tests and the gate.

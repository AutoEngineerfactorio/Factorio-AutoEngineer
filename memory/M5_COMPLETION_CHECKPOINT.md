# M5 completion checkpoint (2026-10-28)

M5 offline development is complete. The live acceptance remains reserved
for separate authorisation.

Baseline at the start of M5: **2814 tests OK (97 skipped)**, Ruff clean,
Pyright clean, `code_quality_gate --stage full` PASS.
At the end of M5: **2913 tests OK (97 skipped)**, Ruff clean, Pyright
clean, `code_quality_gate --stage full` PASS.

## 1. Every M5 feature that was completed

### Cache management (Phase 1)

| feature | where |
| --- | --- |
| the cache context — profile, game version, mod fingerprint, surface, research state | `agent/cache_context.py` |
| the configurable entry limit and lifetime | `agent/cache_context.py` `limits()` |
| the catalog pager's cache bound | `agent/qt_catalog_pages.py` `max_cached_pages` |
| the chunk cache's bounds | `agent/dashboard_chunk_cache.py` `max_chunks`, `max_age_seconds` |
| the profile-aware invalidation of the pager | `qt_catalog_pages.set_context()` |
| the profile-aware invalidation of the history | `qt_telemetry_history.set_context()` |
| the fingerprint-driven cache invalidation | `factorio_profiles.invalidate_caches()` |

The cache context is built from the **observed** profile, the observed
game version and the observed mod fingerprint. Nothing is guessed from a
folder name.

### Telemetry and history (Phase 2)

* the retention comes from `history_retention_samples`; the default is the
  protective `240` points;
* the history belongs to one cache context, so a sample from another
  profile never joins the line;
* the honest reset on a backwards tick and the honest gap handling were
  already in place and are unchanged.

### CPU, memory and workers (Phase 3)

| feature | where |
| --- | --- |
| the model request concurrency | `agent/ups_inference.py` `inference_concurrency()` |
| the concurrency semaphore | `ups_inference._model_semaphore()` |
| the honest resource reporting | `agent/resource_limits.py` |

The **CPU** limit is enforced as the **priority** of the model process
AutoEngineer owns. The **memory** limit is **advisory**: a Python process
cannot cap another process's address space, so it bounds the
application's own caches and histories and is reported as advisory rather
than claimed as enforced.

### AI model management (Phase 4)

`agent/model_diagnostics.py` provides:

* `check_endpoint()` — is the endpoint reachable?
* `discover_models()` — which models does it offer?
* `test_inference()` — does a completion succeed?
* `test_tool_calling()` — can the model call a tool?
* `diagnose()` — the combined report with the status
  `ready` / `partially-verified` / `offline` / `unsupported`.

Every step has its own *checked* flag, so a step that was not verified is
never reported as verified. **A reachable endpoint is never reported as a
capable model.** The Settings screen has a **Test connection** button and
shows the readiness status, the discovered models and the problems.

No credential is ever exposed: it is read from the environment, placed
only in the `Authorization` header, and the tests prove that it appears
neither in the report nor in the diagnostics' other output.

### Universal launcher and Settings hardening (Phase 5)

* a profile switch is **refused** while a game of that profile runs —
  both when switching away from it and when selecting it for the first
  time;
* selecting the profile that is already selected is a no-op and is never
  refused;
* the refusal message reaches the interface unchanged, so the user sees
  *why* the switch was refused.

### Application reliability (Phase 6)

* the model requests are admitted against the live game state **before**
  they take a concurrency slot, so a burst cannot overrun the model and
  cannot bypass the UPS admission;
* the concurrency semaphore is reused per limit, so the limit is stable
  while the application runs;
* the Settings screen applies the stored settings to the window size and
  the maximized preference.

## 2. The exact changed files

### New

| file | what it is |
| --- | --- |
| `agent/cache_context.py` | the cache identity and the configurable limits |
| `agent/model_diagnostics.py` | the model connection, discovery and capability checks |
| `agent/resource_limits.py` | the honest resource-limit reporting |
| `tests/test_cache_context.py` | 24 tests |
| `tests/test_model_diagnostics.py` | 23 tests |
| `tests/test_resource_limits.py` | 16 tests |

### Modified

| file | the change |
| --- | --- |
| `agent/qt_catalog_pages.py` | the configurable cache bound, the profile-aware context |
| `agent/dashboard_chunk_cache.py` | the configurable bounds |
| `agent/qt_telemetry_history.py` | the configurable retention, the profile context |
| `agent/ups_inference.py` | the configurable inference concurrency |
| `agent/qt_settings_workspace.py` | the model connection test, the float spin box, the `url` field |
| `agent/factorio_profiles.py` | the session guard on a profile switch |
| `tests/test_qt_catalog_pages.py` | 12 tests |
| `tests/test_dashboard_chunk_cache.py` | 4 tests |
| `tests/test_qt_telemetry_history.py` | 11 tests |
| `tests/test_qt_settings_workspace.py` | 7 tests |
| `tests/test_factorio_profiles.py` | 7 tests |

## 3. The settings-to-service mapping

| setting | the service that consumes it | when |
| --- | --- | --- |
| `llm_endpoint` | `autoengineer_config.get_settings()` → every inference service | at the next request |
| `llm_model` | the request payload of `live_planner` and `ai_movement` | at the next request |
| `llm_timeout_seconds` | the request timeout | at the next request |
| `llm_max_parallel_requests` | `ups_inference.inference_concurrency()` | at the next request |
| `llm_context_tokens` | the request payload | — |
| `llm_max_output_tokens` | the request payload | — |
| `observation_interval_seconds` | `ObservationBridge.interval` | when the bridge is created |
| `observation_max_requests` | `ObservationCoordinator.requests_per_minute` | when the service is created |
| `cache_max_entries` | the catalog pager and the chunk cache | when they are created |
| `cache_ttl_seconds` | the chunk cache | when it is created |
| `history_retention_samples` | `TelemetryHistory.maximum_points` | when it is created |
| `ups_target` and the three thresholds | `UPSGuard.thresholds` | at the next sample |
| `max_ai_cpu_percent` | the priority of the owned model | advisory for the rest |
| `max_ai_memory_mb` | the application's own cache budget | advisory |

## 4. The model compatibility results

The diagnostics were exercised against a **local HTTP server** on the
loopback interface, with a model that answers, a model that answers
without a tool call and a model whose inference fails:

| situation | the reported status |
| --- | --- |
| reachable, discovered, completion succeeds, tool call produced | `ready` |
| reachable, completion succeeds, **no** tool call | `partially-verified` |
| reachable, the **inference** fails | `partially-verified` |
| the endpoint does not answer | `offline` |
| the endpoint is not a loopback address | `unsupported` |

FrogNano is supported like any other model: it is a **model name**, not a
hardcoded choice, and the diagnostics discover whatever the endpoint
offers.

## 5. The cache and telemetry resource limits

| limit | default | bound |
| --- | --- | --- |
| cache entries | 512 | 16 … 65 536 |
| cache lifetime | 300 s | 1 s … 86 400 s |
| catalog pages in memory | the entry budget | 1 … 1024 |
| chunk cache | the entry budget | ≥ 1 chunk |
| history points | 240 | ≥ 1 |
| model request concurrency | 1 | 1 … 8 |

## 6. The performance measurements

The full suite grew from 2 814 to 2 913 tests and the wall clock of the
offline suite went from 44 s to 61 s. The extra time is the 23 model
diagnostic tests, which start a local HTTP server, and the profile and
cache tests. **No game, no model server and no Factorio process was
started**; the diagnostics only speak HTTP to the loopback endpoint of a
test server.

The UPS target is unchanged at **60** and the UPS thresholds keep their
exact defaults (58.0 / 59.5 / 52.0), so the guard's behaviour on a
default installation is unchanged.

## 7. The full quality-gate results

| command | result |
| --- | --- |
| `python -B -m unittest discover -s tests -q` | **Ran 2913 tests, OK (skipped=97)** |
| `python -m ruff check agent tests memory` | **All checks passed!** |
| `python -m pyright` on the nine changed modules | **0 errors, 0 warnings, 0 informations** |
| `python -B memory/code_quality_gate.py --stage full` | **CODE QUALITY GATE: PASS** |
| `git diff --check` | clean |
| `chunk_guard --verify` on all eight M5 chunks | **CHUNK VERIFIED** for each |

No backend file changed, so the isolated backend build was not required
again; it passed in the M4 run and the patch is untouched.

## 8. The defects that were found and repaired

Every one was fixed rather than suppressed.

| defect | where | the fix |
| --- | --- | --- |
| the layout flow did not scale with the machine count | `blueprint_spatial_layout.py` | the flow uses the whole layout's crafts per minute |
| the power figure was always `0.0` | `blueprint_spatial_layout.py` | the fallback branch was unreachable; it is now reachable |
| the overlay masked an invalid base configuration | `autoengineer_config.py` | the base is validated **first**, then the overlay, then the result |
| the settings wrote the float `59.5` back as `59` | `qt_settings_workspace.py` | the float is no longer truncated |
| the double spin box snapped a half value down | `qt_settings_workspace.py` | the step is half a unit |
| a remote model endpoint could be stored | `settings_store.py` | the endpoint is a `url` field with the loopback rule |
| the secret check refused `llm_context_tokens` | `settings_store.py` | the markers are matched as whole words |
| the advisory test was inverted | `resource_limits.py` | the enforcement check compares against the advisory marker |
| a semaphore could be created with zero permits | `ups_inference.py` | the limit is clamped in the semaphore too |
| the first selection of a running profile was not refused | `factorio_profiles.py` | the target profile is checked as well |
| the discovery reported a missing default folder as broken | `factorio_profiles.py` | a folder without Factorio is not an installation |

## 9. The remaining limitations

* **The CPU and memory limits are not hard caps.** The CPU limit is a
  priority on the owned model; the memory limit is advisory. Both are
  reported as such and neither is claimed to be enforced.
* **`llm_context_tokens` and `llm_max_output_tokens`** are read by the
  bridge and validated, but the request payloads of `live_planner` and
  `ai_movement` still send their own token limit. The plumbing is there;
  the payload uses it only partly.
* **`observation_page_interval_seconds`** and
  **`catalog_capture_page_seconds`** are read by `runtime_settings` but
  the catalog walk still polls on its own schedule.
* **`blueprint_library_root`** is stored but the library still uses the
  module constant.
* **`default_profile`** is stored but the profile manager's own
  `selected.json` decides.
* **`factorio_install_root`** is stored but the discovery does not use
  it as an extra root.
* The **model provider** is a label: every supported provider speaks the
  same OpenAI-compatible API, so there is one client, not five.
* The **cache** is bounded and profile-aware, but the **observation
  coordinator's** own per-request TTL is still its own constant.
* The **worker shutdown** was already correct in the observer and the
  session service; M5 added the bounded model concurrency and did not
  change the shutdown path.

## 10. The operational controls that are not yet live-tested

| control | the offline evidence | what a live test still needs |
| --- | --- | --- |
| the model connection test | 23 tests against a local HTTP server | a real local model answering on the loopback endpoint |
| the model discovery | the local server offers two models | a real endpoint with a model list |
| the tool-calling check | the local server returns a tool call | a real model that can call a tool |
| the profile switch guard | 7 tests with a substituted session state | a real Factorio running under the profile |
| the launch and stop controls | the substituted process | a real Factorio start, a save and a stop |
| the cache invalidation on a mod change | the fingerprint tests | a real mod change under a running game |
| the UPS thresholds | the guard tests | a real game under load |

## 11. The recommended independent acceptance tests

1. **The end-user journey.** Double-click `Launch AutoEngineer.cmd`,
   create a profile for the detected installation, select it, launch the
   game, watch the dashboard, save and stop. Confirm the game used the
   **profile's** `config.ini` and wrote into the **profile's** saves.
2. **The model.** Configure a real local model, press **Test
   connection**, and confirm the status is `ready` only when the model
   really calls a tool.
3. **The profile guard.** Start a game, then try to select another
   profile: the switch must be refused with the reason.
4. **The mod change.** Enable a different mod in the installation, then
   confirm the catalog is re-read and the fingerprint changes.
5. **The UPS target.** Under load, confirm the guard still holds the game
   at 60 UPS with the default thresholds.
6. **The duplicate instance.** Start the game twice: the second start must
   be refused.

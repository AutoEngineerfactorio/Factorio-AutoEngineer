# R10-A — Completion and live acceptance

**Status: PARTIAL.** The Recipes & Research workspace, the Inventory &
Logistics workspace, the shared observation path and the live acceptance are
implemented and verified against the real game. The one outstanding
mandatory item is the **Inventory & Logistics observation coverage**: the
observation protocol does not provide the machine inventories, the logistic
network contents, the robot counts or the transport and storage inventories,
so those fields are shown as explicitly **Unavailable** rather than measured.
Every other mandatory requirement has live evidence.

**Target:** Factorio 2.1.23 only. Repository `D:\AI\Factorio-AutoEngineer-Source`.

---

## 1. Environment repair (DONE)

The project `.venv` had PySide6 but was missing `mcp`, `psutil` and `pytest`,
so the pinned full quality gate could not run and **every Qt test was
skipped**. The venv is now a complete development environment.

| package | version | source of the pin |
| --- | --- | --- |
| PySide6 | 6.9.1 | already installed |
| mcp | 2.3.0 | `requirements.lock` (hash-pinned, `--require-hashes`) |
| pytest | 8.3.4 | `requirements-dev.txt` |
| ruff | 0.17.1 | `requirements-dev.txt` |
| psutil | 7.2.2 | `packaging/requirements-build.txt` |
| pillow | 13.0.0 | matched the system interpreter (test-only, unpinned upstream) |
| pyright | 1.1.414 | installed for the type gate |

The system-wide Python was **not** modified. Every command runs the project
`.venv` interpreter.

### Verification actually performed

| check | command | result |
| --- | --- | --- |
| Imports | `.venv\Scripts\python.exe -c "import PySide6, mcp, psutil, pytest ..."` | `ALL_IMPORTS_OK` |
| Agent imports | `python -c "sys.path.insert(0,'agent'); import qt_shell, qt_catalog, ..."` | `AGENT_IMPORTS_OK` |
| Full offline suite | `.venv\Scripts\python.exe -B -m unittest discover -s tests` | **2268 tests, OK, skipped=86** |
| Quick quality gate | `.venv\Scripts\python.exe -B memory\code_quality_gate.py --stage quick` | `CODE QUALITY GATE: PASS` |
| Full quality gate | `.venv\Scripts\python.exe -B memory\code_quality_gate.py --stage full` | `CODE QUALITY GATE: PASS` (2268 OK, Ruff clean) |
| Ruff | `.venv\Scripts\python.exe -m ruff check agent tests memory` | `All checks passed!` |
| Pyright | `.venv\Scripts\python.exe -m pyright` | `0 errors, 0 warnings, 0 informations` |
| Isolated backend build | `chunk_guard --verify ... --upstream D:\AI\Factorio-AutoEngineer\FactorioMCP` | `PASS Isolated backend build`, 0 warnings, 0 errors |

The count differs from the 2,204 in the original brief because that baseline
was measured with **PySide6 absent**, so every Qt test was skipped. With
PySide6 present the Qt tests really run.

Evidence type: **OFFLINE** (plus an isolated **BUILD**).

---

## 2. Chunks (all VERIFIED)

| # | chunk id | files / lines | outcome |
| --- | --- | --- | --- |
| 1 | `b3116b88e1904150a5c93ef8d38fc31c` | 2 / 692 | bounded multi-page catalog assembly |
| 2 | `e330859507034f6f817ebddab8ce1d9c` | 2 / 407 | Recipes & Research Refresh/Load more, counts, states |
| 3 | `926b6498c1114013ab947766338c09df` | 2 / 672 | shared inventory + logistics snapshot |
| 4 | `6b494d053a1546ac94d0a8601b54dd29` | 3 / 487 | Inventory & Logistics Qt workspace in the shell |
| 5 | `0f827473810448e390fa1d9976fd81dc` | 4 / 245 | user-driven catalog refresh / load more on the worker thread |
| 6 | `f0dc83cbe8e24769a98b9ac52ae33823` | 1 / 34 | live harness drives the catalog and the new workspaces |
| 7 | `7148cbdb47524f459b033ab7a26bddb8` | 2 / 109 | **backend allowlist fix** + safe view diagnostic |
| 8 | `c0fa955a3c254a1e843583d9285fc90a` | 4 / 140 | catalog status is not overwritten; backend row shapes read |
| 9 | `81bfc76eb9ff4ab7a26f706c7d03d2f0` | 2 / 386 | concurrent Qt dashboard during the creative blueprint stress |

### Files modified

**New:**
- `agent/qt_catalog_pages.py` — bounded, cached multi-page catalog assembly.
- `agent/qt_inventory.py` — shared inventory and logistics snapshot.
- `agent/qt_inventory_widget.py` — the Inventory / Logistics Qt workspace.
- `tests/test_qt_catalog_pages.py`
- `tests/test_qt_inventory.py`
- `tests/test_qt_inventory_widget.py`
- `tests/live_r10a_dashboard_stress.py` — the concurrent stress harness.
- `tests/test_live_r10a_dashboard_stress.py`
- `tests/qt_r10a_render.py` — the offscreen screenshot harness.

**Changed:**
- `agent/qt_catalog.py` — read the backend's `total` / `page_count` and the
  research **row objects**; keep plain names working.
- `agent/qt_catalog_widget.py` — Refresh / Load more buttons, counts, the
  researched-technology table, the ingredient/product columns, the machine
  fluid-box column and the explicit availability states.
- `agent/qt_shell.py` — the Inventory and Logistics workspaces, the catalog
  refresh/load-more wiring, the catalog-frame routing and the status-frame
  guard.
- `agent/qt_observation_bridge.py` — the queued, coalesced, user-driven
  catalog request on the observation worker thread.
- `backend-safety/AutoEngineerTools.cs` — `autoengineer_view` now returns a
  safe diagnostic instead of an opaque MCP invocation failure.
- `backend-safety/Tools/ModObservation.cs` — **the allowlist fix**.
- `backend-safety/backend-safety.patch` — regenerated from the readable
  sources by `tests/synthesize_backend_patch.py`.
- `tests/qt_live_acceptance.py` — the harness now presses the real Refresh
  button and samples the catalog, inventory, production and logistics tables.
- `tests/test_qt_catalog.py`, `tests/test_qt_catalog_widget.py`,
  `tests/test_qt_shell.py`, `tests/test_qt_observation_bridge.py`,
  `tests/test_backend_adapter_contract.py` — the regression coverage.

### Bugs found and corrected

1. **The backend refused every view.** `ModObservation.AllowedOperations` was
   missing `inventory`, `terrain` and `overlay`, while `ViewComposer` asks
   for `inventory` on the fast path and for `terrain` / `overlay` on the map
   path. `BuildCommand` therefore threw
   `ArgumentException("Unknown observation operation")` and **every**
   `autoengineer_view` call failed — with `catalogOnly`, without it and with
   `noCatalog`. The MCP SDK hid the cause behind the generic
   *"An error occurred invoking 'autoengineer_view'."*
   The mod's own parser (`observation_parse.lua`) accepted all of them; only
   the backend allowlist had drifted.
   **Fix:** the allowlist now carries every operation the mod accepts, and
   two regression tests pin the backend allowlist against the mod's parser.
   The failure was found only by a **live** run; no offline test had covered
   the join between the two lists.
2. **A failed view was an opaque error.** `autoengineer_telemetry` had a
   try/catch that returns a safe diagnostic; `autoengineer_view` had none,
   so any transient failure became an unexplainable MCP error.
   **Fix:** `View` now returns `{"status":"unavailable",
   "reason":"view_transport_failed","error_type":<type>}` — the exception
   *type* only, never the message, the RCON command or a credential.
3. **The stale telemetry observation was deployed to the vanilla profile.**
   The vanilla profile's `observation_telemetry.lua` read
   `network.network_id`, which **does not exist** in Factorio 2.1.23
   (verified against the offline API archive: `LuaElectricSubNetwork.id` is
   present, `network_id` is absent on both electric classes). The source and
   the Pyanodons profile already carried the correct 2.1.23 code.
   **Fix:** the vanilla profile's mod was re-synced from the source; the
   SHA-256 now matches.
4. **A cached catalog page was returned before the fingerprint was checked**,
   so a changed catalog was never re-fetched.
5. **A `page_out_of_range` status did not stop the page walk**, so the
   assembler kept requesting pages past the end of the catalog.
6. **The "Load more" button was always enabled** when the snapshot carried no
   page information. It is now enabled only when the game itself reported
   more pages.
7. **A status frame erased the observed catalog.** `apply_frame` called
   `set_catalog` with every status frame, and a status frame has no
   `capabilities`, so the Recipes & Research page showed "unavailable" even
   though 16 real recipe rows were on screen.
8. **The backend's own catalog shape was not read.** The backend reports
   `total` / `page_count` (the mod reports `total_count` / `total_pages`) and
   carries the researched technologies as **row objects** (the mod carries
   plain names). Both spellings are now read.
9. **The stress harness attached the dashboard to the wrong run** and started
   the backend before the game's RCON port was open. Both are fixed: the
   harness waits for the *new* run directory and awaits the RCON port.

---

## 3. Live acceptance

All runs used the isolated disposable profiles documented in
`memory/FACTORIO_TEST_PROFILE_ROUTING.md`. The source save's SHA-256 was
compared before and after in every run and was **unchanged** in every run.
No gameplay command was issued; the AI Helper and the dashboard stayed
read-only. The game ran at its normal speed; the speed was never overridden.

### Profile A — Vanilla + Space Age — **PASS**

`python -B tests/qt_live_acceptance.py --profile vanilla --window 180 --dashboard 240`

| metric | measured |
| --- | --- |
| evidence | `.local/live-pillow-2.1.23/evidence/qt-live-vanilla-acceptance.json` |
| mods | `autoengineer-input 2.1.23`, base, core, elevated-rails, quality, recycler, **space-age 2.1.23** |
| catalog status shown | **"Partial catalog page 1 of 42 (662 total recipes)"** |
| catalog rows rendered | **16** |
| inventory rows rendered | **3** |
| frames | 17 received / 17 observed / **0 stale / 0 unavailable** |
| frame kinds | catalog, status, telemetry |
| telemetry | **88/88 OK**, latency median **16 ms**, max 31 ms |
| status latency | median 31 ms |
| bridge stats | 0 failures, 0 coalesced, 0 out-of-order rejections |
| tick UPS | median **60.09**, min **59.62**, max 60.62 |
| render time | median 0.009 ms, max 2.362 ms |
| source save | **unchanged** |

### Profile B — Full Pyanodons — **PASS**

`python -B tests/qt_live_acceptance.py --profile pyanodons --window 180 --dashboard 300`

| metric | measured |
| --- | --- |
| evidence | `.local/live-pillow-2.1.23/evidence/qt-live-pyanodons-acceptance.json` |
| Pyanodons mods | pyalienlife, pyalternativeenergy, pycoalprocessing, pyfusionenergy, pyhightech, pyindustry, pypetroleumhandling, pypostprocessing, pyrawores |
| other mods | TimeTools 3.0.9, Milestones 1.5.2, PerfectlyGenericObject, cargo-bays-and-unloaders, cybersyn, enable-all-feature-flags, flib, qol_research_fork |
| catalog status shown | **"Partial catalog page 1 of 635 (10146 total recipes)"** |
| catalog rows rendered | **16** from a 10,146-recipe catalog |
| inventory rows rendered | **4** |
| frames | 23 received / 23 observed / **0 stale / 0 unavailable** |
| frame kinds | catalog, status, telemetry |
| telemetry | **88/88 OK**, latency median **16 ms**, max 32 ms |
| bridge stats | **0 failures**, 0 coalesced, 0 out-of-order rejections |
| tick UPS | median **60.09**, min **59.62**, max 60.62, 87 samples |
| render time | median 0.007 ms, max 2.411 ms |
| source save | **unchanged** |

Pyanodons was an **ongoing** benchmark, not a final compatibility check: it
was used for the Profile B acceptance, for the concurrent blueprint stress
and for the 10,146-recipe catalog read that the dashboard performed while the
factory was producing.

---

## 4. Creative blueprint stress with the whole stack running — **PASS**

`python -B tests/live_r10a_dashboard_stress.py --replicas 4 --seconds 300`

Evidence: `.local/live-long-stress/py-20261027-180548/`
(`result.json`, `samples.json`, `creative-fluid.json`, `dashboard.json`).

Everything ran **at the same time**: the Factorio 2.1.23 graphical host with
the full Pyanodons mod set, the reviewed oxygen/nitrogen blueprint, the
creative fluid supply and drain, the local FrogNano-4B model server with the
AI Helper's read-only planning completions, the Qt dashboard on the offscreen
platform driven by the real restricted backend over stdio, the observation
coordinator, the observation bridge and the Recipes & Research catalog
request.

### Blueprint production activity

| metric | before the stress | after the stress |
| --- | --- | --- |
| entities placed | 4,900 | 4,900 |
| distilators / with a recipe | 288 / 288 | 288 / 288 |
| **working distilators** | **288** | **288** |
| **working vacuum pumps** | **24** | **24** |
| **working total** | **312** | **312** |

The factory was **actively producing for the whole run** and did not stop.

### Fluid supply and drain

| metric | measured |
| --- | --- |
| fluid samples | **68**, every one with **working = 312** (min 312, max 312) |
| fluid errors | **0** |
| stalls | **0** |
| creative input accumulated | **1,109,730** fluid units |
| product output drained | **2,202,796** fluid units |
| inputs / outputs | `pressured-air` → `nitrogen`, `oxygen`, `pressured-air`, `purest-nitrogen-gas` |

### Performance

| metric | measured |
| --- | --- |
| harness verdict | **`pass`** |
| UPS during inference (155 samples) | average **60.00**, minimum **59.58**, p05 59.58, p50 60.02 |
| **samples below 58 UPS** | **0** |
| **samples below 59 UPS** | **0** |
| UPS over all samples (165) | average 60.00, minimum 59.58, 0 below 58 |
| baseline UPS (before the model) | average 60.03, minimum 60.02 |
| Factorio process peak RSS | **1,414.9 MB** |
| model process peak RSS | **5,450.6 MB** |
| AI completions | **17** successes, 4,352 tokens, **0 deferred**, 0 errors |
| dashboard frames | **25 emitted**, 0 failures, 0 coalesced |
| dashboard catalog | **16 rows** from the 10,146-recipe Pyanodons catalog |
| dashboard inventory | **4 rows** |
| dashboard render time (1,254 samples) | median **0.030 ms**, mean 0.099 ms, max 8.094 ms |
| source save | **unchanged** |

The target of approximately 60 UPS with **no sustained period below 58 UPS**
was met: the minimum of 155 measured samples was 59.58 and no sample was
below 58.

### Measurements that could **not** be collected

- **Rendered FPS and GPU utilisation / VRAM.** The harness drives the game
  over RCON and reads the game's own tick counter; it does not attach to the
  render thread and the offscreen Qt platform has no GPU. These are
  **NOT MEASURED** and are not claimed.
- **The catalog latency of the first page.** The measured 20,055 ms is the
  harness's own 20-second detection deadline, not the game's answer time. The
  catalog **did** arrive (16 rows, correct total and page count) but the
  exact arrival time was not isolated by this harness. The individual
  observation latency was measured instead: median **16 ms**, max **32 ms**.
- **Real logistics throughput.** The blueprint is fed and drained by direct
  machine injection and extraction on the disposable stress surface. That
  proves the machinery is working, not that a real belt or pipe network
  sustains it.

---

## 5. Known limitations

### 5.1 The observation protocol does not cover every Inventory & Logistics field

The mod registers these read-only handlers in
`factorio-mod/autoengineer-input_2.1.23/`: `recipes`, `research`, `machines`,
`capabilities`, `inventory`, `overlay`, `telemetry`, `map`, `terrain`.

| R10-A requirement | Authoritative source | State |
| --- | --- | --- |
| Player inventory items | `observation_inventory.lua` | **observed live** (3–4 rows) |
| Player fluid quantities | — | **not in the protocol** |
| Machine inventories | — | **not in the protocol** |
| Production / consumption rates | `observation_telemetry.lua` | **observed live**, explicitly `partial` (sampled prototypes only) |
| Electrical networks | `observation_telemetry.lua` | **observed live** (1 network, satisfaction and accumulator) |
| Logistic network contents / shortages | — | **not in the protocol** |
| Logistic and construction robot counts | — | **not in the protocol** (only roboport overlay radii) |
| Transport / storage inventories | — | **not in the protocol** |
| Roboport logistic cells | `observation_overlay_entities.lua` | **observed live** |

The Inventory & Logistics workspace shows each gap as an explicit
**Unavailable** row with its reason, visible in the workspace itself. It
never shows a zero for a field the game did not report. Extending the
protocol would mean adding a **new bounded read-only observation handler**
and re-registering it in the backend — a separate, approved change.

### 5.2 Other limitations

- The **offscreen Qt screenshots have no glyphs** (the text renders as
  boxes). The offscreen platform has no fonts; this is the same limitation
  already recorded in `docs/SINGLE_INSTANCE_RUNTIME.md`. A graphical Windows
  session is needed for a readable capture.
- The **paint** of the Qt window was not measured on a real GPU.
- The creative stress proves the machinery is working under creative supply
  and drain; it does **not** prove self-sufficient input logistics, real
  belt or pipe throughput, output storage or backpressure.
- The **AI Helper's read-only planning completions** were exercised through
  the harness's own prompt path; the full multi-workspace AI Helper planner
  UI was not separately live-accepted.

---

## 6. Qt screenshot evidence

| file | workspace | shows |
| --- | --- | --- |
| `.local/r10a-evidence/r10a-recipes-research.png` | Recipes & Research | the Refresh / Load more controls, the search field, the 16-row recipe table with the ingredient and product columns, the machine table and the researched-technology table |
| `.local/r10a-evidence/r10a-inventory.png` | Inventory | the three-tab layout, the 3-row player inventory table and the explicit **Unavailable** declaration for the four unsupported fields |
| `.local/r10a-evidence/r10a-logistics.png` | Logistics | the roboport logistic-cell table and the same explicit unavailable declaration |

These are rendered from the **shapes the live backend returned** during the
acceptance runs, not from invented data. They are offscreen captures, so the
glyphs do not render (see 5.2).

---

## 7. Remaining work

1. **Extend the observation protocol** with a bounded read-only handler for
   the machine inventories, the logistic network contents and the robot
   counts, and re-register it in the restricted backend, so the Inventory &
   Logistics workspace can show measured values instead of explicit
   unavailable states. This is the only mandatory R10-A item still open.
2. A **graphical Windows capture** of the same workspaces with real fonts.
3. **GPU / rendered FPS** telemetry for the graphics-cost validation.
4. A **real belt, pipe and storage** logistics throughput test instead of the
   creative injection and extraction.

No commit, push, publish, repository cleanup or destructive operation was
performed. No save, credential, provider, licence or active game state was
modified. The other agents' chunk locks were preserved and no concurrent
work was overwritten.

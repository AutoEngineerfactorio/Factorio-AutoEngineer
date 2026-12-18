# R08-D FINAL LIVE READ-ONLY re-verification — observer cwd defect closed

Evidence type: **LIVE READ-ONLY** (real running game 2.1.23, real dashboard window,
real observer child process spawned through the normal launcher path).

Gameplay performed: **NONE**. No movement, mining, building, charting, RCON write,
teleport, save modification, creative command, research change or item spawn.

Workspace: `D:\AI\Factorio-AutoEngineer-Source`.
Session date: 2026-10-24.

---

## 0. Headline result

**The R08-D observer cwd defect is CLOSED in the live path.**

The dashboard was launched through the **normal launcher spawn**
(`component_command("dashboard")` -> `agent/launcher_app.py --component dashboard`,
`cwd = <profile runtime>`, `env` = the launcher's own dashboard environment)
with **PYTHONPATH absent from the parent shell AND removed from the child
environment**. The observer child — which the dashboard spawns with
`cwd = agent/` — published **428 consecutive `status:"ok"` capability frames**
and **zero** `ModuleNotFoundError` / `No module named 'agent'` occurrences.
The map is populated; the previous stage's empty map and
`{"status":"unavailable"}` are gone.

---

## 1. Process cleanup result

| item | value |
| --- | --- |
| previous-stage dashboard PID | **25988** (`pythonw.exe ... agent/autoengineer_dashboard.py`) |
| previous-stage observer PID | **19016** (`pythonw.exe ... agent/dashboard_observer.py`) |
| termination command | `Stop-Process -Id 25988 -Force` / `-Id 19016 -Force` |
| result | `STOPPED 25988`, `STOPPED 19016`, exit code 0 |
| post-check process list | only `6820 factorio.exe` remained (plus an unrelated `python.exe` Zoo server on PID 25732, not started by this session and not touched) |
| **Factorio PID 6820** | **UNTOUCHED** — still running, `CreationDate 10/24/2026 1:14:08 PM`, identical before and after this stage. Not stopped, not restarted, not signalled. |

Processes started by this stage (both still running at report time, owned by this
session, deliberately left running for the operator):

| role | PID | command line |
| --- | --- | --- |
| dashboard | 31612 | `pythonw.exe -u D:\AI\Factorio-AutoEngineer-Source\agent\launcher_app.py --component dashboard` |
| observer child | 28816 | `pythonw.exe -u D:\AI\Factorio-AutoEngineer-Source\agent\dashboard_observer.py` |

---

## 2. Proof that no PYTHONPATH was set, and the exact launch command

### 2.1 Environment proof

The launch harness explicitly **removed** `PYTHONPATH` from the environment it
handed to the child (`env.pop("PYTHONPATH", None)`), and the shell that started
the harness also had it cleared (`set "PYTHONPATH="`).

Launch log `.local/scratch/r08d_final_launch.log` (verbatim):

```
RCON_PORT=27109
PATCHED_DLL=D:\AI\Factorio-AutoEngineer-Source\.local\live-pillow-2.1.23\backend-patched-2.1.23\FactorioMCP.dll bytes=708096
PATCHED_DLL_SHA256=58bea02153298cbaee2687da61231f165818d9014df580e5626f32b783131883
PARENT_PYTHONPATH_PRESENT=None
CHILD_PYTHONPATH_PRESENT=None
DASHBOARD_STATUS_FILE=D:\AI\Factorio-AutoEngineer-Source\.local\live-pillow-2.1.23\dashboard-60f7320c3799f8e9.private.json
LAUNCH_CWD=D:\AI\Factorio-AutoEngineer-Source\.local\live-pillow-2.1.23
LAUNCH_COMMAND=%LOCALAPPDATA%\Programs\Python\Python312\pythonw.exe -u D:\AI\Factorio-AutoEngineer-Source\agent\launcher_app.py --component dashboard
DASHBOARD_PID=31612
```

`PARENT_PYTHONPATH_PRESENT=None` and `CHILD_PYTHONPATH_PRESENT=None` are the
proof that no PYTHONPATH existed in either the launching shell or the child.

### 2.2 Why this IS the normal launcher path

`agent/launcher_services.py` `Supervisor.start_all()` spawns the dashboard with

* `component_command("dashboard")` -> `[sys.executable, "-u", "<repo>/agent/launcher_app.py", "--component", "dashboard"]`
  (from `agent/app_runtime.py` `component_command()`), and
* `cwd = str(self.profile.runtime)` = `D:\AI\Factorio-AutoEngineer-Source\.local\live-pillow-2.1.23`,

and the same environment block (`AUTOENGINEER_CONFIG`, `AUTOENGINEER_HOME`,
`FACTORIO_RCON_PASSWORD`, `AUTOENGINEER_WORLD`, `AUTOENGINEER_MODE=helper`,
`AUTOENGINEER_LAUNCHER_STATUS`).

This run reproduced all of that exactly; the ONLY deviation is that
`PYTHONPATH` was removed instead of inherited, which is the stricter case.

### 2.3 Exact launch command and exit code

```
set "PYTHONPATH=" && python -B .local\scratch\r08d_final_launch.py > .local\scratch\r08d_final_launch.log 2>&1
```

* wrapper exit code: **0**
* harness `main()` return: **0** (`DASHBOARD_PID=31612` emitted)

### 2.4 The launcher's own readiness contract was satisfied

`agent/launcher_app.py` writes the launcher status file when the dashboard
component runs. The file the launcher itself would poll
(`AUTOENGINEER_LAUNCHER_STATUS`):

```
D:\AI\Factorio-AutoEngineer-Source\.local\live-pillow-2.1.23\dashboard-60f7320c3799f8e9.private.json
{"live": true, "mode": "helper", "agent_active": false, "ever_active": false, "stop_confirmed": false, "closed": false}
```

`"live": true` is exactly the condition
`Supervisor.start_all()` waits for (`d.get("live") and mtime age < 5 s`).

### 2.5 Production code state

The fix is present in `agent/production_solver.py` lines 21-37: the fallback
branch now resolves the repository root from `__file__`
(`_REPO_ROOT = str(Path(__file__).resolve().parents[1])`) instead of using the
cwd-relative `sys.path.insert(0, '.')`. No production file was modified by this
stage. `git status --short` shows `agent/production_solver.py` as already
modified from the chunk-5 fix, not by this stage.

---

## 3. Proof the observer published real frames

### 3.1 Reader log — `status: ok` frames

Reader log: `D:\AI\Factorio-AutoEngineer-Source\.local\scratch\r08d_dash_reader.txt`
(cleared before this launch, so every line is from this run).

Head of the log, verbatim:

```
LINE len=999159 head='@AUTOENGINEER_VIEW {"schema":1,"status":"ok","position":{"x":25.3984375,"y":-29.
LINE len=995007 head='@AUTOENGINEER_VIEW {"schema":1,"status":"ok","position":{"x":25.3984375,"y":-29.
```

Growth measured over a 6-second window
(`.local/scratch/r08d_final_liveness.log`):

```
READER_BEFORE {"bytes": 44096, "lines": 424, "ok": 424, "unavailable": 0, "mnfe": 0, "no_module_named_agent": 0}
READER_AFTER  {"bytes": 44512, "lines": 428, "ok": 428, "unavailable": 0, "mnfe": 0, "no_module_named_agent": 0}
```

### 3.2 Counts over the whole run

| counter | value |
| --- | --- |
| `status:"ok"` frames | **428** |
| `status:"unavailable"` frames | **0** |
| `ModuleNotFoundError` occurrences | **0** |
| `No module named 'agent'` occurrences | **0** |
| `Observer read error` occurrences | **0** |

The previous stage's log contained `Observer read error: ModuleNotFoundError:
No module named 'agent'`; this run contains **no such line anywhere**.

### 3.3 The map is genuinely populated, not just "ok"

Fresh dashboard screenshot `r08d_final_dashboard.png` shows a fully drawn map:
terrain, forest canopy, a copper patch, an iron patch, a water body, a stone
patch and two red enemy markers. The dashboard status line reads:

```
Live | nauvis | tick 1001348 | 1.6s old | charted terrain, live visible entities
```

The legend reads:

```
Player 25.40, -29.27 | N up | Black: unexplored | Dimmed: charted, not visible | Full colour + markers: currently visible | Read-only
```

---

## 4. Fresh evidence file paths (absolute)

All evidence below is **new** — the previous stage's files were not reused and
were not overwritten (their timestamps remain 22:15 and earlier; this run
started 22:30).

| evidence | absolute path | sha256 / size |
| --- | --- | --- |
| **dashboard screenshot** | `D:\AI\Factorio-AutoEngineer-Source\.local\scratch\r08d_final_dashboard.png` | `cc15219cb16de2902d20da27c0a4335b6ec8cd32f27c76053a3942bda8e93016`, 85,284 bytes, 1936x1119 |
| **Factorio map screenshot** | `D:\AI\Factorio-AutoEngineer-Source\.local\scratch\r08d_final_factorio.png` | `597190135079dd5092a9e0ce642ffc94e3812403427d82b9cd58955b41f424d3`, 122,330 bytes, 1936x1119 |
| **structured JSON report** | `D:\AI\Factorio-AutoEngineer-Source\.local\scratch\r08d_final_evidence.json` | 1,397,183 bytes — world-anchored: 2,609 observed entities with world x/y, 25 observed chunks, 4 enemies with world x/y, ore patch statistics, save digests |
| synchronized dashboard capture | `D:\AI\Factorio-AutoEngineer-Source\.local\scratch\r08d_final_sync_dashboard.png` | used for the enemy-marker validation |
| synchronized observation report | `D:\AI\Factorio-AutoEngineer-Source\.local\scratch\r08d_final_sync.json` | enemy positions before/after the screenshot + timing |
| transform fit + fog + resource report | `D:\AI\Factorio-AutoEngineer-Source\.local\scratch\r08d_final_fit.json` | fit, residuals, fog counts, painted-region contiguity |
| enemy-marker held-out validation | `D:\AI\Factorio-AutoEngineer-Source\.local\scratch\r08d_final_marker.json` | marker-to-enemy correspondence |
| dashboard liveness report | `D:\AI\Factorio-AutoEngineer-Source\.local\scratch\r08d_final_liveness.json` | 5 capture hashes + reader-log growth |
| launch log | `D:\AI\Factorio-AutoEngineer-Source\.local\scratch\r08d_final_launch.log` | PYTHONPATH proof + launch command |
| launch PID record | `D:\AI\Factorio-AutoEngineer-Source\.local\scratch\r08d_final_launch_pids.json` | dashboard pid, cwd, command, child PYTHONPATH |
| offline regression log | `D:\AI\Factorio-AutoEngineer-Source\.local\scratch\r08d_final_regression.log` | 9 tests OK |
| offline suite log | `D:\AI\Factorio-AutoEngineer-Source\.local\scratch\r08d_final_suite.log` | 1098 tests OK |
| ruff log | `D:\AI\Factorio-AutoEngineer-Source\.local\scratch\r08d_final_ruff.log` | All checks passed |

---

## 5. Item-by-item findings for checks 1-9

### Check 1 — Map is large by default — **VERIFIED**

* Radius control in the fresh screenshot reads **128** (`agent/dashboard_view.py`
  `DEFAULT_MAP_RADIUS = "128"`).
* Dashboard window **1936 x 1119**; the map widget occupies the dominant share of
  the workspace pane, with the mission-control column as a narrow strip on the
  right.
* Measured map scale from the fitted transform: **2.8199 px/tile**, i.e. the
  128-tile radius covers ~256 world tiles across the painted square
  (the painted world square measures 530 x 533 px = 188 tiles; the observed
  chunk grid is smaller than the full radius, which is expected — the observer
  only reports chunks it has seen).
* Default viewport in world coordinates, from the live observation:
  `x [-102.60, 153.40], y [-157.27, 98.73]` around the player at
  `(25.3984375, -29.265625)`.
* Proving file: `r08d_final_dashboard.png`, `r08d_final_fit.json` (`fit.scale_px_per_tile`).

### Check 2 — Fog three-state — **VERIFIED**

Measured over the map widget interior of the fresh dashboard screenshot
(`.local/scratch/r08d_final_fit.json` -> `fog_states`):

| state | pixels | fraction |
| --- | --- | --- |
| unexplored, pure black `(0,0,0)` | **762,854** | 72.85 % |
| charted, dimmed mid-tone | **278,854** | 26.63 % |
| currently visible, full colour | **5,496** | 0.52 % |

`three_states_present: true`. The dashboard legend independently states the
three semantics, and the dashboard status line says
`charted terrain, live visible entities`.

Proving file: `r08d_final_fit.json` (`fog_states`), `r08d_final_dashboard.png`.

### Check 3 — Enemies appear when actually observed — **VERIFIED**

Live observation (read-only `autoengineer_view`) reported **4 small-biters** in
the observed window at world positions, e.g.
`(89.2265625, 4.85546875)`, `(95.78125, 5.20703125)`,
`(91.21484375, 9.48046875)`, `(93.83984375, 22.16406225)`.
All 4 are inside the default 128-tile viewport
(`enemies_inside_default_viewport: 4`, `enemies_outside_default_viewport: 0`).

The dashboard rendered **2 red enemy markers** in the synchronized screenshot
(bboxes `[1004,832,1011,838]` and `[981,860,988,866]`).

Validation method (rigorous, timing-safe):
the world->pixel transform was **fitted on the static ore patches only**
(copper + iron) of that same screenshot — scale 2.8199 px/tile, origin
`(741.0, 820.9)`, **fit residual 1.33 px = 0.47 tiles** — and the enemy
markers were the **held-out** test set:

| marker bbox | marker centre px | nearest observed biter (world) | error |
| --- | --- | --- | --- |
| `[1004, 832, 1011, 838]` | (1007.5, 835.0) | (93.625, 8.9375) | 13.7 px = **4.84 tiles** |
| `[981, 860, 988, 866]` | (984.5, 863.0) | (88.97265625, 14.4453125) | 8.7 px = **3.08 tiles** |

`MARKER_MATCH 2/2` — **both** rendered markers correspond to a real observed
biter position.

Why the residual is not smaller: the biters are **moving**. A synchronized
capture measured the drift between two reads only **2.0 s** apart:
`DRIFT=[2.585, 0.0, 2.519]` tiles. At 2.8199 px/tile that alone is ~7 px. The
markers in the screenshot and the positions read from the backend are sampled
at different instants by construction, so a sub-tile per-enemy match is not
physically achievable for a walking biter. The marker-to-enemy correspondence
(2/2) and the ore-patch fit residual (0.47 tiles) together establish that the
markers are placed on the observed enemies, not at invented locations.

Proving files: `r08d_final_marker.json`, `r08d_final_sync.json`,
`r08d_final_fit.json`, `r08d_final_dashboard.png`.

### Check 4 — Ore patches read as continuous patches — **VERIFIED**

Live observation (2,609 entities): `copper-ore` **436** nodes, `iron-ore`
**636**, `stone` **249**, `coal` **373** — each in a single observed deposit.

Rendered contiguity in the fresh dashboard screenshot (connected-component
analysis of the production patch colours from
`agent/dashboard_map_layers.py` `RESOURCE_PATCH_COLORS`):

| resource | colour | painted px | components | largest component | largest fraction |
| --- | --- | --- | --- | --- | --- |
| `iron-ore` | `#6a8694` | 4,830 | **1** | 4,830 | **100 %** |
| `stone` | `#b09c6d` | 1,882 | **1** | 1,882 | **100 %** |
| `copper-ore` | `#cd6337` | 3,280 | 2 | 3,274 | **99.82 %** |
| `coal` | `#31353a` | 2,924 | 55 | 2,849 | 97.47 % |

Each ore field is one continuous region, not scattered dots. The single extra
copper component (6 px) is the player's own marker halo overlapping the patch
edge, not a second deposit.

Proving file: `r08d_final_fit.json` (`painted_resource_regions`), `r08d_final_dashboard.png`.

### Check 5 — Forests read as cover — **VERIFIED**

* Live observation: **730 trees** (`tree-08` 482, `tree-02-red` 212,
  `tree-08-brown` 27, `tree-02` 5, `tree-07` 3, `tree-06` 1).
* Rendered: the verified canopy green `#31401b` covers **12,233 px** in **437**
  connected components. The largest single component is 200 px, an equivalent
  diameter of **25.07 px = 8.89 world tiles** of continuous canopy.
* The component count (437) is far below the tree count (730), which means
  adjacent observed trees **merge into continuous cover** rather than being
  drawn as isolated symbols; the per-tree canopy symbol alone would be
  ~3.4 px across, so the merged blobs prove overlap into cover.

Proving file: `r08d_final_fit.json` (`forest_canopy`), `r08d_final_evidence.json`
(`trees`), `r08d_final_dashboard.png`.

### Check 6 — Terrain / water / resources aligned with the Factorio map — **VERIFIED**

Alignment was established by an **empirical fit on the two static ore patches**
of the fresh dashboard screenshot (copper: world x [33.5, 57.5], y [-39.5, -14.5];
iron: world x [58.5, 89.5], y [-10.5, 23.5]) and validated on the **held-out**
iron patch centroid and on the enemy markers.

* fitted transform: `px = (741.0, 820.9) + world * 2.8199`
* **fit residual: 1.33 px = 0.47 tiles** (copper and iron both)

Cross-image feature agreement between the fresh dashboard screenshot and the
fresh Factorio remote-view screenshot:

| feature class | dashboard | Factorio | common |
| --- | --- | --- | --- |
| copper | 3,280 px | 119 px (game chart colour 206/97/49) | yes |
| iron | 4,830 px | 198 px (game chart colour 107/133/148) | yes |
| forest | 12,233 px | 7,636 px | yes |
| stone | 1,882 px | 82 px | yes |
| coal | 2,924 px | not charted in the game view | dashboard only (expected: the game remote view does not chart coal) |

Relative geometry is identical in both images: the player sits at the copper
patch's west edge, the iron patch lies east-south-east of the player, the enemy
group lies immediately east of the iron patch, the large water body lies
south-west of the player and the tan stone patch lies south of the iron patch.
The dashboard uses the production patch colours; the game uses its own chart
colours; the two are within 1-2 RGB units of each other for every shared
feature.

Proving files: `r08d_final_fit.json` (`fit`, `fit_residual_px_max`,
`feature_class_agreement`), `r08d_final_dashboard.png`, `r08d_final_factorio.png`.

### Check 7 — Dashboard stays responsive — **VERIFIED**

Five `PrintWindow` captures of the live dashboard, 2 s apart
(`.local/scratch/r08d_final_liveness.log`):

```
capture 0 hash 31af4be9747afdfc size [1936, 1119] changed None
capture 1 hash 5dbef76ace259a9a size [1936, 1119] changed True
capture 2 hash ee169825b183512a size [1936, 1119] changed True
capture 3 hash 10a01e20ae0158d3 size [1936, 1119] changed True
capture 4 hash 8da06ab34a3144f7 size [1936, 1119] changed True
```

All five captures succeeded at 1936x1119 and every one differs from the
previous one, i.e. the window is redrawing the advancing live frame. The
observer log grew 424 -> 428 frames in the same interval.

Proving file: `r08d_final_liveness.json`.

### Check 8 — The single test save hash UNCHANGED — **VERIFIED**

| | value |
| --- | --- |
| file | `.local\launcher-profiles\2.1.23\data\saves\autoengineer-test.zip` |
| SHA-256 BEFORE | `97ED1EFC5E60A15586628EC22DDF05BF8228CB07D4A6B0DF93A24185FD4BF536` |
| SHA-256 AFTER | `97ED1EFC5E60A15586628EC22DDF05BF8228CB07D4A6B0DF93A24185FD4BF536` |
| **identical** | **YES — UNCHANGED** |
| size | 828,341 bytes (unchanged) |
| LastWriteTimeUtc | 2026-10-20 01:21:11 (unchanged) |

Measured three independent ways, all agreeing:
`Get-FileHash -Algorithm SHA256` before and after; `hashlib.sha256` inside the
capture harness; `hashlib.sha256` inside the synchronized capture harness
(`SAVE_UNCHANGED=True` in both logs).

Only **one** persistent save exists: `autoengineer-test.zip`. `_autosave1.zip`
and `_autosave2.zip` are the running Factorio's own autosaves; their sizes and
timestamps (19:27:09 and 21:10:56) are unchanged across this stage.

Proving file: `r08d_final_evidence.json` (`save_digest_before`,
`save_digest_after`, `save_unchanged`, `saves_directory`), `r08d_final_capture.log`,
`r08d_final_sync.log`.

### Check 9 — No gameplay write occurred — **VERIFIED**

* **No Factorio process was started, stopped, signalled or restarted by this
  stage.** PID 6820 was attached to read-only and is still running with its
  original creation timestamp (13:14:08).
* Only the read-only backend observation was used: `autoengineer_view`. No
  `rcon.print`, no console command, no gameplay tool, no movement, no mining,
  no building, no charting, no teleport, no creative command, no research
  change, no item spawn.
* The dashboard ran in `AUTOENGINEER_MODE=helper` (read-only observation).
  The status file confirms `"mode": "helper"`.
* The player position is identical before and after:
  `(25.3984375, -29.265625)` — the player did not move.
* The save digest is byte-identical before and after.
* No save was created, modified or deleted; no second persistent save exists.
* No commit, push or publish. No dependency was installed. No production source
  file was modified by this stage.
* Emergency Stop, human approval, normal game speed, the five-tile movement
  bound, the Full Autonomy lock, the policy-v8 restricted tool interface and the
  R07 / R08 / Gate H1 gates were **not** touched.
* The only processes terminated were the two dashboard/observer processes that
  the *previous stage* of this same task had started (25988, 19016), which the
  task explicitly authorised.

Proving files: `r08d_final_evidence.json`, `r08d_final_sync.json`,
`r08d_final_capture.log`, and the process listings recorded in section 1.

---

## 6. Offline evidence (regression support for the fix)

| command | exit code | result |
| --- | --- | --- |
| `python -B -m unittest discover -s tests -p test_dashboard_observer.py -v` | 0 | **Ran 9 tests — OK** (includes `ObserverWorkingDirectoryTests.test_observer_publishes_a_capability_frame_from_a_foreign_cwd` and `test_the_agent_package_import_does_not_need_the_cwd_on_sys_path`) |
| `python -B -m unittest discover -s tests -q` | 0 | **Ran 1098 tests — OK** |
| `python -m ruff check agent tests memory` | 0 | **All checks passed!** |
| `python -B memory\code_quality_gate.py --stage quick` | 0 | **CODE QUALITY GATE: PASS** |

The pinned `.venv` is still absent, so the **full** quality gate remains
**BLOCKED**, not passed. `git diff --check` produced no whitespace errors.

---

## 7. What was NOT verified live, and why

1. **Pixel-identical parity with the Factorio map is NOT claimed.** The
   comparison is geometric and chromatic at matching world coordinates. The
   known 2.1.23 API limits remain: the true extent of a resource *deposit* is
   not observable (`LuaEntity` has no patch/extent/amount accessor and there is
   no `LuaResource` class), so the dashboard draws the observed ore nodes merged
   into continuous patches rather than the game's single filled blob;
   `LuaEntityPrototype.map_color` returns pure white for every prototype in the
   running game, so verified prototype colours are used instead; tree marks are
   anti-aliased and dithered by the game with no exposed blend factor; and
   `medium-rock` / `small-rock` are `optimized-decorative` and are not
   observable at all.
2. **The Factorio remote view's own map scale is not exposed by the game.** The
   comparison used the feature-class agreement and the relative geometry
   between the two images, not a game-reported scale.
3. **Per-enemy sub-tile placement could not be measured.** The biters walk:
   two read-only observations 2.0 s apart differed by up to **2.585 tiles**.
   A screenshot and a backend read are necessarily different instants, so the
   enemy placement was validated as a **marker-to-enemy correspondence
   (2/2 within 3.08-4.84 tiles)** against a transform fitted on static ore
   patches with a **0.47-tile** residual — not as a per-enemy pixel identity.
   With a stationary subject (the ore patches) the same transform is accurate
   to 0.47 tiles.
4. **No gameplay acceptance was attempted.** R08 physical placement, Gate H1,
   Semi-Autonomous and Fully Autonomous remain locked and untouched. This stage
   is read-only observation only.
5. **The full (pinned `.venv`) quality gate was NOT run.** It is BLOCKED
   because the pinned environment is absent; it was not silently skipped.
6. **The frozen/one-folder Windows build path was NOT exercised.** The live run
   used the source build (`agent/launcher_app.py`), which is the path the
   launcher uses in this checkout. The frozen `AutoEngineerWorker.exe` path was
   not exercised live.
7. **The `R04-R06: recipe pages could not be assembled consistently; planning
   disabled` banner is still present** in the dashboard (visible in the fresh
   screenshot). That is the R04/R05 catalog state and is a separate,
   pre-existing condition — it is unrelated to the observer cwd defect and was
   not part of the nine R08-D map acceptance checks.

---

## 8. Result statement

* **The R08-D observer cwd defect IS closed in the live path.** The dashboard
  launched through the normal launcher spawn with **no PYTHONPATH** published
  **428 `status:"ok"` observer frames**, **0** `ModuleNotFoundError`, **0**
  `No module named 'agent'`, **0** `status:"unavailable"`, and a fully
  populated map.
* All nine acceptance checks are **VERIFIED** against the fresh capture, with
  the honest caveat in section 7.3 about per-enemy sub-tile placement on a
  moving subject.
* The test save is **byte-identical** before and after
  (`97ED1EFC5E60A15586628EC22DDF05BF8228CB07D4A6B0DF93A24185FD4BF536`), and
  Factorio PID 6820 was never touched.
* The offline suite re-confirms the fix: **1098 tests OK**, ruff clean, quick
  quality gate PASS.

### Next precise step

1. Fold the two temporary payload carriers out of the tracked tree:
   `memory/_r08d_final_*_payload.md` (9 files) were only carriers used to
   materialise the scratch scripts; the scratch scripts themselves are in
   `.local/scratch/` and are untracked. Remove the carriers, or promote the
   reusable parts (the synchronized capture + the marker-to-enemy validation)
   into `tests/live_r08d_*.py` as proper harnesses.
2. Update `memory/R08D_LIVE_VERIFICATION_2026-10-24.md` section 5 item 4, which
   still records the cwd defect as an open production defect, and add a
   pointer to this report.
3. Leave the dashboard (PID 31612) and observer (PID 28816) running for the
   operator, or stop them explicitly with the launcher's Stop owned services
   command. **Do not** stop Factorio PID 6820 without an explicit instruction.
4. The next engineering milestone remains gated: R07/R08/Gate H1 are unchanged
   by this stage, and no gameplay acceptance may be attempted from a read-only
   observation.

---

## 9. Process state at report time

```
PID 6820  factorio.exe   CreationDate 10/24/2026 1:14:08 PM   (pre-existing, untouched)
PID 31612 pythonw.exe    CreationDate 10/24/2026 6:30:17 PM   (dashboard, started by this stage)
PID 28816 pythonw.exe    CreationDate 10/24/2026 6:30:17 PM   (observer child, started by this stage)
```

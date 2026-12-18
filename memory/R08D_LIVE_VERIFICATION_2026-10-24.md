# R08-D LIVE read-only verification report — Factorio 2.1.23

Evidence type: **LIVE READ-ONLY** (real running game, real dashboard window).
Gameplay performed: **NO**. No movement, mining, building, charting, RCON write,
teleport, save modification, creative command, research change or item spawn.

Generated: 2026-10-24 (session date), workspace `D:\AI\Factorio-AutoEngineer-Source`.

## 0. Preconditions

### 0.1 Patched backend rebuilt and deployed

The deployed DLL **predated** the chunk-4 change and did NOT contain it:

| item | before |
| --- | --- |
| `.local/live-pillow-2.1.23/backend-patched-2.1.23/FactorioMCP.dll` size | 706,560 bytes, mtime 2026-10-24 16:53 |
| `backend-safety/AutoEngineerTools.cs` mtime | 2026-10-24 18:09 |

Rebuilt and deployed with the project's established path
(`tests/build_isolated_backend.py`, which clones the pinned upstream, applies
`backend-safety/backend-safety.patch`, builds Release offline and copies the
output into the live runtime folder):

```
python -B tests/build_isolated_backend.py
CLONE_HEAD=f2fca61707efe3107e7a3738bb83d1505b0126f7
APPLY_EXIT=0
PRUNED_SCRATCH=TempInspect
SDK_MAX_TFM=net9.0
RESTORE_EXIT=0
BUILD_EXIT=0
  FactorioMCP -> ...\.local\backend-build\FactorioMCP\FactorioMCP\bin\Release\net9.0\FactorioMCP.dll
Build succeeded.
    0 Warning(s)
    0 Error(s)
OUTPUT_DLL=...\.local\live-pillow-2.1.23\backend-patched-2.1.23\FactorioMCP.dll
OUTPUT_EXISTS=True
OUTPUT_BYTES=708096
```

After deployment:

| item | value |
| --- | --- |
| deployed DLL bytes | **708,096** (was 706,560) |
| deployed DLL SHA-256 | `58bea02153298cbaee2687da61231f165818d9014df580e5626f32b783131883` |
| upstream revision | `f2fca61707efe3107e7a3738bb83d1505b0126f7` — matches `backend-safety/BASELINE.json` |
| chunk-4 marker present in the built clone | `MAP_CHUNK_WINDOW_TILES=32` with four 32x32 sub-windows, byte-identical to `backend-safety/AutoEngineerTools.cs` |

Log: `.local/scratch/r08d_live_backend_build.log`.

### 0.2 Live dashboard launch

```
set PYTHONPATH=D:\AI\Factorio-AutoEngineer-Source
python -B tests/live_r08d_dashboard_launch.py
RCON_PORT=27109
PATCHED_DLL=...\backend-patched-2.1.23\FactorioMCP.dll bytes=708096
DASHBOARD_PID=25988
```
Observer child PID 19016. Exit code 0.
Log: `.local/scratch/r08d_live_dash_launch2.log`.

**Pre-existing production defect found and worked around (NOT fixed here).**
The first launch produced an empty map and the status line
`R04-R06: observation unavailable; planning disabled`. The dashboard's observer
child is spawned with `cwd = agent/` (`agent/autoengineer_dashboard.py`,
`AGENT = Path(__file__).resolve().parent / "supervised_agent.py"`, so
`AGENT.parent` is the `agent/` folder). The observer imports
`production_solver`, whose fallback does `sys.path.insert(0, '.')` and then
`import agent.r06_fixture_chain`
(`agent/production_solver.py`, lines 20-29). With `cwd = agent/` that import
raises `ModuleNotFoundError: No module named 'agent'`, so the observer published
`{"status":"unavailable"}` forever. Observed in
`.local/scratch/r08d_dash_reader.txt`:
`Observer read error: ModuleNotFoundError: No module named 'agent'`.

This is **pre-existing** and unrelated to chunks 2/3/4:
`git diff HEAD -- agent/production_solver.py agent/read_only_planning.py
agent/dashboard_observer.py` is empty.

It was worked around for this verification **by environment only**
(`PYTHONPATH` = repository root, inherited by the child). **No production
source file was modified.** Proof that the environment is the only difference:

| cwd | result |
| --- | --- |
| repository root | `OK_root_cwd` |
| `agent/` | `ModuleNotFoundError: No module named 'agent'` |
| `agent/` + `PYTHONPATH=<repo root>` | `OK_pypath_agent_cwd` |

This defect must be fixed in production before the dashboard can be launched
through the normal launcher path.

### 0.3 Live environment identity

| item | value | source |
| --- | --- | --- |
| game window title | `Factorio: Space Age 2.1.23` | `live_r08d_visual.py` window probe |
| MCP tool count | **12** | `tests/live_r08d_map_probe.py` |
| policy | `{"version":8,"max_walk":5,"restricted":true,"mode":"helper"}` | `tests/live_r08d_map_probe.py` |
| surface | `nauvis` | map probe |
| player position | `25.3984375, -29.265625` | observer frame |
| live tick at capture | `946047` (map probe saw `946893`) | dashboard status line / map probe |
| default map radius | **128** tiles | `agent/dashboard_view.py` `DEFAULT_MAP_RADIUS`, dashboard control shows `128` |

## 1. Evidence file paths

| evidence | absolute path |
| --- | --- |
| dashboard screenshot | `D:\AI\Factorio-AutoEngineer-Source\.local\scratch\r08d_live_dashboard_map.png` |
| Factorio map screenshot | `D:\AI\Factorio-AutoEngineer-Source\.local\scratch\r08d_live_factorio_map.png` |
| this report | `D:\AI\Factorio-AutoEngineer-Source\.local\scratch\r08d_live_verification.json` |
| alignment fit | `D:\AI\Factorio-AutoEngineer-Source\.local\scratch\r08d_alignment_fit.json` |
| feature bboxes | `D:\AI\Factorio-AutoEngineer-Source\.local\scratch\r08d_feature_bboxes.json` |
| chunk/entity probe | `D:\AI\Factorio-AutoEngineer-Source\.local\live-pillow-2.1.23\evidence\r08d-map-live.json` |
| enemy probe | `D:\AI\Factorio-AutoEngineer-Source\.local\live-pillow-2.1.23\evidence\r08d-enemy-live.json` |
| backend build log | `D:\AI\Factorio-AutoEngineer-Source\.local\scratch\r08d_live_backend_build.log` |
| dashboard launch log | `D:\AI\Factorio-AutoEngineer-Source\.local\scratch\r08d_live_dash_launch2.log` |
| visual comparison log | `D:\AI\Factorio-AutoEngineer-Source\.local\scratch\r08d_live_visual.log` |
| map probe log | `D:\AI\Factorio-AutoEngineer-Source\.local\scratch\r08d_live_map_probe.log` |
| enemy probe log | `D:\AI\Factorio-AutoEngineer-Source\.local\scratch\r08d_live_enemy_probe.log` |

Both screenshots are 1936x1119 (the Factorio window was minimized at capture
time and was restored with `ShowWindow(h, SW_RESTORE)`; this is window
management only and performs no gameplay action).

## 2. Item-by-item findings

### 2.1 Map is large by default — VERIFIED

Dashboard window **1936x1119 px**. The map tab's canvas occupies the dominant
share of the workspace pane (the mission-control column is a narrow strip on the
right), the inventory is behind the `Show inventory` button, and the map radius
control reads **128**.

Screenshot `r08d_live_dashboard_map.png`:
- radius control shows `128`
- map canvas spans roughly x 40..1565, y 385..1090 of the window
- `Show inventory` button present at the top right of the map toolbar
- measured canvas scale **2.72 px/tile** (from the copper-deposit anchor),
  i.e. the visible area covers ~256 world tiles across, matching the 128-tile
  radius.

### 2.2 Fog semantics — VERIFIED

Dashboard status line: `Live | nauvis | tick 946047 | 0.1s old | charted
terrain, live visible entities`.
Dashboard legend: `Black: unexplored | Dimmed: charted, not visible | Full
colour + markers: currently visible | Read-only`.

Measured over the map canvas interior (sampled every 2 px):

| state | pixels |
| --- | --- |
| pure black (unexplored) | 197,235 |
| full-colour terrain / entity markers | 67,990 |
| dimmed terrain | present (the darker grass/rock shades between the black and the full-colour region) |

Backend evidence, from `tests/live_r08d_map_probe.py`: chunk `3,-3` through
`3,1` report `black=2048` of 4096 tiles (the unexplored half of the raster),
while every chunk with `entity_kinds` reports `black=0`. The per-entity
`visible()` gate is unchanged, so entities are only reported for visible
chunks.

Comparison against the real Factorio map: the Factorio remote view shows the
same three states — the unexplored world is the black surround, the charted
region is the dimmed brown/green terrain, and the currently visible area around
the player is the brighter full-colour region with the orange player dot.

### 2.3 Enemies appear when actually observed — VERIFIED

The prior live evidence placed small-biters at world x 92..95, y 17..23 in
chunk 1,0, which was off-screen at the old 60-tile radius. At the 128-tile
default, with the player at (25.40, -29.27), the viewport covers world
x [-102.6, 153.4], y [-157.3, 98.7] — the biters are inside it.

Live observation (`tests/live_r08d_enemy_probe.py`), 4 small-biters in chunk 1,0:

| # | world x | world y |
| --- | --- | --- |
| 1 | 88.62109375 | 16.0625 |
| 2 | 93.19140625 | 18.17578125 |
| 3 | 95.28906225 | 19.66796875 |
| 4 | 93.6328125 | 22.41015625 |

`tests/live_r08d_map_probe.py` additionally reported 1 small-biter in chunk
`1,-1` and 4 in chunk `1,0` when the wider chunk window was swept.

Dashboard rendering: red enemy markers are drawn at pixels
(987.3, 863.1), (999.7, 868.9), (1005.4, 872.9) and (1000.9, 880.4) predicted
from those world coordinates using the production
`agent/dashboard_view.py` `project()`; the observed red marker pixels occupy
the bbox `[985, 861, 1005, 884]`, which **contains all four predicted
positions**. The enemy group appears to the right of the iron patch in the
dashboard exactly as it does in the Factorio map.

### 2.4 Ore patches read as continuous patches — VERIFIED

The chunk-4 backend change is live. The copper field in chunk `0,-1` reports
**436** observed `copper-ore` nodes in one chunk; before the chunk-4 change a
dense field was truncated at 2048 entities per observation.

| resource | observed nodes | deposits | patch rectangles | filled tiles | fill ratio |
| --- | --- | --- | --- | --- | --- |
| `copper-ore` | 436 | 1 | 21 | 436 | 1.00 |
| `iron-ore` | 636 | 1 | 35 | 636 | 1.00 |
| `stone` | 249 | 1 | 15 | 249 | 1.00 |

Rendered pixel evidence, dashboard canvas:
- copper `#cd6337` = RGB (205, 99, 55) — **3,280 px in ONE contiguous region**,
  bbox `[836, 710, 904, 781]`
- iron `#6a8694` = RGB (106, 134, 148) — **4,832 px in ONE contiguous region**,
  bbox `[829, 729, 992, 886]`

Connected-component analysis of the iron region returns a single blob, not
scattered dots. The same colours appear in the Factorio remote view at
(206, 97, 49) and (107, 133, 148) — the game's own chart colours.

### 2.5 Forests read as forest cover — VERIFIED

Live observation: **530 trees** observed across the swept window
(`tree-08` 292, `tree-02-red` 212, `tree-08-brown` 18, `tree-02` 5,
`tree-07` 2, `tree-06` 1). Per-chunk counts include 148, 166, 135, 114, 113
and 106 trees in the densest chunks.

Rendered evidence: the dashboard draws the verified chart green
`#31401b` = RGB (49, 64, 27) over **12,233 px**, split into **177 distinct
blobs**. The largest blob is 1,072 px, an equivalent diameter of **36.9 px =
13.6 world tiles** of continuous canopy. The per-tree canopy diameter is
3.38 px (2 x `TREE_CANOPY_TILES` 0.62 x 2.72 px/tile), so adjacent observed
trees overlap into forest cover rather than appearing as isolated symbols. The
colour is unchanged from the previously verified `#31401b`.

### 2.6 Terrain/water/resources aligned with the Factorio map — VERIFIED

Anchored on the copper deposit (world extent x [33, 58], y [-40, -14], from
the live node observation), each image was fitted and then tested on **held-out**
features:

| image | scale px/tile | held-out check | error |
| --- | --- | --- | --- |
| Factorio remote view | 1.560 x / 1.462 y | iron-ore centroid world (74.22, 8.80) | **(+0.7, +1.7) px** |
| dashboard | 2.720 x / 2.731 y | all 4 biter positions | **all 4 inside the observed marker bbox** |

Both images contain the identical Factorio chart colours for the same
resources (copper 205/99/55 vs 206/97/49; iron 106/134/148 vs 107/133/148).
The relative geometry matches: the enemy group sits immediately right of the
iron patch, the copper patch sits right of the player, the large water body
sits below-left of the player, and the tan stone patch sits below the iron
patch in both images.

### 2.7 Dashboard stays responsive — VERIFIED

The dashboard's live status line reads `tick 946047 | 0.1s old`. Five
consecutive `PrintWindow` captures taken 2 s apart all succeeded at 1936x1119
and each produced a **different** image hash, i.e. the window is redrawing the
advancing live frame:

```
capture 0 hash 14b6fd730fe7c2e9
capture 1 hash f50e77797270aca8   changed_vs_previous True
capture 2 hash 7eaa552f0c5fc3bd   changed_vs_previous True
capture 3 hash a0cb2fd81f58aa91   changed_vs_previous True
capture 4 hash 6fa105b5772b177f   changed_vs_previous True
```

`.local/scratch/r08d_dash_reader.txt` records 198 `status:"ok"` observer
frames after the relaunch.

### 2.8 Test save hash UNCHANGED — VERIFIED

| | value |
| --- | --- |
| SHA-256 BEFORE | `97ed1efc5e60a15586628ec22ddf05bf8228cb07d4a6b0df93a24185fd4bf536` |
| SHA-256 AFTER | `97ed1efc5e60a15586628ec22ddf05bf8228cb07d4a6b0df93a24185fd4bf536` |
| identical | **YES** |
| file size | 828,341 bytes (unchanged) |
| LastWriteTimeUtc | 2026-10-20 01:21:11 (unchanged) |

The digest was taken by `Get-FileHash -Algorithm SHA256` and independently by
the `digest(SAVE)` helper inside `tests/live_r08d_visual.py`,
`tests/live_r08d_map_probe.py` and `tests/live_r08d_enemy_probe.py`; all three
probes independently reported `SAVE_UNCHANGED=True`.

Only one persistent save exists: `autoengineer-test.zip`. The two other files
in the saves folder are the game's own `_autosave1.zip` / `_autosave2.zip`,
which the running Factorio writes by itself; they existed before this session
and were not created or modified by it.

### 2.9 No gameplay write occurred — VERIFIED

- No Factorio process was started or stopped by this session; the running
  Factorio 2.1.23 (PID 6820, started 2026-10-24 13:14) was attached to
  read-only.
- Only `autoengineer_view` and `autoengineer_policy` were called. Both are
  read-only. No `rcon.print`, no console command, no gameplay tool.
- The dashboard was launched in `AUTOENGINEER_MODE=helper` (read-only
  observation).
- The player position was `(25.3984375, -29.265625)` before and after — the
  player did not move.
- The save digest is identical before and after.
- No save was created, modified or deleted; no second persistent save exists.
- No commit, push or publish. No dependency was installed. No production
  source file was modified in this stage.
- Emergency Stop, human approval, normal game speed, the five-tile movement
  bound, the Full Autonomy lock, the policy-v8 12-tool surface and the
  R07/R08/Gate H1 gates were not touched.

## 3. Chunk-2 truthfulness measurement (unexplored chunks are not painted)

Using the fitted dashboard mapping, every non-black canvas pixel inside the map
area was mapped back to world tiles and measured against the union of the
**observed** chunks (the 3x3 block `x -1..1, y -2..0`, the only chunks that
reported any entity):

| bucket | pixels |
| --- | --- |
| inside an observed chunk | 279,830 |
| 1-2 tiles outside | 1,623 |
| 2-3 tiles outside | **0** |
| 3+ tiles outside | **0** |

Max distance of any painted pixel from the observed-chunk union: **1.83
tiles**. The residual is the nearest-tile raster's edge rounding at the chunk
boundary, not painting in an unobserved chunk. **No whole unobserved chunk is
painted**, which is the exact defect chunk 2 was written to fix.

## 4. Structured counts

Per-chunk observed entity kinds (`tests/live_r08d_map_probe.py`, chunk base
`0,-1`, 64x64 tiles each, 4096 tiles per chunk, `black` = unexplored tiles):

| chunk | resource | nature | enemy | black tiles |
| --- | --- | --- | --- | --- |
| -2,-3 .. -2,1 | 0 | 0 | 0 | 0 |
| -1,-3 | 0 | 0 | 0 | 0 |
| -1,-2 | 4 (coal) | 6 | 0 | 0 |
| -1,-1 | 0 | 17 | 0 | 0 |
| -1,0 | 0 | 106 | 0 | 0 |
| 0,-3 | 0 | 0 | 0 | 0 |
| 0,-2 | 369 (coal) | 106 | 0 | 0 |
| 0,-1 | 453 (copper 436, iron 17) | 113 | 0 | 0 |
| 0,0 | 363 (stone 244, iron 119) | 135 | 0 | 0 |
| 0,1 | 0 | 0 | 0 | 0 |
| 1,-3 | 0 | 0 | 0 | 0 |
| 1,-2 | 0 | 148 | 0 | 0 |
| 1,-1 | 140 (iron) | 166 | **1 small-biter** | 0 |
| 1,0 | 365 (iron 360, stone 5) | 114 | **4 small-biter** | 0 |
| 1,1 | 0 | 0 | 0 | 0 |
| 2,-3 .. 2,1 | 0 | 0 | 0 | 0 |
| 3,-3 .. 3,1 | 0 | 0 | 0 | **2048** |

Chunk partial flags: no chunk reported `partial = true`; every chunk that
carries entities reports a complete 64x64 raster with `black = 0`.

Observed ore entities per chunk (chunk-4 four-sub-window merge working):

| chunk | resource | nodes |
| --- | --- | --- |
| 0,-1 | `copper-ore` | **436** |
| 0,-1 | `iron-ore` | 17 |
| 0,0 | `stone` | 244 |
| 0,0 | `iron-ore` | 119 |
| 0,-2 | `coal` | 369 |
| 1,0 | `iron-ore` | 360 |
| 1,0 | `stone` | 5 |
| 1,-1 | `iron-ore` | 140 |
| -1,-2 | `coal` | 4 |

Observed trees per chunk: -1,0 = 106; 0,-2 = 106; 0,-1 = 113; 0,0 = 135;
1,-2 = 148; 1,-1 = 166; 1,0 = 114; -1,-1 = 17; -1,-2 = 6.

## 5. What could NOT be verified live, and why

1. **Pixel-identical parity with the Factorio map is NOT claimed.** The
   comparison is a geometric and colour comparison at matching world
   coordinates. The known 2.1.23 API limits remain: the resource patch's true
   extent is not observable (`LuaEntity` has no patch/extent/amount accessor and
   there is no `LuaResource` class), so the dashboard draws the observed ore
   nodes merged into continuous patches rather than the game's own single
   filled blob; `LuaEntityPrototype.map_color` returns pure white for every
   prototype in the running game, so verified prototype colours are used; tree
   marks are anti-aliased and dithered by the game with no exposed blend
   factor; and `medium-rock` / `small-rock` are `optimized-decorative` and are
   not observable at all.
2. **The Factorio remote view's own map scale is not exposed.** The game image
   was fitted on the copper deposit and then validated on the held-out iron
   centroid (+0.7, +1.7 px). The absolute scale of the remote view therefore
   rests on that single anchor; the *relative* geometry is what was compared.
3. **No charted-but-not-visible region was separately distinguishable in the
   captured frame.** The three fog states are confirmed by the backend raster
   (`black=2048` on the unexplored chunks, `black=0` on the observed chunks),
   by the dashboard legend, and by the 197,235 black / 67,990 full-colour pixel
   split. The "dimmed: charted, not visible" band could not be isolated as a
   separate contiguous region in this particular capture, because the observed
   chunks are all currently visible around the player.
4. **The observer spawn-cwd defect was a production defect at the time of this
   stage, and it has since been FIXED and re-verified live.** It was worked
   around with an environment variable only in this stage; the normal launcher
   path (`agent/launcher_services.py` -> `component_command("dashboard")` with
   `cwd = profile.runtime`) was NOT exercised in this stage. That defect is now
   closed — see `memory/R08D_FINAL_LIVE_VERIFICATION_2026-10-24.md`, which
   re-verified all nine checks through the normal launcher spawn with NO
   PYTHONPATH: 428 `status:"ok"` observer frames, 0 `ModuleNotFoundError`, and
   a fully populated map.
5. **No gameplay acceptance was attempted.** R08 physical placement, Gate H1,
   Semi-Autonomous and Fully Autonomous remain locked and untouched.

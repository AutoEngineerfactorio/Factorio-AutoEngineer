# Single-instance creative acceptance — 2026-10-27

**Status: PASS for isolated vanilla/Space Age single graphical host and read-only
Qt observation; NOT a 60-UPS guarantee with local AI or Pyanodons.**

## Scope and isolation
- User explicitly authorized a live creative-item test.
- One graphical Factorio 2.1.23.87750 process launched with `--host` and
  private loopback RCON. **No separate headless server or local LLM ran.**
- Original isolated save copied to per-run directory; creative items and the
  new `ae-live-creative` surface only affected the disposable save.
- Local mod directory copied per-run; corrected observation Lua used only in
  private mod copy. Canonical source and staged *test* mod are synchronized.
- First Lua-console permission warning was satisfied with a harmless marker
  probe before the one and only creative setup operation. **Normal launcher
  health/telemetry reads were registered mod commands, not console Lua.**
- Owned graphical host was closed after the test; source save SHA-256 matched.

## Reproduction and evidence
Harness: `tests/live_single_instance_creative.py`.
Final JSON evidence:
`.local/live-single-instance-creative/20261027-094523/result.json`.
Qt offscreen capture:
`.local/live-single-instance-creative/20261027-094523/qt-live-electrical.png`.
Private game log is kept only within the disposable run directory.

| Check | Result |
| --- | --- |
| Single graphical-host launched | YES |
| Separate headless server | NO |
| Registered launcher RCON health | PASS |
| Creative factory created | PASS |
| Live telemetry polls | 5 successful |
| Material flow rows | 18 |
| Rows with nonzero production/consumption | 3 |
| Observed electrical networks | 1 |
| Observed electrical generation | 186,000 W |
| Qt Electrical screenshot saved | YES |
| UPS before creative setup | 60.17 observed |
| UPS after creative setup | 60.04 observed |
| Original source save unchanged | YES |
| Process left running by harness | NONE |
| Harness reported errors | NONE |

This is **short-window, single-instance performance evidence**; it is not
an FPS/UPS guarantee for mega-factories, loaded Pyanodons, GPU inference or
concurrent CPU workloads.

## Defects resolved during acceptance
1. `agent/launcher_services.py:Rcon.health` sent achievement-sensitive
   `/silent-command`. It now uses `/autoengineer-observe status` with
   strict version/field checks and fail-closed readiness.
2. The live Qt telemetry adapter did not surface electrical network rows.
   `agent/qt_telemetry.py` now validates live network measurements and
   carries actual generation/consumption to the Qt model and history.
   Unknown/nonfinite rates are not turned into zero.
3. The 2.1.23 Lua observer erroneously read
   `LuaElectricSubNetwork.network_id`. The correct field is `id`;
   the corresponding `LuaElectricNetwork.flow_last_tick` still comes
   from the parent. Fixed `observation_telemetry.lua`, tested against a
   real active electrical network.
4. The creative harness erroneously called `set_recipe()` on an electric
   furnace. Furnace now receives ore without that invalid API call.
5. The staging copy in `.local/mod-test-mods/2.1.23` was synchronized
   (prior version backed up under `.local/live-single-instance-creative`).

## Offline verification
- Full Python suite: **2,159 tests, 0 failures, 148 skipped**.
- Changed-file Ruff and Pyright passed; chunk-guard verification passed.
- VS Code Problems still reported four existing diagnostics, including
  `tests/_qt_memory_probe.py`. The live harness no longer introduces
  a missing PySide6 import diagnostic; Problems gate remains separately
  blocked by the scratch-file issue.
- Offscreen Qt screenshot has missing font glyphs. A real visible desktop
  font/UI inspection remains pending.

## Follow-up
- Wire UPSGuard into real inference and cached observation schedules.
- Measure 60 UPS/FPS and CPU/GPU/VRAM while running one local coding AI.
- Run a separate isolated Pyanodons graphical-host creative acceptance.
- Verify visible desktop fonts and remaining Qt AI Helper workspaces.
- Keep Full Autonomous locked until its independent safety gates pass.

No Git commit/push and no user save/config modification were performed.

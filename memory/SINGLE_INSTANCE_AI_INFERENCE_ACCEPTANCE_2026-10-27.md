# AutoEngineer — single-host + local AI UPS milestone (2026-10-27)

**Result: PASS for one short vanilla/Space Age creative-save model-inference
acceptance. Not a 60-UPS guarantee and not Pyanodons acceptance.**

## Software changes
- New `agent/ups_inference.py`: registered `/autoengineer-observe status`
  RCON health tick sampler, four accepted readings separated by ~4.2s,
  minimum 12.6s observed near-60 UPS before **every new** HTTP completion.
  Paused, disconnected, invalid, severely slow and nonstandard-fast games
  refuse inference without sending an HTTP model request.
- `agent/supervised_agent.py`, `agent/live_planner.py`,
  `agent/ai_movement.py`: all three game-attached inference HTTP call
  sites use the same guarded context manager. No gameplay permissions
  changed, and Full Autonomous remains locked.
- `agent/qt_observation_bridge.py`: **offline-tested** adaptive status
  and telemetry schedule from already received status game ticks, no extra
  RCON poller or background catalog scan. 2s healthy, 4s unknown,
  5s degraded and 10s critical. A status transport error resets to unknown.
- New test coverage: `tests/test_ups_inference.py` and additions to
  `tests/test_movement_proposals.py` and
  `tests/test_qt_observation_bridge.py`.
- `tests/live_ai_probe.py` adds opt-in one-model acceptance to the already
  authorized disposable graphical-host creative harness. Use only
  `python -B -u tests/live_single_instance_creative.py --with-ai`.

## Real test (isolated vanilla / Space Age, Factorio 2.1.23)
Evidence: `.local/live-single-instance-creative/20261027-102817/result.json`.
Source save and installed mod remained unchanged. Game and llama-server
processes were stopped by their owning harness.

| Measurement | Recorded result |
| --- | --- |
| One graphical host / separate headless server | 1 / 0 |
| Creative setup, registered health, Qt telemetry render | PASS |
| Flows / active flows / electricity networks | 18 / 3 / 1 |
| Game baseline pre/post creative before model | 60.17 / 60.04 UPS |
| FrogNano-4B-2609 Q4_K_M | One real successful 48-token completion |
| UPS with model loaded, before request | 59.66 |
| UPS during admission + model response, average | 60.03 |
| Lowest sampled UPS during that interval | 59.11 |
| Model process peak resident RAM | 2762.8 MB |
| Timed request including 12.6s admission samples | 13.3s |
| Observed game tick samples in model benchmark | 13 |
| Source save hash unchanged; test errors | YES; NONE |

The AI test only covers a single short text completion; it does not
exercise sustained token generation or factory-scale planning. No
reliable game FPS, GPU-utilization, or GPU VRAM series were gathered.
The inference gate blocks **new** requests; it cannot yet cancel one
mid-generation. No global cross-process model queue yet.

## Verification and known QA
- Complete offline suite after all code changes: **2,173 tests,
  0 failures, 148 skipped**.
- Changed-file Ruff and Pyright: PASS (0 Pyright issues).
- Chunk edit-safety verifications: PASS on inference stages and Qt
  observer initial stage; late observer corrections were also
  regression-tested and linted after verification.
- VS Code Problems export remains separately blocked by **4 errors,
  0 warnings**, including temporary `tests/_qt_memory_probe.py`.
  No diagnostics were suppressed or claimed cleared.
- No Git commit, push, reset, cleaning or switch of default launcher.
- The Qt offscreen screenshots show missing glyphs; native visible
  Windows visual acceptance is still outstanding.

## Next work
1. Real full-Pyanodons disposable graphical host plus local model
   stress, with actual game update-time/UPS and GUI FPS.
2. Global single-LLM scheduling with interrupt/abort capability when
   game UPS degrades during a long inference.
3. Profile-specific cache/poll tuning and benchmark of new adaptive
   Qt observer under sustained load.
4. Proper Windows-visible fonts and dashboard workspace parity.

Do not present offline synthetic results as live or unlock Full
Autonomous on the strength of this Helper-only acceptance.

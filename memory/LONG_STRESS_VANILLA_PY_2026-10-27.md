# Sustained local AI + Factorio GUI-host stress — 2026-10-27

**Status: BOTH PASSED.** Tested on authorized Windows host
DESKTOP-QH3ADGJ using Factorio 2.1.23.87750, one graphical
host at a time, and one FrogNano-4B-2609-Q4_K_M local llama.cpp worker.
Each run performed **300 seconds of repeated live local inference**
after graphical game startup, a 22-second baseline and model loading.
There was no headless server, other game instance, or gameplay write.

## Evidence (private, disposable test runs)
- Vanilla / Space Age:
  `.local/live-long-stress/vanilla-20261027-105218/result.json`
  and `samples.json`
- Full Pyanodons:
  `.local/live-long-stress/py-20261027-110005/result.json`
  and `samples.json`
- Harness: `tests/live_long_stress.py --profile vanilla|py --seconds 300`
- Isolated original saves: `.local/launcher-profiles/2.1.23/data/saves/autoengineer-test.zip`
  and `autoengineer-test modded.zip`; SHA-256 unchanged in both runs.
- Private per-run host/model logs and authentication copies stay in
  ignored `.local` directories; never print, publish, or commit them.

| Metric | Vanilla/Space Age | Full Pyanodons |
| --- | ---: | ---: |
| Enabled mod count | 6 | 30 |
| pY suite present | no | yes |
| Baseline avg/min UPS, game alone | 60.03 / 60.02 | 60.03 / 60.02 |
| Repeated-AI load duration | 300 s | 300 s |
| Load UPS intervals | 156 | 156 |
| Load average UPS | **60.00** | **60.00** |
| Load minimum UPS | **59.58** | **59.55** |
| Load UPS 5th percentile | 59.58 | 59.58 |
| Load UPS intervals below 59 / 58 | 0 / 0 | 0 / 0 |
| Successful AI responses | 20 / 20 | 20 / 20 |
| Model generated tokens | 5120 | 5120 |
| Governor deferrals / test errors | 0 / 0 | 0 / 0 |
| Game peak process resident RAM | 1210.9 MB | 1336.4 MB |
| Model peak process resident RAM | 5932.1 MB | 5932.4 MB |
| Source save hash unchanged | yes | yes |
| Owned Factorio & llama processes cleaned up | yes | yes |
| Verdict | PASS | PASS |

### What this demonstrates
- A single Factorio 2.1.23 graphical multiplayer-host session can
  coexist with local llama.cpp GPU inference while maintaining
  approximately 60 UPS **for these two disposable small-factory saves**.
- The guarded inference boundary admitted repeated requests at normal
  game speed; one local model process was used and cleaned up per run.
- The full pY **mod set** genuinely loaded (30 enabled mods, no Space Age)
  and a Pyanodons save was used. This is **not** a full, built-out
  Pyanodons megabase benchmark.
- The UPS values are computed from registered live game ticks sampled
  about every two seconds. The results are tick-rate observations,
  not screenshots, GUI FPS, or detailed per-tick simulation profiling.
- The 300-second inference interval includes the governor's admission
  time, and each completion was capped at 256 generated tokens. The
  game was *not* subjected to uninterrupted maximum-throughput AI load.
- The sampler used registered **status** observations. The harness
  does not claim the Qt production/electrical renderer or recipe
  catalog was live-stressed simultaneously; that requires a later test.
- GPU utilization, actual VRAM residency and rendered FPS were not
  collected. Process RAM should not be confused with GPU VRAM.

## Safety and offline QA
- No raw Lua, creative-item cheat, autonomous gameplay action, file
  deletion, or change to an existing save in these two stress runs.
- Original saves compared SHA-256 before and after.
- Harness refuses unrelated running Factorio/llama-server PIDs,
  cleans up only its owned processes, and uses private loopback RCON.
- The harness is in `tests/live_long_stress.py` with
  `tests/test_live_long_stress.py` contract/statistics tests.
- Ruff, Pyright, edit chunk guard PASS.
- Full offline suite: **2,177 tests, 0 failures, 148 skipped**.
- VS Code Problems gate is independently **BLOCKED** on four diagnostic
  entries, including a previously known temporary Qt memory probe.
- Work not committed, pushed, or deployed as the launcher default.

## Recommended next tests
1. Sustain AI Helper + Qt observation and historical charts, real
   recipe/research queries, and modded catalog pagination together.
2. Run a large active-production Pyanodons save with many assembling
   machines, rails, bots, fluids, surfaces and byproducts.
3. Collect Windows GPU dedicated VRAM/utilization and actual
   graphical FPS, plus per-tick Factorio update time.
4. Add a globally coordinated inference queue and abort/interrupt for
   already running inference when UPS degrades.
5. Distinguish deliberately accelerated TimeTools speed from normal
   UPS headroom, retaining the existing fail-closed policy.

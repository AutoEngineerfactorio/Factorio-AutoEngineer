# AutoEngineer creative-fluid pY blueprint stress — 2026-10-27

**Result: PASS**, five minutes of sustained active machinery and local AI
inference on the authorized disposable full-Pyanodons Factorio 2.1.23
graphical host. No dedicated server or second Factorio process.

## Confirmed previous blocker
Prior run: `.local/live-long-stress/py-20261027-120851/result.json`
placed 4,900 entities (four full blueprint copies), but working counts
fell from 144 distilators + 24 vacuum pumps to 0 + 0. It correctly
reported partial. The former fluid diagnostics accessed deleted
`LuaEntity.fluidbox`; Factorio **2.1 removed that property** in favor of
`LuaEntity.insert_fluid`, `extract_fluid`, `get_fluid`, etc.

The separate `tests/live_py_creative_fluid.py` wrapper now feeds all
live recipe fluid ingredients and extracts product fluids from the
distilators and vacuum pumps **only** on a disposable named test surface
`ae-py-blueprint-stress`. It uses an independent loopback RCON connection
and bounded 5-second checks; aborts a newly requested inference if
working machinery drops below 50 for three successive fluid samples.
No existing `tests/live_long_stress.py` or
`tests/live_blueprint_direct.py` code was changed: those files were
locked under another agent's active chunk checkpoint
`270f22c805e94144b8fc64666288a2db`.

## Real run and evidence
- Command: `python -B -u tests/live_py_creative_fluid.py --replicas 4 --seconds 300`
- Game: Factorio 2.1.23, **30 enabled mods**, full Pyanodons without
  Space Age; one graphical host on copied `autoengineer-test modded.zip`.
- Blueprint: previously reviewed Pyanodons oxygen/nitrogen production,
  `https://factoriobin.com/post/u1wmtx/44`; verified SHA-256:
  `959a1b82e9ca7620a64c006eb3ba87d65d3bc8d105758d5c83636ab23907f46f`
- Evidence:
  `.local/live-long-stress/py-20261027-132033/result.json`,
  `.local/live-long-stress/py-20261027-132033/samples.json`,
  `.local/live-long-stress/py-20261027-132033/creative-fluid.json`.
- Original source save SHA-256 unchanged. Owned Factorio and llama
  processes were both closed, without touching unrelated processes.

| Metric | Observed |
| --- | ---: |
| Blueprint copies | 4 |
| Entities placed | 4,900 / 4,900 |
| Distilators / vacuum pumps | 288 / 24 |
| Working before and after | 312 / 312 |
| Working machines across 68 fluid samples | **minimum 312 / 312** |
| Creative fluid input | 1,108,167 fluid units, accumulated |
| Creative fluid output drained | 2,200,541 fluid units, accumulated |
| Fluid errors / reported stalls | 0 / 0 |
| AI request successes | 17 |
| Tokens generated | 4,352 |
| Requested AI load duration | 300 seconds |
| Average / minimum sampled UPS | **60.00 / 59.55** |
| Sampled intervals below 59 UPS | 0 |
| Test verdict | PASS |
| Original save unchanged | YES |

Creative input automatically identified `pressured-air` from the live
recipe ingredients. Product fluid names included oxygen, nitrogen,
purest-nitrogen-gas and pressured-air. Source and sink methods were
verified against the actual game rather than inferred from blueprint
entity placement.

## Accuracy limits
- This proves performance under **sustained creative input/output**
  operation of the actual blueprint machinery; it does **not** prove
  self-sufficient input logistics, water/air supply routing, output
  storage or belt throughput. Creatively extracting products can bypass
  real downstream backpressure.
- UPS is derived from real registered game ticks, not GUI FPS.
  No dedicated GPU VRAM or rendered FPS series were gathered.
- The test used one local FrogNano model and short 256-token capped
  sequential requests. Full AI Helper + Qt catalog and graphs running
  concurrently was not part of this run.
- The old active code edit checkpoint still exists and was **not**
  force-released or overwritten. This independent test bypasses it.
- No source tree reset/clean/commit/push was performed.
- Unit tests for the new harness: 4 passed; targeted blueprint and stress
  tests: 10 passed; Ruff and Pyright: 0 errors.

## Next options
1. Run real fluid **logistics/backpressure** checks, e.g. visible
   infinity-pipe source/sink and actual pipe connections instead of
   direct machine injection/extraction.
2. Benchmark Qt charts, recipe page queries and electrical telemetry
   while this 4,900-entity factory is operating and local AI runs.
3. Add FPS/GPU/VRAM telemetry for graphics-cost validation.

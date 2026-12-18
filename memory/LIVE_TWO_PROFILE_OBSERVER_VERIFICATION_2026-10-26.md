# R06/R08 two-profile live observer verification — 2026-10-26

## Scope and provenance

Authorized by user in this chat: bounded **read-only live tests** on the two Factorio 2.1.23 isolated profiles. Tests used separate disposable save copies, the restricted backend in AI Helper mode, and existing authenticated profiles. No crafting, placement, mining, research, cheat commands, or changes to canonical saves. No git commit or push. Both original save SHA-256 values were unchanged after the respective test runs. All test-created Factorio server and client processes were stopped; no Factorio process was left running.

Verified game executable:
`D:\AI\Factorio-Isolated-2.1.23\Factorio_2.1.22\bin\x64\factorio.exe`
Windows file version 2.1.23.87750. The inner folder name 2.1.22 is stale.

Isolated backend rebuilt from current patch using `python -B tests/build_isolated_backend.py`: pristine upstream f2fca617; `APPLY_EXIT=0`, `RESTORE_EXIT=0`, `BUILD_EXIT=0`, 0 warnings and 0 errors, DLL 782,848 bytes. 13 MCP tools exposed in live sessions.

Evidence reports (locally ignored test artifacts):
- `.local/live-pillow-2.1.23/evidence/approved-live-perf-20261026-retry2/summary.json` — Pyanodons.
- `.local/live-pillow-2.1.23/evidence/approved-live-perf-20261026-vanilla-diagnostic/summary.json` — vanilla/Space Age.
- `.local/live-pillow-2.1.23/evidence/approved-live-perf-20261026/summary.json` — initial cold-start/time-out; do NOT confuse with the successful retry.

## Pyanodons live results

Mod directory: `.local/mod-test-mods/2.1.23`. Full pY components and TimeTools verified in server log, input guard `autoengineer-input_2.1.23` loaded. Space Age disabled. The canonical modded save `autoengineer-test modded.zip` remained byte-identical to before test.

- Connected and entered Factorio `InGame` with existing persistent auth profile `.local/live-pillow-2.1.23/client-profile`, no sign-in requested.
- **Repeated client login test passed:** one client joined in 30.03s, was stopped, second client with SAME persistent profile joined in 30.01s; no new login profile created.
- First session `autoengineer_view(noCatalog=True)`: 0.8505 and 0.8297 seconds wall time.
- Second session fast view: 0.8402 and 0.8342 seconds wall time.
- `capabilities` and `catalog_status` were absent (not an empty catalog) on the fast view as designed.
- An **explicit single catalog page** (`autoengineer_view(catalogPage=1,catalogPageSize=32)`) took 2.93 seconds end-to-end; status `ok`, declared recipes 10,146, first page 256 machine entries and 5 excluded recipes. NOT a complete multi-page sweep.
- `autoengineer_telemetry` returned `is_error=True`, twice (both sessions). **No successful telemetry sample**. Caller saw generic MCP invocation error, not usable details.
- No directly recorded Factorio UPS/FPS or frame times. End-to-end MCP latency is not game-tick execution time.

## Vanilla/Space Age live results

Mod directory: `D:\AI\Factorio-Isolated-2.1.23\Factorio_2.1.22\mods`. Space Age enabled, no Pyanodons. Input guard loaded per server log. Canonical `autoengineer-test.zip` remained byte-identical.

- FIRST cold-start attempt used `.local/launcher-profiles/2.1.23/data` for the GUI client; graphical sprite loading lasted past the bounded join wait and was not a successful observation test. The disposable test server and client were stopped.
- CORRECTED: use the standalone portable GUI config `D:\AI\Factorio-Isolated-2.1.23\Factorio_2.1.22\config\config.ini` and its existing portable `player-data.json`. It holds a non-empty authentication token and an existing crop-cache, preserving the proper vanilla profile.
- Client joined in 17.02s without a sign-in prompt in latest diagnostic run.
- Fast view (`noCatalog=True`) 1.1196 and 0.8079 seconds, catalog omitted correctly.
- Explicit one catalog page: 2.5888 seconds, `status=ok`, declared recipes 662, 18 machine entries in first-page payload.
- `autoengineer_telemetry` returned MCP `is_error=True`, same as Pyanodons. Exact sanitized text: `An error occurred invoking 'autoengineer_telemetry'.`
- A previous run returned `status=unavailable` immediately after joining; subsequent run succeeded. The view's requirement for one connected player with a character should be checked for readiness, rather than treating multiplayer socket join as full player readiness.
- No direct UPS/FPS baseline, no in-game GUI command invocation performed.

## Important discoveries and next steps

1. **Live reproducible telemetry tool invocation failure in BOTH profiles.** Do not mark the telemetry/redesign phase complete. Diagnose MCP invocation path, exact server exception, restricted tool dispatch, Lua command/runtime API, and readiness; add a live regression verifying `status=ok` and sampled/power field semantics. Do not print credentials or full RCON command strings.
2. **Fast dashboard no-catalog path works live**, with correct absent-catalog semantics. Observe effective end-to-end speed advantage versus explicit catalog paging; numbers here are wall-clock seconds, not pure Lua CPU-s, FPS, or UPS.
3. **Persistent login reuse proven** for Pyanodons (two actual connected sessions), and vanilla using its own portable authenticated profile.
4. **Factorio log join detector:** `PlayerJoinGame` followed by `newState(InGame)` is valid Factorio 2.1.23 evidence. A harness waiting only for the literal phrase `joined the game` is defective and falsely times out. Correct future tests to accept the real 2.1.23 log format and separately confirm player/character readiness.
5. Test harness `.local/live-pillow-2.1.23/evidence/approved-live-perf-20261026.py` is a disposable investigation artifact, not a production launcher. Use the two canonical profiles from `memory/FACTORIO_TEST_PROFILE_ROUTING.md`.
6. **No whole-game UPS reduction established.** Next performance acceptance needs identical-workload game update/UPS measurements with AutoEngineer off, fast view on, telemetry on (after repair), and map+catalog on, preferably both profiles and under supervised GUI instrumentation.
7. No complete Pyanodons excluded-recipe sweep in this test, and live machine speeds/module slots were not independently tallied. Do not infer all 256 machine speeds are observed merely because 256 machine entries were returned.
8. Existing uncommitted source and other agents' files were untouched during this live test, except new evidence files in .local and this checkpoint.

Outcome: **PARTIAL LIVE PASS** (two valid profiles, the command mod loaded, persistent authentication reuse, backend fast path and one-page catalog). **BLOCKED** (telemetry invocation error, exact UPS/FPS measurement and subsequent production-scale acceptance). Do not call the entire backend redesign or R06 rate-planning live acceptance complete.

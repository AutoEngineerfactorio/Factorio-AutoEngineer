# Factorio AutoEngineer — Test Profile Routing (verified 2026-10-26)

## Exactly TWO active Factorio 2.1.23 test profiles

1. **Vanilla + Space Age:** the portable GUI profile, whose own mods directory is `D:\AI\Factorio-Isolated-2.1.23\Factorio_2.1.22\mods`. Its existing portable `player-data.json` is authenticated; do not create a new login for every test.
2. **Modded Pyanodons:** `D:\AI\Factorio-AutoEngineer-Source\.local\mod-test-mods\2.1.23`, with the one persistent authenticated test client at `D:\AI\Factorio-AutoEngineer-Source\.local\live-pillow-2.1.23\client-profile`. Use `tests/r06_live_environment.py:prepare_client_profile` to reuse it.

**Both** have `autoengineer-input_2.1.23` installed and enabled (verified by matching SHA-256 of `control.lua`). These are two *active gameplay/mod configurations*, not two different binaries. Keep old 2.0.77 and 2.1.22 installations as archived cross-version compatibility assets; do not select them in standard MiniMax tests. Do not create a third per-run profile or copy authentication into every evidence folder.

## Do not confuse the executable with the mod profile

The executable at `D:\AI\Factorio-Isolated-2.1.23\Factorio_2.1.22\bin\x64\factorio.exe` is **Factorio 2.1.23.87750**, verified from the Windows file version and Factorio logs. The inner directory name is stale, not the actual game version.

### GUI Space Age profile (visual/dashboard and human command-mod checks)

- Executable: `D:\AI\Factorio-Isolated-2.1.23\Factorio_2.1.22\bin\x64\factorio.exe`
- Portable GUI mods: `D:\AI\Factorio-Isolated-2.1.23\Factorio_2.1.22\mods`
- Mod: `autoengineer-input_2.1.23` installed here on 2026-10-26, with `mod-list.json` entry `autoengineer-input: true`, independently verified control.lua hash.
- Space Age is enabled in the GUI mod-list. This is **not** the Pyanodons mod profile.
- Mod commands: `/autoengineer-status` (read-only status) and `/autoengineer-takeover` (human-control safety takeover). The mod is an input guard, not an unrestricted Factorio developer command executor.
- Mod installation/config is verified on disk. A fresh **in-game GUI startup and command registration test has not yet happened**.

### Isolated Pyanodons profile (large-modpack R06 stress test)

- Same verified 2.1.23 executable.
- **Explicit mod directory**: `D:\AI\Factorio-AutoEngineer-Source\.local\mod-test-mods\2.1.23`
- Has full Pyanodons, TimeTools, and `autoengineer-input_2.1.23`; the mod-list enables AutoEngineer input and has `space-age: false`.
- Historical server log `D:\AI\Factorio-AutoEngineer-Source\.local\live-pillow-2.1.23\server\data\factorio-current.log` confirms `Loading mod autoengineer-input 2.1.23`.
- R06 harness paths `tests/r06_live_environment.py` and `tests/r06_live_catalog_sweep.py` explicitly select this mod directory with `--mod-directory`. They prove Pyanodons catalog behavior; they do **not** prove GUI Space Age command visibility.

### Archived 2.1.22 compatibility assets (NOT a third active profile)

- `D:\AI\Factorio-Isolated-2.1.22\Factorio_2.1.22\bin\x64\factorio.exe` has Windows version `2.1.22.87719`.
- Its isolated mod dir is `D:\AI\Factorio-AutoEngineer-Source\.local\mod-test-mods\2.1.22`.
- Do not use for 2.1.23 acceptance unless the test explicitly targets cross-version compatibility.

## Authentication reuse, not repeated sign-in

- `tests/r06_live_catalog_sweep.py`, `tests/live_modded_catalog_verify.py`, and `tests/live_r06_game_side_verify.py` use the same `r06_live_environment.prepare_client_profile` for Pyanodons; no new evidence/client-data directory per test.
- The persistent modded profile and GUI portable profile each retain their own game-managed authentication state. Never print, log, commit, or expose a `service-token` value.
- Existing token *presence* is verified; actual continued server authentication requires a separately authorized future startup check. If a token is revoked or expires, report that and ask for **one** GUI sign-in to refresh it; never silently mint another profile.
- Do not clear or delete `.local/live-pillow-2.1.23/client-profile`. Test-run evidence files may have distinct names, but they must not contain independent login state.

## Non-negotiable preflight before any MiniMax/Zoo/ChatGPT Factorio test

1. State which of the **two active 2.1.23 profiles** is under test: **Vanilla/Space Age** or **Pyanodons**. Older compatibility binaries are not regular test profiles.
2. Display executable path and verified file version; identify the mod directory from the exact launch args (`--mod-directory`) or configured portable default.
3. Inspect the chosen mod-list and confirm `autoengineer-input` enabled. Confirm the corresponding versioned folder and `info.json` are present. Do not confuse source folders with installed mods.
4. For GUI/input commands and dashboard interaction, tests must actually open and observe the GUI profile (with separate authorization); headless RCON-only sweeps are insufficient.
5. For modded stress tests, explicitly point both server and client at the same isolated Pyanodons mod directory.
6. Report save path and destination (not secret values); do not replace saves, delete mod profiles, restart a running server or run game commands without separately authorized scope.
7. Avoid duplicating mod code and avoid mixing Space Age and Pyanodons mod lists in the same directory.
8. An on-disk enabled mod is **not** proof its commands are registered live: confirm by a matching fresh startup log and benign `/autoengineer-status` after the user authorizes launching the game.

2026-10-26 corrective action: an unchanged copy of the tracked 2.1.23 command/input mod was installed into the portable GUI mod directory and enabled. Previous GUI mod-list saved at `D:\AI\Factorio-AutoEngineer-Source\.local\gui-2.1.23-mod-list-before-input.json`. Pyanodons test mods were left unchanged. No Factorio process was running or started; no save was written.

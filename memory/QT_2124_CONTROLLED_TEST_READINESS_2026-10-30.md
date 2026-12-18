# AutoEngineer Qt / Factorio 2.1.24 controlled-test readiness — 2026-10-30

## Current status
**READY FOR CONTROLLED HANDS-ON TESTING** of the Qt shell, read-only AI Helper/planner, supported blueprint generation, save/stop lifecycle and disposable physical smoke fixtures. **NOT YET FULL PHASE D FEATURE ACCEPTANCE** for parallel high-rate belt/pump/underground/recycling end-to-end construction.

## Version
- Steam Factorio **2.1.24 build 87808** observed directly from installed executable.
- Legacy isolated executable remains **2.1.23 build 87750**, preserved.
- `agent/factorio_profiles.py` SUPPORTED_GAME_VERSION updated to **2.1.24**.
- Existing mod `autoengineer-input_2.1.23` declares Factorio 2.1, base >= 2.1.23; physically loaded on 2.1.24 in tests. Do not rename or rewrite historic fixtures without validating all release paths.

## Successful gates
- **3,208 tests passed** full suite after active version update (2026-10-30).
- Ruff clean; Pyright **0 errors, 0 warnings**; git diff --check passed.
- Qt source offscreen startup remained alive 4 seconds (test explicitly terminated it).
- Steam 2.1.24 disposable save: registered /autoengineer-save, actual valid ZIP write, RCON reconnect, and GameSession.stop for owned process passed; evidence `.local/qt-2124-acceptance/20261030-173648/result.json`.
- Steam 2.1.24 physical blueprint ghosts: 32/32 placed and revived, two machines with recipes assigned; evidence `.local/phase-d-2124-physical-smoke/20261030-173722/result.json`.
- Steam 2.1.24 isolated water/crude oil networks: 12 pipes placed, 100 units each reached destination; evidence `.local/phase-d-2124-physical-smoke/20261030-173754/result.json`.
- Steam 2.1.24 pY snapshot multi-material: 21/21 entities placed; phenol and coke crafted/stored, about 59.98 ticks/s over 42 seconds; evidence `.local/phase-d-2124-physical-smoke/20261030-173812/result.json`. This uses archived pY g16 fixture, not a fresh full 2.1.24 observation catalog.
- No Factorio process left running at final check.

## Manual testing path
`cd /d D:\AI\Factorio-AutoEngineer-Source`
`.venv\Scripts\python.exe agent\qt_desktop_entry.py`

Use an isolated profile and disposable copy of a save. Launch/Stop through the authoritative Qt ProfileBar; stop only an owned session after the loaded save can be verified on disk. AI Stop remains separate in the header. Never run test commands against a user-owned Steam session.

## Explicit unverified / restricted
- High-throughput physically separate lane inserter endpoints, splitter throughput, and measured belt rate.
- Fluidbox machine-integration, pumps, underground pipes, underground belts.
- Complete catalyst/recycling loops, byproduct overflow, energized generator performance at scale.
- Fresh 2.1.24 full vanilla AND Pyanodons observed catalogs and stress with large factory 60 UPS.
- Packaged unsigned GUI blocked by Windows Code Integrity policy; use the tested Qt source launcher.
- Physical tests are headless isolated server + backend path; not automated real interactive mouse-click acceptance of every Qt Designer control.

## Policy
Keep source-only Qt development, preserve existing dirty tree, never bypass Windows app-control policy, no commits or resets by this checkpoint.

# Qt migration final acceptance — 2026-10-30

Project: D:\AI\Factorio-AutoEngineer-Source
Factorio target: 2.1.23 (build 87750)
Status: **Code migration + source/live acceptance passed; packaged GUI execution BLOCKED by Windows Code Integrity policy.**

## Completed changes
- Primary source launcher: Qt/PySide6, no Tk launch path.
- Packaged GUI points to qt_desktop_entry.py, worker to qt_worker_entry.py.
- Qt ProfileBar is the authoritative game-session owner. Competing CommandCenter Supervisor removed.
- Registered mod command /autoengineer-save added and staged for vanilla and pY; acknowledges request only, not completion.
- GameSession save-before-stop requires stable, updated, valid ZIP on the explicitly loaded profile save path; unverified saves leave game running.
- Pure Qt geometry extracted from former Tk dashboard; shared catalog, inventory and raster functions extracted to toolkit-independent files.
- **33 legacy UI/test/diagnostic files removed from active tree**, copied to .local/qt-legacy-archive-20261030/ with manifest.
- No tkinter imports reachable from Qt desktop or worker entrypoint (static dependency graph).

## Automated acceptance
- **3,208 tests passed**, full `pytest tests -q --disable-warnings --maxfail=1` run at 2026-10-30, ~127 sec.
- Ruff: All checks passed.
- Pyright: 0 errors, 0 warnings, 0 informations.
- Qt source offscreen launch: remained alive for 4 seconds (terminated by test itself).
- PyInstaller clean build: both binaries built successfully under .local/qt-migration-dist/AutoEngineer.
- Frozen worker --help: launched successfully.

## Actual live tests, isolated headless game only
- Pyanodons disposable 2.1.23: .local/qt-save-acceptance/20261030-164127/result.json.
- Vanilla disposable 2.1.23: .local/qt-vanilla-acceptance/20261030-165705/result.json.
- In both cases: registered save requested, the **copied disposable ZIP changed on disk**, fresh RCON connection succeeded, and `GameSession.stop(confirm=True)` terminated only its owned test process. No original save or Steam process was operated on.
- Production Qt GUI interactions tested by fakes and source offscreen launch, **not** interactive live GUI clicks against game.

## Remaining external blocker
- Windows Code Integrity denied execution of the unsigned packaged GUI with WinError 4551.
- Code Integrity Operational event **3077** at 2026-10-30 17:00:15 reports AutoEngineer.exe did not meet **Enterprise signing level requirements** / policy ID 0283ac0f-fff1-49ae-ada1-8a933130cad6.
- Event 3033 corroborates the signing requirement.
- Do NOT circumvent or weaken Windows application-control policy. Use an appropriately authorized enterprise code-signing pipeline/certificate or approved application packaging/deployment workflow; until then run the source Qt app.
- Packaged GUI interactive launch is **not accepted** until the environment approves the executable.

## Safety
No resets/cleans/commits of the existing dirty tree. Temporary mod copies and save tests isolated. Legacy backups retained locally.

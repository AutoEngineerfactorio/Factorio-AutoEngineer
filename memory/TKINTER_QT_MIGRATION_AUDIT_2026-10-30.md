# AutoEngineer Tkinter → Qt migration audit — 2026-10-30

Workspace: D:\AI\Factorio-AutoEngineer-Source. Audit only; no removals or launcher switch.

## Confirmed findings
- 7 Python agent files import tkinter or the Tk dashboard (including the Qt-named qt_map_scene.py; inspect for type-only cross-reference before removal).
- 18 tests/scripts import tkinter or dashboard_view, including legacy dashboard visual/inventory/map tests and two Qt-named test files with cross-dependencies.
- Tk UI: agent/launcher_app.py (342 lines), agent/autoengineer_dashboard.py (1197 lines), dashboard_view.py, planning_view.py, telemetry_view.py, factorio_theme.py.
- Qt application entry: agent/qt_desktop_entry.py; agent/qt_shell.py (1603 lines) and Qt blueprint, inventory, map, observation, helper and control-center modules.
- Production runtime still maps 'dashboard' and 'backend_check' in agent/app_runtime.py to agent/launcher_app.py; source-mode default remains Tk. The Qt shell is separately launchable.
- Docs/PROTOTYPE_SETUP.md still directs starting autoengineer_dashboard.py.
- Approved dashboard contract (docs/APPROVED_DASHBOARD_IMPLEMENTATION_2026-10-28.md) explicitly says Qt is the target and launcher switch is *not yet complete*.
- Prior failures of tests/test_dashboard_inventory_view.py were associated with intermittent Tk init.tcl initialization; these tests cover the legacy UI, not a Qt bug.

## Migration sequencing and safety
1. Freeze legacy Tk UX; do not expand it further.
2. Compare operational capabilities of launcher_app.py and autoengineer_dashboard.py with Qt shell: supervised start/stop/save/authorization, observer lifecycle, user confirmation, settings, error reporting, and profile isolation.
3. Add equivalent Qt tests for any missing capabilities; preserve shared non-UI planners, observers, telemetry, and backend.
4. Switch source and packaged launcher routing only once controlled Qt lifecycle tests pass, keeping reversible configuration/rollback.
5. Migrate or retire Tk UI tests with replacement Qt coverage; Qt-named tests importing Tk need special inspection rather than blind deletion.
6. Update docs, packaging, rules, and entrypoint references. Remove unused Tk dependencies only after reference/coverage audit.
7. Run full regression in isolated process groups to avoid Tk/Qt interpreter/shared GUI test state contamination; no intentional suppression of real failures.
8. Run isolated vanilla and Pyanodons live Qt read-only/operational acceptance before deleting legacy fallback.

## Status
AUDIT COMPLETE — MIGRATION NOT EXECUTED.
No assumptions that Qt has parity or that dashboard start/stop/save are currently implemented.

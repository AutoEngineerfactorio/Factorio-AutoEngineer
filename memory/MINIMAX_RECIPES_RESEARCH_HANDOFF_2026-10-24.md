# MiniMax / Zoo Code — Recipe & Research Correctness Task
Date: 2026-10-24
Repository: D:\AI\Factorio-AutoEngineer-Source
Branch: main
Scope: **recipes and research ONLY**; a separate agent owns the dashboard redesign.

## Mission
Make the AI Helper's recipe/research catalog, research gating and production calculations correct for Factorio 2.1.23, including Space Age, quality, alternate recipes and heavily modded Pyanodons production chains. Preserve facts from the live game; never invent unlocked recipes, ingredients, productivity, technology status or recipe availability.

## First inspection (read-only)
1. Read docs/CODING_QUALITY_RULES.md, memory/SESSION_CHECKPOINT.md and current recipe/research roadmap. Inspect agent/planning_view.py, agent/read_only_planning.py, agent/production_solver.py, agent/recipe_material_planner.py, agent/catalog_assembly.py, tests and the backend's catalog adapter.
2. Produce a gap matrix for catalog pagination/completeness, actual researched/unlocked status, disabled/hidden recipes, technology prerequisites, quality, crafting categories, modules and beacons, fluid temperatures/byproducts, recycling, surfaces and modded progression.
3. Identify source-of-truth provenance for every field. Do not infer missing game data as an observed value.

## Implementation
- Work in short verified chunks per memory/chunk_guard.py and repository coding rules; each source fix includes a focused regression test.
- Prioritize correctness before UI and speed. Exercise vanilla + Space Age first, then full pY benchmark from its isolated profile when configured.
- Ensure the recipe list and technology list are same-tick, fully paginated or marked partial; never merge incompatible force/surface snapshots.
- Verify production arithmetic (items/s, machines, fluids and byproducts), technology-unlock gates, alternative paths and handling of cycles.
- Preserve AI Helper read-only policy, no gameplay actions, no test save writes, no edits to dashboard layout files.
- Run Ruff, Pyright, focused unit tests and full offline tests, and give exact results. Live checks must be read-only against isolated disposable Factorio profiles.

## Boundaries
Do NOT edit agent/autoengineer_dashboard.py, agent/dashboard_view.py, agent/dashboard_observer.py, tests/test_dashboard_mapfree_layout.py or the dashboard layout in this task.
Do NOT commit or push until requested. Do NOT replace the user's active Factorio save or config.
If Zoo Code is not running, this is the handoff prompt to load when it starts.

## First deliverable
Report concrete recipe/research inaccuracies with file:line, failing reproduction, priority, proposed fix and regression test. Then implement highest-impact verified issue in one chunk.

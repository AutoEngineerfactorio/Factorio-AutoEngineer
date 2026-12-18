# Phase C Recipe Planner checkpoint ? 2026-10-29

## Status
Core Phase C production planning, mapping, machine gating, objective selection,
plan persistence, and Qt Blueprint Designer draft handoff are IMPLEMENTED and
LIVE-OBSERVATION ACCEPTANCE TESTED on Factorio 2.1.23 Pyanodons.

This does NOT establish full physical blueprint buildability or universal
support for mechanics the catalog excludes. Such claims remain explicitly
unverified. Comprehensive full-suite regression status is tracked separately.

## Authorized isolated live test
- Executable: D:\AI\Factorio-Isolated-2.1.23\Factorio_2.1.22\bin\x64\factorio.exe (runtime 2.1.23)
- Profile: .local/factorio-profiles/pyanodons-2-1-23
- Launched with --config and --mod-directory .local/mod-test-mods/2.1.23.
- Loaded a disposable COPY named saves/phase-c-acceptance-disposable.zip.
- Original saves/test.zip not used as writable save. Note normal Factorio
  autosaves did update isolated profile _autosave1/_autosave2/_autosave3.
- Factorio was gracefully closed following the read-only acceptance test.

## Live catalog evidence
- Save ID 9464-519638285, generation g16, complete.json present, 318/318 pages.
- Catalog compiled using read_or_build_compiled with current game version,
  save ID, generation and mod signature.
- 9,487 supported recipes, 679 explicitly excluded, 648 machines.
- 578 machines have prototype-observed placed_by item mappings.
- Strict machine validation accepted all 648 including 578 placement mappings.
- Full catalog snapshot is complete when the completed merged frame is explicitly
  labeled status=assembled and state=observed.
- There were 3 researched technologies and 3 machine prototypes whose
  placing items had recipes both enabled and research-qualified.
- Cached-old g12 had zero placement mappings; do not use it for buildability.

## Real catalog solver and Qt evidence
- Observed recipe copper-plate at 0.1 product/second, suitable supplied inputs:
  solve_observed_flow status=estimated in 0.491 seconds; one stone-furnace.
- PySide6 Qt RecipePlannerWidget loaded the full 9,487-recipe catalog, selected
  copper-plate, and produced an estimated 60/min plan with 10 stone-furnaces.
- BlueprintDesigner.load_plan accepted this fingerprint-matching plan.
- BlueprintDesigner.generate produced a valid exchange string. Decoding found
  10 actual prototype-name entities matching the 10-machine plan.
- Generated blueprint is a draft_not_buildability_verified. Belt/pipe/electrical
  routing, physical placement and actual factory output remain Phase D.
- FlowPlannerWidget JSON save/load roundtrip with full catalog preserved
  item:copper-plate, supplies and selected-resource weighted objective 4.
  Separate regression tests reject mismatched fingerprint/schema.
- A compiled catalog parse took 0.338 seconds with ~31.27 MiB traced
  peak Python allocations on this test computer. These are not UPS results.

## Implementation and regression
- agent/observed_flow.py validates technology unlocks of both production
  recipes AND building recipes, requires observed placed_by and a verified
  enabled, unlocked placement-item recipe, and passes all MILP objectives.
- agent/read_only_planning.py accepts and validates the observed placed_by.
- agent/qt_catalog_widget.py uses placed_by rather than identical item/entity names.
- agent/qt_flow_planner.py exposes machines/power/raw-resource/waste/weighted
  selected-resource objectives, and JSON plan save/load.
- agent/qt_blueprint_designer.py rejects mismatched catalog fingerprint/version
  and unverified machine/recipe states.
- Focused test suites and Ruff/Pyright checks passed during development.
- No commit or push performed.

## Truthfulness and known limitations
- Production solver is a steady-state estimate, not in-game machine throughput.
- Some modded mechanics remain explicitly unsupported (including qualification
  of certain temperature/quality/spoilage/recycling paths).
- Pyanodons is a benchmark; only observed game content can be assumed.
- 679 catalog recipe rows are explicitly excluded; these cannot silently enter
  plans. 70 machines did not expose placement mappings and remain unknown.
- Live telemetry did not find a readable nearby electric network: no
  live power correctness or 60 UPS claim is made here.
- The complete Python regression suite has independent historical errors;
  do not say it passed without its final results.
- Comprehensive Phase D and user-approved physical factory placement tests
  are separate from Phase C.


## Final dashboard live/stale correction
- Prior to this acceptance, qt_shell.py always marked complete single-player
  cached frames stale and blocked Phase C planning, even during a live export.
- Fixed the handoff: validated same-save/same-mod-signature telemetry with a
  fresh on-disk timestamp and successful sample promotes the current complete
  generation to observed; historical or expired frames remain stale.
- Changing from live to stale also updates the UI; no permanent optimistic
  live state remains after game exit.
- qt_save_catalog_cache.live_telemetry_matches tests verify good/mismatched
  save ID, mod signature, and expired telemetry.
- Qt Shell unbound handoff test verifies observed/complete true when fresh,
  then stale/complete false when no fresh observation.
- Updated module Ruff and Pyright checks pass, with zero warnings/errors.

## Final regression status
- Phase C solver, production-planner advanced, Qt planner, blueprint,
  observed mapping, caching, research and telemetry focused suites passed.
- System Python (with lupa) executed all 10 research-export Lua tests and
  all 14 telemetry-export Lua tests successfully.
- A broad full-repository suite and a separate Qt-shell suite consumed
  excessive resources (around 9.7 GiB and 5.5 GiB respectively) without
  finishing; those TWO test processes were stopped explicitly, NOT passed.
  Prior reported full-suite baseline was 63 errors and 3 failures; no new
  complete full-suite result exists.
- No gameplay-changing action beyond isolated test launch and normal profile
  autosave was performed; original saves/test.zip remains separate.
- All code remains uncommitted/unpushed in the active worktree.

## Final isolated quality-gate resolution — 2026-10-29
- Completed an isolated sweep covering all 196 test_*.py resources.
- 191 test files passed on the first isolated sweep. All five exceptional
  files were investigated and rechecked successfully:
  - test_mod_stage_consistency.py: staged Lua exporter resynchronized; 3 OK.
  - test_qt_settings_workspace.py: corrected stale auto-selection/backend
    assumptions; 40 OK.
  - test_telemetry_pillow.py: pytest format, not unittest; 4 passed.
  - test_qt_shell.py and test_qt_telemetry_integration.py: split into 96
    individual methods to avoid the accumulated Qt GUI memory spike.
    96 of 96 methods passed after correcting two outdated assertions.
- Total reconciled tests: 3,274 PASS across isolated runs and correct test
  runners. This is not a successful one-process unittest discover run.
- The old 63 Lua-related errors were addressed in Lua test shims:
  on_load/on_init/on_configuration_changed/on_nth_tick; preserving the
  original game-mod event behavior and updated export-reset expectation.
- test_catalog_builder.py fixture now exposes the Factorio game mock globally:
  4/4 passed. test_factorio_profiles.py first-selection test respects
  create() selecting the new profile: 70/70 passed.
- A fresh-file timestamp granularity guard in qt_save_catalog_cache.py
  allows a two-second future skew, while stale data is still refused.
- Ruff: All checks passed across agent/tests/memory.
- Pyright for changed Phase C implementation files: 0 errors, 0 warnings.
- Core Phase C ready for Phase D. Prototype mechanics that were explicitly
  excluded remain unsupported rather than fabricated. Generated blueprint
  strings are valid drafts, not live physical-placement proof.
- Changes preserved locally in D:\AI\Factorio-AutoEngineer-Source;
  no commit or push was performed.

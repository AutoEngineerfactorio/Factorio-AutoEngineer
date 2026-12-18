# AutoEngineer Blueprint Studio engineering acceptance — 2026-10-31

## Scope and source
Active Windows checkout: D:\AI\Factorio-AutoEngineer-Source.
Do not reset/clean/overwrite unrelated concurrent-agent changes or touch the user's Steam saves/mod configuration.
The goal remains **human-quality, self-sufficient production blueprints**, not geometry alone.

## Actual changes in this pass
- New `agent/blueprint_inserter_ports.py`: choose placeable 1x1 inserter prototype and cardinal direction using observed pickup and drop offsets; never pick the alphabetically first long inserter and assume it serves a 1-tile chest/belt handoff. Fail closed when a required vector is unavailable. Does not validate Bob's runtime adjustments, filters or observed transfer speed.
- Updated `agent/blueprint_multi_item_router.py`: independently rate each ingredient and each output/byproduct tap based on active observed recipe, target product and target output/min. One unstacked output lane uses four items/tile. Preserve chosen belt prototype and rate in endpoint metadata. Returns geometry-only status until native transfer and sustained production are proven.
- Updated `agent/blueprint_item_router.py`: shared `select_single_lane_belt` and `belt_for_endpoint` fail-closed helpers; single-recipe rows use the conservative per-lane capacity estimate and a 10% margin. Capacity upper bound only; inserter and actual feeder throughput are NOT proven.
- `agent/blueprint_input_supply.py` and `agent/blueprint_output_storage.py`: preserve rated tap belt tier through actual chest-to-lane and lane-to-chest extension; select inserter with correct observed transfer vector. Prefer generic non-logistic chests when eligible to avoid active-provider draining the intended output store.
- `agent/blueprint_design_engine.py` passes target rate/product to geometry generators, returns per-tap capacity warnings, and now applies Blueprint Studio layout clearance to machine placements.
- `agent/qt_blueprint_designer.py`: shows tap rate/capacity vs prototype, labels clearances accurately, and compares layout alternatives using the user's selected clearance. All suggestions explicitly remain drafts.
- `tests/live_phase_d_physical_smoke.py`: supports overriding test executable via `AUTOENGINEER_DISPOSABLE_FACTORIO_EXE`, detects actual binary version and copies the test configuration with the matching binary's base-data directory. The user Steam config, mods and saves are NOT changed.

## Tests
- Offline multi-material routing, inserter geometry and item capacity targeted tests passed (47 passed).
- UI/spacing/handoff tests passed (45 passed).
- Final complete project regression **after the routing, spacing, UI and isolated harness changes**: 3296 passed, 0 failed (2026-10-31). Ruff checks on the changed blueprint code passed. Scoped git diff --check for blueprint files passed. The repository-wide git diff --check still reports unrelated existing trailing whitespace at agent/factorio_profiles.py:1048; that concurrent-agent file was deliberately left untouched.
- 2.1.23 isolated Pyanodons fixture: 21/21 physical placements; recipe `coal-phenol`; steel-chest outputs `coke=40`, `phenol=20`; ~59.95 UPS (test 42 sec). Evidence .local/phase-d-physical-smoke/20261031-092547/result.json.
- 2.1.24 Steam binary used as **test executable only**, with isolated pY mods, archived catalog and copied disposable save: 21/21 physical placements, both products stored (40 coke, 20 phenol) and 60.0 ticks/s over 42 sec. Evidence .local/phase-d-physical-smoke/20261031-093817/result.json.
- 2.1.24 simple-recipe generated blueprint native ghost and entity import/placement: expected 18, ghosts created/revived 18, two machine recipes assigned. Production throughput NOT verified. Evidence .local/phase-d-physical-smoke/20261031-093955/result.json.
- The 2.1.24 modded fixture uses an **archived Pyanodons catalog snapshot** and creative test supplies; do NOT call this live active-Steam 2.1.24 catalog compatibility.
- The 2.1.24 executable initially failed with mismatched 2.1.23 base-data path. Matching binary base-data in copied test config fixed it. Evidence of original issue .local/phase-d-physical-smoke/20261031-093632/factorio.log.

## Major remaining blockers to human-level equivalence
1. Fresh current save/catalog/technology/force/surface observation from the Steam single-player session, and P0 fingerprint consistency.
2. **Actual production** in a freshly generated target-rate factory over >=240 simulated seconds with continuously supplied input and drained outputs, plus measured UPS, fuel, power and per-inserter throughput. 42 sec crafting demonstration is only a P4 limited test, NOT P5.
3. Fluid-pipe port identity and connection correctness in large modded multi-stage chains, real input/output fluid rates, compatible fluid filters and native flow proof.
4. Networked poles, actual copper wire, live electric/steam/heat supply, burner fueling, surface restrictions and research gates.
5. Multiple-stage item/fluid networks and byproduct storage/recycling/sinks that cannot clog in long-running factories.
6. Circuit wiring, 2.1 separated red/green I/O, bot logistics, trains, rockets/space platforms, quality/spoilage and fully versioned templates/books.
7. Attributed human reference blueprint permitted for testing, imported under identical 2.1.24 mod/surface/tech/input/output conditions and physically measured; no human-level or universal superiority claim until benchmark meets criteria.

## Official capacity sources
- https://wiki.factorio.com/Transport_belts/Physics
- https://wiki.factorio.com/inserters

Always distinguish: blueprint string valid, geometry passes, native entities placed, recipe produces, sustained target met, and better than a human baseline.

# Phase D independent source repair checkpoint — 2026-10-30

## Status
**PARTIALLY IMPLEMENTED — SOURCE REGRESSION VALIDATED; LIVE ACCEPTANCE NOT RUN.**

## Completed this session
- Factorio 2.x copper pole connections now use blueprint-root `wires` tuples with copper connector ID 5, not fake copper-cable entities. Generator placement uses observed whole footprints, repeated observed capacities and collision checks; fuel/input delivery is explicitly unverified.
- Underground belt substitution replaces safe straight surface segments with matched input/output underground endpoints when both modes and maximum length are observed.
- Output storage attaches to the actual terminal output belt and follows its direction instead of starting at an inserter tile.
- Downstream stage SpatialLayout positions are shifted to world coordinates; fluidbox and pole placement now receive actual machine coordinates rather than per-stage-local layout positions.
- Single-output fluid tanks are placed only for outgoing fluids with a verified observed tank footprint and input port, without overlap; missing supplies/sinks remain explicit.
- A compatible two-tile, north-oriented pump can replace two fluid pipe cells when its observed input/output ports match an existing straight route. Other pump geometries still need implementation.
- Large item flows are split before routing into independent machine-port inserter/belt connections rather than relying on a capacity-multiplying splitter. Incoming supply entrances follow the observed pickup vector.
- Existing Phase C solver recipe selections are preserved; no invented recycling/disposal recipe.

## Evidence
- 620 tests passed in 49 Phase C/D modules after latest multi-lane changes.
- Ruff passed `agent tests` with no errors.
- Pyright 0 errors, 0 warnings, 0 information after optional pump-port capture fix.
- `git diff --check` passed.
- A full `pytest tests` run stopped at ~20% on unrelated Tk runtime installation issue: missing `tk8.6/ttk/entry.tcl`.

## Still incomplete or needing independent verification
- Entire universal multi-lane/high-rate transport at arbitrary modded machine footprints and rates; limited to available independent adjacent machine ports.
- Fluid pump rotations, underground pipe pairs/crossings, observed fluid flow rates and mixed modded port layouts.
- Research-gated choice and installation of recycling and catalyst recovery processes, catalyst startup stock and loops.
- Generator fuel/fluid/heat supply and **energized** physical power in game.
- Actual filled-storage/overflow telemetry and automated downstream disposal; finite storage is not permanent waste handling.
- Actual Qt UI/worker/persistence acceptance, refreshed vanilla and Pyanodons catalogs, Factorio 2.1.23 blueprint placement and continuous production, 60 UPS stress acceptance.
- Full-suite Tk repair outside Phase D.

## Safety
No Steam Factorio process or save modified. No commit, push, reset or clean.

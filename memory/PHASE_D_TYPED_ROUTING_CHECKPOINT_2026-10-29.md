# Phase D follow-on checkpoint — 2026-10-29

## Session changes
- `blueprint_route_emitter.py`: clarified and corrected belt turning/terminal direction calculation. Added `test_belts_face_next_tile_at_every_turn`.
- `blueprint_material_connector.py`: new bounded typed item/fluid endpoint connector, reserving disjoint collision-free tile routes. Rejects unmatched inputs/outputs, including byproducts without destinations.
- `test_blueprint_material_connector.py`: mixed fluid/item routes and missing byproduct destination regression coverage.
- `blueprint_capacity_check.py`: bounded item belt theoretical throughput preflight using observed belt speed. Refuses unsupported rates and reports overcapacity; explicitly does not certify inserter or actual throughput.
- `test_blueprint_capacity_check.py`: speed, overcapacity, missing-speed tests.

## Verification
- 319 blueprint tests passed, 9 Qt blueprint Designer tests passed.
- Ruff clean for changed route/capacity implementation and tests.
- Steam Factorio process is still running; deliberately not touched.
- All changes remain in the active worktree, uncommitted and unpushed.

## Do not overclaim
- Typed endpoint connection is geometry only. It must be provided observed, validated vacant endpoints; automatic machine/fluidbox discovery and real factory graph wiring remain incomplete.
- No guaranteed inserter transfer, belt compression, pipe fluid direction, waste disposal/recycling, actual power, game placement, production or 60 UPS.
- In-game acceptance on isolated Factorio 2.1.23 has not been done for these particular changes.

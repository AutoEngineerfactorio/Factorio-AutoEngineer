# Phase D advanced factory-generation acceptance — 2026-10-30, Factorio 2.1.24

**Result: PARTIAL; full advanced acceptance NOT CERTIFIED.** This run was on a separate copied save with Steam Factorio 2.1.24 (build 87808), no user-owned gameplay session.

## Actual checks passed
- 72 offline tests: parallel transport, fluid routing/networks, power routing/networks, factory builder, output storage, stage planner.
- 14 further tests: parallel transport, generator variants, material pairing, pY snapshot, capacity.
- Physical generated blueprint: 32 entities placed, two configured machines, 6 gear output in 10s, 60.4 measured ticks/s. **Requested target rate not verified.**
- Pyanodons snapshot: 21 physical entities, coal+filtration-media inputs, phenol and coke in storage, ~59.98 ticks/s for 42s. **Uses archived pY g16 snapshot rather than a fresh 2.1.24 catalog.**
- Physical fluid smoke: 12 pipes, isolated water and crude oil transfers; **factory fluidbox integration not verified**.
- Full physical run evidence: .local/phase-d-2124-physical-smoke/20261030-174404/result.json

## Mandatory gates still not passed
- Fresh full mod catalogs on Factorio 2.1.24 for both vanilla/Space Age and Pyanodons; observe inserter vectors, fluidbox positions, prototype footprints, electric reach, research gates.
- Generated high-rate design with independently attached multiple belt lanes, measured splitter capacity and no duplicated transport segments.
- Physical underground-belt and underground-pipe substitution; pump fluidbox orientation and throughput at machines.
- Autonomous multi-stage build for several products from observed 2.1.24 recipe catalog, with production rates matching calculated targets.
- Cycle/catalyst recycling, byproduct overflow mitigation, full waste disposal, storage exhaustion response.
- Generator-connected energized power network capacity under full load; throughput and stability at scale for long 60 UPS testing.
- Human-in-the-loop Qt Designer start, edit, export, save/reopen, place in real client, with confirm/cancel lifecycle.
- No automated live acceptance of all cases above exists; **do not declare fully ready or all requirements passed**.

## Safe continuation
- Keep existing 2.1.23 archives. Stage latest input mod into disposable 2.1.24 profile with 2.1.24 Steam data directory and separate write root.
- Build fresh observed catalogs, then generate source-based designs and measure actual physical production.
- Preserve original saves, no destructive cleanup/reset, no policy bypass.

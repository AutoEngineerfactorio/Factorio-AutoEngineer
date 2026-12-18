# Factorio 2.1 AutoEngineer AI Helper — implementation priority from research
Audit as of 2026-10-30. This file is not a claim that every capability exists. Current research spans 22 major domains, but physically verified behavior is substantially narrower.

## Priority A — the user's immediate AI Helper goal
1. **Game-to-catalog freshness:** distinguish running Steam single-player vs isolated test server; observe version/mod signature/current force/surface/research, honor valid cached offline drafts and clearly label stale/unverified.
   Acceptance: open actual current 2.1.24 game with corrected mod, observe full pages/technologies/machines/ports; recipes+excluded counted and no misreported truncation; AI Helper responds to actual game open/closed.
2. **Recipes -> Send Plan -> Blueprint Studio:** selected recipe, output product, target units/rate, compatible researched machine, blueprint exchange and preview, exact source fingerprint.
   Acceptance: GUI click-to-export including multi-output recipes and modded machines. Reject wrong save, missing tech or unsupported prototype instead of a visually attractive but unusable draft.
3. **Single-stage physical routing:** multi-item lane identity, adjustable inserter prototype/runtime positions, actual fuel/electric power, output sink, collision-free blueprint geometry.
   Acceptance: each of vanilla/Space Age/active Steam/K2/SE/Pyanodons/Bob's ONLY when their exact modpack is installed and available. Never infer all profiles passed from one steam modpack.
4. **Capacity proofs:** simulate inputs/outputs, calculate individual belt-lane and inserter drop capacity, avoid starvation/backpressure, measure output per game tick across multiple craft cycles. Compare compact vs dedicated-input vs tileable alternatives.
   Acceptance: requested items/min rate achieved on isolated 2.1.24 world with actual in-game source/drain and UPS guard.

## Priority B — universal physical factories (known gaps or unverified)
5. Fully connected fluid ports and strict 2.1 filter/mixing/temperature/throughput checks; verified multi-ingredient fluid/item branches and source-to-sink pipes.
6. Electrical and heat networks, burner refueling, steam/nuclear thermal startup, byproduct and recycling loops, multi-recipe catalysts, quality/probability, spoilage.
7. Multi-stage designer assembly, connected transport between stages, circuit signal paths (2.1 separate red/green I/O), compact and scalable layout search.
8. Dynamic Bob's/Pyanodons integrators by observed mod capabilities and tech; never hardcode prototype names or assume mod presence means compatible. Dedicated isolated mod smoke tests necessary.

## Priority C — optional advanced families when relevant
9. Logistic robot networks: requester/active/passive/buffer/storage chests, robot coverage/charging, research/permissions, feed rates.
10. Trains: rail layer and snap parity, signal blocks, stations, unloading pumps/cargo lanes, deadlock and quality capacity.
11. Space Age: planet surfaces, orbital rockets/transfer, landing pad unloaders, platform defense/mass, Gleba spoilage/Fulgora scrap/Aquilo heating.
12. Blueprint books, parameterized templates, two-copy tileability, upgrading/downgrading research and quality, valid mirroring and circuit copy settings.

## Validation reports
Every generated candidate must publish:
- Observed active version, mod signature, force, surface and research state.
- Recipe target item/fluid rate, machine count, all actual material flows, fuel/energy, sources, waste sinks.
- Blueprint entity count, layout family, routing/collision/power/fluid/circuit proof status, source fingerprint.
- P0–P6 checks separately with evidence paths. A positive offline math solve or valid blueprint string cannot be described as physically verified.
- If not tested, label as **draft**, with exact unsupported feature/unknown source. Do not silently supply modded data from internet blueprints.

## Research maintenance triggers
Recheck the official 2.1.x changelog after the 2.1.24 pinned version changes, particularly circuit, fluid, platform, quality, schema, prototype/technology and mod migration details. User-provided Reddit, factorio.school and YouTube blueprints are references with provenance and declared versions; do not auto-download or import creator strings.

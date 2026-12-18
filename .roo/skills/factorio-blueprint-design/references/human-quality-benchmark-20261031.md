# Human-quality blueprint benchmark — Factorio 2.1.24 (2026-10-31)

**Goal: beat comparable tested player-built factory layouts, not merely lower belt count.** Human quality is a multi-objective claim; lack of live measurements must remain explicit.

## Key research
- Academic combinatorial model: https://arxiv.org/abs/2310.01505 — placement, routing, network design and throughput must be solved together.
- Player optimization experiments: https://www.reddit.com/r/factorio/comments/1tirq60/i_tried_training_ai_to_optimize_blueprints_and/ — constrained pattern-guided search beat pure random approaches.
- Player mixed-integer optimization: https://www.reddit.com/r/factorio/comments/1wdglh8/optimisation_madness_mixedinteger_linear/ — compactness can create impractical routing and readability tradeoffs.
- 2.1 competitor Blueprint from Helmod: https://mods.factorio.com/mod/blueprint-from-helmod/changelog — multiple candidate placement topologies, directed routes, physical capacity checks, splitter pooling, fluid separation, bounded A* search, and resumability. The developer's reported 27 items/s and six-target validations are not independently verified here. The mod remains explicitly experimental; do not copy code unless licensing permits.
- Human blueprint discovery: https://www.factorio.school/ , https://factoriocodex.com/ , https://factoriobin.com/ . Source game version, creator, mods, entities and claimed performance must be recorded. Never import creator strings automatically.
- Maintainable blueprints: https://rainbowcoalition.net/factorio/designtips — names, required resources, production rate, energy, setup instructions, byproducts, readable ports.
- 2.1 stable: https://www.factorio.com/blog/post/fff-449 .

## Comparison contract
1. Match the exact 2.1 patch, mod signature, force technology, recipe and quality, machine/module/beacon tier, surface, target item/rate, external input feed and output drain.
2. Reject layouts with invalid JSON/codec, collisions, disconnected or wrong-lane belts, unpowered equipment, unsupplied fuel, unconnected fluid/waste endpoints, circuit faults, or unbuildable entities.
3. Measure **both** candidates on the same disposable test world with actual inventories and production over >=240 simulated seconds (or more than several craft cycles). Report rate versus target, source consumption, output delivery and UPS; exclude transients or item buffers.
4. Once functionally equal, compare actual occupied tile area, placed machines, belts/pipes, material cost, power, robots, expandability and legibility. Structural center-bbox is only an estimate, not true tile footprint.
5. Compare compact, throughput-first and tileable variants; consider Pareto dominance, don't select purely by total entity count.
6. The human baseline must be attributed, available for permitted test import, version-and-mod compatible, and separately tested. A title or community popularity score is NOT evidence.
7. No superiority verdict without both independently verified evidence records, including same fingerprint, product, target and game; report limitations even if one narrow scenario matches a human.

## Eight representative scenario families
A. Simple smelting with equal ore/fuel feed and output drain.
B. Two-solid-input crafting plus inserter rate bottlenecks.
C. Pyanodons or other modded multi-output chain, fluids, waste and catalysts.
D. Tiered/electric smelting with modules/beacons and powered poles.
E. Robot-fed mall with requester/provider/buffer logic and recharge.
F. Space Age quality/recycling, spoilage, and surface-specific routing.
G. Tileable city block with two repeated adjacent copies and seam throughput.
H. Circuit-controlled processing with 2.1 distinct red/green input/output behavior.

## Current engineering state
`agent/blueprint_quality_benchmark.py` audits structural costs and refuses unsupported human comparisons. `agent/blueprint_layout_search.py` tests several machine-row widths without modifying the selected plan. Blueprint Studio's **Compare layout alternatives (draft only)** displays candidates, not an unverified winner. This is useful but **not yet a human-level generator**: it lacks independently tested human baseline blueprints, advanced placement/routing strategies, validated comprehensive item-fluid-power circuits, and Pareto selection with UPS and visual maintainability.

**Definition of success:** AutoEngineer matches a named, compatible human layout's measured rate within 1%, meets target, and is no worse in relevant cost/footprint; exact input/output/UPS and maintainability conditions must be stated. Repeat across scenario families before making a general quality claim.

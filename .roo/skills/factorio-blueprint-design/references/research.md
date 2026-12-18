# Factorio Blueprint Design Research — source notebook

Compiled 2026-10-30. Scope: AI Helper Blueprint Studio design heuristics for Factorio 2.1.x (vanilla, Space Age, K2/SE, Pyanodons, Bob's, arbitrary mod sets). This notebook is a *research-derived design reference*, not a claim of reading or importing full blueprint strings.

## User-provided search launch point
- DuckDuckGo query: https://duckduckgo.com/?q=factorio+blueprints&ia=web
- This search link is a **discovery source**; our browsing environment could not directly retrieve the DuckDuckGo result page. Equivalent targeted web searches were used. Individual primary/library/community sources below were inspected independently.

## Primary mechanics and implementation
1. Official Factorio blueprint documentation: https://wiki.factorio.com/Blueprint
   - Blueprints create ghosts, can be stored in books, imported/exported as strings. A syntactically valid string does not prove actual production or placement. Rotations, flips, research and collision must be handled by the game.
2. Blueprint string format: https://wiki.factorio.com/Blueprint_string_format
   - Compressed JSON + base64 exchange format and blueprint entity data. **Wiki itself flags 2.0 update needs**, so confirm compatibility against the target version and project's encoder/decoder/live imports.
3. Blueprint books: https://wiki.factorio.com/Blueprint_book
   - A book can organize modular design variants and upgrades, not replace runtime compatibility checks.
4. Belt simulation/throughput: https://wiki.factorio.com/Transport_belts/Physics
   - A basic belt provides 7.5 items/s **per lane** or 15 items/s across two lanes in vanilla; stacked belts and modded speed can change capacities. An inserter must intersect the exact item-bearing belt tile. For modded play use observed speeds/stacking and belt contents rather than a hardcoded 15/s.
5. Inserter mechanics: https://wiki.factorio.com/Inserters
   - Throughput depends on orientation, pickup/drop, inserter class, stack size and belt interaction. Older experimental numbers cannot be automatically applied to 2.1 or modded configurations.
6. Stack capacity modifiers: https://wiki.factorio.com/Transport_belt_capacity_%28research%29
   - Space Age stacking modifies belt throughput. Treat only as available when the game/tech actually supplies the mechanic.

## YouTube examples (index/description/chapter headings reviewed; NOT fully watched or transcript audited)
7. Nilaus — "Simple, Tileable EARLY SMELTING Designs" (2020; Factorio 0.18):
   https://www.youtube.com/watch?v=wb4JAX9QWuA
   Chapters: 1:21 copper/iron smelting, 8:07 city-block alignment, 8:55 steel, 13:40 upgrading to red belts.
   Design lesson: start with a small, repeatable, upgradable furnace module with consistent input/output direction. Historical version, so no vanilla ratio copied to 2.1 overhaul mods.
8. Nilaus — "End-game SMELTING with Beacons and Modules" (2020):
   https://www.youtube.com/watch?v=2yM7vfIaUCI
   Chapters: 0:56 beacons/modules, 4:22 copper/iron, 16:07 steel, 26:36 optimized steel.
   Design lesson: throughput/module effects and beacon footprints must inform layout; early and late designs require different constraints.
9. Trupen — "The BEST Smelting and Mining Setup | Ultimate Factorio Tutorial" (2023):
   https://www.youtube.com/watch?v=z050M9RWdME
   Chapters: 4:48 miners per belt, 7:12 smelting setup, 13:45 fuel, 14:51 furnace upgrades, 18:13 electric furnaces, 22:11 beaconed smelters.
   Design lesson: size supply belts and fuel delivery; don't generate rows of unfueled furnaces or make output-only tests.
10. Trupen companion public blueprint book (Factorio 1.1.x):
    https://factoriobin.com/post/8tcaizOC
    Lists smelting, steel, belt compressors and balancers; useful patterns, NOT a source for importing into 2.1 modpacks without checking licenses, prototype matches and version.

## Community advice — insights are not authoritative runtime proof
11. Reddit, Tileable blueprint tips (2021):
    https://www.reddit.com/r/factorio/comments/pqcf07
    Discussion emphasizes ratioed modules, aligned interfaces, last-module throughput, snapping, and sometimes sacrificing compactness for scaling.
12. Reddit, Compact tileable circuit layouts (2019):
    https://www.reddit.com/r/factorio/comments/cbexmu
    Highlights choosing maximum useful module length based on throughput; an ultra-short visually neat arrangement may have poor repeatability.
13. Reddit, Compact Smelters (2024):
    https://www.reddit.com/r/factorio/comments/1epx9w0
    Author explicitly contrasts balanced inputs versus balanced output, early/mid/late belt tiers, and avoiding awkward belt weaving when upgrades matter.
14. Reddit, Help with 8 tile smelters (2026):
    https://www.reddit.com/r/factorio/comments/1s9crmj
    Discusses mixed ore/fuel lanes and shared output. Conditional lesson: symmetric input/output orientation is useful only when the input rates and inserter reach support it.
15. Reddit, Blueprint Layout Optimisation dissertation (2024):
    https://www.reddit.com/r/factorio/comments/1ft7lwc
    Notes the need for interacting optimizers: machine placement, pathfinding for belts and global search; placing machine footprints first isn't sufficient.
16. Reddit, AI / genetic / wave-function blueprint optimization (2026):
    https://www.reddit.com/r/factorio/comments/1tirq60/i_tried_training_ai_to_optimize_blueprints_and/
    Reports that pure randomized generation struggled and more constrained methods worked better. Engineering takeaway: use known-valid patterns + deterministic evaluation, not only random shapes.
17. Reddit, mixed-integer optimized Vulcanus science block (2026):
    https://www.reddit.com/r/factorio/comments/1wdglh8/optimisation_madness_mixedinteger_linear/
    Geometric optimum can be complex; use practical objectives and robust boundaries, not pure smallest-footprint optimization.
18. Reddit, modded beacon challenges (2024):
    https://www.reddit.com/r/factorio/comments/1986ev4
    Shows SE-style beacon layout and tradeoffs; never carry a vanilla beacon rule into modded layouts without measuring.
19. Reddit, community planning tool (October 2026):
    https://www.reddit.com/r/factorio/comments/1x7e1dy/factory_planning_tool/
    Author describes observed recipe data, research-aware imports, machine/belt/pipe/pole routing and preview/validation. This is an **unverified external tool claim**, not an AutoEngineer dependency.
20. Reddit, compact modular bioflux (October 2026):
    https://www.reddit.com/r/factorio/comments/1wyky4u/pretty_compact_and_modular_bioflux_design/
    Discusses spoilage times, output bottlenecks and drop-lane configurations: mod- or planet-specific dynamic behavior must be considered.

## Blueprint libraries and open project inspiration
21. FactorioBin, K2+SE modular mall:
    https://factoriobin.com/post/A9mcj3QS
    Older 1.1.x blueprints with named modules for inserters, pipes, pumps, power and space. Useful **componentization pattern**, not an authorized import.
22. Factorio Factory Factory:
    https://factoriofactoryfactory.com/
    External CSV-to-blueprint pipeline with documented limitations (multi-output, cycles, mining layouts, mod support). Learn to define interfaces and failure modes explicitly.
23. FactorioLab source:
    https://github.com/factoriolab/factoriolab
    Resource-calculator pattern: recipe-rate solver separate from physical layout solver; mod selection and recipe alternatives are explicit.
24. Factoriocalc:
    https://github.com/ekimekim/factoriocalc
    Older open-source blueprint generator whose readme decomposes production DAG, steps limited by belt capacity and physical placement. Confirm license before reusing any code.
25. Factorio blueprint editor/diff and validation utilities:
    https://factorio.iampavel.dev/
    Blueprint-diff and library-viewer approach may help regression testing and source provenance, not substitute for dynamic mod support.

## Additional YouTube tutorial and blueprint tips research (2026-10-30)

The user's searches for blueprint tutorials and tips yielded indexed primary video records from Laurence Plays (Factorio 2.0 blueprint workflow and snapping), Trupen (blueprints, logistics bots and upgrade/deconstruction planners), KatherineOfSky (parameterized blueprints), AVADII Strategy (Factorio 2.1 parameterized mall templates), and Nilaus (upgradeable blue circuits).

Full attributed URLs, indexed chapters, game-version caveats, and a feature/validation matrix are in references/youtube-blueprint-workflows.md. These are video descriptions and chapters, not full videos or transcripts. See workflow_references in references/design-patterns.json for candidate checks; those entries explicitly do not assert a feature is implemented.

## User-supplied Nilaus playlists and six further tutorials (2026-10-30)

Seven supplied individual videos and two Nilaus playlists were researched using accessible YouTube metadata, indexed chapter lists and some transcript excerpts. See [the dedicated, attributed research notes](user-video-playlists-20261030.md) for exact URLs, descriptions, timestamps, evidence limits and planning/validation rules. Key takeaways: full-transport capacity before megabase repetition; progression-aware blueprint books; user-selected city-block grids with intersection tests; main-bus taps and balanced lanes; burner/fuel/fluids/output backpressure; upgradeable smelting tiers. These are **advisory**, not new verified generator capabilities.

## Factorio Prints and additional video tips (2026-10-30)

See `references/factorio-school-trupen-playlists-20261030.md` for seven attributed factorio.school pages and three Trupen tutorial playlists, and `references/five-factory-tips-videos-20261030.md` for five additional videos. These references expand the design rubric with historical modded multi-stage factories, circuit-controlled resource flow, researched logistic chest roles, mirrored fluidbox layouts, and inspectable factory modules. Source claims and video excerpts are advisory only; the active game/mod catalog and live production checks take priority.

## Synthesis for AutoEngineer

Prioritize (1) game-source-truth and rate targets, (2) valid machine/transport connectivity, (3) capacity per segment including starvation and output backpressure, (4) fuel/power/fluids/byproducts, then (5) compactness, symmetry and repeatable boundaries. Score candidate patterns against all **hard constraints** first; only optimize cost/area afterward. The user's existing four-furnace compact draft reduced belts from 50 to 22, but belt count alone cannot prove target throughput. Require game-tick measurements with sustained feed and output sink.

Do not infer YouTube video teaching beyond the retrieved title, description and chapter outline. Do not automatically download/store third-party blueprint strings (many examples are user-authored/licensing unclear). Add more sources or verified annotated reference layouts later with author consent and exact mod/version tags.

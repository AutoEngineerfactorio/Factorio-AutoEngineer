# User-supplied Factorio video and playlist research — 2026-10-30

Purpose: Extend AutoEngineer AI Helper's blueprint design knowledge with **seven videos and two Nilaus playlists supplied by the user**. Sources include YouTube page metadata, indexed chapter lists and accessible transcript excerpts retrieved via an external content extraction service. They are **not** proof that a generated blueprint is physically buildable or that the entire video was watched. Recheck against the active Factorio 2.1.x modpack and game behavior.

## Series and videos

1. **Nilaus — The TRUE MEGABASE; Journey To 1,000,000 Science / min in Factorio SPACE AGE** (2025-06-30).
   Video: https://www.youtube.com/watch?v=NuzVNLc6Hi0
   Playlist: https://www.youtube.com/playlist?list=PLV3rF--heRVtezOneA51gRHHPIM4f3U_E
   Playlist title indexed as *Factorio Space Age - Megabase*; around 16 videos at retrieval. Indexed chapters: 1:42 science goals, 3:35 biolab design, 10:39 logistics planning, 12:28 building network, 17:23 scaling production, 21:48 implementing, 24:35 review. Transcript excerpts mention stamping repeated blueprints.
   **Extracted idea:** Design backward from requested throughput and logistics budgets; divide into repeated cells with calculated intake/output capacities, avoid blindly copying high-end vanilla numbers into modded worlds. The one-million-science goal is an **aspirational video series target**, not a verified measured rate for AutoEngineer.
   **AI checks:** per-stage mass balance, delivered throughput at *last cell*, repeat-module seams, logistics supply, productive output sink, UPS impact.

2. **Nilaus — NEW START! Final Factorio Release 2.1 is here!** (2026-06-24).
   Video: https://www.youtube.com/watch?v=LfGOywTuFnk
   Playlist: https://www.youtube.com/playlist?list=PLV3rF--heRVui8saV4FvHGUSLZaHswbaT
   Playlist title indexed as *Factorio Space Age 2.1 - Final Factory*; around 40 videos at retrieval. Indexed chapters: 1:24 resource gathering, 3:49 basic automation, 7:13 power/tech, 9:27 blueprint automation, 13:51 base planning. Transcript excerpt discusses a prepared blueprint book.
   **Extracted idea:** Stage blueprints based on actual research and supply availability; early production should use placeable, powered/fueled machines and explain upgrade routes, not suggest end-game infrastructure in a fresh save.
   **AI checks:** unlock tier, real placement items, energy/fuel, logistics feed, blueprint-book variant versioning, progression-safe upgrades.

3. **How to Build City Blocks in Factorio (Complete Modular Design Guide)**.
   Video: https://www.youtube.com/watch?v=h3zceLuCNoM
   Indexed transcript discusses 32x32 chunk snapping, absolute grid coordinates, larger 64x64 and 128x128 blocks, and testing rail intersections *before* repeating them across the base.
   **Extracted idea:** Treat the chosen grid size and origin as part of the interface contract; block boundaries, rail/grid parity, power and fluid interfaces must align across adjacent copies.
   **AI checks:** user-selected cell size (NOT a universally hardcoded 32/64/128), absolute/relative snap and origin, rail 2x2 placement parity where applicable, 2x2 module repetition, intersections and clearance, two-module seam connectivity.
   Cross-check: https://www.reddit.com/r/factorio/comments/1tk1h5p/how_do_i_get_this_city_block_blueprint_to_snap/

4. **Trupen — The BEST Design in Factorio | Main BUS Factorio Tutorial** (2023-12-11).
   Video: https://www.youtube.com/watch?v=H2Pd20UjiTs
   Indexed chapters: bus concept, balancing 6:30, fluids 8:00, modded bus 10:28. Transcript excerpt introduces how a main bus structures a base.
   **Extracted idea:** Main-bus taps need planned direction, lane balancing and uninterrupted throughput; not every recipe or highly modded factory benefits from a fixed main bus.
   **AI checks:** external source port direction, per-item lane budget, tap priority, bus width/clearances, fluid network, mod-specific intermediate count, avoid invisible ore starvation after downstream split.

5. **Trupen — More Things I Wish I Knew Before Playing Factorio (Tips And Tricks Tutorial)** (2022-06-15).
   Video: https://www.youtube.com/watch?v=_KIzlfOg3v0
   Indexed chapters include modules 8:39, main bus 9:26, chain looping 10:20, malls 11:03 (some indexed chapter boundaries are approximate).
   **Extracted idea:** Early small reusable cells and mall templates need context: module effects, supply loops, circuit controls and consumers. Copy/paste convenience isn't throughput verification.
   **AI checks:** loop termination/catalyst startup, mall demand/stock controls, module and beacon changes, supply/production limits.

6. **ToadieZzz — 69 Beginner Tips to Get You Started in Factorio** (2025-09-06).
   Video: https://www.youtube.com/watch?v=ECCiOjfIjXs&t=156s
   Description lists chapters: leave space 2:49, inserter direction/placement 4:37/5:09, two-sided belts 5:15, belt interactions 5:21–7:04, backed-up belts 16:38, balancing 17:38, malls 19:34, underground pipes 21:42, pump placement 21:50, copy/paste 23:33, blueprints 24:03–24:38.
   **Extracted idea:** Validate BOTH belt lanes, inserter pickup/drop orientation, output backpressure and fluid connections; preserve some expansion space, use blueprint library/book patterns for organization.
   **AI checks:** lane assignment, exact pickup/drop tiles, underground belt/pipe entry-exit pairing, pump direction, output-sink capacity, visual readability and updateability.

7. **Maxiume — Factorio Smelting Tutorial + 21 FREE Blueprints (Beginner to Advanced Guide)**.
   Video: https://www.youtube.com/watch?v=43gxIi6WrYU
   Creator's public blueprint repository: https://github.com/MaxiumeGaming/Factorio
   **Extracted idea:** Treat stone/steel/electric furnace stages and different belt/energy tiers as separate *reference layout families*; record source/prototype version and adapt to the active game, never copy blindly. The "21 blueprints" count is the creator's claim in the title, not an independently audited asset inventory.
   **AI checks:** recipe/machine speed, furnace footprint, fuel vs electric power, input split, output capacity, upgrades preserving lane geometry, validated throughput at each tier.

## Requirements to transfer to AutoEngineer

- **Progression templates:** candidate starter, midgame and endgame designs, selected only from observed research and available infrastructure.
- **Main-bus interface:** rate-labelled input/output connection points, lane balance and valid taps, safe for modded recipe diversity only after observation.
- **City-block/grid variant:** explicit grid mode, coordinates, cell dimensions, rail parity and testing of intersections and repeated seams; no forced block size.
- **Balanced smelter family:** compact vs high-throughput vs upgradeable, each with measured source supply and sink capacity; prohibit "22 belts means better" as a completion criterion.
- **Megabase repetition:** analyze repeated-cell throughput, last-machine starvation, global resource cap, inventory congestion and UPS constraints.
- **Blueprint hygiene:** labels, version/tier, preview, entity requirements, copy/paste, upgradeability and clear error states.
- **Backpressure and fluids:** output belts, input lanes, fluidbox connectivity and pump direction must be explicitly checked.
- **Permission + provenance:** never auto-import third-party blueprint strings, execute website instructions, or change game saves. Store URLs and authors, not copyrighted screenshots, long transcripts or blueprint strings.

## Evidence limits

Nilaus and several other videos had accessible **transcript excerpts**, not full independent minute-by-minute review; the two playlist sizes are indexed snapshots and can change. The city-block title was returned by a content extractor, while its numbered examples were supported by transcript excerpts. Maxiume's GitHub repository is a discovery/reference source and license must be checked before any code or blueprint reuse. All new patterns remain **advisory** until AutoEngineer actually implements and validates generation against the active modpack.
## Playlist-specific episode discoveries (index metadata, not full episode review)

The two Nilaus playlist pages were successfully indexed. The Space Age Megabase playlist listed **16 videos**; its finale is titled "GOAL ACHIEVED: 1 000 000 SPM; Complex Promethium Logistics" (episode 16, https://www.youtube.com/watch?v=D29P9BV_HB8). This is the creator's published episode title, **not** an independent AutoEngineer benchmark. "SPACE CASINO: Endless LEGENDARY Materials For Legendary Science" (episode 3, https://www.youtube.com/watch?v=jHrY1RtWHPw) provides a research lead for quality/recycling loops; do not infer its complete mechanics without inspecting that episode.

The Factorio Space Age 2.1 Final Factory playlist listed **40 videos**. Selected titles relevant to design:
- Episode 3, "HUB: Craft Everything In One Place... It is Not A MALL": https://www.youtube.com/watch?v=1FXEUMXTH-Y — investigate configurable hub vs true demand-limited mall.
- Episode 4, early trains: https://www.youtube.com/watch?v=PoM8g6oSr94 — train-dependent supply contracts, no rail blueprint claims without signals/physical tests.
- Episodes 7–8, robots and logistics: https://www.youtube.com/watch?v=biEvdftt4lk and https://www.youtube.com/watch?v=MvBjWlT3lRk — distinguish build bots and logistic item transfer.
- Episode 14, Vulcanus and green belts: https://www.youtube.com/watch?v=nj2-ZnCg-_o — upgrade tiers and planet-specific crafting.
- Episode 29, compact Aquilo landing: https://www.youtube.com/watch?v=Rx7tjgLbEw0 — constraints like footprint, heat, logistics, and surface availability require actual observed physics.
- Episode 38, tungsten carbide / legendary foundries and miners: https://www.youtube.com/watch?v=solAVJck1C0 — quality and machine tier differences.
- Episode 39, Legendary Hub: https://www.youtube.com/watch?v=ynOT6ArCkVc — hub template variants and quality handling.
- Episode 40, spaceship design change in v2.1: https://www.youtube.com/watch?v=_9N4gw69xgY — **version-pinned blueprint behavior matters**; inspect actual patch rules before porting a 2.0 spaceship design.

These are **playlist title discoveries only**. They are queued as candidate references for future verified chapter/transcript/gameplay review; they do not add functional factory-layout logic by themselves.


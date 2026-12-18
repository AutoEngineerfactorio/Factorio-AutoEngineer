# Five additional Factorio videos — 2026-10-30

Research for AutoEngineer's Blueprint Design skill. The five URLs were provided by the user. Information below comes from indexed titles, chapters and selected public transcript excerpts; **not full playback or validation inside Factorio**. Each is a *design requirement candidate*, never proof of current game compatibility.

## Videos and applicable ideas

1. **Factorio beginner tips (title/creator not independently confirmed)** — https://www.youtube.com/watch?v=u-AFp_gZ3x0
   Transcript excerpts emphasize early automation of belts, inserters and assemblers (around 00:23–00:52), keeping generous space for a main bus and expansion (02:00–02:20), expanding ore supply (about 03:00), technology-tier upgrades, science-guided priorities, robots and avoiding blindly copied blueprints.
   **AI Helper lesson:** provide starter mall/production blueprints using *currently researched* machines; expose expandable input/output boundaries, rate-limited ore supply, and alternative tiers. Reserve space when expansion demands it rather than optimizing smallest footprint in isolation.

2. **Dorrian — Circuit Tricks Every Factorio Player Should Know** — https://www.youtube.com/watch?v=GJcV18QzKWI
   Indexed chapters: 00:42 smart early smelters, 03:05 belt monitoring, 05:18 belt throughput, 08:10 faster inserter patterns, 10:28 fluid voiding, 13:14 memory cells, 15:16 latches, 19:36 clocks, 24:06 cross-surface radar communication, 25:08 smart labs.
   **AI Helper lesson:** treat circuits as optional, research-and-version-gated *control networks*, separate from transport belts. Verify wire graph, feedback loops, selectors and conditions, wire colors, inserter configuration and actual performance. Never presume fluid disposal exists or can void arbitrarily on all surfaces/modpacks.

3. **AVADII Strategy — Every Factorio Logistic Chest Explained in 5 Minutes** — https://www.youtube.com/watch?v=2smJOtPXhIU
   Indexed chapters: 00:10 passive provider, 00:30 active provider, 00:59 storage, 01:41 requester, 03:16 buffer, 04:18 logistic priorities.
   **AI Helper lesson:** do not interchange provider/requester/buffer/storage chest types; validate research eligibility, robot coverage, permissions, requested items, available bots, throughput and charging budget before generating a bot-fed blueprint.

4. **Tony Zhu — Factorio teaches you software engineering, seriously** — https://www.youtube.com/watch?v=vPdUjLqC15Q
   Chapters: 02:13 spaghetti code, 05:10 debugging/readability, 08:41 scaling systems, 12:12 traffic shaping/automation, 15:08 dependencies/system design.
   **AI Helper lesson:** structure factories as inspectable modules with explicitly typed input/output interfaces, isolate constraints and bottlenecks, preserve readable routing and traceable dependencies. This is conceptual systems-design framing, not a Factorio API specification.

5. **AVADII Strategy — Factorio: 5 Overlooked Strategies You NEED to Know!** — https://www.youtube.com/watch?v=kFkv3lk9Ijs
   Chapters: 00:00 research prioritization, 01:13 entity flipping, 01:49 lab productivity, 02:37 efficiency modules, 03:28 handcrafting. Transcript excerpt specifically describes flipping alternating refineries and chemical plants to simplify fluid pipe geometry.
   **AI Helper lesson:** test rotation *and mirroring* of asymmetrical fluidbox ports where the game allows flipping; recalculate module productivity, energy and speed effects, and preserve research availability. Flipping a blueprint is not just visual if fluidbox orientation changes.

## Combined blueprint validation requirements

- **Expansion:** a compact layout is allowed only if source/sink throughput and future connections are clear; compare compact and extendable candidates with measured rate/size tradeoffs.
- **Circuit controls:** define circuit ports and sensor/read/enable/filter contracts; validate network wiring and update dynamics in a disposable game before calling a factory automated.
- **Bot logistics:** record chest role and inventory request/provision contract, roboport coverage, bot fleet, recharge, power and permission. Never show an unconnected requester as a functional input.
- **Mirrored fluids:** use observed rotated/flipped fluidbox geometry, connector parity, and game-build tests. Invalid/surface-blocked flips fail closed.
- **Systems architecture:** treat every recipe module as a component with rate-labeled materials, byproducts, energy/fluid/circuit edges and measurable acceptance criteria.

## Attribution, reuse and uncertainty

No blueprint strings, full transcripts, screenshots or copyrighted creator assets were copied or stored. Indexed chapters and short excerpts are reference context, not evidence of a fully reviewed video. Official Factorio current-version prototype/game mechanics override creator advice when modded settings differ. For circuits, cross-check https://wiki.factorio.com/Circuit_network and https://wiki.factorio.com/Tutorial:Circuit_network_cookbook.

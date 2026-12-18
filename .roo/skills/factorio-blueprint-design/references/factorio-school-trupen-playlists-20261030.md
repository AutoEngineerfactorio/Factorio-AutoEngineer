# Factorio Prints (factorio.school) and Trupen tutorial playlists — research supplement

Compiled 2026-10-30. Research is for AutoEngineer's AI Helper blueprint design skill, not a catalog of imported blueprint strings. Grounded in publicly indexed page metadata, video descriptions, chapters, and selected transcript excerpts. Full video/playlist episodes were **not exhaustively watched**; creator performance claims are **not independent measurements**.

## Blueprint library: Factorio Prints

- Home: https://www.factorio.school/
- The site is a community blueprint library with search by title, tags and listings. Its page metadata may include **version, creator, tags, entity counts, recipes, book contents and stated output**. Search links such as https://www.factorio.school/?title=smelting or https://www.factorio.school/?tags=mods%2Fspace-age offer discovery.
- Open-source site implementation: https://github.com/FactorioBlueprints/factorio-prints — describes tag browsing and search by recipe, entity, game version and mod. Inspect licensing before reusing any site code or uploads. This is about the site's own software, **not** a license to redistribute visitors' blueprint strings.
- A favorite or search ranking is a discovery hint, **not a guarantee of quality, functionality, current version or research accessibility**. Version tags and page version may disagree; prefer explicit game-version metadata and target-game import validation.
- **Never auto-import** arbitrary third-party strings into the user's game, distribute creators' blueprints, execute embedded commands, or change save/mod configuration. Study labeled reference patterns, then **generate a fresh design from the active prototypes** and run P0–P6 validation.

## Verified reference pages (observed page metadata, not downloaded strings)

1. **RobberFox' Smelting Stacks**, https://www.factorio.school/view/-Ox0gKkEitE5l73t3EpM , author robchikbob, game version **2.0.77.0**. Two published beaconed electric-furnace variants; 700 electric furnaces, 1,470 fast inserters and substantial express belts in the metadata. Creator claims a three-stack design saturates a blue belt with speed-module beacons. **Pattern:** separate a high-throughput, beaconed smelting tier from starter layouts; compute real machine/beacon effects and conveyor limits before making a saturation claim.

2. **Tileable Smelting Beaconized**, https://www.factorio.school/view/-OBplLLJbngDfKxZ4lX5 , author MzzyWRLD, version **2.0.11.3**. Marked compact/tileable, with electric furnaces, beacons, express belts, splitters, substations and bulk inserters. Published belt-equivalent numbers differ by module/replication count. **Pattern:** define repeatable module end ports, measured per-cell throughput and *last replicated module* supply. Verify actual Factorio 2.1 entity/belt and beacon behavior before adopting an old game's counts.

3. **Pyanodon – Processed Iron Smelting**, https://www.factorio.school/view/-M6fbDTP_Q7s7sy_2aCo , author Eyl, version **0.18.18.1**. Metadata contains jaw crushers, advanced foundries, vacuum pumps, pipes, miniloader inserters and a reported full yellow belt output. **Pattern:** a production chain may require preprocessing, hot air, multiple materials and fluids, not just direct iron ore into a furnace. This historical print **cannot certify compatibility** with current Pyanodons/Factorio 2.1 and must never be automatically imported.

4. **Large Smelting Array [Electric Ready]**, https://www.factorio.school/view/-Lg9s337j8oHUZfq407Y , author Rafał Synowiec, version **0.17.44.5**. Description intentionally reserves lanes/space for future electric furnaces. **Pattern:** future technology replacement and growth corridors can justify extra whitespace even in an efficient design. **Do not** copy old footprint assumptions.

5. **Space Age Blueprints**, https://www.factorio.school/view/-OglzvHBH0h-t8JIZKyF , author Justin R, version **2.0.72.0**. Public blueprint book has planet-specific child categories, labs, foundries, circuits, a space platform, quality upcyclers, logistics, grid, etc. **Pattern:** a book hierarchy should organize by planet/technology/purpose; each child needs independent research/surface/prototype validation.

6. **Smelting by Foundries**, https://www.factorio.school/view/-OBi8Zr6ZQ7mOehtFN0Z , author Bld_Skeleton, version **2.0.15.4**. Tags include beaconized, compact, tileable, Space Age, Vulcanus, modules, and smelting; many pipes/inserters/poles. **Pattern:** fluids and power networks are primary layout constraints for certain machine classes.

7. **pY Blocks 9/14**, https://www.factorio.school/view/-P1TOcwj2cN0AafXqLaQ , author dezixn1; page tags refer to Factorio 2.0 and contains extremely large rail/belt/pipe/pole entity counts. **Pattern:** do not try to paste an entire giant third-party book into the AI Helper or simulate every component synchronously. Decompose into referenced blocks, validate signatures, use bounded catalog searches and independent cell tests.

These are **reference case notes only**. Never treat displayed entity counts as build recommendations or assume they represent one blueprint instead of a full book.

## User-provided Trupen playlists

1. **Ultimate Factorio Tutorial (tips and tricks guide) | Factorio beginner's guide** — listed **7 videos** at retrieval:
   https://www.youtube.com/playlist?list=PLdmTzXEEUupTNeJEZ68zdTbgdZ8bE8zBg
   First link: **Your First Hour in Factorio**, https://www.youtube.com/watch?v=MtypKdgWWtk , published 2023-09-04.
   Indexed sections: first power plant 04:59, first automation 08:55, base expansion 11:48, iron smelting 13:27, power troubleshooting 15:45, copper smelting 18:44, iron shortage 27:58, balancers 29:42, mall 31:45, steel production 43:41.
   **Lessons:** blueprint templates should be feasible at the *current* research and power tier; recognize undersupplied ore/iron, replace bad ratios, supply a clear output sink, and allow a growth path from starter furnaces to sustained automated production. Don't infer optimal ratios from the video without checking the current observed recipes.

2. **Quick Factorio: Space Age tutorials** — listed **21 short videos** at retrieval:
   https://www.youtube.com/playlist?list=PLdmTzXEEUupQhHvpiLLnlHEzsAp1dbRBZ
   First linked video: **Space Science is EASY**, https://www.youtube.com/watch?v=G0u4hgNC444 . Its accessible excerpt mentions stationary versus moving space-science platforms and asteroid supply; playlist covers quality, elevated rails, railguns, Gleba, Aquilo, Vulcanus, Nauvis, Fulgora.
   **Lessons:** choose recipes, heat/power and resource flow per *planet/surface*; never reuse Nauvis ground layouts unchanged on platforms/other planets, and separate a satellite-orbit or mobile asteroid-supply plan from ordinary belts.

3. **Quick Factorio Tutorials Season 2** — listed **32 shorts** at retrieval:
   https://www.youtube.com/playlist?list=PLdmTzXEEUupTMPNlxYegNu3csfiKSUSx6
   First linked video: https://www.youtube.com/watch?v=MfnPN4R9Rig . Accessible transcript excerpt discusses nuclear startup and fuel processing, including that a fully developed enrichment loop is not always necessary before an initial reactor can operate. Cross-check the current Factorio 2.x nuclear/heat mechanics with https://wiki.factorio.com/Nuclear_power — no unverified reactor ratios.
   Other indexed episodes include *Blueprints are Easy*, https://www.youtube.com/watch?v=v1BgZlF2RvY ; *Blueprints are the BEST!*, https://www.youtube.com/watch?v=N9_QoHsQWfk ; and *Blueprints Library*, https://www.youtube.com/watch?v=MrfcA_cGkhI .
   **Lessons:** blueprint management, versioned library entries, staged power system dependency checks, and research-aware progression. Creator/playlist metadata isn't proof of a tested power plant.

## Requirements distilled for AutoEngineer

- Source examples by **full URL + author + declared version + tags + entity/recipe classes + claimed output + verification level**.
- Search Factorio Prints by compatible machine/recipe, then rank similar examples by functional constraints (not favorites alone). If mod identities or version mismatch, present as *historical design inspiration only*.
- Learn recurring **topologies** (shared-lane, dedicated feeder, upgrading smelting rows, multistage Pyanodons, modular city blocks) but never hardcode a copied entity array or blueprint string.
- For high-volume production, ask whether the belt throughput and inserter transfer can actually reach end machines; for high-input recipes, prefer more feeder lines over prettier but starved common lines.
- Verify every input type, fuel, fluid, power, research unlock and output/byproduct sink. For historical prints, explicitly report risks.
- Distinguish private local blueprint catalog caching from downloading third-party designs; do not persist copyrighted strings/screenshots without permission.

## Evidence limits

These site pages and playlists were accessible as public metadata and excerpts. Not every episode or blueprint-book child was reviewed and no complete transcript, image set, or source blueprint string was copied. Popularity, item counts and creators' capacity claims are **unvalidated** until the current-game disposable acceptance test proves them.

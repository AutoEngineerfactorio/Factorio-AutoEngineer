# Blueprint tutorials and tips - YouTube research supplement

Compiled 2026-10-30 for Factorio AutoEngineer (especially 2.1.x). YouTube's dynamic search-result pages could not be opened in the research environment; the two user-provided search URLs were used as **discovery prompts**, with independently indexed individual video descriptions, titles and chapter headings cross-checked. **The videos were not watched and full transcripts were not reviewed.** Do not present these notes as frame-by-frame or gameplay verification.

## User-provided YouTube searches
- Tutorials: https://www.youtube.com/results?search_query=factorio+blueprints+tutorial
- Tips and tricks: https://www.youtube.com/results?search_query=factorio+blueprints+tips+and+tricks

## Recent and directly relevant indexed videos

1. **Laurence Plays - Blueprints and Planners tutorial, updated for Factorio 2.0** (2025-03-28). https://www.youtube.com/watch?v=JXHsegWYaHY
   Indexed chapter headings: 0:27 creating blueprints; 4:41 placing; 6:55 snap to grid; 10:56 deconstruction/upgrade planners; 14:22 blueprint manager; 16:06 additional tip. Description also names 2.0 super-force ghost placement.
   **Use in AutoEngineer:** Separate edit/import/preview/export from actual construction; store snap-grid/anchor metadata explicitly; distinguish upgrade/deconstruction from building. A valid ghost placement can still lack material supply.

2. **Trupen - Blueprints are Easy** (2022-12-06). https://www.youtube.com/watch?v=v1BgZlF2RvY
   Indexed captions/description mention selecting a blueprint area, removing unwanted entities, text sharing, snap settings, and **absolute** alignment for large map-based builds vs **relative** alignment for small tileable pieces.
   **Use in AutoEngineer:** Offer repeatable module connectors and a preview that allows removing/editing entities before import. Never embed user-supplied blueprint strings as executable instructions.

3. **Trupen - Quit using belts and embrace bots! | Ultimate Factorio Tutorial** (2024-08-02). https://www.youtube.com/watch?v=T9kVLAPd7Z8
   Chapters: 0:41 bots, 1:42 roboports/logistic chests, 6:39 construction bots, 8:42 logistics bots, 9:58 construction-bot rush, 11:34 blueprints/deconstruction/upgrade planners, 14:20 Spidertron builders, 15:33 power plant.
   **Use in AutoEngineer:** Plan separately for a *blueprint placement/construction path* and the factory's ongoing *item transport*. Logistic bots do not replace every belt by default. Check roboports, coverage, construction/logistic tech, charging power, logistic chests and available bots.

4. **KatherineOfSky - Factorio Parameterized BPs: Short Tutorial** (2026-02-01). https://www.youtube.com/watch?v=lVb01xdfJwA
   Description says blueprint parameters make repeated blueprints adaptable to user-selected values.
   **Use in AutoEngineer:** Treat recipes, target products and request quantities as candidate template parameters, but allow substitution only when the observed prototype, category, unlocked recipes and transport ports can be revalidated.

5. **AVADII Strategy - How to Build a Parameterized Mall Blueprint in Factorio 2.1** (2026-08-31). https://www.youtube.com/watch?v=vvE-I5VAGoY
   Indexed chapters: 0:00 setup; 2:32 mall assembler; 6:02 foundries and nonmatching outputs; 11:21 dynamic quantities/formulas; 13:28 upgrade planners; 15:20 biochamber mall and spoilage removal; 19:00 in-game parameterization setting.
   **Use in AutoEngineer:** Explore *mod-aware template families* and validated quantity formulas. Do not pretend an assembler/foundry/biochamber swap is a cosmetic rename; recalculate recipe categories, footprints, energy, inputs, outputs, fluids and spoilage. Do not claim AutoEngineer can currently author parameterized templates until generation/import is tested.

6. **Nilaus - Tileable/Upgradeable BLUE CIRCUITS / PROCESSING UNIT design** (2020-07-09; historical 0.18). https://www.youtube.com/watch?v=atD8tVTFxD4
   Indexed chapters: 1:15 red-belt layout, 7:35 moduled design, 10:45 final design.
   **Use in AutoEngineer:** Candidate layout families for progressively improved technology. Historical vanilla ratios and module effects are not transferable without current-game confirmation.

## Cross-check with Factorio documentation

- Official blueprint wiki: https://wiki.factorio.com/Blueprint
- String format (includes `snap-to-grid`, `absolute-snapping`, `position-relative-to-grid`, `version` fields): https://wiki.factorio.com/Blueprint_string_format
- Blueprint library and books: https://wiki.factorio.com/Blueprint_library
- Grid alignment is not connectivity. A snapped module can still have disconnected belts, fluid boxes or electrical networks; test two horizontally/vertically adjacent copies before claiming tileability.
- Parameterization was added in Factorio 2.0.7, but actual per-entity fields and mod support should be verified against the version-pinned API/runtime. This notebook is **not** implementation proof.
- Large global map/city block designs commonly use absolute grid; locally repeated manufacturing modules commonly use relative grid, but let the user choose.

## AI Helper / Blueprint Studio feature checklist (guidance only)

| Feature | Candidate user experience | Required test before saying implemented |
|---|---|---|
| Snap to grid | Choose off / relative / absolute, cell dimensions and origin offset | Blueprint codec round-trip plus two placed adjacent copies retaining connector alignment |
| Reusable templates | Select current observed output product and machine tier | Every substitution revalidates recipe, force tech, machine category/footprint, port geometry, materials and throughput |
| Blueprint book | Store compact / throughput-first / tileable designs under one production target | Game imports book with correct ordering, versions, labels and contained blueprints |
| Upgrade planner | Upgrade machines, belts, inserters, modules or poles where supported | Each replacement is available/researched, fits space, keeps pickup/drop geometry and still meets target rate |
| Deconstruction and super-forced placement | Provide visual conflicts and voluntary replacement options | Validate each target entity/tile on a disposable surface; never automatically destroy the user's base |
| Bots and roboports | Optionally suggest robot-fed factory module | Confirm logistic network supply/coverage, available bots, chest permissions and power budget |
| Spoilage and alternate machines | Optional modded mall/biochamber/foundry template | Check input buffer time, byproduct removal, compatible recipe and actual steady-state production |
| Preview and exports | Show visual and exportable blueprint plus limitations | Roundtrip codec, no hidden errors, preview matches imported game geometry |

## Integration priority

1. Finish existing single-recipe routing, material delivery and sustained-production proofs.
2. Add tested grid/snap metadata and two-module seam checks **before** reusing tileable guides.
3. Add controlled parameterized templates and upgrade variants after the blueprint codec and game can round-trip the relevant version-specific fields.
4. Use books to organize **already validated** variants; do not auto-import third-party books.

The sources are design inspirations and indexed metadata only; no creator strings or video transcripts were downloaded, copied or imported.

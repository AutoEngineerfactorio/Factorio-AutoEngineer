# Factorio 2.1.24 blueprint-generation coverage audit
Research 2026-10-30. Scope: AutoEngineer AI Helper / Blueprint Studio, vanilla, Space Age, Pyanodons, Bob's, and arbitrary observed modpack.

## Primary 2.1 sources (current before community anecdotes)
- https://www.factorio.com/blog/post/fff-449 — 2.1 stable announcement 2026-10-23; current stable 2.1.24
- https://www.factorio.com/blog/post/fff-441 — mixed rockets, platform-to-platform transfers, radar Universe channels
- https://www.factorio.com/blog/post/fff-442 — flipping, belt drop lanes, fluid filters and flow scaling, Quality
- https://www.factorio.com/blog/post/fff-443 — new red/green input-output circuit behavior, lab/boiler controls, landing pad unloader
- https://www.factorio.com/blog/post/fff-448 — 2.1.21 asteroid collision/drag balancing
- https://wiki.factorio.com/Version_history/2.1.0 — exact 2.1.x changes (including 2.1.24 test flags)
- https://lua-api.factorio.com/2.1.24/concepts/BlueprintEntity.html — type-specific blueprint fields
- https://lua-api.factorio.com/2.1.24/classes/LuaItemStack.html — blueprint import/build and entity setting
- https://lua-api.factorio.com/2.1.24/classes/LuaEntity.html — inserter world positions
- https://lua-api.factorio.com/2.1.24/types/FluidBox.html — fluid ports/filters/volume

## 2.1 behavior every blueprint system must recognize

1. **Circuit I/O split**: reads and writes now independently choose red or green wire colors; old "magic self subtraction" is gone. 2.0 assembler/asteroid collector circuits may fail when ported. For a recipe-selector circuit, test read ingredients on one color and set recipe on the other. Source: FFF-443; also community reproduction https://www.reddit.com/r/factorio/comments/1w0r10s/set_recipe_read_ingredients_broken/.
2. **Additional circuit roles**: lab set research, boiler/heat exchanger, pipe circuit reads, land-mine detector, radar Universe channels, rocket-silo/landing-pad/hub requests, time/quality selector modes. Validate connector indices, wire graph, filters, oscillating feedback, tech and surfaces.
3. **Fluid mixing**: bidirectional pipe networks with different fluid filters cannot merge until conflict cleared; mixing warnings can appear from rotations/robots. Unidirectional connections can still combine fluids, so ensure actual downstream identity. Per-connection flow now scales with buffer volume and machine effective rate, not the old fixed 2.0 cap. Source: FFF-442.
4. **Flipping & lane identity**: pumpjacks and burner miners can flip; splitters receive inserter drops on input side in 2.1, and machines' perpendicular/parallel belt output lane is orientation-sensitive. Preserve mirrored ports and actual lane flow after blueprint rotation/flip. Source: FFF-442 and https://www.reddit.com/r/factorio/comments/1wwnpsg/sad_this_doesnt_work/.
5. **Blueprint schema**: entity-specific quality, mirror, wires, requested items/fuel/module placements, recipe and recipe-quality, inserter filter/stack/pickup/drop, logistic sections, rail layer/schedules, rocket requests, space-platform-hub requests. Preserve legitimate unknown fields on round trip; 2.1 ItemStack blueprint entity methods changed positional handling. Source: BlueprintEntity and LuaItemStack official APIs.
6. **Grid/parameters**: absolute/relative snapping, grid origin and parameters must round-trip through the game, and repeated copies must connect. 2.1 includes fixes for relative grid and formula parameters; do not assume 2.0 blueprint expression behavior remains identical. Source: version history.
7. **Inserter diversity**: prototype reach and runtime pickup/drop vectors, filter/stack, loading/unloading source type, research and fuel. Bob's Adjustable Inserters 3.0.0 (2.1) adds research-gated reach, angle and near/far settings; programmable and modded inserters need ghost/runtime acceptance too. https://mods.factorio.com/mod/bobinserters/changelog
8. **Pyanodons**: Coal Processing 3.1.x brings current 2.1 compatibility, fluidbox and programmable inserter changes, ash/tar/coke byproducts, scripted mining and non-vanilla power. Some parameterized blueprints need extra compatibility support. No hardcoded standard recipes. https://mods.factorio.com/mod/pycoalprocessing/changelog and https://mods.factorio.com/mod/pycoalprocessing
9. **Quality and recyclers**: Space Age may have Quality disabled and separate Recycler mod; quality-bearing entities/items, quality-specific recipes, inventory/stack identity and different train capacities. Asteroid reprocessing no longer permits Quality modules. Source: FFF-442.
10. **Space logistics**: mixed-item rockets, item weight, silo batch requests, Import from Any, orbital platform-to-platform inventory, provides-to-others, hub circuit requests and Universe radar channels. Surface and orbit material delivery is distinct from belt feed. Source: FFF-441.
11. **Cargo landing pad unloading**: new 2.1 bay permits inserter extraction to trains/chests/belts, with placement-range limits; elevated rails can cross cargo bays. Source: FFF-443.
12. **Platform flight**: asteroid damage depends on remaining health; in 2.1.21 stationary damage and mass-based drag changed. Simulate ammo, defenses, fuel/oxidizer, thrusters, hub requests and platform mass; old 2.0 width heuristics are obsolete. Source: FFF-448.
13. **Transport & balancing**: separate belt-lane throughput, stacked items, splitter drop location, loaders, underground pairing, machine-to-machine insertion, chests, bots and trains. Inserter belt-drop speeds differ from chest transfer; direct-insertion does not imply same capacity. Community test https://www.reddit.com/r/factorio/comments/1w3lme0/inconsistent_legendary_stack_inserter_behaviour/.
14. **Construction/logistics robots**: different passive/active provider, storage, requester and buffer roles; energy, coverage, fleet charging, supply and permission. Ghost placement is not construction nor production.
15. **Rail logistics**: ground/elevated layers, train/chain signal blocks, station limits, junction deadlock, wagon unloading including pumps connecting to wagon ends, cargo capacity/quality. Snap alignment alone is insufficient.
16. **Energy and heat**: boilers, turbines, nuclear reactor start-up and fuel cycles, heat pipes, backup/circuit supply, accumulator/solar and surface constraints. Electrical pole reach alone does not prove powered.
17. **Universal production chains**: multiple item/fluid ingredients, alternate producers, multiple products/byproducts, catalysts and loops, quality/probability/productivity, spoilage, researched machine compatibility and placement items. Design waste sinks and startup buffers. All constraints from active catalog.
18. **Planet/surface mechanics**: Nauvis, Vulcanus, Fulgora, Gleba, Aquilo and space platforms differ in resources, foundations, spoilage, temperature/heat, scrap, lava and build restrictions. Check the observed surface and installed DLC/features before choosing a layout.
19. **Extraction/supply**: miners, pumpjacks, fluid mining and oil processing, resource patch coverage/depletion, source belts/rail throughput, power/heat, pollution/defense and material supply bottlenecks.
20. **Defense and permissions**: collision/mineability/tile foundation, force/surface, terrain/cliffs, roboport builder coverage, fluids and destructive placement preview. No automatic super-force clearing of user saves.
21. **Game integration tests**: 2.1.24 introduces --test-save, --test-scenario, --test-ticks, --test-arg and LuaBootstrap.finish_test. Investigate these for disposable automated acceptance; no live Steam console modification. Check import, construction, flow, measured output per game tick, UPS and actual rate.
22. **Reliability**: profile/mod/version fingerprint, research gating, large mod catalog caching, no laggy repeated snapshot queries, transparent P0-source/P1-codec/P2-geometry/P3-capacity/P4-physical/P5-sustained/P6-GUI status.

## Additional version and mod safety
- https://mods.factorio.com/mod/Krastorio2 : Krastorio 2 + Space Age requires a compatibility add-on for functional progression; K2+Space Exploration different profile. Do not promise cross-overhaul support based solely on mod loading.
- https://mods.factorio.com/mod/bplib/changelog : Blueprint Manipulation Library 2.1 dropped deprecated calls.
- https://mods.factorio.com/mod/simpleadjustableinserters/changelog : an alternative configurable inserter mod has different settings.
- https://www.reddit.com/r/factorio/comments/1v3m961/splitters_clog_up_after_21_update/ : 2.1 belt-lane positioning can back up recycling layouts.

**Coverage is research, not implementation proof.** A downloaded blueprint, codec success or reduced belt count is not P4/P5. Maintain an honest implementation gap register in factorio-2.1-coverage.json and compare every suggested pattern to mod-specific observations.

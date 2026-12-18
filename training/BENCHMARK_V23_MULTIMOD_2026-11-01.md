# AutoEngineer Blueprint Benchmark V23 — Multi-profile Live Results

**Date:** 2026-11-01  
**Game:** Isolated Factorio **2.1.23** (build 87750)  
**Profiles:** Pyanodons test modset, and a newly generated, isolated official Space Age/Quality/Elevated Rails game. Both use copied or newly generated disposable saves. Steam gameplay saves and the original community blueprint library were not modified.

## 500-record scorecard

| Status | Distinct source blueprints |
| --- | ---: |
| Strict source entity *name/count* census preserved and all entity ghosts revived in at least one tested profile | **244** |
| Physically tested but source entity fidelity failed (import loss or incomplete revival) | 65 |
| Available entity prototypes in a tested profile, but no full physical placement attempt | 165 |
| Missing required prototypes in BOTH tested profiles | 26 |
| **TOTAL** | **500** |

**Strict pass by profile:** 123 Pyanodons, plus **121 different** Space Age designs. **309 distinct blueprints** have received a physical placement attempt (174 in Pyanodons and 135 in Space Age). None has been verified as a fully working production factory.

### Pyanodons profile

Original 500-prototype screening showed 176 designs had all named entity prototypes, and 324 lacked at least one prototype. Later runs correctly adjusted the fake test surface from non-buildable `empty-space` to verified `grass-1` in copied saves, excluding auxiliary tile ghosts from entity counts.

- First 98 small candidates: 80 source entity census passes; 14 hidden legacy beacon alias losses; 3 entity-configuration import losses; 1 ghost-collision/revival failure.
- Later 78 larger candidates: 43 strict source census passes; 27 import losses; 6 incomplete revivals; 2 source entity numbering defects (not altered).
- Total strict Pyanodons passes: **123**.

**Root cause for legacy beacons:** The active Pyanodons `beacon` entity prototype is hidden, and an item named `beacon` places `beacon-AM1-FM1`, not the original `beacon` entity. This mod-specific alias is NOT an automatically safe substitute for historical layouts.

**Other import losses:** A/B tests showed unsupported `control_behavior`, module `items`, `recipe`, and in one case `quality` metadata caused Factorio to omit some assemblers, requester chests, and combinators. Source copies with selected fields removed retained all *entity names*, but removal also discards important factory semantics. Original source designs must be preserved and not marked repaired.

**Collision case:** The same 12-entity blueprint revived 8 entities forward, 9 in reverse, and invalidated other ghosts when earlier ghosts were revived. This is not solved by swapping revival order. Needs an actual geometry/prototype compatibility analysis.

### Official Space Age profile

The isolated Factorio installation has its own built-in `space-age`, `quality`, `elevated-rails`, and `recycler` game data. A separate new save and temporary modlist enabled these and confirmed live prototypes such as platform hubs, thrusters, asteroid collectors, recyclers, foundries and turbo belts.

- Space Age prototype availability: **470/500** blueprint source-entity sets, compared with 176/500 in Pyanodons.
- **298** designs missing prototypes in Pyanodons are fully prototype-present in official Space Age.
- Intersection of profile availability: 172 available in both; 4 Pyanodons-only; 298 Space Age-only; 26 neither.
- Of 135 physically screened, small, *land-surface* Space Age-only candidates: **121** strict source-census-and-revival passes, 3 source imports with missing entities, 11 incomplete revivals. All batches executed without a reported harness exception.
- A player/spawn-area obstruction at the origin led to a verified safe placement anchor of (32,32) on the temporary flat-grass testing surface. Source records and original saves remain untouched.
- Space-platform-only entities and larger candidates remain for later surface-appropriate testing.

## New authoritative files

Project:

`D:\AI\Factorio-AutoEngineer-Source`

Benchmark directory:

`.local\factorio-training\v3-benchmarks\`

- `benchmark_500_multimod_v23.jsonl`: **current authoritative 500-record multi-profile benchmark dataset**.
- `benchmark_500_multimod_v23_manifest.json`: profile counts, categories and evidence paths.
- `benchmark_500_placement_v20.jsonl`: detailed Pyanodons source-census placement data.
- `benchmark_500_diagnostic_v18.jsonl`: per-design root-cause classification for the first Pyanodons 500-case queue.
- `spaceage-v21-20261101-131112/prototype_results_500.jsonl`: actual live Space Age prototype inventory cross-check.
- `spaceage-place-v22-20261101-131422/source_placement.jsonl`, plus the three subsequent `spaceage-place-v22-*` runs: direct game placement evidence on owned copied Space Age test saves.
- `minimal-fields-v16-20261101-130139/summary.json`: exact field-stripping A/B diagnosis (not a faithful production repair).
- `collision-v17-20261101-130250/revive_order.jsonl`: observed collision/order-dependent invalidation.

Source scripts:

- `training/benchmark_large_v19.py`
- `training/benchmark_spaceage_v21.py`
- `training/benchmark_spaceage_placement_v22.py`
- `training/merge_multimod_v23.py`
- `training/test_multimod_benchmark_v23.py`

## What strict passing means

A strict pass verifies the source blueprint JSON's **entity prototype names and counts** survived Factorio's blueprint importer, and those imported entity ghosts successfully became game entities on a prepared surface. It does **not** prove original geometry/direction/recipes/modules/circuit/wire equivalence, complete belt and fluid networks, sustained output, target throughput, electrical watts or per-blueprint UPS. None of these third-party blueprints is automatically approved for model fine-tuning or labeled expert-quality.

The previous controlled AutoEngineer-generated gear/phenol factory production smoke test is separate positive evidence; its output must not be assigned to the 500 third-party designs.

## Next milestones

1. For the **244 strict-placement cases**, compare import/export entity geometry, orientation, recipes, module assignments, circuit definitions and wires before functional testing.
2. Measure production with controlled input feeds, output capture, electrical network integration, power consumption, at least several steady-state windows and server UPS. Use a captured mod fingerprint and disposable saves. Do not invent rate results.
3. Test the **165 physically untested but prototype-available cases**, including correct Space Age platform surfaces instead of terrestrial grass where appropriate; handle large books carefully.
4. Identify missing third-party mods for **26 designs** that have absent prototypes in both current profiles. Don't treat them as invalid blueprints.
5. Preserve historical raw evidence, source attribution and training rights review. Do not fine-tune on unapproved community examples.

**QA:** Three focused V23 tests pass; no source blueprint files were changed. All game processes spawned by each benchmark harness are terminated when it exits.

# AutoEngineer blueprint pattern references — 2026-10-30

Use these public references to extract **general layout principles**, not to hardcode a
vanilla furnace blueprint into the universal planner.

## Sources inspected

- Basic Early Iron/Copper Smelter Array, Factorio Blueprints:
  https://factorio-blueprints.com/blueprint/basic-early-ironcopper-smelter-array
  - Shared ore and coal feeds, ordered output lanes, expandable segments, low material cost
- All Smelters, Blueprint Atlas:
  https://factorio.menzies.io/prints/-MEIuf247Al2SbgMphPX
  - Long-handed inserter variants, belt-capacity tiers, different fuel inputs
- tactic-factorio-blueprints (community reference library):
  https://github.com/tactictalisman/tactic-factorio-blueprints
  - Separate starter furnaces, bus routing, and scalable builds
- fbp static blueprint analysis (MIT-licensed tool, methods as reference):
  https://github.com/chrisjmendoza/factorio-blueprint-tools
  - Trace belt-lane item flow, report missing ingredients, lint wasted/misdirected inserters
- Factorio Wiki:
  https://wiki.factorio.com/Blueprint
  - Native blueprint constraints, inventory, orientation and placement behavior
- Factorio Wiki, Inserters (reviewed 2026-10-31):
  https://wiki.factorio.com/Inserters
  - Pickup from moving belts depends on belt speed, pickup side, hand capacity,
    inserter rotation/extension and research; chest-to-chest speed is NOT a
    reliable substitute for belt-to-machine throughput.

## Implementation decisions

1. Separate **horizontal machine spacing** from **vertical routing clearance**.
   Compact rows need roughly one free horizontal tile, while north/south inserters
   need enough vertical reach clearance. Never change observed machine footprints.
2. Only place a belt over the **actual pickup/drop taps** and expose one external
   input/output connection. No belt just to cover empty machine margins.
3. Favor one shared straight input lane and one shared output lane for simple
   one-item recipes. Choose direction so supply arrives first at real inserters.
4. Check *both* geometry and input distribution; physical production rate with
   external feed/sink is an independent acceptance check.
5. Burners require **fuel logistics**, not just ore/product belts. Without runtime
   fuel-source and prototype details, label the blueprint a draft and do not
   claim a self-running factory. Extend the observer and supply planner first.
6. Modded layouts must derive recipes, machine footprint, belt tier, inserter
   pickup/drop vectors, energy source and research from the currently observed
   game. Never copy vanilla coordinates or an external blueprint unchanged.
7. Use external blueprints as reference examples; record attribution/licensing
   before reusing an actual third-party exchange string or geometry.
8. A belt lane with enough nominal capacity is not necessarily deliverable by
   its inserters. Check each observed inserter's actual pickup/drop geometry and
   measured belt-to-machine rate. When unknown, fail the sustained-throughput
   gate closed and schedule a physical test rather than borrowing wiki numbers
   from a different prototype, researched hand-size bonus or belt configuration.
9. Reject malformed entity IDs and NaN/infinite coordinates before ranking or
   exporting candidate layout metrics; prettier metrics must never overrule a
   failed validity gate.

## Reproducible example

Current Steam 2.1.24 mod signature, 4 stone furnaces producing iron plate:
- Before: 4 furnaces, 8 burner inserters, **50 belts**.
- Compact after: 4 furnaces, 8 burner inserters, **22 belts**.
- Offline geometry and send-plan-to-studio tests passed.
- Live throughput measured independently on disposable saves; only mark passed
  if the specific resulting blueprint and input/output conditions are verified.

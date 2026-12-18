# Phase D architecture findings — observed catalog and 2.1.23 API audit

Date: 2026-10-29
Scope: Phase 0 reconnaissance for "Complete Phase D: Universal Physical Factory Generation".
Worktree: `D:\AI\Factorio-AutoEngineer-Source` (active). Nothing committed, nothing pushed.

All claims below were produced by executing code or reading the verbatim
`.local/factorio-api-offline/2.1.23/files/` archive, not by recollection.

---

## 1. Correct project environment (resolves the "missing PySide6" issue)

The default `python` on PATH is CPython 3.12.10 **without** PySide6
(`ModuleNotFoundError: No module named 'PySide6'`). The project ships two
virtual environments:

| Environment | Python | PySide6 | pytest | ruff | pyright |
|---|---|---|---|---|---|
| `.venv` | 3.12.10 | **6.9.1** | 8.3.4 | 0.17.1 | 1.1.414 |
| `.venv-visual` | 3.12.10 | 6.12.0 | - | - | - |
| system `python` | 3.12.10 | absent | 9.1.1 | 0.17.1 | - |

**`.venv` is the correct project environment.** Qt verification is therefore
possible and must not be skipped. The system Python additionally carries
`lupa 2.8`, which `.venv` does not, so the Lua-export test suites still run
under the system interpreter.

## 2. Observed catalog shape (Pyanodons, save 9464-519638285, generation g16)

Assembled through `qt_save_catalog_cache.read_or_build_compiled`:

* `capabilities.recipes`: **9487**
* `capabilities.excluded`: 679
* `capabilities.machines`: **648**
* `capabilities.infrastructure`: 83
* `capabilities.research`: 3
* `capabilities.source_fingerprint`: `poly31x131-v1:1387750459-3859998179`
* `game_version`: `2.1.23`
* `mod_signature`: 33 mods (Pyanodons suite + Milestones/TimeTools/Flib/FNEI-era set)

### Recipe row (observed)
`name`, `enabled`, `hidden`, `simple`, `category`, `categories`,
`crafting_time`, `ingredients[]`, `products[]`, `unlock_technologies`.

Ingredient and product rows carry `name`, `type` (`item`/`fluid`) and `amount`;
product rows additionally carry `independent_probability`, `shared_probability`,
`deterministic`, `affected_by_quality`.

### Machine row (observed, field coverage over 648 rows)
`allowed_effects` 646, `allowed_module_categories` 646, `crafting_categories`
648, `crafting_speed` 648, `crafting_speed_quality_multiplier` 646,
`energy_drain` 548, `energy_usage` 646, `fluid_boxes` 648, `module_slots` 648,
`placed_by` 578, `quality_affects_module_slots` 646, `size` 380.

### Infrastructure row (observed, 83 rows)
`name` 83, `size` 83, `type` 83, `placed_by` 41, `belt_speed` 13.

Type histogram: `inserter` 54, `electric-pole` 7, `pipe` 4, `pipe-to-ground` 4,
`splitter` 3, `transport-belt` 3, `underground-belt` 3, `loader` 3,
`loader-1x1` 1, `pump` 1.

## 3. THE decisive constraint: Factorio 2.1.23 exposes no machine item ports

From the verbatim `prototype-api.json` (279 prototype types) and
`runtime-api.json` (706 runtime classes):

* `CraftingMachinePrototype` declares `energy_source`, `energy_usage`,
  `trash_inventory_size` and **no** item-port coordinates.
* `FurnacePrototype` declares `cant_insert_at_source_message_key` and
  **no** item-port coordinates.
* `LuaEntityPrototype` exposes `inserter_pickup_position`,
  `inserter_drop_position`, `fluidbox_prototypes`, `selection_box`,
  `inventory_type`, `inventory_properties`, `supports_direction` — but
  **no** machine input/output slot positions.
* `LuaEntity` exposes `insert_plan`, `get_output_inventory`,
  `get_item_insert_specification`, `extract_fluid`, `insert_fluid` — these
  operate on **placed** entities, not on prototypes.

**Consequence.** The position of a machine's item input and output slots is
not prototype data in Factorio 2.1.23. It is internal GUI state. There is no
catalog field that can be read to learn it.

This is why every Phase D routing primitive so far required the caller to
supply endpoint coordinates by hand, and why `blueprint_item_router`,
`blueprint_multi_item_router` and `blueprint_fluid_router` were written
against caller-supplied ports.

**The only sound universal sources of item-port truth are therefore:**

1. **Observed placed entities** - the game resolves the real slot; or
2. **Factorio's own interaction rule**: an inserter may pick up from, or drop
   into, a machine when the inserter's target tile lies orthogonally adjacent
   to the machine's occupied footprint. Factorio then binds the exact slot
   internally.

Option 2 is a property of the game's inserter rule rather than of any
individual machine prototype, so it generalises to arbitrary modded machines
without hardcoding. It must still be *proved* against the live game, not
assumed.

## 4. What the observation mod already emits but the g16 catalog lacks

`factorio-mod/autoengineer-input_2.1.23/observation_capabilities.lua` already
observes, for **infrastructure** rows:

* `inserter_pickup_position`, `inserter_drop_position` (from
  `inserter_pickup_position` / `inserter_drop_position` prototype fields)
* `supply_area_distance` (via `get_supply_area_distance`)
* `max_wire_distance` (via `get_max_wire_distance`)

and for **machine** rows:

* `fluid_ports` - per fluidbox: `index`, `production_type`,
  `flow_direction`, `positions[]`, optional `filter`

**Verified by grep across the catalog generations on disk:**

| Generation | `fluid_ports` | `inserter_pickup_position` | `supply_area_distance` |
|---|---|---|---|
| g10 | absent | absent | absent |
| g12 | absent | absent | absent |
| g15 | absent | absent | absent |
| **g16** | **absent** | **absent** | **absent** |

No generation ever carried these fields. The **deployed** mod in
`.local/mod-test-mods/2.1.23/autoengineer-input_2.1.23/` (written
2026-10-29 21:41) **does** contain all four observation blocks, verified by
`Select-String` counts: `fluid_ports` 1, `inserter_pickup_position` 1,
`supply_area_distance` 3, `max_wire_distance` 2.

**Therefore:** g16 is stale relative to the deployed mod, and a **fresh**
catalog export from the isolated profile will carry `fluid_ports`,
`inserter_pickup_position`, `inserter_drop_position`,
`supply_area_distance` and `max_wire_distance`. This is why
`blueprint_fluid_router` and `blueprint_power_router`, which already read
those exact keys, cannot succeed against the stored g16 catalog.

**No mod source change is required for these fields.** A fresh export is.

## 5. Fields still absent from every observation

* Machine **item** input/output slot positions - not exposed by the game at
  all (section 3).
* Generator maximum energy production - `GeneratorPrototype.energy_source`
  is observed, but the produced power is not.
* Belt item-per-second throughput is available indirectly through the
  observed `belt_speed` (tiles/tick) and the Factorio lane rule of 8 items
  per tile, which `blueprint_capacity_check.py` already uses.

## 6. Baseline test state

`.venv\Scripts\python.exe -m pytest tests -q -k "blueprint or physical_routing
or recipe_chain or production_planner or phase_c_solver"`:

```
453 passed, 13 skipped, 2820 deselected in 22.58s
```

## 7. Implementation consequence for Phase D

The pipeline must be built so that:

1. **Stage planning** consumes the Phase C solver result
   (`PlanResult.recipes`, `machine_of_recipe`, `recipe_rates_per_minute`) and
   lays each stage out from the observed footprint - already proven by
   `blueprint_spatial_layout.plan_layout`.
2. **Item routing** uses the observed inserter pickup/drop vectors to place
   inserters, and binds to machines through the game's adjacency rule,
   because no per-machine slot coordinate exists. The adjacency rule must be
   **verified in the live game** before it can be claimed.
3. **Fluid routing** uses the observed `fluid_ports`, which require a fresh
   catalog generation to exist.
4. **Power routing** uses the observed `supply_area_distance` /
   `max_wire_distance`, which likewise require a fresh catalog generation.
5. Everything that cannot be proved stays explicitly `not_verified`. The
   status strings must never claim physical completion from geometry alone.

# Factorio 2.1.25: what changed for AutoEngineer

Written 2026-12-18 by comparing `runtime-api.json` and `prototype-api.json` of 2.1.23 and 2.1.25.
Both are API version 6. No class, event, concept, prototype or type was added or removed, and no
compared member was removed. The comparison covers names only, not changes in types or behavior.

## Added: runtime

| Where | New |
|---|---|
| `LuaBootstrap` | `finish_test()`, `test_arg` |
| `LuaEntityPrototype` | `exchange_input_lines`, `exchange_output_lines` |
| `LuaGuiElement` | `opacity`, `zoom_limits` |
| `LuaItemPrototype` | `get_draw_selection_counts()` |
| `LuaRecord` | `name`, `prototype`, `record_id`, `shelf_index` |
| `LuaRenderObject` | `animation_frame`, `sprite_height`, `sprite_width` |
| `LuaSimulation` | `camera_show_alerts` |
| `LuaTransportLine` | `index` |
| events `on_gui_opened`, `on_gui_closed` | `record` |
| `defines.input_action` | `flush_opened_entity_fluid_system` |

## Added: data stage

| Prototype or type | New |
|---|---|
| `BlueprintItemPrototype` | `draw_collision_indicators` |
| `PipePrototype` | `draw_window`, `random_variation_on_create` |
| `SplitterPrototype` | `exchange_input_lines`, `exchange_output_lines` |
| `SelectionModeData` | `draw_selection_counts` |

The new splitter line-exchange properties may matter to blueprint generation. The generator does
not use them.

## Calling prototype methods

Call with a dot and without the prototype:

```lua
local speed = proto.get_crafting_speed()
local reach = proto.get_supply_area_distance(quality)
```

`proto:get_crafting_speed()` and `pcall(proto.get_crafting_speed, proto)` fail with "Invalid
QualityID". Checked in a real 2.1.25 game for `get_crafting_speed`, `get_supply_area_distance`,
`get_max_wire_distance`, `get_max_energy_production` and `get_inserter_rotation_speed`.

## The mod's Lua scripts (`factorio-mod/autoengineer-input_2.1.25`)

| File | Role |
|---|---|
| `control.lua` | runtime entry point |
| `data.lua` | data stage |
| `inputs.lua` | input handling |
| `observation.lua` | observation commands |
| `observation_capabilities.lua` | recipes, machines, belts, poles and pipes |
| `observation_catalog.lua` | recipe and machine lists |
| `observation_catalog_builder.lua` | builds catalog pages |
| `observation_inventory.lua` | inventories |
| `observation_logistics.lua` | logistic network |
| `observation_map.lua` | map |
| `observation_overlay.lua` | map overlay |
| `observation_overlay_entities.lua` | overlay entities and power |
| `observation_parse.lua` | argument parsing |
| `observation_singleplayer_export.lua` | single-player catalog export |
| `observation_telemetry.lua` | production and power telemetry |
| `observation_terrain.lua` | terrain |

## Not yet moved to 2.1.25

- The Lua Language Server bundle and `docs/LUA_DIAGNOSTICS_2123.md` are still 2.1.23.
- Dated reports under `docs/` and `memory/` describe the version they were tested on.

## Official sources

- Factorio wiki, modding: https://wiki.factorio.com/Modding
- Factorio wiki, modding tutorial: https://wiki.factorio.com/Tutorial:Modding_tutorial
- Runtime Lua API for 2.1.25: https://lua-api.factorio.com/2.1.25/index-runtime.html
- Prototype (data stage) API for 2.1.25: https://lua-api.factorio.com/2.1.25/index-prototype.html

# R10-B — Verified Factorio 2.1.23 API facts

**Source of truth:** `.local/factorio-api-offline/2.1.23/files/` — `runtime-api.json`
(`application_version` `2.1.23`, `api_version` `6`) and `defines.html`.
Every name below was read out of that archive. A name that is **not** listed
here is UNVERIFIED and must not be used in an observation handler.

---

## 1. Entity inventory access

`LuaEntity` inherits from `LuaControl`, which supplies:

| API | Exact signature |
| --- | --- |
| `LuaControl.get_inventory` | `get_inventory(inventory: defines.inventory) -> LuaInventory` |
| `LuaControl.get_inventory_name` | `get_inventory_name(inventory: defines.inventory) -> string` |
| `LuaControl.get_main_inventory` | `get_main_inventory() -> LuaInventory` |

`LuaEntity` adds the inventory accessors that are safe to read:

| API | Signature | Notes |
| --- | --- | --- |
| `LuaEntity.get_fuel_inventory` | `() -> LuaInventory` | burner fuel |
| `LuaEntity.get_module_inventory` | `() -> LuaInventory` | module slots |
| `LuaEntity.get_output_inventory` | `() -> LuaInventory` | machine output |
| `LuaEntity.get_burnt_result_inventory` | `() -> LuaInventory` | burnt result |
| `LuaEntity.get_fluid_contents` | `() -> dictionary` | fluid name -> amount |
| `LuaEntity.get_fluid_count` | `(fluid: string?) -> FluidAmount` | |
| `LuaEntity.get_fluid_capacity` | `(index: FluidStorageIndex) -> FluidAmount` | |
| `LuaEntity.get_fluid` | `(index: FluidStorageIndex) -> Fluid` | fluid + temperature |
| `LuaEntity.get_recipe` | `() -> LuaRecipe, LuaQualityPrototype` | selected recipe |
| `LuaEntity.get_logistic_point` | `(index: defines.logistic_member_index?) -> LuaLogisticPoint \| array<LuaLogisticPoint>` | requester slots |

`LuaEntity` read attributes: `name: string`, `type: string`,
`prototype: LuaEntityPrototype`, `quality: LuaQualityPrototype`,
`valid: boolean`, `active: boolean`, `crafting_progress: float`,
`burner: LuaBurner` (optional), `train: LuaTrain` (optional).

### The decisive detail

**`defines.inventory` has NO generic `input` / `output` / `modules`
identifier.** It is a fixed enum of *entity-specific* inventories. The
complete 2.1.23 list is in `defines.html` and includes, among others:

`fuel`, `burnt_result`, `chest`, `logistic_container_trash`,
`character_main`, `character_guns`, `character_ammo`, `character_armor`,
`character_vehicle`, `character_trash`, `god_main`, `editor_main`,
`editor_guns`, `editor_ammo`, `editor_armor`, `roboport_robot`,
`roboport_material`, `robot_cargo`, `robot_repair`,
`assembling_machine_dump`, `lab_input`, `lab_modules`, `lab_trash`,
`mining_drill_modules`, `item_main`, `rocket_silo_rocket`,
`rocket_silo_trash`, `rocket_silo_attached_cargo_unit`, `cargo_unit`,
`car_trunk`, `car_ammo`, `car_trash`, `cargo_wagon`, `turret_ammo`,
`beacon_modules`, `character_corpse`, `artillery_turret_ammo`,
`artillery_wagon_ammo`, `spider_trunk`, `spider_ammo`, `spider_trash`,
`hub_main`, `hub_trash`, `cargo_landing_pad_main`,
`cargo_landing_pad_trash`, `proxy_main`, `agricultural_tower_input`,
`agricultural_tower_output`, `agricultural_tower_modules`,
`linked_container_main`, `crafter_input`, `crafter_output`,
`crafter_modules`, `crafter_trash`, `asteroid_collector_output`,
`asteroid_collector_arm`.

**Consequence for the design:** a machine's *ingredient* inventory cannot be
reached through a single universal enum member. A modded machine may use
any of the identifiers above, or none of them. The handler therefore must
**probe** a bounded, explicitly-listed candidate set and report what it
actually found, rather than assume a layout.

`LuaEntityPrototype` exposes `module_inventory_size: uint32`,
`inventory_type`, `inventory_properties`, `allowed_module_categories`,
`fixed_recipe`, `burner_prototype` — enough to classify a prototype as
fuel-burning, module-bearing or neither without reading the game state.

---

## 2. Logistic networks

`LuaLogisticNetwork` (read-only attributes):

| Attribute | Type |
| --- | --- |
| `network_id` | `uint32` |
| `object_name` | `string` |
| `custom_name` | `string` |
| `valid` | `boolean` |
| `force` | `LuaForce` |
| `available_logistic_robots` | `uint32` |
| `all_logistic_robots` | `uint32` |
| `available_construction_robots` | `uint32` |
| `all_construction_robots` | `uint32` |
| `robot_limit` | `uint32` |
| `logistic_robots` / `construction_robots` / `robots` | `array<LuaEntity>` |
| `providers` / `requesters` / `storages` / `logistic_members` | `array<LuaEntity>` |
| `provider_points` / `requester_points` / `storage_points` / `active_provider_points` / `passive_provider_points` / `empty_provider_points` | `array<LuaLogisticPoint>` |
| `empty_providers` | `array<LuaEntity>` |
| `cells` | `array<LuaLogisticCell>` |

`LuaLogisticNetwork` methods:

| Method | Signature |
| --- | --- |
| `get_contents` | `(member: literal(storage) \| literal(providers)?) -> array<ItemWithQualityCount>` |
| `get_item_count` | `(item: ItemWithQualityID?, member: literal(storage) \| literal(providers)?) -> int32` |
| `get_supply_counts` | `(item: ItemWithQualityID) -> LogisticsNetworkSupplyCounts` |
| `get_supply_points` | `(item: ItemWithQualityID) -> LogisticsNetworkSupplyPoints` |
| `can_satisfy_request` | `(count: uint32?, include_buffers: boolean?, item: ItemWithQualityID) -> boolean` |

**Important:** the network API reports **available counts** and the
**provider/requester/storage membership**. It does **not** expose a
per-request "shortage" number, and `can_satisfy_request` answers a
question the caller must pose about one specific item. A shortage figure
must therefore never be fabricated: it is reported as *not observable* unless
it can be derived from the network's own request data.

`LuaForce.logistic_networks` is a **dictionary** `string -> array<LuaLogisticNetwork>`.
`LuaSurface.find_logistic_network_by_position(force: ForceID, position: MapPosition) -> LuaLogisticNetwork`
and `LuaForce.find_logistic_network_by_position(position, surface) -> LuaLogisticNetwork`
give the network at a point.

`defines.logistic_member_index` (2.1.23): `logistic_container`,
`logistic_container_trash_provider`, `vehicle_storage`,
`character_requester`, `character_storage`, `character_provider`,
`generic_on_off_behavior`, `spidertron_requester`, `spidertron_provider`,
`car_requester`, `car_provider`, `roboport_provider`, `roboport_requester`,
`rocket_silo_provider`, `rocket_silo_requester`,
`rocket_silo_trash_provider`, `space_platform_hub_requester`,
`space_platform_hub_provider`, `cargo_landing_pad_requester`,
`cargo_landing_pad_provider`, `cargo_landing_pad_trash_provider`.

`defines.logistic_mode`: `none`, `active_provider`, `storage`, `requester`,
`passive_provider`, `buffer`.

---

## 3. Surfaces and entity search

| API | Signature |
| --- | --- |
| `LuaSurface.find_entities_filtered` | `(filter: EntitySearchFilters) -> array<LuaEntity>` |
| `LuaSurface.count_entities_filtered` | `(filter: EntitySearchFilters) -> uint32` |
| `LuaSurface.name` / `.index` / `.valid` | `string` / `uint32` / `boolean` |
| `LuaSurface.find_logistic_network_by_position` | `(force: ForceID, position: MapPosition) -> LuaLogisticNetwork` |
| `LuaSurface.find_closest_logistic_network_by_position` | `(force: ForceID, position: MapPosition) -> LuaLogisticNetwork` |
| `LuaSurface.find_logistic_networks_by_construction_area` | `(force: ForceID, position: MapPosition) -> array<LuaLogisticNetwork>` |
| `LuaGameScript.surfaces` | `array<LuaSurface>` |
| `LuaGameScript.forces` | `array<LuaForce>` |
| `LuaGameScript.tick` | `uint` |

---

## 4. Trains and transport

| API | Signature |
| --- | --- |
| `LuaTrain.get_contents` | `() -> array<ItemWithQualityCount>` |
| `LuaTrain.get_fluid_contents` | `() -> dictionary` |
| `LuaTrain.get_fluid_count` | `(fluid: string?) -> double` |
| `LuaTrain.get_rails` | `() -> array<LuaEntity>` |
| `LuaEntity.get_train_stop_trains` | `() -> array<LuaTrain>` |
| `LuaEntity.get_stopped_train` | `() -> LuaTrain` |

**There are NO `LuaCargoWagon`, `LuaFluidWagon`, `LuaLocomotive`,
`LuaFluidTank`, `LuaStorageTank`, `LuaRoboport`, `LuaLogisticRobot`,
`LuaConstructionRobot`, `LuaCharacter` or `LuaFluidBox` runtime classes in
2.1.23.** Wagons, locomotives, tanks and roboports are all `LuaEntity`
instances distinguished by their **prototype type** and their
`type` string. The train is reached through `LuaEntity.train` (a
`LuaTrain`), and a wagon's item inventory through
`LuaControl.get_inventory(defines.inventory.cargo_wagon)`.

---

## 5. Item stacks and quality

| API | Type |
| --- | --- |
| `LuaItemStack.name` | `string` |
| `LuaItemStack.count` | `uint32` |
| `LuaItemStack.quality` | `LuaQualityPrototype` (use `.name`) |
| `LuaItemStack.valid_for_read` | `boolean` |
| `LuaItemStack.valid` | `boolean` |
| `LuaInventory.get_contents` | `() -> array<ItemWithQualityCount>` |
| `LuaInventory.get_item_count` | `(item: ItemWithQualityID?) -> uint32` |
| `LuaInventory.get_bar` | `() -> uint32` |
| `LuaInventory.is_empty` | `() -> boolean` |
| `LuaInventory.get_item_quality_counts` | `(item: ItemID?) -> dictionary` |
| `LuaQualityPrototype.name` | `string` (inherited from `LuaPrototypeBase`) |

`LuaInventory` is indexed by slot (`inventory[index]`) and `#inventory` is
the slot count.

---

## 6. Rules this forces on the implementation

1. **Never** assume a machine has an input, an output, a fuel or a module
   inventory. Probe a bounded candidate list and report what was found.
2. **Never** merge the inventories of two different networks.
3. **Never** report a shortage that the API did not give.
4. **Never** scan every entity on every tick. Use `count_entities_filtered`
   first, then a bounded `find_entities_filtered`.
5. A missing inventory is **Unavailable**, not zero.
6. `LuaEntity.valid` must be checked before and after reading, because an
   entity can be destroyed between two reads.

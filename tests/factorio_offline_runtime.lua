-- A stand-in for the running game, filled from the real data stage.
--
-- Every object is strict: reading a member the shipped API description does
-- not declare for its class is recorded and raises, as the game would.
local api_members = ...

violations = {}

local function object(class, values)
    local known = assert(api_members[class], "unknown API class " .. class)
    return setmetatable({}, {__index = function(_, key)
        local value = values[key]
        if value ~= nil then return value end
        if type(key) == "string" and not known[key] then
            violations[class .. "." .. key] = true
            error(class .. " doesn't contain key " .. key)
        end
        return nil
    end, __newindex = function(_, key)
        error("observation wrote " .. class .. "." .. tostring(key))
    end})
end

local function set(list)
    local result = {}
    for _, value in ipairs(list or {}) do result[value] = true end
    return result
end

local function energy(text)
    if type(text) ~= "string" then return nil end
    local number, prefix = text:match("^([%d%.]+)([kKMGTPEZY]?)[WJ]$")
    local scale = {[""] = 1, k = 1e3, K = 1e3, M = 1e6, G = 1e9, T = 1e12}
    return number and tonumber(number) * scale[prefix] or nil
end

local function vector(v)
    if not v then return nil end
    return {x = v.x or v[1], y = v.y or v[2]}
end

local function extent(box, axis)
    if not box then return nil end
    local low, high = vector(box[1] or box.left_top), vector(box[2] or box.right_bottom)
    return math.max(1, math.ceil(high[axis] - low[axis]))
end

local function fluidboxes(prototype)
    local found = {}
    local function add(box)
        if type(box) ~= "table" or not box.pipe_connections then return end
        local connections = {}
        for _, connection in ipairs(box.pipe_connections) do
            local position = vector(connection.position)
            connections[#connections + 1] = {
                flow_direction = connection.flow_direction or "input-output",
                direction = connection.direction,
                positions = connection.positions
                    or {position, position, position, position},
            }
        end
        found[#found + 1] = object("LuaFluidBoxPrototype", {
            pipe_connections = connections,
            production_type = box.production_type or "none",
            volume = box.volume,
            filter = box.filter and prototypes.fluid[box.filter] or nil,
        })
    end
    add(prototype.fluid_box)
    add(prototype.input_fluid_box)
    add(prototype.output_fluid_box)
    for _, box in ipairs(prototype.fluid_boxes or {}) do add(box) end
    return found
end

local crafting_machine = {["assembling-machine"] = true, furnace = true,
    ["rocket-silo"] = true, character = true}

local function underground_distance(prototype)
    if prototype.type ~= "pipe-to-ground" then return prototype.max_distance end
    for _, connection in ipairs(prototype.fluid_box.pipe_connections) do
        if connection.max_underground_distance then return connection.max_underground_distance end
    end
end

--- The game calls these as proto.method(quality); passing the prototype fails.
local function quality_method(result)
    return function(quality)
        if quality ~= nil and type(quality) ~= "string" then
            error("Wrong argument: expected a quality")
        end
        return result()
    end
end

local function entity_prototype(prototype)
    local source = prototype.energy_source
    local values = {
        name = prototype.name, type = prototype.type,
        crafting_categories = prototype.crafting_categories
            and set(prototype.crafting_categories) or nil,
        energy_usage = energy(prototype.energy_usage)
            and energy(prototype.energy_usage) / 60 or nil,
        module_inventory_size = prototype.module_slots,
        tile_width = prototype.tile_width or extent(prototype.collision_box, "x"),
        tile_height = prototype.tile_height or extent(prototype.collision_box, "y"),
        belt_speed = prototype.speed and prototype.type:find("belt") and prototype.speed
            or prototype.type == "splitter" and prototype.speed or nil,
        max_underground_distance = underground_distance(prototype),
        fluidbox_prototypes = fluidboxes(prototype),
        inserter_pickup_position = prototype.pickup_position,
        inserter_drop_position = prototype.insert_position,
        allow_custom_vectors = prototype.type == "inserter"
            and prototype.allow_custom_vectors == true or nil,
        allowed_effects = prototype.allowed_effects and set(
            type(prototype.allowed_effects) == "string"
                and {prototype.allowed_effects} or prototype.allowed_effects) or nil,
        allowed_module_categories = prototype.allowed_module_categories
            and set(prototype.allowed_module_categories) or nil,
        map_color = prototype.map_color,
        turret_range = prototype.attack_parameters and prototype.attack_parameters.range,
    }
    if source and source.type == "electric" then
        values.electric_energy_source_prototype = object(
            "LuaElectricEnergySourcePrototype", {drain = (energy(source.drain) or 0) / 60})
    end
    if prototype.type == "inserter" then
        values.get_inserter_rotation_speed = quality_method(function() return prototype.rotation_speed end)
    end
    if crafting_machine[prototype.type] then
        values.get_crafting_speed = quality_method(function() return prototype.crafting_speed or 1 end)
    end
    if prototype.type == "electric-pole" then
        values.get_supply_area_distance = quality_method(function() return prototype.supply_area_distance end)
        values.get_max_wire_distance = quality_method(function() return prototype.maximum_wire_distance or 0 end)
    end
    if prototype.type == "beacon" then
        values.get_supply_area_distance = quality_method(function() return prototype.supply_area_distance end)
        values.distribution_effectivity = prototype.distribution_effectivity
        values.profile = prototype.profile
    end
    if prototype.type == "generator" or prototype.type == "burner-generator" then
        values.get_max_energy_production = quality_method(function()
            return (energy(prototype.max_power_output) or 900000) / 60
        end)
    end
    return object("LuaEntityPrototype", values)
end

--- Build the runtime globals from data.raw.
function build_game(raw, mod_versions)
    prototypes = {entity = {}, item = {}, fluid = {}}
    for name in pairs(raw.fluid) do
        prototypes.fluid[name] = object("LuaFluidPrototype", {name = name})
    end
    for kind in pairs(defines.prototypes.entity) do
        for name, prototype in pairs(raw[kind] or {}) do
            prototypes.entity[name] = entity_prototype(prototype)
        end
    end
    for kind in pairs(defines.prototypes.item) do
        for name, prototype in pairs(raw[kind] or {}) do
            prototypes.item[name] = object("LuaItemPrototype", {
                name = name, type = kind,
                place_result = prototype.place_result
                    and prototypes.entity[prototype.place_result] or nil,
                category = prototype.category, tier = prototype.tier,
                module_effects = kind == "module" and prototype.effect or nil,
            })
        end
    end
    local recipes = {}
    prototypes.recipe = {}
    for name, recipe in pairs(raw.recipe) do
        prototypes.recipe[name] = object("LuaRecipePrototype", {
            name = name,
            allowed_effects = {productivity = recipe.allow_productivity == true},
        })
        recipes[name] = object("LuaRecipe", {
            name = name,
            enabled = recipe.enabled ~= false,
            hidden = recipe.hidden == true,
            energy = recipe.energy_required or 0.5,
            categories = recipe.categories or {recipe.category or "crafting"},
            ingredients = recipe.ingredients or {},
            products = recipe.results or {},
        })
    end
    local technologies = {}
    for name, technology in pairs(raw.technology) do
        technologies[name] = object("LuaTechnology", {
            name = name, researched = false, enabled = technology.enabled ~= false,
            level = 1, prerequisites = {},
            prototype = object("LuaTechnologyPrototype",
                {effects = technology.effects or {}}),
        })
    end

    local function statistics()
        return object("LuaFlowStatistics", {
            input_counts = {["iron-plate"] = 10}, output_counts = {["iron-ore"] = 10},
            get_flow_count = function() return 60 end,
        })
    end
    local force_values = {
        name = "player", recipes = recipes, technologies = technologies,
        research_progress = 0, research_queue = {}, logistic_networks = {},
        get_item_production_statistics = statistics,
        get_fluid_production_statistics = statistics,
        is_chunk_charted = function() return true end,
        is_chunk_visible = function() return true end,
        find_chart_tags = function() return {} end,
    }
    local force = object("LuaForce", force_values)

    local world = {}
    function matching(filter)
        filter = filter or {}
        local function wanted(value, given)
            if given == nil then return true end
            if type(given) ~= "table" then return value == given end
            for _, item in ipairs(given) do if item == value then return true end end
            return false
        end
        local found = {}
        for _, entity in ipairs(world) do
            if wanted(entity.name, filter.name) and wanted(entity.type, filter.type) then
                found[#found + 1] = entity
            end
        end
        return found
    end

    local surface = object("LuaSurface", {
        name = "nauvis", index = 1, valid = true,
        find_entities_filtered = function(filter) return matching(filter) end,
        count_entities_filtered = function(filter) return #matching(filter) end,
        get_tile = function()
            return object("LuaTile", {name = "grass-1", valid = true,
                prototype = object("LuaTilePrototype", {name = "grass-1"}),
                collides_with = function() return false end})
        end,
        get_pollution = function() return 0 end,
        get_chunks = function() return function() return nil end end,
    })
    local inventory = object("LuaInventory", {
        valid = true, get_contents = function()
            return {{name = "iron-plate", quality = "normal", count = 8}}
        end,
        is_empty = function() return false end,
        get_item_count = function() return 8 end,
    })
    local character = object("LuaEntity", {
        name = "character", type = "character", valid = true, surface = surface,
        position = {x = 0, y = 0}, walking_state = {walking = false},
        get_inventory = function() return inventory end,
    })
    local player = object("LuaPlayer", {
        index = 1, name = "tester", character = character, force = force,
        position = {x = 0, y = 0}, surface = surface, driving = false,
        controller_type = defines.controllers.character,
        get_main_inventory = function() return inventory end,
        print = function() end,
    })

    local function place(name, x, values)
        local prototype = assert(prototypes.entity[name], name)
        values = values or {}
        values.name, values.type, values.prototype = name, prototype.type, prototype
        values.valid, values.active, values.surface, values.force = true, true, surface, force
        values.position, values.unit_number = {x = x, y = 2}, x + 100
        values.direction, values.quality = 0, object("LuaQualityPrototype", {name = "normal"})
        values.bounding_box = {left_top = {x = x - 1, y = 1}, right_bottom = {x = x + 1, y = 3}}
        values.get_inventory = values.get_inventory or function() return inventory end
        world[#world + 1] = object("LuaEntity", values)
    end
    place("assembling-machine-2", 3, {get_recipe = function() return recipes["iron-gear-wheel"] end})
    place("steel-chest", 6)
    local network
    local cell = object("LuaLogisticCell", {valid = true, transmitting = true,
        logistic_radius = 25, construction_radius = 55})
    place("roboport", 9, {logistic_cell = cell})
    network = object("LuaLogisticNetwork", {valid = true, network_id = 1, robot_limit = 100,
        all_logistic_robots = 10, available_logistic_robots = 8,
        all_construction_robots = 5, available_construction_robots = 5,
        providers = {}, requesters = {}, storages = {}, cells = {cell},
        get_contents = function() return {{name = "iron-plate", quality = "normal", count = 4}} end})
    force_values.logistic_networks = {nauvis = {network}}
    place("locomotive", 12, {backer_name = "one", train = object("LuaTrain", {
        valid = true, id = 1, get_contents = function() return {} end,
        get_fluid_contents = function() return {} end})})

    storage = {}
    game = {tick = 100, speed = 1, connected_players = {player},
        forces = {player = force}, surfaces = {nauvis = surface, [1] = surface},
        get_player = function() return player end,
        is_multiplayer = function() return false end,
        create_random_generator = function() return function() return 1 end end}
    script = {active_mods = mod_versions, nth = {},
        on_event = function() end, on_init = function() end,
        on_load = function() end, on_configuration_changed = function() end}
    function script.on_nth_tick(period, handler) script.nth[period] = handler end
    registered_commands = {}
    commands = {add_command = function(name, _, handler) registered_commands[name] = handler end}
    remote = {interfaces = {}}
    function remote.add_interface(name, methods) remote.interfaces[name] = methods end
    function remote.call(name, method, ...) return remote.interfaces[name][method](...) end
end

function advance(ticks)
    for _ = 1, ticks do
        game.tick = game.tick + 1
        if script.nth[1] then script.nth[1]() end
    end
end

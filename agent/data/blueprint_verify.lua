-- Loaded only into the separate test copy of Factorio by blueprint_verify.py.
-- Builds each blueprint on an empty surface and records how much actually comes
-- out. Only creative entities serve it: an electric energy interface for power,
-- infinity chests with loaders for items and infinity pipes for fluids.
-- jobs.lua holds the jobs as JSON.

local WINDOW = 3600          -- one game minute
local MAX_WINDOWS = 30       -- long layouts need several minutes to fill
local GOOD = 0.95
local EMPTY = 300            -- how often the output chests are counted and cleared

local jobs = helpers.json_to_table(require("jobs"))
local state = {}             -- not saved: the benchmark never reloads
local finished = false

local statuses = {}
for name, value in pairs(defines.entity_status) do statuses[value] = name end

-- Surface properties its recipes ask for, for example low gravity.
local function conditions(job)
    local wanted = {}
    for _, name in ipairs(job.recipes) do
        local recipe = prototypes.recipe[name]
        for _, c in ipairs(recipe and recipe.surface_conditions or {}) do
            wanted[c.property] = math.max(c.min or 0, math.min(c.max or c.min or 0, 1e12))
        end
    end
    local names = {}
    for property in pairs(wanted) do names[#names + 1] = property end
    table.sort(names)
    local key = "ae"
    for _, property in ipairs(names) do key = key .. "-" .. property .. "=" .. wanted[property] end
    return key, wanted
end

local function fluid_output(job)
    for _, port in ipairs(job.outputs) do
        if port.item == job.item and port.kind == "pipe" then return true end
    end
    return false
end

local function surface_for(job)
    local key, wanted = conditions(job)
    -- A fluid is measured from production statistics, so it needs its own surface.
    if fluid_output(job) then key = key .. "-" .. job.id end
    local surface = game.surfaces[key]
    if not surface then
        surface = game.create_surface(key)
        surface.generate_with_lab_tiles = true
        for property, value in pairs(wanted) do surface.set_property(property, value) end
    end
    return surface
end

local function generate(surface, area)
    for x = math.floor(area[1][1] / 32), math.floor(area[2][1] / 32) do
        for y = math.floor(area[1][2] / 32), math.floor(area[2][2] / 32) do
            surface.request_to_generate_chunks({x * 32 + 16, y * 32 + 16}, 0)
        end
    end
    surface.force_generate_chunk_requests()
end

local function add_power(surface, force, poles)
    for _, pole in ipairs(poles) do
        local reach = math.floor(pole.prototype.get_supply_area_distance(pole.quality))
        for dy = -reach, reach do
            for dx = -reach, reach do
                local spot = {pole.position.x + dx, pole.position.y + dy}
                if surface.can_place_entity{name="electric-energy-interface", position=spot, force=force} then
                    local source = surface.create_entity{
                        name="electric-energy-interface", position=spot, force=force}
                    if source and source.is_connected_to_electric_network() then return source end
                    if source then source.destroy() end
                end
            end
        end
    end
end

local function setup(job)
    local force = game.forces.player
    local surface = surface_for(job)
    local origin = {x=job.at_x, y=job.at_y}
    -- The game centres a blueprint on the position, so make ground all round it.
    generate(surface, {{origin.x - job.width / 2 - 64, origin.y - job.height / 2 - 64},
                       {origin.x + job.width / 2 + 64, origin.y + job.height / 2 + 64}})
    local holder = game.create_inventory(1)
    local stack = holder[1]
    stack.set_stack{name="blueprint"}
    local imported = stack.import_stack(job.blueprint)
    local ghosts = imported == 0 and stack.build_blueprint{
        surface=surface, force=force, position=origin,
        build_mode=defines.build_mode.forced, skip_fog_of_war=true} or {}
    holder.destroy()
    local record = {job=job, surface=surface, rates={}, taken=0,
                    result={id=job.id, expected=job.expected, placed=0}}
    if #ghosts == 0 then
        record.result.error = "the game would not place the blueprint"
        record.done = true
        return record
    end
    -- Ghosts keep the layout's spacing; find how far the game moved it.
    local low_x, low_y = math.huge, math.huge
    for _, ghost in ipairs(ghosts) do
        low_x = math.min(low_x, ghost.position.x)
        low_y = math.min(low_y, ghost.position.y)
    end
    record.dx = math.floor(low_x - job.low_x + 0.5)
    record.dy = math.floor(low_y - job.low_y + 0.5)
    local entities, poles, machines = {}, {}, {}
    for _, ghost in ipairs(ghosts) do
        if ghost.valid then
            local wanted = ghost.item_requests          -- the modules it asks for
            local _, entity, proxy = ghost.revive{raise_revive=false}
            if entity then
                if proxy and proxy.valid then proxy.destroy() end
                for _, request in ipairs(wanted) do
                    local slots = entity.get_module_inventory()
                    local put = slots and slots.insert{name=request.name, count=request.count} or 0
                    if put < request.count then record.result.error = "a module would not go in" end
                end
                entities[#entities + 1] = entity
                if entity.type == "electric-pole" then poles[#poles + 1] = entity end
                if entity.type == "assembling-machine" or entity.type == "furnace"
                    or entity.type == "rocket-silo" then machines[#machines + 1] = entity end
            end
        end
    end
    record.result.placed = #entities
    record.entities, record.machines = entities, machines
    -- The ports go in first: the power source takes any free spot, which could be theirs.
    local function at(port)
        local found = surface.find_entities_filtered{
            position={port.x + record.dx + 0.5, port.y + record.dy + 0.5},
            type={"transport-belt", "underground-belt", "splitter", "pipe", "pipe-to-ground"},
            limit=1}
        return found[1]
    end
    record.extras, record.chests = {}, {}
    local function place(spec)
        spec.force = force
        -- A supply or drain pipe may touch pipes of other fluids; the layout is judged on
        -- what then flows, not refused at placement.
        local entity = spec.name == "infinity-pipe" and surface.create_entity(spec)
        entity = entity or (surface.can_place_entity{name=spec.name, position=spec.position,
            direction=spec.direction, force=force} and surface.create_entity(spec))
        if not entity then
            local x, y = spec.position.x or spec.position[1], spec.position.y or spec.position[2]
            error(string.format("no room for a %s at %d,%d", spec.name,
                math.floor(x - record.dx), math.floor(y - record.dy)))
        end
        record.extras[#record.extras + 1] = entity
        return entity
    end
    local steps = {[defines.direction.north]={0, -1}, [defines.direction.east]={1, 0},
                   [defines.direction.south]={0, 1}, [defines.direction.west]={-1, 0}}

    for _, port in ipairs(job.inputs) do
        local belt = at(port)
        if not belt then error("nothing at an input") end
        if port.kind == "pipe" then
            local source_pipe = place{name="infinity-pipe",
                position={belt.position.x, belt.position.y - 1}}
            source_pipe.set_infinity_pipe_filter{name=port.items[1], percentage=1, mode="exactly"}
        else
            local way = steps[belt.direction]
            local loader = place{name="ae-loader", type="output", direction=belt.direction,
                position={belt.position.x - way[1], belt.position.y - way[2]}}
            local chest = place{name="infinity-chest",
                position={belt.position.x - 2 * way[1], belt.position.y - 2 * way[2]}}
            for slot, item in ipairs(port.items) do
                chest.set_infinity_container_filter(slot,
                    {name=item, count=prototypes.item[item].stack_size, mode="exactly"})
            end
            for lane = 1, 2 do loader.set_filter(lane, port.items[math.min(lane, #port.items)]) end
        end
    end
    -- Every output is emptied, or a by-product would back up and stop the lot.
    local measured, emptied = 0, {}
    for _, port in ipairs(job.outputs) do
        local spot = port.x .. "," .. port.y
        if port.item == job.item then measured = measured + 1 end
        if not emptied[spot] then
            emptied[spot] = true
            local belt = at(port)
            if not belt then error("nothing at the output") end
            if port.kind == "pipe" then
                local drain = place{name="infinity-pipe",
                    position={belt.position.x, belt.position.y + 1}}
                drain.set_infinity_pipe_filter{name=port.item, percentage=0, mode="exactly"}
                if port.item == job.item then record.fluid = true end
            else
                local way = steps[belt.direction]
                place{name="ae-loader", type="input", direction=belt.direction,
                    position={belt.position.x + way[1], belt.position.y + way[2]}}
                record.chests[#record.chests + 1] = place{name="infinity-chest",
                    position={belt.position.x + 2 * way[1], belt.position.y + 2 * way[2]}}
            end
        end
    end
    if measured == 0 then error("no output to measure") end
    local source = add_power(surface, force, poles)
    if not source then
        record.result.error = "no free spot next to a pole for the power source"
        record.done = true
        return record
    end
    record.source = source
    local dark = 0
    for _, pole in ipairs(poles) do
        if pole.electric_network_id ~= source.electric_network_id then dark = dark + 1 end
    end
    record.result.unconnected_poles = dark

    record.done = record.result.error ~= nil
    return record
end

-- Count what reached the output chests, then empty them.
local function collect(record)
    for _, chest in ipairs(record.chests) do
        local inventory = chest.get_inventory(defines.inventory.chest)
        if not record.fluid then
                record.taken = record.taken + inventory.get_item_count(record.job.item)
        end
        inventory.clear()
    end
end

-- Return how much arrived since the last window.
local function arrived(record)
    if record.fluid then
        local statistics = game.forces.player.get_fluid_production_statistics(record.surface)
        local total = statistics.get_input_count(record.job.item)
        local gained = total - (record.total or 0)
        record.total = total
        -- Emptying barrels is left out of the statistics, so count crafts too.
        local made = 0
        for _, machine in ipairs(record.machines) do
            local recipe = machine.get_recipe()
            for _, product in ipairs(recipe and recipe.products or {}) do
                if product.name == record.job.item then
                    made = made + machine.products_finished * (product.amount or 0)
                end
            end
        end
        local crafted = made - (record.made or 0)
        record.made = made
        return math.max(gained, crafted)
    end
    local gained = record.taken
    record.taken = 0
    return gained
end

local function close(record)
    local tally, by_recipe = {}, {}
    for _, machine in ipairs(record.machines or {}) do
        if machine.valid then
            local name = statuses[machine.status] or "unknown"
            tally[name] = (tally[name] or 0) + 1
            local recipe = machine.get_recipe()
            local key = recipe and recipe.name or "no recipe"
            by_recipe[key] = by_recipe[key] or {}
            by_recipe[key][name] = (by_recipe[key][name] or 0) + 1
        end
    end
    record.result.statuses = tally
    record.result.recipes = by_recipe
    for _, entity in ipairs(record.extras or {}) do
        if entity.valid then entity.destroy() end
    end
    for _, entity in ipairs(record.entities or {}) do
        if entity.valid then entity.destroy() end
    end
    if record.source and record.source.valid then record.source.destroy() end
    record.done = true
end

local function report(done)
    local results = {}
    for _, record in ipairs(state) do results[#results + 1] = record.result end
    helpers.write_file("ae_verify.json",
        helpers.table_to_json({complete=done, game_version=script.active_mods.base, results=results}))
end

script.on_event(defines.events.on_tick, function(event)
    if finished then return end
    if #state == 0 then
        -- Recipes only: research would also add inserter stack bonuses.
        for _, recipe in pairs(game.forces.player.recipes) do recipe.enabled = true end
        for _, job in ipairs(jobs) do
            local ok, record = pcall(setup, job)
            if not ok then
                record = {job=job, done=true, result={id=job.id, error=tostring(record)}}
            end
            state[#state + 1] = record
        end
        state.start = event.tick
        report(false)
        return
    end
    local elapsed = event.tick - state.start
    local open = 0
    for _, record in ipairs(state) do
        if not record.done then
            open = open + 1
            local ok, problem = pcall(function()
                if elapsed % EMPTY == 0 then collect(record) end
            end)
            if not ok then
                record.result.error = tostring(problem)
                close(record)
            elseif elapsed % WINDOW == 0 then
                local rate = arrived(record)   -- per game minute
                record.rates[#record.rates + 1] = rate
                record.result.per_minute = math.max(rate, record.result.per_minute or 0)
                record.result.minutes = #record.rates
                if rate >= GOOD * record.job.per_minute or #record.rates >= MAX_WINDOWS then
                    close(record)
                end
            end
        end
    end
    if open == 0 then
        finished = true
        report(true)
    elseif elapsed % WINDOW == 0 then
        report(false)
    end
end)

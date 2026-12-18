-- AutoEngineer read-only observation API - telemetry.
--
-- The telemetry observation is map-free and recipe-free: it reads the
-- production statistics of the player's surface and the electrical flow of
-- the networks near the player. Nothing here charts, generates, selects or
-- mutates anything.
--
-- Every collection is bounded and the coverage is reported explicitly, so a
-- sampled answer is never presented as a complete force-wide rate.
--
-- Factorio 2.1.23 API only.

local observation = require("observation")

-- Hard bounds. These cap the work and the response size of one observation.
local MAX_TELEMETRY_ITEMS = 24
local MAX_TELEMETRY_FLUIDS = 12
local MAX_ELECTRIC_NETWORKS = 4
local MAX_ELECTRIC_POLES = 16

-- The production windows the answer reports. ``one_minute`` is the rate
-- window Factorio keeps for the last minute and ``five_seconds`` the short
-- window. Both are reported as the average rate across their own window.
local WINDOWS = { "one_minute", "five_seconds" }

-- Factorio's flow statistics are normalised to units **per minute** for every
-- type except electric networks, which are per tick. The 2.1.23 archive
-- states: "All return values are normalized to be per-tick for electric
-- networks and per-minute for all other types." A per-second rate is
-- therefore the per-minute rate divided by 60, whatever the window is.
local SECONDS_PER_MINUTE = 60

--- Read one production statistic flow count defensively.
---
--- The 2.1.23 signature is
--- ``get_flow_count(name, category, precision_index, sample_index?, count?)``
--- with **positional** arguments. A single table argument is not the
--- documented call and makes every reading fail.
local function flow_count(statistics, name, category, precision)
    if not statistics then return nil end
    if type(name) ~= "string" or #name < 1 or #name > 128 then return nil end
    if type(category) ~= "string" then return nil end
    if type(precision) ~= "number" then return nil end
    local ok_call, value = pcall(function()
        return statistics.get_flow_count(name, category, precision)
    end)
    if not ok_call or type(value) ~= "number" then return nil end
    if value ~= value or value == math.huge or value == -math.huge then return nil end
    if value < 0 then return nil end
    return value
end

--- Read the production windows for one statistics object.
---
--- Factorio's production statistics GUI shows the **consumed** column on the
--- left and the **produced** column on the right, and the 2.1.23 archive
--- documents ``input_counts`` as the left-hand (consumed) data and
--- ``output_counts`` as the right-hand (produced) data. So ``input`` is what
--- the factory consumes and ``output`` is what it produces.
local function production_windows(statistics, name)
    local row = {}
    for _, window in ipairs(WINDOWS) do
        local precision = defines.flow_precision_index[window]
        if type(precision) == "number" then
            -- ``input`` is consumption, ``output`` is production.
            local consumed = flow_count(statistics, name, "input", precision)
            local produced = flow_count(statistics, name, "output", precision)
            if consumed ~= nil or produced ~= nil then
                row[window] = {
                    produced = produced or 0,
                    consumed = consumed or 0,
                    -- The API average is per-minute in every window.
                    per_second_produced = produced and produced / SECONDS_PER_MINUTE or nil,
                    per_second_consumed = consumed and consumed / SECONDS_PER_MINUTE or nil,
                }
            end
        end
    end
    return row
end

--- Rank the observed material names by their flow magnitude.
---
--- Selecting the alphabetically first names would always show the same
--- handful of prototypes ("ash", "boiler", "bolts") and would hide every
--- material that actually moves in the factory. The names are ranked by the
--- largest observed flow instead, and the remaining names are kept in a
--- stable order so the selection is reproducible.
local function rank_by_flow(statistics, names)
    local ranked = {}
    for _, name in ipairs(names) do
        local windows = production_windows(statistics, name)
        local magnitude = 0
        for _, window in ipairs(WINDOWS) do
            local values = windows[window]
            if values then
                magnitude = magnitude + (values.produced or 0) + (values.consumed or 0)
            end
        end
        ranked[#ranked + 1] = { name = name, magnitude = magnitude }
    end
    table.sort(ranked, function(a, b)
        if a.magnitude ~= b.magnitude then return a.magnitude > b.magnitude end
        return a.name < b.name
    end)
    local ordered = {}
    for index, entry in ipairs(ranked) do
        ordered[index] = entry.name
    end
    return ordered, ranked
end

--- Read one electric network's last-tick flow.
---
--- The 2.1.23 archive declares ``LuaElectricNetwork.flow_last_tick`` as a
--- table with exactly these double fields. Every one of them is read here,
--- and a network that does not report all of them is **unknown**, never zero.
local function electric_row(network, tick, subnetwork_id)
    local flow = network.flow_last_tick
    if not flow then return nil end
    local row = { network_id = subnetwork_id, tick = tick }
    for _, field in ipairs({
        "maximum_production",
        "maximum_consumption",
        "consumption_satisfaction",
        "production_satisfaction",
        "accumulator_energy",
        "accumulator_capacity",
    }) do
        local value = flow[field]
        if type(value) ~= "number" or value ~= value or value < 0 or value == math.huge then
            return nil
        end
        row[field] = value
    end
    return row
end

--- Read the item production and consumption of the player's surface.
local function observe_items(player, character, surface)
    -- Sample from actual force production statistics, not the player's
    -- inventory: machines can produce items the player never carries.
    local ok_call, statistics = pcall(function()
        return player.force.get_item_production_statistics(surface)
    end)
    if not ok_call or not statistics then
        return {
            status = "unavailable",
            reason = "production statistics are unavailable for this surface",
            items = {},
            item_names_sampled = 0,
            item_names_truncated = false,
            partial = true,
        }
    end
    local seen = {}
    for name in pairs(statistics.input_counts) do seen[name] = true end
    for name in pairs(statistics.output_counts) do seen[name] = true end
    local names = {}
    for name in pairs(seen) do names[#names + 1] = name end
    local ordered = rank_by_flow(statistics, names)
    local truncated = #ordered > MAX_TELEMETRY_ITEMS
    local items = {}
    for index = 1, math.min(#ordered, MAX_TELEMETRY_ITEMS) do
        local name = ordered[index]
        local windows = production_windows(statistics, name)
        if windows.one_minute or windows.five_seconds then
            items[#items + 1] = {
                name = name,
                one_minute = windows.one_minute,
                five_seconds = windows.five_seconds,
            }
        end
    end
    return {
        status = "ok",
        items = items,
        item_names_sampled = #ordered,
        item_names_truncated = truncated,
        partial = truncated,
    }
end

--- Read the fluid production and consumption of the player's surface.
local function observe_fluids(player, surface)
    local ok_call, statistics = pcall(function()
        return player.force.get_fluid_production_statistics(surface)
    end)
    if not ok_call or not statistics then
        return {
            status = "unavailable",
            reason = "fluid production statistics are unavailable for this surface",
            fluids = {},
            partial = true,
        }
    end
    local seen = {}
    for name in pairs(statistics.input_counts) do seen[name] = true end
    for name in pairs(statistics.output_counts) do seen[name] = true end
    local names = {}
    for name in pairs(seen) do names[#names + 1] = name end
    local ordered = rank_by_flow(statistics, names)
    local fluids = {}
    for index = 1, math.min(#ordered, MAX_TELEMETRY_FLUIDS) do
        local windows = production_windows(statistics, ordered[index])
        if windows.one_minute or windows.five_seconds then
            fluids[#fluids + 1] = {
                name = ordered[index],
                one_minute = windows.one_minute,
                five_seconds = windows.five_seconds,
            }
        end
    end
    return {
        status = "ok",
        fluids = fluids,
        fluid_names_sampled = #ordered,
        fluid_names_truncated = #ordered > MAX_TELEMETRY_FLUIDS,
        partial = #ordered > MAX_TELEMETRY_FLUIDS,
    }
end

--- Read the electrical flow of the networks near the player.
---
--- ``LuaElectricNetwork.flow_last_tick`` lives on the **parent** network, so
--- two poles that sit on different sub-networks of the same parent report
--- the same flow. The parent is therefore the unit of observation, and a
--- parent is only counted once.
local function observe_power(player, surface, force)
    local poles_ok, poles = pcall(function()
        return surface.find_entities_filtered({
            position = player.position,
            radius = 48,
            force = force,
            type = "electric-pole",
            limit = MAX_ELECTRIC_POLES,
        })
    end)
    if not poles_ok or not poles then
        return {
            status = "unavailable",
            reason = "the electric network survey failed",
            unit = "joules_per_tick",
            networks = {},
            partial = true,
        }
    end
    local networks = {}
    local seen_networks = {}
    local parent_count = 0
    for _, pole in ipairs(poles) do
        local network = pole.electric_network
        if network then
            local parent = network.parent_network or network
            -- The sub-network id identifies the segment, but the flow that
            -- the network actually carries is the parent's flow. The segment
            -- id is kept so two segments of one parent stay distinguishable.
            local id = network.id
            if id and not seen_networks[id] then
                seen_networks[id] = true
                parent_count = parent_count + 1
                if #networks < MAX_ELECTRIC_NETWORKS then
                    local row = electric_row(parent, game.tick, id)
                    if row then networks[#networks + 1] = row end
                end
            end
        end
    end
    if #networks == 0 then
        return {
            status = "unavailable",
            reason = "no nearby readable electric network",
            unit = "joules_per_tick",
            networks = {},
            partial = false,
        }
    end
    table.sort(networks, function(a, b) return a.network_id < b.network_id end)
    return {
        status = "ok",
        unit = "joules_per_tick",
        tick = game.tick,
        networks = networks,
        -- The survey is a sample of the poles near the player, so more poles
        -- than the bound means more networks may exist than were observed.
        partial = #poles >= MAX_ELECTRIC_POLES or parent_count > #networks,
    }
end

-- Constant-cost context: current force research and the character's own chunk.
local function dashboard_context(force, surface, position)
    local research = {status="unavailable"}
    local research_ok, current = pcall(function() return force.current_research end)
    if research_ok then
        if current == nil then research = {status="ok",active=false}
        else
            local ok_values, name, progress = pcall(function()
                return current.name, force.research_progress
            end)
            if ok_values and type(name) == "string" and #name <= 128
                and type(progress) == "number" and progress >= 0 and progress <= 1 then
                research = {status="ok",active=true,name=name,progress=progress}
            end
        end
    end
    local pollution = {status="unavailable",coverage="character_chunk"}
    local ok_pollution, amount = pcall(function() return surface.get_pollution(position) end)
    if ok_pollution and type(amount) == "number" and amount == amount
        and amount >= 0 and amount < math.huge then
        pollution = {status="ok",coverage="character_chunk",amount=amount}
    end
    return research, pollution
end

-- The requested game speed and the speed the game actually achieved.
--
-- ``game.speed`` is the speed Factorio was **asked** to run at. Factorio's
-- Lua environment does not expose a wall clock, so achieved speed cannot be
-- measured safely here. Report the requested speed only and leave the
-- achieved speed unknown rather than treating the request as proof.
local function speed_context()
    local requested = nil
    local ok_speed, speed = pcall(function() return game.speed end)
    if ok_speed and type(speed) == "number" and speed >= 0 and speed < math.huge then
        requested = speed
    end
    return {status = "unavailable", requested = requested}
end

local function observe_telemetry()
    local player, character = observation.observed_player()
    if not player or not character then
        return observation.unavailable("no_connected_player_with_character")
    end
    local surface = character.surface
    local force = player.force

    local items = observe_items(player, character, surface)
    local fluids = observe_fluids(player, surface)
    local power = observe_power(player, surface, force)
    local research, pollution = dashboard_context(force, surface, character.position)
    local speed = speed_context()

    return observation.ok({
        tick = game.tick,
        x = character.position.x,
        y = character.position.y,
        surface = surface.name,
        force = force.name,
        speed = speed,
        production = {
            status = items.status,
            reason = items.reason,
            items = items.items,
            item_names_sampled = items.item_names_sampled,
            item_names_truncated = items.item_names_truncated,
            fluids = fluids.fluids,
            fluid_status = fluids.status,
            fluid_reason = fluids.reason,
            fluid_names_sampled = fluids.fluid_names_sampled,
            fluid_names_truncated = fluids.fluid_names_truncated,
            partial = items.partial or fluids.partial,
            coverage = ("the largest observed flows of this surface; "
                        .. "not a complete force-wide rate"),
            unit = "units_per_minute",
        },
        power = power,
        research = research,
        pollution = pollution,
    })
end

observation.HANDLERS.telemetry = observe_telemetry

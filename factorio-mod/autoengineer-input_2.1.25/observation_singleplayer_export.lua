-- Single-player-only catalog export with a persistent identity per world/save.
-- Exported pages are namespaced by save identity and mod signature.
local observation = require("observation")
local PAGE_SIZE = 32
-- Raise this when the exported rows change, so saves write their catalog again
-- even though the mod list is the same.
local CATALOG_FORMAT = 4
local PERIOD = 60
local MAX_SPEED = 64
local MARKER_SECONDS = 10

-- The maximum number of unlock names exported for one technology.
local MAX_UNLOCKS = 64
-- A technology whose observed max level is at least this large is treated
-- as unbounded. Factorio's data stage allows "infinite"; the runtime
-- reports a very large uint32 for it, so the bound keeps the export
-- readable instead of printing a meaningless number.
local UNBOUNDED_LEVEL = 1000000

-- Factorio callbacks use simulated ticks, not wall-clock seconds.
-- Under Time Tools, pace heavy exports against the requested game speed.
-- If real UPS falls behind, exports become *slower*, never more frequent.
local function pacing_ticks(seconds)
    local speed = math.max(1, math.min(MAX_SPEED, game.speed or 1))
    return math.ceil(seconds * PERIOD * speed)
end

-- Factorio's deterministic runtime does not expose a wall clock, so telemetry
-- is paced using simulated ticks like the other periodic exports.
local TELEMETRY_SECONDS = 4

local function mods_signature()
    local names = {}
    for name, version in pairs(script.active_mods) do
        names[#names + 1] = name .. "=" .. version
    end
    table.sort(names)
    return table.concat(names, ";")
end

-- Build the research document of one force.
--
-- Every field is read from a real Factorio 2.1.23 runtime object:
--   LuaTechnology.researched / .enabled / .level / .prerequisites
--   LuaTechnology.research_unit_ingredients / .research_unit_count
--   LuaTechnology.research_unit_energy / .visible_when_disabled
--   LuaTechnologyPrototype.max_level / .upgrade / .effects
-- The data-stage-only prototype fields (``.unit``) are never read here:
-- they crash Factorio at runtime.
--
-- The function is separated from the export loop so that it can be executed
-- against a strict mock in the offline test suite.
local function research_snapshot(force)
    local technologies = {}
    local unlocks = {}
    for name, tech in pairs(force.technologies) do
        local prerequisites, ingredients = {}, {}
        for _, prerequisite in pairs(tech.prerequisites or {}) do
            prerequisites[#prerequisites + 1] = prerequisite.name
        end
        table.sort(prerequisites)
        -- LuaTechnology has runtime research_unit_* fields. Prototype
        -- .unit belongs to data stage and crashes Factorio at runtime.
        local unit_ingredients = tech.research_unit_ingredients
        if unit_ingredients then
            for _, ingredient in pairs(unit_ingredients) do
                ingredients[#ingredients + 1] = {
                    name=ingredient.name, amount=ingredient.amount}
            end
        end
        -- LuaTechnologyPrototype.max_level is a uint32 in 2.1.23. A
        -- technology whose data-stage max_level is "infinite" reports a
        -- very large bound at runtime, so an unbounded technology is
        -- reported as such instead of as a huge level limit.
        local prototype = tech.prototype
        local max_level, upgrade, repeatable = nil, nil, nil
        if prototype then
            local observed_max = prototype.max_level
            if type(observed_max) == "number" and observed_max >= 0 then
                max_level = observed_max
            end
            upgrade = prototype.upgrade and true or false
            -- A technology is unbounded when it has no level limit at all,
            -- or when its limit is far beyond any real progression. The
            -- meaningless large bound is not exported as a number.
            repeatable = max_level == nil or max_level >= UNBOUNDED_LEVEL
            if repeatable then max_level = nil end
        end
        -- The unlock effects name the recipes, qualities and locations that
        -- the technology unlocks. Only the names are exported.
        local unlocks_recipes, unlocks_quality, unlocks_location = {}, {}, {}
        if prototype and type(prototype.effects) == "table" then
            for _, effect in ipairs(prototype.effects) do
                if type(effect) == "table" then
                    if effect.type == "unlock-recipe"
                        and type(effect.recipe) == "string"
                        and #effect.recipe <= 128
                        and #unlocks_recipes < MAX_UNLOCKS then
                        unlocks_recipes[#unlocks_recipes + 1] = effect.recipe
                    elseif effect.type == "unlock-quality"
                        and type(effect.quality) == "string"
                        and #effect.quality <= 128
                        and #unlocks_quality < MAX_UNLOCKS then
                        unlocks_quality[#unlocks_quality + 1] = effect.quality
                    elseif effect.type == "unlock-space-location"
                        and type(effect.space_location) == "string"
                        and #effect.space_location <= 128
                        and #unlocks_location < MAX_UNLOCKS then
                        unlocks_location[#unlocks_location + 1] =
                            effect.space_location
                    end
                end
            end
        end
        if #unlocks_recipes > 0 or #unlocks_quality > 0
            or #unlocks_location > 0 then
            table.sort(unlocks_recipes)
            table.sort(unlocks_quality)
            table.sort(unlocks_location)
            unlocks[name] = {
                recipes=unlocks_recipes, qualities=unlocks_quality,
                locations=unlocks_location}
        end
        technologies[#technologies + 1] = {
            name=name, researched=tech.researched, enabled=tech.enabled,
            visible_when_disabled=tech.visible_when_disabled,
            level=tech.level,
            max_level=max_level, upgrade=upgrade, repeatable=repeatable,
            prerequisites=prerequisites,
            ingredients=ingredients,
            count=tech.research_unit_count,
            time=tech.research_unit_energy}
    end
    table.sort(technologies, function(a,b) return a.name < b.name end)
    local queue = {}
    for _, queued in ipairs(force.research_queue or {}) do
        queue[#queue + 1] = queued.name
    end
    return {
        active=force.current_research and force.current_research.name or nil,
        progress=force.research_progress,
        queue=queue, technologies=technologies, unlocks=unlocks}
end

local function ensure_job()
    storage.ae_export = storage.ae_export or {}
    local job = storage.ae_export
    if not job.id then
        local generator = game.create_random_generator()
        job.id = tostring(game.tick) .. "-" .. tostring(generator(1, 2147483647))
    end
    job.page = job.page or 1
    job.generation = job.generation or 0
    job.next_export_tick = job.next_export_tick or 0
    job.next_marker_tick = job.next_marker_tick or 0
    job.next_telemetry_tick = job.next_telemetry_tick or 0
    job.next_research_tick = job.next_research_tick or 0
    if job.complete == nil then job.complete = false end
    job.research_dirty = job.research_dirty or false
    return job
end

-- Persist one bounded diagnostic per generation to identify reset loops.
local function record_reset(job, reason)
    helpers.write_file("autoengineer/catalog/last-reset.json",
        helpers.table_to_json({reason=reason, game_tick=game.tick,
            old_generation=job.generation, page=job.page,
            speed=game.speed}), false)
end

local resumed_save = false
script.on_load(function()
    resumed_save = true
end)
script.on_init(function()
    ensure_job()
end)
script.on_configuration_changed(function()
    local job = ensure_job()
    job.page, job.complete, job.signature = 1, false, nil
    job.next_export_tick = 0
    job.next_marker_tick = 0
    job.generation = job.generation + 1
end)

script.on_nth_tick(PERIOD, function()
    if game.is_multiplayer() then return end
    local player = game.connected_players[1]
    if not player or not player.character then return end
    local job = ensure_job()
    if resumed_save then
        resumed_save = false
        if not job.complete then
            record_reset(job, "save_reloaded")
            job.page = 1
            job.next_export_tick = 0
            job.generation = job.generation + 1
        end
    end
    if game.tick >= job.next_marker_tick then
        job.next_marker_tick = game.tick + pacing_ticks(MARKER_SECONDS)
        local signature = mods_signature()
        helpers.write_file("autoengineer/catalog/current.json",
            helpers.table_to_json({save_id=job.id, mod_signature=signature,
                generation=job.generation,
                game_version=script.active_mods.base, tick=game.tick}),
            false, player.index)
    end
    -- Real research state from the active force, including modded technologies.
    -- Sampling once every 15 real seconds avoids scanning every game tick.
    if game.tick >= job.next_research_tick then
        job.next_research_tick = game.tick + pacing_ticks(15)
        local snapshot = research_snapshot(player.force)
        helpers.write_file("autoengineer/research/current.json",
            helpers.table_to_json({save_id=job.id,
                mod_signature=mods_signature(), tick=game.tick,
                active=snapshot.active, progress=snapshot.progress,
                queue=snapshot.queue, technologies=snapshot.technologies,
                unlocks=snapshot.unlocks}),
            false, player.index)
    end
    -- Single-player has no RCON telemetry observer. Export a bounded sample
    -- independently of the long-running catalog generation.
    --
    -- Pace the sample with simulated ticks, adjusted for the requested speed.
    if game.tick >= job.next_telemetry_tick then
        job.next_telemetry_tick = game.tick + pacing_ticks(TELEMETRY_SECONDS)
        local sample = observation.run("telemetry")
        if sample.status == "ok" then
            helpers.write_file("autoengineer/telemetry/current.json",
                helpers.table_to_json({save_id=job.id,
                    mod_signature=mods_signature(), sample=sample}),
                false, player.index)
        end
    end
    if job.format ~= CATALOG_FORMAT then
        record_reset(job, "catalog_format_changed")
        job.format, job.page, job.complete = CATALOG_FORMAT, 1, false
        job.next_export_tick = 0
        job.generation = job.generation + 1
    end
    if job.complete then
        if not job.research_dirty then return end
        -- Preserve the last complete generation while beginning a refreshed
        -- snapshot. Research changes must not discard an unfinished export.
        job.research_dirty = false
        job.page, job.complete, job.next_export_tick = 1, false, 0
        job.generation = job.generation + 1
    end
    if game.tick < job.next_export_tick then return end
    job.next_export_tick = game.tick + pacing_ticks(1)
    local signature = mods_signature()
    if job.signature ~= signature then
        record_reset(job, "mod_signature_changed")
        job.page, job.complete, job.signature = 1, false, signature
        job.generation = job.generation + 1
    end
    local document = observation.run(
        "capabilities page=" .. job.page .. " page_size=" .. PAGE_SIZE)
    local catalog = document.catalog_status
    if document.status ~= "ok" or not catalog or catalog.status ~= "ok" then
        -- Retry transient errors with bounded exponential backoff. A page
        -- failure must never trap the exporter in an endless silent loop.
        local reason = (catalog and catalog.status) or document.reason or "unknown"
        job.error_streak = (job.error_streak or 0) + 1
        job.next_export_tick = game.tick + pacing_ticks(
            math.min(2 ^ (job.error_streak - 1), 8))
        if reason == "snapshot_expired" or job.error_streak >= 3 then
            record_reset(job, "export_error:" .. tostring(reason))
            job.page, job.complete, job.error_streak = 1, false, 0
            job.generation = job.generation + 1
        end
        return
    end
    job.error_streak = 0
    local prefix = "autoengineer/catalog/" .. job.id ..
        "/g" .. job.generation .. "/"
    helpers.write_file(prefix .. "page-" .. job.page .. ".json",
        helpers.table_to_json(document), false, player.index)
    job.page = job.page + 1
    if catalog.total_pages and job.page > catalog.total_pages then
        job.complete = true
        helpers.write_file(prefix .. "complete.json",
            helpers.table_to_json({
                save_id = job.id, generation = job.generation,
                total_pages = catalog.total_pages,
                game_version = script.active_mods.base,
                mod_signature = signature, tick = game.tick,
            }), false, player.index)
    end
end)

commands.add_command("autoengineer-export-reset",
    "Refresh the single-player AI Helper catalog.",
    function(command)
        if not command.player_index or game.is_multiplayer() then return end
        if storage.ae_export then
            local job = storage.ae_export
            job.page, job.complete = 1, false
            job.next_export_tick = 0
            job.generation = (job.generation or 0) + 1
        end
    end)

-- Research unlocks change the enabled recipe set within the same save.
local function invalidate_for_research()
    local job = ensure_job()
    -- Coalesce research events until the current snapshot has completed.
    -- Research is exported independently, so UI unlock state stays fresh.
    job.research_dirty = true
end
script.on_event(defines.events.on_research_finished, invalidate_for_research)
script.on_event(defines.events.on_research_reversed, invalidate_for_research)

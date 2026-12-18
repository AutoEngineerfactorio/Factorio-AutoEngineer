"""Import and physically place a small AutoEngineer-generated blueprint.

Uses the existing copied-save RCON harness. Static fixture is verified by
actual game entity creation; it is not a full observed pY catalog plan.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "agent"))
from blueprint_design_engine import generate_draft  # noqa: E402


def generated_exchange() -> tuple[str, int]:
    plan = {
        "recipe": {"name": "iron-gear-wheel", "category": "crafting",
                   "crafting_time": .5,
                   "ingredients": [{"name": "iron-plate", "type": "item", "amount": 2}],
                   "products": [{"name": "iron-gear-wheel", "type": "item", "amount": 1}]},
        "machine": {"name": "assembling-machine-1",
                    "crafting_categories": ["crafting"],
                    "crafting_speed": 1.0, "energy_source": "burner",
                    "energy_usage": 75000,
                    "size": {"width": 3, "height": 3}, "direction": 0},
        "status": "estimated", "machine_count": 2,
        "target": {"name": "iron-gear-wheel", "per_minute": 60},
        "source_fingerprint": "isolated-live-fixture-not-catalog",
        "game_version": "2.1.25",
    }
    infrastructure = (
        {"name": "transport-belt", "type": "transport-belt",
         "size": {"width": 1, "height": 1},
         "placed_by": "transport-belt", "belt_speed": .03125},
        {"name": "inserter", "type": "inserter",
         "size": {"width": 1, "height": 1},
         "placed_by": "inserter",
         "inserter_pickup_position": {"x": 0, "y": -1},
         "inserter_drop_position": {"x": 0, "y": 1}},
    )
    result = generate_draft(
        plan, columns=2, infrastructure=infrastructure,
        available_items=frozenset({"transport-belt", "inserter"}))
    if result["routing_preflight"]["status"] != "item_lanes_geometry_validated":
        raise RuntimeError("Live fixture did not produce routed item lanes")
    return result["exchange"], len(result["document"]["blueprint"]["entities"])


def place_generated(rcon) -> dict:
    exchange, expected = generated_exchange()
    response = str(rcon.command("/c storage.ae_d_blueprint='';rcon.print('AE_D_INIT')"))
    if "AE_D_INIT" not in response:
        raise RuntimeError("Cannot initialize disposable generated blueprint transfer")
    for i in range(0, len(exchange), 700):
        chunk = exchange[i:i + 700]
        if "'" in chunk:
            raise RuntimeError("Unsafe transfer character")
        response = str(rcon.command(
            "/c storage.ae_d_blueprint=storage.ae_d_blueprint..'" +
            chunk + "';rcon.print('AE_D_CHUNK')"))
        # Lua uses .. for concatenation; do not retry an unacknowledged write.
        if "AE_D_CHUNK" not in response:
            raise RuntimeError("Generated blueprint transfer failed")
    lua = (
        "local ok,reason=pcall(function()"
        "local s=game.surfaces['ae-phase-d-physical-smoke'];"
        "s.request_to_generate_chunks({100,0},3);s.force_generate_chunk_requests();"
        "local area={{80,-30},{120,30}};"
        "for _,e in pairs(s.find_entities_filtered{area=area,"
        "type={'tree','simple-entity','resource','cliff'}}) do e.destroy() end;"
        "local ground={};for yy=-30,30 do for xx=80,120 do "
        "ground[#ground+1]={name='landfill',position={xx,yy}} "
        "end end;s.set_tiles(ground,true);"
        "local inv=game.create_inventory(1);local stack=inv[1];"
        "local code=stack.import_stack(storage.ae_d_blueprint);"
        "if not stack.is_blueprint_setup() then error('import:'..tostring(code)) end;"
        "local imported=stack.get_blueprint_entities() or {};"
        "local ghosts=stack.build_blueprint{surface=s,force=game.forces.player,"
        "position={100,0},build_mode=defines.build_mode.superforced};"
        "local revived=0;local recipes=0;"
        "for _,ghost in pairs(ghosts) do "
        "if ghost.valid and ghost.type=='entity-ghost' then "
        "local _,entity=ghost.silent_revive();"
        "if entity and entity.valid then revived=revived+1;"
        "local ok,r=pcall(function()return entity.get_recipe() end);"
        "if ok and r and r.name=='iron-gear-wheel' then recipes=recipes+1 end "
        "end end end;"
        "local physical=s.find_entities_filtered{name='assembling-machine-1',"
        "area={{80,-30},{120,30}}};"
        "local assigned=0;for _,e in pairs(physical) do "
        "local yes,r=pcall(function()return e.get_recipe() end);"
        "if yes and r and r.name=='iron-gear-wheel' then assigned=assigned+1 end end;"
        "s.request_to_generate_chunks({180,0},2);s.force_generate_chunk_requests();"
        "for _,e in pairs(s.find_entities_filtered{area={{160,-25},{200,25}},"
        "type={'tree','simple-entity','resource','cliff'}}) do e.destroy() end;"
        "local direct=0;local direct_recipes=0;"
        "local by_type={};local failed={};"
        "for _,e in pairs(imported) do "
        "local p=e.position;"
        "local created=s.create_entity{name=e.name,force=game.forces.player,"
        "position={180+p.x,p.y},direction=e.direction or 0};"
        "if created and created.valid then "
        "direct=direct+1;by_type[e.name]=(by_type[e.name] or 0)+1;"
        "if e.recipe then "
        "local yes=pcall(function()created.set_recipe(e.recipe)end);"
        "if yes then local assigned=created.get_recipe();"
        "if assigned and assigned.name==e.recipe then "
        "direct_recipes=direct_recipes+1 end end end "
        "else failed[#failed+1]=e.name end end;"
        "rcon.print('AE_D_RESULT:'..helpers.table_to_json{"
        "expected=#imported,ghosts_created=#ghosts,ghost_revived=revived,"
        "ghost_machines_present=#physical,ghost_recipes=assigned,"
        "direct_created=direct,direct_recipes=direct_recipes,"
        "by_type=by_type,failed=failed})"
        "end);if not ok then rcon.print('AE_D_ERROR:'..tostring(reason)) end"
    )
    response = str(rcon.command("/c " + lua))
    if "AE_D_RESULT:" not in response:
        raise RuntimeError("Generated blueprint import or physical placement failed: " +
                           response[:220])
    result = json.loads(response.split("AE_D_RESULT:", 1)[1])
    if result.get("expected") != expected:
        raise RuntimeError("Game imported an unexpected entity count")
    result["ghost_placement_complete"] = (
        result.get("ghost_machines_present") == 2
        and result.get("ghost_recipes") == 2)
    result["placement_complete"] = (
        result.get("direct_created") == expected
        and result.get("direct_recipes") == 2
        and not result.get("failed"))
    result["placement_method"] = "direct_creative_from_imported_blueprint"
    result["production_throughput"] = "not_verified"
    return result

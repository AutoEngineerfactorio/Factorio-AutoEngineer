"""Physical direct-creative placement for observed Pyanodons multi-material draft.

Reads only the archived pY catalog to choose a real recipe/machine; the
archive is stale for current mod signature and must NOT qualify live gameplay.
"""
from __future__ import annotations

import json
from pathlib import Path

from blueprint_design_engine import generate_draft
from qt_save_catalog_cache import read_save_catalog

ROOT = Path(__file__).resolve().parents[1]


def observed_multi_exchange() -> tuple[str, int]:
    directory = (ROOT / ".local/factorio-profiles/pyanodons-2-1-23"
                 / "script-output/autoengineer/catalog/9464-519638285/g16")
    frame = read_save_catalog(directory, game_version="2.1.25")
    if frame is None:
        raise RuntimeError("Archived pY catalog missing")
    caps = frame["capabilities"]
    recipe = next(r for r in caps["recipes"] if r["name"] == "coal-phenol")
    machine = next(m for m in caps["machines"] if m["name"] == "hpf")
    infrastructure = (
        {"name": "transport-belt", "type": "transport-belt",
         "size": {"width": 1, "height": 1},
         "placed_by": "transport-belt", "belt_speed": .03125},
        {"name": "inserter", "type": "inserter",
         "size": {"width": 1, "height": 1}, "placed_by": "inserter",
         "inserter_pickup_position": {"x": 0, "y": -1},
         "inserter_drop_position": {"x": 0, "y": 1}},
        {"name": "steel-chest", "type": "container",
         "size": {"width": 1, "height": 1}, "placed_by": "steel-chest"},
    )
    plan = {"recipe": recipe, "machine": machine, "status": "estimated",
            "machine_count": 1, "target": {"name": "phenol"},
            "source_fingerprint": "archived-g16-disposable-test-only",
            "game_version": "2.1.25"}
    result = generate_draft(plan, infrastructure=infrastructure,
                            available_items=frozenset({"transport-belt", "inserter", "steel-chest"}))
    if result["routing_preflight"]["status"] != "separate_item_taps_geometry_only":
        raise RuntimeError("Four-sided pY material routing not generated")
    return result["exchange"], len(result["document"]["blueprint"]["entities"])


def verify_observed_multi_placement(rcon) -> dict:
    exchange, expected = observed_multi_exchange()
    response = str(rcon.command(
        "/c storage.ae_d_multi='';rcon.print('AE_D_MULTI_INIT')"))
    if "AE_D_MULTI_INIT" not in response:
        raise RuntimeError("Multi-material blueprint transfer initialization failed")
    for index, offset in enumerate(range(0, len(exchange), 680)):
        piece = exchange[offset:offset + 680]
        if "'" in piece:
            raise ValueError("Unsafe blueprint transfer")
        response = str(rcon.command(
            "/c storage.ae_d_multi=storage.ae_d_multi..'" +
            piece + "';rcon.print('AE_D_MULTI_ACK_" + str(index) + "')"))
        if "AE_D_MULTI_ACK_" + str(index) not in response:
            raise RuntimeError("Blueprint chunk was not acknowledged")
    lua = (
        "local ok,err=pcall(function()"
        "local s=game.surfaces['ae-phase-d-physical-smoke'];"
        "s.request_to_generate_chunks({260,0},3);s.force_generate_chunk_requests();"
        "for _,e in pairs(s.find_entities_filtered{area={{240,-25},{280,25}},"
        "type={'tree','simple-entity','resource','cliff'}}) do e.destroy() end;"
        "local inv=game.create_inventory(1);local b=inv[1];"
        "local code=b.import_stack(storage.ae_d_multi);"
        "if not b.is_blueprint_setup() then error('import:'..tostring(code)) end;"
        "local rows=b.get_blueprint_entities() or {};"
        "local counts={};local failed={};local machines=0;local recipe_ok=0;"
        "for _,row in ipairs(rows) do "
        "local p=row.position;"
        "local entity=s.create_entity{name=row.name,force=game.forces.player,"
        "position={260+p.x,p.y},direction=row.direction or 0};"
        "if entity and entity.valid then "
        "counts[row.name]=(counts[row.name] or 0)+1;"
        "if row.name=='hpf' then "
        "machines=machines+1;"
        "local yes=pcall(function()entity.set_recipe('coal-phenol')end);"
        "if yes then local recipe=entity.get_recipe();"
        "if recipe and recipe.name=='coal-phenol' then "
        "recipe_ok=recipe_ok+1 end end end "
        "else failed[#failed+1]=row.name end end;"
        "rcon.print('AE_D_MULTI_RESULT:'..helpers.table_to_json{"
        "imported=#rows,counts=counts,failed=failed,machines=machines,"
        "recipes=recipe_ok})"
        "end);if not ok then rcon.print('AE_D_MULTI_ERROR:'..tostring(err)) end"
    )
    response = str(rcon.command("/c " + lua))
    if "AE_D_MULTI_RESULT:" not in response:
        raise RuntimeError("Multi-material physical placement: " + response[:240])
    report = json.loads(response.split("AE_D_MULTI_RESULT:", 1)[1])
    report["expected"] = expected
    report["placement_complete"] = (
        report["imported"] == expected and not report["failed"]
        and sum(report["counts"].values()) == expected)
    report["recipe_assigned"] = report["recipes"] == 1
    report["actual_production"] = "not_verified"
    report["source_snapshot"] = "archived_pY_g16_test_only"
    return report

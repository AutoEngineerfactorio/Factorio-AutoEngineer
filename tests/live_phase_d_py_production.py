"""Observe physical crafting of pY high-pressure furnace on disposable surface."""
from __future__ import annotations

import json
import time


def _query(rcon, label: str, statement: str) -> dict:
    response = str(rcon.command("/c " + statement))
    if label not in response:
        raise RuntimeError("pY recipe probe failed: " + response[:230])
    return json.loads(response.split(label, 1)[1])


def test_py_multi_crafting(rcon) -> dict:
    setup = (
        "local ok,err=pcall(function()"
        "local s=game.surfaces['ae-phase-d-physical-smoke'];"
        "game.forces.player.research_all_technologies();"
        "local machines=s.find_entities_filtered{name='hpf',area={{250,-20},{280,20}}};"
        "local e=machines[1];if not e then error('missing observed hpf') end;"
        "local coal=0;local filter=0;local source_chests=0;"
        "for _,chest in pairs(s.find_entities_filtered{name='steel-chest',"
        "area={{250,-20},{280,20}}}) do "
        "if chest.position.y<0 then "
        "coal=coal+chest.insert{name='coal',count=200};"
        "source_chests=source_chests+1 "
        "elseif chest.position.x<260 then "
        "filter=filter+chest.insert{name='filtration-media',count=20};"
        "source_chests=source_chests+1 end end;"
        "local fuel=0;if e.burner then "
        "fuel=e.burner.inventory.insert{name='coal',count=50} end;"
        "local pole=s.create_entity{name='substation',"
        "position={269,0},force=game.forces.player};"
        "local west_pole=s.create_entity{name='substation',"
        "position={257,9},force=game.forces.player};"
        "local gen=s.create_entity{name='electric-energy-interface',"
        "position={269,4},force=game.forces.player};"
        "if gen then gen.power_production=10000000;gen.power_usage=0;"
        "gen.electric_interface_mode=defines.electric_interface_mode.primary_output end;"
        "local energy_set=pcall(function()e.energy=10000000 end);"
        "rcon.print('AE_PY_MULTI_SETUP:'..helpers.table_to_json{"
        "tick=game.tick,coal=coal,filtration_media=filter,fuel=fuel,"
        "input_source_chests=source_chests,"
        "electric_network=e.electric_network_id or -1,energy_set=energy_set,"
        "power_pole=pole~=nil,west_pole=west_pole~=nil,"
        "creative_generator=gen~=nil})"
        "end);if not ok then rcon.print('AE_PY_MULTI_ERROR:'..tostring(err)) end"
    )
    before = _query(rcon, "AE_PY_MULTI_SETUP:", setup)
    start = time.monotonic()
    time.sleep(42)
    statement = (
        "local ok,err=pcall(function()"
        "local s=game.surfaces['ae-phase-d-physical-smoke'];"
        "local e=s.find_entities_filtered{name='hpf',area={{250,-20},{280,20}}}[1];"
        "local inv=e.get_output_inventory();"
        "local out=inv and inv.get_contents() or {};"
        "local contents={};for _,r in pairs(out) do "
        "contents[r.name]=(contents[r.name] or 0)+r.count end;"
        "local belts=s.find_entities_filtered{name='transport-belt',"
        "area={{250,-15},{280,15}}};"
        "local belt_items={};for _,belt in pairs(belts) do "
        "for side=1,2 do local line=belt.get_transport_line(side);"
        "if line then for _,row in pairs(line.get_contents()) do "
        "belt_items[row.name]=(belt_items[row.name] or 0)+row.count "
        "end end end end;"
        "local chest_counts={};"
        "local chests=s.find_entities_filtered{name='steel-chest',"
        "area={{250,-20},{280,20}}};"
        "for _,chest in pairs(chests) do "
        "local inv=chest.get_inventory(defines.inventory.chest);"
        "if inv then for _,row in pairs(inv.get_contents()) do "
        "chest_counts[row.name]=(chest_counts[row.name] or 0)+row.count "
        "end end end;"
        "local arms={};"
        "for _,arm in pairs(s.find_entities_filtered{name='inserter',"
        "area={{250,-20},{280,20}}}) do "
        "local label='unknown';for k,v in pairs(defines.entity_status) do "
        "if v==arm.status then label=k;break end end;"
        "arms[#arms+1]={x=arm.position.x,y=arm.position.y,"
        "status=arm.status,status_name=label,"
        "electric=arm.electric_network_id or -1,energy=arm.energy,"
        "pickup=arm.pickup_position,drop=arm.drop_position} end;"
        "local name='unknown';for key,val in pairs(defines.entity_status) do "
        "if val==e.status then name=key;break end end;"
        "local current=e.get_recipe();"
        "rcon.print('AE_PY_MULTI_RESULT:'..helpers.table_to_json{"
        "tick=game.tick,status=e.status,status_name=name,"
        "recipe=current and current.name or '',energy=e.energy,"
        "network=e.electric_network_id or -1,"
        "output_inventory=contents,belts=belt_items,"
        "storage=chest_counts,storage_chests=#chests,arms=arms})"
        "end);if not ok then rcon.print('AE_PY_MULTI_ERROR:'..tostring(err)) end"
    )
    after = _query(rcon, "AE_PY_MULTI_RESULT:", statement)
    elapsed = time.monotonic() - start
    return {"setup": before, "observation": after,
            "elapsed_seconds": round(elapsed, 2),
            "ticks_per_second": round((after["tick"] - before["tick"]) / elapsed, 2),
            "byproduct_stored": after["storage"].get("coke", 0) > 0,
            "product_stored": after["storage"].get("phenol", 0) > 0,
            "outputs_observed": bool(after["output_inventory"].get("coke", 0)
                                     or after["output_inventory"].get("phenol", 0)
                                     or after["belts"].get("coke", 0)
                                     or after["belts"].get("phenol", 0))}

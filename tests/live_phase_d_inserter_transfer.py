"""Verify real long-handed inserter transfer in a disposable Factorio world."""
from __future__ import annotations

import json
import time


def _invoke(rcon, tag, lua):
    response = str(rcon.command("/c " + lua))
    if tag not in response:
        raise RuntimeError("Inserter test command failed: " + response[:350])
    return json.loads(response.split(tag, 1)[1])

def verify_long_handed(rcon):
    setup = _invoke(rcon, "AE_INS_SETUP:", (
        "local ok,result=pcall(function() "
        "local s=game.surfaces['ae-inserter-reach-acceptance'] or "
        "game.create_surface('ae-inserter-reach-acceptance',{water=0});"
        "s.request_to_generate_chunks({0,0},2);s.force_generate_chunk_requests();"
        "local proto=prototypes.entity['long-handed-inserter'];"
        "if not proto then error('long-handed prototype unavailable') end;"
        "local function xy(v) return v.x or v[1],v.y or v[2] end;"
        "local px,py=xy(proto.inserter_pickup_position);"
        "local dx,dy=xy(proto.inserter_drop_position);"
        "local x,y=40.5,40.5;"
        "local source=s.create_entity{name='steel-chest',position={x+px,y+py},force='player'};"
        "local sink=s.create_entity{name='steel-chest',position={x+dx,y+dy},force='player'};"
        "local arm=s.create_entity{name='long-handed-inserter',position={x,y},force='player',direction=0};"
        "local pole=s.create_entity{name='substation',position={x+6,y+2},force='player'};"
        "local power=s.create_entity{name='electric-energy-interface',position={x+6,y+5},force='player'};"
        "if not(source and sink and arm and pole and power) then error('entity placement failed') end;"
        "power.power_production=10000000;power.power_usage=0;"
        "power.electric_interface_mode=defines.electric_interface_mode.primary_output;"
        "source.insert{name='iron-plate',count=30};"
        "storage.ae_inserter_acceptance={source_pos={x+px,y+py},"
        "sink_pos={x+dx,y+dy},arm_pos={x,y}};"
        "return {pickup={x=px,y=py},drop={x=dx,y=dy},"
        "custom=proto.allow_custom_vectors,source=source.unit_number,"
        "sink=sink.unit_number,arm=arm.unit_number,pole=pole.unit_number,"
        "source_count=source.get_item_count('iron-plate')} end);"
        "rcon.print('AE_INS_SETUP:'..helpers.table_to_json(ok and result or {error=tostring(result)}))"
    ))
    if "error" in setup:
        raise RuntimeError("Setup: " + setup["error"])
    time.sleep(8)
    measured = _invoke(rcon,"AE_INS_RESULT:",(
        "local s=game.surfaces['ae-inserter-reach-acceptance'];"
        "local a=storage.ae_inserter_acceptance;"
        "local source=s.find_entity('steel-chest',a.source_pos);"
        "local sink=s.find_entity('steel-chest',a.sink_pos);"
        "local arm=s.find_entity('long-handed-inserter',a.arm_pos);"
        "if not(source and sink and arm) then "
        "rcon.print('AE_INS_RESULT:'..helpers.table_to_json{error='entity missing',"
        "source=source~=nil,sink=sink~=nil,arm=arm~=nil});return end;"
        "rcon.print('AE_INS_RESULT:'..helpers.table_to_json{"
        "source=source.get_item_count('iron-plate'),"
        "sink=sink.get_item_count('iron-plate'),"
        "held=arm.held_stack.valid_for_read and arm.held_stack.count or 0,"
        "status=arm.status,energy=arm.energy,"
        "pickup_position=arm.pickup_position,drop_position=arm.drop_position})"
    ))
    return {"setup":setup,"measured":measured,
            "transferred":measured["sink"]>0 and measured["source"]<30}

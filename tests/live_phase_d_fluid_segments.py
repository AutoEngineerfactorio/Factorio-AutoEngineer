"""Actual Factorio 2.1 fluid-segment validation for generated pipe routes."""
from __future__ import annotations

import json

from blueprint_fluid_network import join_fluid_stubs


def verify_fluid_segments(rcon) -> dict:
    endpoints = [
        {"fluid": fluid, "position": {"x": x + .5, "y": y + .5}}
        for fluid, y in (("water", 0), ("crude-oil", 4))
        for x in (0, 5)
    ]
    occupied = {(0, 0), (5, 0), (0, 4), (5, 4)}
    network = join_fluid_stubs(
        endpoints, occupied, pipe_name="pipe", first_entity_number=1)
    if any(n.get("status") != "pipe_geometry_connected" for n in network["networks"]):
        raise RuntimeError("Two fluid networks were not geometrically connected")
    tiles = sorted(occupied | {
        (int(e["position"]["x"] - .5), int(e["position"]["y"] - .5))
        for e in network["entities"]
    })
    parts = ",".join("{" + str(420 + x) + "," + str(y) + "}"
                     for x, y in tiles)
    script = (
        "local ok,err=pcall(function()"
        "local s=game.surfaces['ae-phase-d-physical-smoke'];"
        "s.request_to_generate_chunks({422,1},2);s.force_generate_chunk_requests();"
        "local tiles={" + parts + "};local created=0;local entities={};"
        "for _,p in ipairs(tiles) do "
        "local e=s.create_entity{name='pipe',position={p[1]+.5,p[2]+.5},"
        "force=game.forces.player};"
        "if e and e.valid then created=created+1;"
        "entities[p[1]..':'..p[2]]=e end end;"
        "local wa=entities['420:0'];local wb=entities['425:0'];"
        "local oa=entities['420:4'];local ob=entities['425:4'];"
        "if not (wa and wb and oa and ob) then "
        "error('Missing pipe network terminals') end;"
        "local water=wa.set_fluid_segment_fluid(1,{name='water',amount=100});"
        "local oil=oa.set_fluid_segment_fluid(1,{name='crude-oil',amount=100});"
        "local downstream_water=wb.get_fluid_segment_fluid(1);"
        "local downstream_oil=ob.get_fluid_segment_fluid(1);"
        "rcon.print('AE_D_FLUID_RESULT:'..helpers.table_to_json{"
        "created=created,water_inserted=water,oil_inserted=oil,"
        "water_destination=downstream_water,oil_destination=downstream_oil,"
        "water_source_segment=wa.get_fluid_segment_id(1),"
        "water_destination_segment=wb.get_fluid_segment_id(1),"
        "oil_source_segment=oa.get_fluid_segment_id(1),"
        "oil_destination_segment=ob.get_fluid_segment_id(1)})"
        "end);if not ok then rcon.print('AE_D_FLUID_ERROR:'..tostring(err)) end"
    )
    response = str(rcon.command("/c " + script))
    if "AE_D_FLUID_RESULT:" not in response:
        raise RuntimeError("Live fluid segment check: " + response[:240])
    data = json.loads(response.split("AE_D_FLUID_RESULT:", 1)[1])
    data["expected_pipes"] = len(tiles)
    data["physically_connected"] = (
        data["created"] == len(tiles)
        and data.get("water_destination", {}).get("name") == "water"
        and data.get("oil_destination", {}).get("name") == "crude-oil"
        and data["water_source_segment"] == data["water_destination_segment"]
        and data["oil_source_segment"] == data["oil_destination_segment"]
        and data["water_source_segment"] != data["oil_source_segment"]
    )
    data["factory_fluidbox_connection"] = "not_verified"
    return data

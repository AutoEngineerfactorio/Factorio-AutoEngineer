"""Measure actual crafting and item transport on the disposable Phase D surface."""
from __future__ import annotations

import json
import time


def command_json(rcon, prefix: str, lua: str) -> dict:
    response = str(rcon.command("/c " + lua))
    if prefix not in response:
        raise RuntimeError("Live production query failed: " + response[:230])
    return json.loads(response.split(prefix, 1)[1])


def measure_production(rcon, *, seconds: int = 10) -> dict:
    """Supply a generated two-assembler factory and observe live output.

    Uses the direct-creative imported blueprint located near x=180 on
    ae-phase-d-physical-smoke, never a user's game surface or save.
    """
    if not 3 <= seconds <= 30:
        raise ValueError("Production observation window out of range")
    lua = (
        "local ok,reason=pcall(function()"
        "local s=game.surfaces['ae-phase-d-physical-smoke'];"
        "local force=game.forces.player;"
        "local pole=s.create_entity{name='substation',"
        "position={185,1},force=force};"
        "local gen=s.create_entity{name='electric-energy-interface',"
        "position={185.5,3.5},force=force};"
        "if gen then gen.power_production=10000000;gen.power_usage=0;"
        "gen.electric_interface_mode=defines.electric_interface_mode.primary_output end;"
        "local belts=s.find_entities_filtered{name='transport-belt',"
        "area={{178,-3},{194,-1}}};"
        "local machines=s.find_entities_filtered{name='assembling-machine-1',"
        "area={{160,-25},{200,25}}};"
        "local fuelled=0;"
        "for _,machine in pairs(machines) do "
        "if machine.burner then "
        "local added=machine.burner.inventory.insert{name='coal',count=50};"
        "if added>0 then fuelled=fuelled+1 end end end;"
        "local inserted=0;"
        "for _,belt in pairs(belts) do "
        "local line=belt.get_transport_line(1);"
        "if line then for i=1,4 do "
        "local good=pcall(function()"
        "if line.insert_at_back{name='iron-plate',count=1} then "
        "inserted=inserted+1 end end);"
        "if not good then break end end end end;"
        "rcon.print('AE_D_PROD_SETUP:'..helpers.table_to_json{"
        "tick=game.tick,input_belts=#belts,inserted=inserted,fuelled=fuelled,"
        "pole_created=(pole~=nil),generator_created=(gen~=nil),"
        "pole_network=pole and pole.electric_network_id or -1,"
        "generator_network=gen and gen.electric_network_id or -1})"
        "end);if not ok then rcon.print('AE_D_PROD_ERROR:'..tostring(reason)) end"
    )
    setup = command_json(rcon, "AE_D_PROD_SETUP:", lua)
    start = time.monotonic()
    time.sleep(seconds)
    query = (
        "local ok,reason=pcall(function()"
        "local s=game.surfaces['ae-phase-d-physical-smoke'];"
        "local machines=s.find_entities_filtered{name='assembling-machine-1',"
        "area={{160,-25},{200,25}}};"
        "local out=s.find_entities_filtered{name='transport-belt',"
        "area={{178,4},{194,5}}};"
        "local counts={};local energy={};"
        "local active=0;local crafted=0;"
        "for _,e in pairs(machines) do "
        "energy[#energy+1]={network=e.electric_network_id or -1,"
        "energy=e.energy,status=e.status,x=e.position.x,y=e.position.y,"
        "burner_heat=e.burner and e.burner.remaining_burning_fuel or 0};"
        "if e.energy and e.energy>0 then active=active+1 end end;"
        "for _,belt in pairs(out) do "
        "for side=1,2 do local line=belt.get_transport_line(side);"
        "if line then for _,row in pairs(line.get_contents()) do "
        "counts[row.name]=(counts[row.name] or 0)+row.count end end end end;"
        "crafted=counts['iron-gear-wheel'] or 0;"
        "rcon.print('AE_D_PROD_RESULT:'..helpers.table_to_json{"
        "tick=game.tick,machines=#machines,energized_machines=active,"
        "machine_energy=energy,output_belts=#out,"
        "output_gear_observed=crafted,output_contents=counts})"
        "end);if not ok then rcon.print('AE_D_PROD_ERROR:'..tostring(reason)) end"
    )
    observed = command_json(rcon, "AE_D_PROD_RESULT:", query)
    elapsed = time.monotonic() - start
    output = {"setup": setup, "observation": observed,
              "elapsed_seconds": round(elapsed, 2),
              "observed_ticks_per_second": round(
                  max(0, observed["tick"] - setup["tick"]) / elapsed, 2),
              "production_observed": observed["output_gear_observed"] > 0,
              "verified_target_rate": False}
    return output

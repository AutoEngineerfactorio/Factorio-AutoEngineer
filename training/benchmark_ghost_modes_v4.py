"""Factorio 2.1.23 isolated blueprint placement v4: compare build modes.

Runs only on an owned disposable save copy. No original game saves are changed.
No claims of production throughput without live supply and consumption measurements.
"""
import argparse
import json
import sys
import time
from collections import Counter
from datetime import datetime, timezone

import live_benchmark_disposable as base

ROOT = base.ROOT
OUTPUT = ROOT / ".local/factorio-training/v3-benchmarks"
INDEX = base.BLUEPRINTS
PREV = OUTPUT / "live-20261101-120810" / "live_prototype_checks.jsonl"


def attempt(rcon, blueprint, identifier, mode, *, resource_patch=False, offset=(0, 0),
            chart_force=False, skip_fog=None):
    if (not isinstance(offset, tuple) or len(offset) != 2
            or any(type(v) is not int or abs(v) > 96 for v in offset)):
        raise ValueError("bounded integer benchmark offsets required")
    code=base.exchange_string(blueprint)
    base.transfer(rcon,code)
    lua=(
      "local ok,err=pcall(function() "
      "local s=game.surfaces['ae-benchmark-v3'];"
      "local area={{-125,-125},{125,125}};"
      "for _,e in pairs(s.find_entities_filtered{area=area}) do "
      "if e.valid and e.type~='character' then e.destroy() end end;"
      "local seeded=0;"
      + ("for x=-12,12 do for y=-12,12 do "
         "local ore=s.create_entity{name='iron-ore',position={x+0.5,y+0.5},"
         "amount=100000};if ore then seeded=seeded+1 end end end;"
         if resource_patch else "")
      + ("game.forces.player.chart_all(s);" if chart_force else "")
      + "local inv=game.create_inventory(1);local bp=inv[1];"
      "local import_result=bp.import_stack(storage.ae_benchmark_v3);"
      "if not bp.is_blueprint_setup() then "
      "rcon.print('AE_V4:'..helpers.table_to_json({"
      "status='import_failed',import_result=tostring(import_result)}));return end;"
      "local defs=bp.get_blueprint_entities() or {};"
      "local names={};local def_positions={};for _,item in pairs(defs) do "
      "names[item.name]=(names[item.name] or 0)+1;"
      "if #def_positions<32 then def_positions[#def_positions+1]={"
      "name=item.name,x=item.position.x,y=item.position.y} end end;"
      "local mode=defines.build_mode."+mode+";"
      "local ghosts=bp.build_blueprint{surface=s,force=game.forces.player,"
      f"position={{{offset[0]},{offset[1]}}},build_mode=mode"
      + (",skip_fog_of_war=true" if skip_fog is True
         else ",skip_fog_of_war=false" if skip_fog is False else "")
      + "};"
      "local observed={};local failures={};local ghost_valid=0;"
      "local ghost_positions={};"
      "local revived=0;local rev_err=0;"
      "for _,g in pairs(ghosts) do "
      "if g.valid and g.type=='entity-ghost' then "
      "ghost_valid=ghost_valid+1;"
      "local name=g.ghost_name or 'unknown';"
      "observed[name]=(observed[name] or 0)+1;"
      "if #ghost_positions<32 then ghost_positions[#ghost_positions+1]={"
      "name=name,x=g.position.x,y=g.position.y} end;"
      "local worked,items,e=pcall(function()return g.silent_revive() end);"
      "if worked and e and e.valid then revived=revived+1 "
      "else failures[name]=(failures[name] or 0)+1;"
      "if not worked then rev_err=rev_err+1 end end end end;"
      "local physically={};local real_count=0;"
      "for _,e in pairs(s.find_entities_filtered{area=area,force=game.forces.player}) do "
      "if e.valid and e.type~='entity-ghost' "
      "and e.type~='tile-ghost' then "
      "real_count=real_count+1;"
      "physically[e.name]=(physically[e.name] or 0)+1 end end;"
      "local missing={};for name,count in pairs(names) do "
      "local delta=count-(observed[name] or 0);"
      "if delta>0 then missing[name]=delta end end;"
      "rcon.print('AE_V4:'..helpers.table_to_json({status='observed',"
      "mode='"+mode+"',expected=#defs,ghost_returned=#ghosts,"
      "ghost_valid=ghost_valid,auxiliary_ghosts=#ghosts-ghost_valid,"
      "revived=revived,revive_errors=rev_err,"
      "world_real=real_count,expected_names=names,ghost_names=observed,"
      "missing_from_ghosts=missing,failed_revives=failures,"
      "def_positions=def_positions,ghost_positions=ghost_positions,"
      "world_names=physically,seeded_resource_tiles=seeded,game_tick=game.tick})) "
      "end);if not ok then rcon.print('AE_V4_ERROR:'..tostring(err)) end"
    )
    response=str(rcon.command("/c "+lua))
    if "AE_V4_ERROR:" in response:
        return {"id":identifier,"mode":mode,"status":"lua_error",
                "message":response.split("AE_V4_ERROR:",1)[1][:400]}
    if "AE_V4:" not in response:
        return {"id":identifier,"mode":mode,"status":"missing_result",
                "message":response[:400]}
    obj=json.loads(response.split("AE_V4:",1)[1].strip())
    obj.update(id=identifier,mode=mode,resource_patch=resource_patch,offset=offset,
               chart_force=chart_force,skip_fog=skip_fog)
    return obj


def choose():
    data=[json.loads(x) for x in PREV.open(encoding="utf-8")]
    choices=[x for x in data if x["ready_for_placement_candidate"]]
    choices.sort(key=lambda r:(r["entity_count"],r["blueprint_id"]))
    return choices


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--limit",type=int,default=12)
    args=parser.parse_args()
    if not 1<=args.limit<=98:
        parser.error("limit must be 1–98 for controlled 2.1.23 benchmark")
    chosen=choose()[:args.limit]
    assert chosen
    work=OUTPUT/("live-v4-"+datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S"))
    work.mkdir(parents=True,exist_ok=False)
    process=None
    rcon=None
    summary={"version":"2.1.23","source":"isolated Pyanodons 2.1.23",
             "sample_size":len(chosen),"ghost_modes":["normal","forced","superforced"],
             "reported":0,"mode_outcomes":{},"warnings":[],
             "original_game_saves_modified":False,
             "physical_production_measured":False}
    try:
        process,port,password,copy=base.start_isolated(work)
        summary["save_copy"]=str(copy)
        rcon=base.connect(process,port,password)
        gate=str(rcon.command("/c rcon.print('AE_V4_READY')"))
        if "AE_V4_READY" not in gate:
            gate=str(rcon.command("/c rcon.print('AE_V4_READY')"))
        if "AE_V4_READY" not in gate:
            raise RuntimeError("RCON preflight failed")
        summary["surface_setup"]=base.surface_setup(rcon)
        print("RUNNING V4 GHOST COMPARISON",len(chosen),flush=True)
        counts=Counter()
        with (work/"placement_modes.jsonl").open("w",encoding="utf-8") as output:
            for i,row in enumerate(chosen,1):
                ident=row["blueprint_id"]
                bp=json.loads((INDEX/(ident+".json")).read_text(encoding="utf-8"))
                for mode in ("normal","forced","superforced"):
                    started=time.perf_counter()
                    try:
                        observation=attempt(rcon,bp,ident,mode)
                    except Exception as error:
                        observation={"id":ident,"mode":mode,"status":"exception",
                                     "message":str(error)[:400]}
                    observation["seconds"]=round(time.perf_counter()-started,3)
                    observation["source_entities"]=len(bp.get("entities",[]))
                    observation["original_blueprint_modified"]=False
                    output.write(json.dumps(observation,ensure_ascii=False)+"\n")
                    output.flush()
                    key=(mode,observation.get("status"))
                    counts[key]+=1
                    if observation.get("status")=="observed":
                        counts[(mode,"complete_revival")]+=bool(
                            observation["revived"]==observation["expected"])
                summary["reported"]=i
                if i % 5==0 or i==len(chosen):
                    print("COMPLETED",i,"of",len(chosen)," | ",
                          dict((m,counts[(m,"complete_revival")]) for m in
                               ("normal","forced","superforced")),flush=True)
        summary["mode_outcomes"]={mode:{"complete":counts[(mode,"complete_revival")],
                                       "observed":counts[(mode,"observed")],
                                       "errors":counts[(mode,"exception")]+counts[(mode,"lua_error")]}
                                  for mode in ("normal","forced","superforced")}
    except Exception as error:
        summary["warnings"].append(f"{type(error).__name__}: {str(error)[:400]}")
        print("ERROR",summary["warnings"][-1],flush=True)
    finally:
        if rcon:
            rcon.close()
        if process and process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=25)
            except Exception as error:
                summary["warnings"].append("Owned server shutdown: "+str(error)[:150])
        summary["finished_utc"]=datetime.now(timezone.utc).isoformat()
        (work/"summary.json").write_text(json.dumps(summary,indent=2),encoding="utf-8")
        print("REPORT",work,flush=True)
        print(json.dumps(summary,indent=2),flush=True)
    return 0 if not summary["warnings"] and summary["reported"]==len(chosen) else 1


if __name__=="__main__":
    sys.exit(main())

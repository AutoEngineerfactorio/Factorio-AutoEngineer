"""V9: physical placement on a verified flat ground testing surface.

Only modifies an owned *copy* of a disposable 2.1.23 Pyanodons save.
Replaces synthetic empty-space with grass-1 on the benchmark surface.
This is not a claim that the blueprints work on their original planets.
"""
import argparse
import json
import sys
import time
from collections import Counter
from datetime import datetime, timezone

import benchmark_ghost_modes_v4 as ghosts
import benchmark_placement_v5 as v5
import live_benchmark_disposable as base


def prepare_ground(rcon):
    expression=(
      "local s=game.surfaces['ae-benchmark-v3'];"
      "if not prototypes.tile['grass-1'] then error('grass-1 unavailable') end;"
      "local tiles={};"
      "for x=-96,96 do for y=-96,96 do "
      "tiles[#tiles+1]={name='grass-1',position={x,y}} end end;"
      "s.set_tiles(tiles,true,false);"
      "local positions={{-16,0},{-5,0},{0,0},{16,0},{32,32},{64,0}};"
      "local samples={};"
      "for _,p in pairs(positions) do "
      "samples[#samples+1]={x=p[1],y=p[2],tile=s.get_tile(p[1],p[2]).name,"
      "can_place=s.can_place_entity{name='iron-chest',"
      "position={p[1]+0.5,p[2]+0.5},force=game.forces.player}} end;"
      "rcon.print('AE_FLAT:'..helpers.table_to_json({"
      "requested_tiles=#tiles,samples=samples}))"
    )
    return base.command_json(rcon,expression,"AE_FLAT:")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit",type=int,default=24)
    args=parser.parse_args()
    if not 1<=args.limit<=98:
        parser.error("limit should be 1..98")
    group,mining=v5.candidates(args.limit)
    run=base.OUT/("live-v9-"+datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S"))
    run.mkdir(parents=True,exist_ok=False)
    summary={"experiment":"flat_ground_placement_after_empty_space_discovery",
             "requested_candidates":len(group),
             "resource_examples":len(mining),
             "game_version":"2.1.23",
             "source_save_unchanged":True,
             "production_rates_measured":0,
             "warnings":[]}
    proc=rcon=None
    cases=[("synthetic-control",v5.synthetic(),(0,0),False),
           ("synthetic-control",v5.synthetic(),(32,32),False)]
    for row in group:
        doc=json.loads((ghosts.INDEX/(row["blueprint_id"]+".json")).read_text(encoding="utf-8"))
        cases.append((row["blueprint_id"],doc,(0,0),False))
    for row in mining:
        doc=json.loads((ghosts.INDEX/(row["blueprint_id"]+".json")).read_text(encoding="utf-8"))
        cases.append((row["blueprint_id"],doc,(0,0),False))
        cases.append((row["blueprint_id"],doc,(0,0),True))
    counters=Counter()
    try:
        proc,port,password,copy=base.start_isolated(run)
        summary["copy"]=str(copy)
        rcon=base.connect(proc,port,password)
        gate=str(rcon.command("/c rcon.print('AE_V9_GATE')"))
        if "AE_V9_GATE" not in gate:
            gate=str(rcon.command("/c rcon.print('AE_V9_GATE')"))
        if "AE_V9_GATE" not in gate:
            raise RuntimeError("Could not confirm command permission")
        base.surface_setup(rcon)
        summary["ground_evidence"]=prepare_ground(rcon)
        if not all(s["tile"]=="grass-1" and s["can_place"]
                   for s in summary["ground_evidence"]["samples"]):
            raise RuntimeError("Flat surface validation failed; not safe to benchmark")
        print("FLAT SURFACE VALIDATED",len(cases),"cases",flush=True)
        with (run/"placements.jsonl").open("w",encoding="utf-8") as out:
            for i,(ident,doc,offset,ore) in enumerate(cases,1):
                start=time.perf_counter()
                try:
                    row=ghosts.attempt(rcon,doc,ident,"superforced",
                                        offset=offset,resource_patch=ore)
                except Exception as exc:
                    row={"id":ident,"status":"exception",
                         "error":type(exc).__name__+": "+str(exc)[:230]}
                row["source_entities"]=len(doc["entities"])
                row["elapsed_seconds"]=round(time.perf_counter()-start,3)
                row["flat_ground_test"]=True
                row["production_verified"]=False
                row["complete_ghosts"]=(
                    row.get("status")=="observed" and
                    row["ghost_valid"]==row["expected"] and
                    row["ghost_names"]==row["expected_names"])
                row["complete_revived"]=(
                    row["complete_ghosts"] and
                    row["revived"]==row["expected"])
                counters["total"]+=1
                counters["ghost_complete"]+=row["complete_ghosts"]
                counters["revived_complete"]+=row["complete_revived"]
                counters[row["status"]]+=1
                out.write(json.dumps(row,ensure_ascii=False)+"\n")
                out.flush()
                if i%10==0 or i==len(cases):
                    print("FLAT",i,"/",len(cases),
                          "complete",counters["revived_complete"],flush=True)
        summary["counts"]=dict(counters)
    except Exception as exc:
        summary["warnings"].append(type(exc).__name__+": "+str(exc)[:300])
        print("V9 ERROR",summary["warnings"][-1],flush=True)
    finally:
        if rcon:
            rcon.close()
        if proc and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=25)
            except Exception as exc:
                summary["warnings"].append("shutdown "+str(exc)[:120])
        (run/"summary.json").write_text(json.dumps(summary,indent=2),
                                           encoding="utf-8")
        print("RUN_DIR",run,flush=True)
        print(json.dumps(summary,indent=2),flush=True)
    return 0 if not summary["warnings"] else 1


if __name__=="__main__":
    sys.exit(main())

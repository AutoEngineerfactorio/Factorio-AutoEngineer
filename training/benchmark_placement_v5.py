"""V5 placement benchmark: varied candidates, known-good control, resource lane.

All tests use one isolated Factorio 2.1.23 copied Pyanodons save.
No community original is edited, and outputs remain unverified for production.
"""
import argparse
import json
import sys
import time
from collections import Counter
from datetime import datetime, timezone

import benchmark_ghost_modes_v4 as ghost
import live_benchmark_disposable as base


def synthetic():
    """Simple, nonoverlapping diagnostic blueprint entirely authored for tests."""
    names=("iron-chest", "transport-belt", "iron-chest", "medium-electric-pole")
    return {
        "item":"blueprint",
        "version":(2 << 48) | (1 << 32),
        "entities":[{"entity_number":idx,"name":name,
                     "position":{"x":idx*3+.5,"y":0.5}}
                    for idx,name in enumerate(names,1)]
    }


def candidates(limit):
    options=ghost.choose()
    not_drills=[r for r in options if "burner-mining-drill" not in r["entity_types"]]
    drills=[r for r in options if "burner-mining-drill" in r["entity_types"]]
    return not_drills[:limit],drills[:4]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit",type=int,default=24)
    args=parser.parse_args()
    if not 1<=args.limit<=40:
        parser.error("bounded 1..40 nonresource candidates")
    normal,mining=candidates(args.limit)
    run=base.OUT/("live-v5-"+datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S"))
    run.mkdir(parents=True,exist_ok=False)
    summary={"version":"2.1.23","date_utc":datetime.now(timezone.utc).isoformat(),
             "candidate_count":len(normal),"resource_design_count":len(mining),
             "diagnostic_control":True,"source_save_untouched":True,
             "measured_production_rates":0,"warnings":[]}
    process=rcon=None
    counts=Counter()
    try:
        process,port,password,copy=base.start_isolated(run)
        summary["isolated_save_copy"]=str(copy)
        rcon=base.connect(process,port,password)
        ready=str(rcon.command("/c rcon.print('AE_V5_GATE')"))
        if "AE_V5_GATE" not in ready:
            ready=str(rcon.command("/c rcon.print('AE_V5_GATE')"))
        if "AE_V5_GATE" not in ready:
            raise RuntimeError("Console gate unavailable")
        summary["surface"]=base.surface_setup(rcon)
        tests=[("synthetic-control",synthetic(),"superforced",False)]
        for row in normal:
            item=json.loads((ghost.INDEX/(row["blueprint_id"]+".json")).read_text(encoding="utf-8"))
            tests.append((row["blueprint_id"],item,"superforced",False))
        for row in mining:
            item=json.loads((ghost.INDEX/(row["blueprint_id"]+".json")).read_text(encoding="utf-8"))
            tests.append((row["blueprint_id"],item,"superforced",False))
            tests.append((row["blueprint_id"],item,"superforced",True))
        print("V5 run",len(tests),"test attempts including",len(mining),"resource pairs",flush=True)
        with (run/"placements.jsonl").open("w",encoding="utf-8") as output:
            for i,(ident,item,mode,resource) in enumerate(tests,1):
                start=time.perf_counter()
                try:
                    result=ghost.attempt(rcon,item,ident,mode,resource_patch=resource)
                except Exception as exc:
                    result={"id":ident,"mode":mode,"resource_patch":resource,
                            "status":"exception","message":str(exc)[:350]}
                result["source_entities"]=len(item["entities"])
                result["elapsed_seconds"]=round(time.perf_counter()-start,3)
                result["benchmark_lane"]="resource_patch" if resource else "cleared_ground"
                result["new_physical_production_measured"]=False
                output.write(json.dumps(result,separators=(",",":"),ensure_ascii=False)+"\n")
                output.flush()
                counts[result["status"]]+=1
                if result.get("status")=="observed":
                    counts["complete_ghosts"]+=(
                        result["ghost_returned"]==result["expected"])
                    counts["complete_revived"]+=(
                        result["revived"]==result["expected"])
                if i%5==0 or i==len(tests):
                    print("V5",i,"/",len(tests),"ghost-complete",
                          counts["complete_ghosts"],flush=True)
        summary["attempts"]=len(tests)
        summary["counts"]=dict(counts)
        summary["ghost_complete"]=counts["complete_ghosts"]
        summary["revived_complete"]=counts["complete_revived"]
    except Exception as exc:
        summary["warnings"].append(type(exc).__name__+": "+str(exc)[:350])
        print("BENCHMARK ERROR",summary["warnings"][-1],flush=True)
    finally:
        if rcon:
            rcon.close()
        if process and process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=25)
            except Exception as exc:
                summary["warnings"].append("server shutdown: "+str(exc)[:200])
        summary["finished_utc"]=datetime.now(timezone.utc).isoformat()
        (run/"summary.json").write_text(json.dumps(summary,indent=2),encoding="utf-8")
        print("REPORT",run,flush=True)
        print(json.dumps(summary,indent=2),flush=True)
    return 0 if not summary["warnings"] and summary.get("attempts")==len(tests) else 1


if __name__=="__main__":
    sys.exit(main())

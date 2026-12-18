"""Anchor-shift comparison using the same isolated Factorio 2.1.23 executable."""
import argparse
import json
import sys
import time
from collections import Counter
from datetime import datetime, timezone

import benchmark_ghost_modes_v4 as ghosts
import benchmark_placement_v5 as v5
import live_benchmark_disposable as base


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--limit",type=int,default=12)
    args=parser.parse_args()
    if not 1<=args.limit<=24:
        parser.error("limit must be 1..24")
    chosen,_=v5.candidates(args.limit)
    root=base.OUT/("live-v6-"+datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S"))
    root.mkdir(parents=True,exist_ok=False)
    outcomes=Counter()
    summary={"experiment":"placement_anchor_shifts",
             "source":"isolated Factorio 2.1.23 Pyanodons",
             "source_save_untouched":True,
             "control_targets":[(0,0),(32,32),(-32,-32),(64,0)],
             "community_targets":[(0,0),(32,32)],
             "warnings":[]}
    proc=rcon=None
    trials=[]
    for p in summary["control_targets"]:
        trials.append(("synthetic-control",v5.synthetic(),tuple(p)))
    for row in chosen:
        data=json.loads((ghosts.INDEX/(row["blueprint_id"]+".json")).read_text(encoding="utf-8"))
        for p in summary["community_targets"]:
            trials.append((row["blueprint_id"],data,tuple(p)))
    try:
        proc,port,password,copy=base.start_isolated(root)
        summary["disposable_copy"]=str(copy)
        rcon=base.connect(proc,port,password)
        ready=str(rcon.command("/c rcon.print('AE_V6_READY')"))
        if "AE_V6_READY" not in ready:
            ready=str(rcon.command("/c rcon.print('AE_V6_READY')"))
        if "AE_V6_READY" not in ready:
            raise RuntimeError("RCON gate closed")
        summary["surface"]=base.surface_setup(rcon)
        print("ANCHOR TEST",len(trials),"cases",flush=True)
        with (root/"anchors.jsonl").open("w",encoding="utf-8") as file:
            for i,(ident,blueprint,offset) in enumerate(trials,1):
                start=time.perf_counter()
                try:
                    result=ghosts.attempt(rcon,blueprint,ident,"superforced",offset=offset)
                except Exception as error:
                    result={"id":ident,"offset":offset,"status":"exception",
                            "error":str(error)[:250]}
                result["runtime_seconds"]=round(time.perf_counter()-start,3)
                result["full_placement"]=bool(
                    result.get("status")=="observed"
                    and result["revived"]==result["expected"])
                outcomes[(tuple(offset),result["status"])]+=1
                outcomes[(tuple(offset),"complete")]+=result["full_placement"]
                file.write(json.dumps(result,ensure_ascii=False)+"\n")
                file.flush()
                if i%8==0 or i==len(trials):
                    print("ANCHOR",i,"/",len(trials),flush=True)
        summary["completed"]=len(trials)
        summary["mode_totals"]={str(k):v for k,v in outcomes.items()}
    except Exception as error:
        summary["warnings"].append(type(error).__name__+": "+str(error)[:300])
    finally:
        if rcon:
            rcon.close()
        if proc and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=25)
            except Exception as error:
                summary["warnings"].append("shutdown: "+str(error)[:100])
        (root/"summary.json").write_text(json.dumps(summary,indent=2),
                                           encoding="utf-8")
        print("OUTPUT",root,flush=True)
        print(json.dumps(summary,indent=2),flush=True)
    return 0 if not summary["warnings"] else 1


if __name__=="__main__":
    sys.exit(main())

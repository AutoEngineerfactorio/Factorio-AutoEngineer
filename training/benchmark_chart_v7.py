"""Diagnose blueprint fog-of-war charting with copied 2.1.23 test save."""
import json
import sys
import time
from datetime import datetime, timezone

import benchmark_ghost_modes_v4 as v4
import benchmark_placement_v5 as v5
import live_benchmark_disposable as base


def main():
    root=base.OUT/("live-v7-"+datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S"))
    root.mkdir(parents=True,exist_ok=False)
    selected,miners=v5.candidates(8)
    trials=[
        ("synthetic-control",v5.synthetic(),(0,0),False,None,False),
        ("synthetic-control",v5.synthetic(),(0,0),False,False,False),
        ("synthetic-control",v5.synthetic(),(0,0),True,None,False),
        ("synthetic-control",v5.synthetic(),(0,0),True,False,False),
        ("synthetic-control",v5.synthetic(),(32,32),True,False,False),
    ]
    for row in selected:
        bp=json.loads((v4.INDEX/(row["blueprint_id"]+".json")).read_text(encoding="utf-8"))
        trials.append((row["blueprint_id"],bp,(0,0),True,False,False))
        trials.append((row["blueprint_id"],bp,(32,32),True,False,False))
    for row in miners:
        bp=json.loads((v4.INDEX/(row["blueprint_id"]+".json")).read_text(encoding="utf-8"))
        trials.append((row["blueprint_id"],bp,(0,0),True,False,False))
        trials.append((row["blueprint_id"],bp,(0,0),True,False,True))
    summary={"test":"chart_and_skip_fog_factorial","trials_expected":len(trials),
             "game_version":"2.1.23","original_save_untouched":True,
             "warnings":[],"live_production_measured":False}
    proc=rcon=None
    try:
        proc,port,password,copy=base.start_isolated(root)
        summary["copy"]=str(copy)
        rcon=base.connect(proc,port,password)
        ready=str(rcon.command("/c rcon.print('AE_V7_GATE')"))
        if "AE_V7_GATE" not in ready:
            ready=str(rcon.command("/c rcon.print('AE_V7_GATE')"))
        if "AE_V7_GATE" not in ready:
            raise RuntimeError("Console permission gate unavailable")
        summary["surface"]=base.surface_setup(rcon)
        with (root/"fog_chart_tests.jsonl").open("w",encoding="utf-8") as out:
            for idx,(ident,bp,offset,chart,skip,ore) in enumerate(trials,1):
                start=time.perf_counter()
                try:
                    res=v4.attempt(rcon,bp,ident,"superforced",offset=offset,
                                   chart_force=chart,skip_fog=skip,
                                   resource_patch=ore)
                except Exception as exc:
                    res={"id":ident,"status":"exception",
                         "error":type(exc).__name__+": "+str(exc)[:150],
                         "offset":offset,"chart_force":chart,"skip_fog":skip,
                         "resource_patch":ore}
                res["duration_seconds"]=round(time.perf_counter()-start,3)
                res["full_ghost_placement"]=(
                    res.get("status")=="observed" and
                    res.get("revived")==res.get("expected"))
                out.write(json.dumps(res,ensure_ascii=False)+"\n")
                out.flush()
                if idx%5==0 or idx==len(trials):
                    print("V7",idx,"/",len(trials),flush=True)
        summary["trials_completed"]=len(trials)
    except Exception as exc:
        summary["warnings"].append(type(exc).__name__+": "+str(exc)[:220])
    finally:
        if rcon:
            rcon.close()
        if proc and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=25)
            except Exception as exc:
                summary["warnings"].append("shutdown "+str(exc)[:120])
        summary["finish_utc"]=datetime.now(timezone.utc).isoformat()
        (root/"summary.json").write_text(json.dumps(summary,indent=2),
                                           encoding="utf-8")
        print("V7 REPORT",root,flush=True)
        print(json.dumps(summary,indent=2),flush=True)
    return 0 if not summary["warnings"] else 1


if __name__=="__main__":
    sys.exit(main())

"""V19 bounded large-blueprint placement benchmark in copied Factorio save."""
import argparse
import hashlib
import json
import sys
import time
from collections import Counter
from datetime import datetime, timezone

import benchmark_flat_ground_v9 as ground
import benchmark_ghost_modes_v4 as ghost
import live_benchmark_disposable as base

BASE=base.OUT
PREV=BASE/"benchmark_500_diagnostic_v18.jsonl"


def candidates():
    result=[]
    for line in PREV.open(encoding="utf-8"):
        row=json.loads(line)
        if row["diagnostic_class"]=="requires_larger_layout_test":
            result.append(row)
    return sorted(result,key=lambda row:(row["entity_count"],row["blueprint_id"]))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start",type=int,default=0)
    parser.add_argument("--limit",type=int,default=30)
    args=parser.parse_args()
    choices=candidates()
    if len(choices)!=78 or args.start<0 or not 1<=args.limit<=40:
        parser.error("Expected 78 candidates; start>=0 and limit 1..40")
    selected=choices[args.start:args.start+args.limit]
    if not selected:
        parser.error("No candidates within selected range")
    run=BASE/("large-v19-"+datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S"))
    run.mkdir(parents=True,exist_ok=False)
    summary={"game_version":"2.1.23",
             "profile":"isolated disposable Pyanodons",
             "start_index":args.start,"requested":len(selected),
             "source_save_unchanged":True,"original_blueprints_unchanged":True,
             "production_measured":False,"warnings":[]}
    proc=rcon=None
    counts=Counter()
    try:
        proc,port,password,copy=base.start_isolated(run)
        summary["disposable_save_copy"]=str(copy)
        rcon=base.connect(proc,port,password)
        reply=str(rcon.command("/c rcon.print('AE_V19_GATE')"))
        if "AE_V19_GATE" not in reply:
            reply=str(rcon.command("/c rcon.print('AE_V19_GATE')"))
        if "AE_V19_GATE" not in reply:
            raise RuntimeError("RCON permission gate unavailable")
        base.surface_setup(rcon)
        surface=ground.prepare_ground(rcon)
        assert all(x["tile"]=="grass-1" and x["can_place"]
                   for x in surface["samples"])
        print("V19 GAME READY",len(selected),"candidates",flush=True)
        with (run/"large_placements.jsonl").open("w",encoding="utf-8") as out:
            for i,choice in enumerate(selected,1):
                start=time.perf_counter()
                identity=choice["blueprint_id"]
                row={"blueprint_id":identity,
                     "source_ent_count":choice["entity_count"],
                     "source_original_unchanged":True,
                     "game_version":"2.1.23"}
                try:
                    path=base.BLUEPRINTS/(identity+".json")
                    raw=path.read_bytes()
                    if hashlib.sha256(raw).hexdigest()!=identity:
                        raise ValueError("source SHA mismatch")
                    blueprint=json.loads(raw)
                    if not isinstance(blueprint.get("entities"),list):
                        raise ValueError("source entities unavailable")
                    if choice["invalid_entity_number_count"]:
                        row["status"]="invalid_source_numbering_unmodified"
                    else:
                        obs=ghost.attempt(rcon,blueprint,identity,"superforced")
                        row.update(obs)
                        original=Counter(x["name"] for x in blueprint["entities"])
                        accepted=Counter(obs.get("expected_names",{}))
                        row["source_name_census_preserved"]=(original==accepted)
                        row["imported_entity_revived"]=(obs.get("status")=="observed"
                            and obs.get("ghost_valid")==obs.get("expected")
                            and obs.get("ghost_names")==obs.get("expected_names")
                            and obs.get("revived")==obs.get("expected"))
                        row["full_source_census_revival"]=(
                            row["source_name_census_preserved"]
                            and row["imported_entity_revived"])
                        row["missing_original_names"]=dict(original-accepted)
                        row["status"]=(
                            "source_census_revived" if row["full_source_census_revival"]
                            else "source_import_loss" if not row["source_name_census_preserved"]
                            else "ghost_revival_incomplete"
                        )
                except Exception as exc:
                    row["status"]="exception"
                    row["error"]=type(exc).__name__+": "+str(exc)[:250]
                row["duration_seconds"]=round(time.perf_counter()-start,3)
                row["throughput_verified"]=False
                row["training_approved"]=False
                counts[row["status"]]+=1
                out.write(json.dumps(row,ensure_ascii=False)+"\n")
                out.flush()
                if i%5==0 or i==len(selected):
                    print("LARGE",i,"/",len(selected),
                          "strict_pass",counts["source_census_revived"],
                          "exceptions",counts["exception"],flush=True)
        summary["completed"]=len(selected)
        summary["results"]=dict(counts)
    except Exception as exc:
        summary["warnings"].append(type(exc).__name__+": "+str(exc)[:280])
        print("RUN_ERROR",summary["warnings"],flush=True)
    finally:
        if rcon:
            rcon.close()
        if proc and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=25)
            except Exception as exc:
                summary["warnings"].append("shutdown: "+str(exc)[:120])
        (run/"summary.json").write_text(json.dumps(summary,indent=2),
                                          encoding="utf-8")
        print("REPORT",run,flush=True)
        print(json.dumps(summary,indent=2),flush=True)
    return 0 if not summary["warnings"] and summary.get("completed")==len(selected) else 1


if __name__=="__main__":
    sys.exit(main())

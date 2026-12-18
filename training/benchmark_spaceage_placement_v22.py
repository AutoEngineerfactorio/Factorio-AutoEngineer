"""V22 test Space Age-compatible small community blueprints in a new isolated save.

This is an entity-import/ghost-revival screen, not factory throughput verification.
"""
import argparse
import hashlib
import json
import secrets
import shutil
import subprocess
import sys
import time
from collections import Counter
from datetime import datetime, timezone

import benchmark_flat_ground_v9 as ground
import benchmark_ghost_modes_v4 as ghost
import benchmark_spaceage_v21 as space
import live_benchmark_disposable as base

ROOT=base.ROOT
BASE=base.OUT
V20=BASE/"benchmark_500_placement_v20.jsonl"
SPACE=BASE/"spaceage-v21-20261101-131112/prototype_results_500.jsonl"
SPACE_SAVE=BASE/"spaceage-v21-20261101-131112/spaceage-new-disposable.zip"
EXCLUDED={"space-platform-hub","thruster","asteroid-collector","cargo-bay",
          "rocket-silo","fusion-reactor"}


def candidates():
    p={r["blueprint_id"]:r for r in map(json.loads,V20.open(encoding="utf-8"))}
    s={r["blueprint_id"]:r for r in map(json.loads,SPACE.open(encoding="utf-8"))}
    chosen=[]
    for key,r in p.items():
        if not r["live_entity_prototype_absence"] or s[key]["missing_entity_prototypes"]:
            continue
        if r["invalid_entity_number_count"]:
            continue
        path=base.BLUEPRINTS/(key+".json")
        source=json.loads(path.read_text(encoding="utf-8"))
        names={e["name"] for e in source["entities"]}
        if len(source["entities"])<=300 and not (EXCLUDED & names):
            chosen.append((len(source["entities"]),key))
    return sorted(chosen)


def start(run):
    config,mods,settings=space.make_settings(run)
    copied=run/"copied-spaceage-disposable.zip"
    shutil.copy2(SPACE_SAVE,copied)
    port,rcon_port=base.open_port(),base.open_port()
    while rcon_port==port:
        rcon_port=base.open_port()
    password=secrets.token_urlsafe(30)
    log=(run/"server.log").open("wb")
    try:
        proc=subprocess.Popen([
            str(base.EXE),"--config",str(config),
            "--mod-directory",str(mods),"--start-server",str(copied),
            "--server-settings",str(settings),"--port",str(port),
            "--rcon-bind",f"127.0.0.1:{rcon_port}","--rcon-password",password
        ],cwd=str(base.EXE.parent),stdout=log,stderr=subprocess.STDOUT)
    finally:
        log.close()
    return proc,rcon_port,password,copied


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--limit",type=int,default=25)
    parser.add_argument("--start",type=int,default=0)
    args=parser.parse_args()
    all_choices=candidates()
    if not 1<=args.limit<=40 or args.start<0:
        parser.error("limit must be 1..40; start >= 0")
    selected=all_choices[args.start:args.start+args.limit]
    if not selected:
        parser.error("No eligible Space Age candidate at that offset")
    run=BASE/("spaceage-place-v22-"+datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S"))
    run.mkdir(parents=True,exist_ok=False)
    summary={
        "test":"Space Age small land-based source-census placement",
        "version":"2.1.23","mod_profile":"official Space Age + Quality + Elevated Rails",
        "available_candidates":len(all_choices),
        "start":args.start,"requested":len(selected),
        "original_game_save_unchanged":True,
        "original_source_blueprints_unchanged":True,
        "measured_production_cases":0,"warnings":[]}
    proc=rcon=None
    counters=Counter()
    try:
        proc,port,password,copy=start(run)
        summary["save_copy"]=str(copy)
        rcon=base.connect(proc,port,password)
        response=str(rcon.command("/c rcon.print('AE_V22_READY')"))
        if "AE_V22_READY" not in response:
            response=str(rcon.command("/c rcon.print('AE_V22_READY')"))
        if "AE_V22_READY" not in response:
            raise RuntimeError("Console gate unavailable")
        base.surface_setup(rcon)
        surface=ground.prepare_ground(rcon)
        summary["ground_samples"]=surface
        safe_spots=[x for x in surface["samples"]
                    if (x["x"],x["y"]) in ((32,32),(64,0))]
        if len(safe_spots)!=2 or not all(x["tile"]=="grass-1" and x["can_place"]
                   for x in safe_spots):
            raise RuntimeError("Shifted flat-ground fixture not buildable")
        summary["placement_anchor"]=[32,32]
        summary["origin_blocked_but_preserved"]=any(
            x["x"]==0 and x["y"]==0 and not x["can_place"]
            for x in surface["samples"])
        print("SPACE AGE PHYSICAL TEST",len(selected),"from",len(all_choices),flush=True)
        with (run/"source_placement.jsonl").open("w",encoding="utf-8") as out:
            for index,(expected,key) in enumerate(selected,1):
                started=time.perf_counter()
                result={"blueprint_id":key,"source_entities":expected}
                try:
                    raw=(base.BLUEPRINTS/(key+".json")).read_bytes()
                    if hashlib.sha256(raw).hexdigest()!=key:
                        raise ValueError("source hash mismatch")
                    bp=json.loads(raw)
                    reported=ghost.attempt(rcon,bp,key,"superforced",
                                           offset=(32,32))
                    source_names=Counter(e["name"] for e in bp["entities"])
                    imported_names=Counter(reported.get("expected_names",{}))
                    fidelity=source_names==imported_names
                    revived=(reported.get("status")=="observed"
                             and reported.get("ghost_valid")==reported.get("expected")
                             and reported.get("ghost_names")==reported.get("expected_names")
                             and reported.get("revived")==reported.get("expected"))
                    result.update(reported)
                    result["source_census_preserved"]=fidelity
                    result["imported_entities_revived"]=revived
                    result["full_source_census_revived"]=fidelity and revived
                    result["lost_names"]=dict(source_names-imported_names)
                    status="strict_pass" if fidelity and revived else (
                        "source_import_loss" if not fidelity else "revival_incomplete")
                except Exception as exc:
                    status="exception"
                    result["error"]=type(exc).__name__+": "+str(exc)[:250]
                result["status"]=status
                result["duration_seconds"]=round(time.perf_counter()-started,3)
                result["production_verified"]=False
                result["training_approved"]=False
                counters[status]+=1
                out.write(json.dumps(result,ensure_ascii=False)+"\n")
                out.flush()
                if index%5==0 or index==len(selected):
                    print("SPACE AGE",index,"/",len(selected),
                          "strict",counters["strict_pass"],
                          "errors",counters["exception"],flush=True)
        summary["counts"]=dict(counters)
        summary["tested"]=len(selected)
    except Exception as exc:
        summary["warnings"].append(type(exc).__name__+": "+str(exc)[:300])
        print("ERROR",summary["warnings"],flush=True)
    finally:
        if rcon:
            rcon.close()
        if proc and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=25)
            except Exception as exc:
                summary["warnings"].append("shutdown "+str(exc)[:100])
        (run/"summary.json").write_text(json.dumps(summary,indent=2),encoding="utf-8")
        print("RUN_DIR",run,flush=True)
        print(json.dumps(summary,indent=2),flush=True)
    return 0 if not summary["warnings"] and summary.get("tested")==len(selected) else 1


if __name__=="__main__":
    sys.exit(main())

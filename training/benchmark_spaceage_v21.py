"""V21 independent Space Age 2.1.23 game-compatibility lane.

Creates its OWN disposable save, config and mod directory. No Steam game or
existing user's Vanilla/Pyanodons profile is modified.
"""
import json
import secrets
import subprocess
import sys
from collections import Counter
from datetime import datetime, timezone

import live_benchmark_disposable as base

DATA=base.ROOT/".local/factorio-training/v3-benchmarks"
INPUT=DATA/"preflight_500.jsonl"


def make_settings(path):
    text=base.ORIGINAL_CONFIG.read_text(encoding="utf-8")
    src="read-data="+str(base.EXE.parent.parent.parent/"data")
    import re
    text,n=re.subn(r"(?m)^read-data=.*$",lambda _:src,text,count=1)
    if n!=1:
        raise RuntimeError("Cannot isolate read-data setting")
    text,n=re.subn(r"(?m)^write-data=.*$",lambda _:"write-data="+str(path),text,count=1)
    if n!=1:
        raise RuntimeError("Cannot isolate write-data setting")
    config=path/"config.ini"
    config.write_text(text,encoding="utf-8")
    mods=path/"mods"
    mods.mkdir()
    mod_list={"mods":[{"name":name,"enabled":True} for name in
                       ("base","elevated-rails","quality","recycler","space-age")]}
    (mods/"mod-list.json").write_text(json.dumps(mod_list,indent=2),encoding="utf-8")
    settings=json.loads(base.SETTINGS.read_text(encoding="utf-8"))
    settings["visibility"]={"public":False,"lan":False}
    settings["auto_pause"]=False
    settingsfile=path/"server-settings.json"
    settingsfile.write_text(json.dumps(settings,indent=2),encoding="utf-8")
    return config,mods,settingsfile


def main():
    root=DATA/("spaceage-v21-"+datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S"))
    root.mkdir(parents=True,exist_ok=False)
    summary={"game_version":"2.1.23",
             "requested_mods":["base","elevated-rails","quality","recycler","space-age"],
             "original_saves_untouched":True,"original_profiles_untouched":True,
             "scope":"live prototype availability only; no construction or production",
             "warnings":[]}
    proc=rcon=None
    try:
        config,mods,settings=make_settings(root)
        save=root/"spaceage-new-disposable.zip"
        stdout=(root/"create.log").open("wb")
        try:
            create=subprocess.run([
                str(base.EXE),"--config",str(config),
                "--mod-directory",str(mods),"--create",str(save)
            ],cwd=str(base.EXE.parent),stdout=stdout,
                stderr=subprocess.STDOUT,timeout=170,check=False)
        finally:
            stdout.close()
        if create.returncode!=0 or not save.is_file():
            raise RuntimeError("Space Age isolated save creation failed: "+str(create.returncode))
        print("CREATED OWN SPACE AGE SAVE",save.stat().st_size,"bytes",flush=True)
        p1,p2=base.open_port(),base.open_port()
        while p2==p1:
            p2=base.open_port()
        pwd=secrets.token_urlsafe(28)
        log=(root/"game.log").open("wb")
        try:
            proc=subprocess.Popen([
                str(base.EXE),"--config",str(config),
                "--mod-directory",str(mods),"--start-server",str(save),
                "--server-settings",str(settings),"--port",str(p2),
                "--rcon-bind",f"127.0.0.1:{p1}","--rcon-password",pwd
            ],cwd=str(base.EXE.parent),stdout=log,stderr=subprocess.STDOUT)
        finally:
            log.close()
        rcon=base.connect(proc,p1,pwd)
        gate=str(rcon.command("/c rcon.print('AE_V21_READY')"))
        if "AE_V21_READY" not in gate:
            gate=str(rcon.command("/c rcon.print('AE_V21_READY')"))
        if "AE_V21_READY" not in gate:
            raise RuntimeError("Space Age RCON gate unavailable")
        names={n for row in map(json.loads,INPUT.open(encoding="utf-8"))
               for n in row.get("entity_types",{})}
        proto=base.check_live_prototypes(rcon,names,"entity")
        live_names=Counter()
        results=[]
        for src in map(json.loads,INPUT.open(encoding="utf-8")):
            absent=sorted(name for name in src["entity_types"] if not proto.get(name,False))
            current={"blueprint_id":src["blueprint_id"],
                     "active_game":"Factorio 2.1.23 Space Age official mods",
                     "missing_entity_prototypes":absent,
                     "all_source_entities_have_game_prototypes":not absent,
                     "game_placement_verified":False,
                     "source_file_unchanged":True}
            live_names["prototype_available" if not absent else "prototype_missing"]+=1
            results.append(current)
        with (root/"prototype_results_500.jsonl").open("w",encoding="utf-8") as out:
            for record in results:
                out.write(json.dumps(record,ensure_ascii=False)+"\n")
        summary["compared_500"]=len(results)
        summary["counts"]=dict(live_names)
        summary["available_entity_types"]=sum(proto.values())
        summary["total_entity_types"]=len(proto)
        summary["space_age_probe"]={
           name:bool(proto.get(name)) for name in
           ("space-platform-hub","asteroid-collector","thruster",
            "foundry","recycler","turbo-transport-belt")
        }
        print("LIVE SPACE AGE RESULTS",summary["counts"],
              summary["space_age_probe"],flush=True)
    except Exception as exc:
        summary["warnings"].append(type(exc).__name__+": "+str(exc)[:400])
        print("ERROR",summary["warnings"],flush=True)
    finally:
        if rcon:
            rcon.close()
        if proc and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=25)
            except Exception as exc:
                summary["warnings"].append("shutdown "+str(exc)[:180])
        (root/"summary.json").write_text(json.dumps(summary,indent=2),encoding="utf-8")
        print("REPORT_DIR",root,flush=True)
    return 0 if not summary["warnings"] and summary.get("compared_500")==500 else 1


if __name__=="__main__":
    sys.exit(main())

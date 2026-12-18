"""Isolated Factorio 2.1.23 benchmark on a copied disposable save.

The Steam client/save is never accessed. Records prototype checks for the
500 queued designs and tests physical placement of a bounded compatible subset.
"""
from __future__ import annotations

import base64
import json
import re
import secrets
import shutil
import socket
import subprocess
import sys
import time
import zlib
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "agent"))
from launcher_services import Rcon  # noqa: E402

EXE = Path(r"D:\AI\Factorio-Isolated-2.1.23\Factorio_2.1.22\bin\x64\factorio.exe")
ORIGINAL_CONFIG = ROOT / ".local/factorio-profiles/pyanodons-2-1-23/config/config.ini"
ORIGINAL_SAVE = ROOT / ".local/factorio-profiles/pyanodons-2-1-23/saves/phase-d-fresh-disposable.zip"
MODS = ROOT / ".local/mod-test-mods/2.1.23"
SETTINGS = ROOT / ".local/launcher-profiles/2.1.23/server-settings.json"
PREFLIGHT = ROOT / ".local/factorio-training/v3-benchmarks/preflight_500.jsonl"
BLUEPRINTS = ROOT / ".local/factorio-training/community-index"
OUT = ROOT / ".local/factorio-training/v3-benchmarks"
SAFE_PROTOTYPE = re.compile(r"^[a-zA-Z0-9_.-]{1,120}$")


def open_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1",0))
        return sock.getsockname()[1]


def command_json(rcon, expression, tag):
    response = str(rcon.command("/c " + expression))
    if tag not in response:
        raise RuntimeError("Game query failed: " + response[:220])
    text = response.split(tag,1)[1].strip()
    return json.loads(text)


def check_live_prototypes(rcon, names, proto):
    result = {}
    safe = [name for name in sorted(set(names)) if SAFE_PROTOTYPE.fullmatch(name)]
    for at in range(0,len(safe),35):
        segment = safe[at:at+35]
        lua = ("local n={" + ",".join(json.dumps(x) for x in segment) + "};" +
               ";local a={};for _,k in pairs(n) do "
               "a[k]=(prototypes."+proto+"[k]~=nil) end;"
               "rcon.print('AE_V3_PROTOTYPES:'..helpers.table_to_json(a))")
        result.update(command_json(rcon,lua,"AE_V3_PROTOTYPES:"))
    return result


def transfer(rcon, exchange):
    r = str(rcon.command("/c storage.ae_benchmark_v3='';rcon.print('AE_V3_INIT')"))
    if "AE_V3_INIT" not in r:
        raise RuntimeError("Failed to initialize RCON transfer")
    for idx in range(0,len(exchange),1400):
        chunk=exchange[idx:idx+1400]
        if not re.fullmatch(r"[0-9A-Za-z+/=]+",chunk):
            raise ValueError("unsafe exchange text")
        reply=str(rcon.command("/c storage.ae_benchmark_v3=storage.ae_benchmark_v3..'"
                                +chunk+"';rcon.print('AE_V3_CHUNK')"))
        if "AE_V3_CHUNK" not in reply:
            raise RuntimeError("Unacknowledged blueprint chunk; no retry")
    return len(exchange)


def exchange_string(blueprint):
    payload = json.dumps({"blueprint":blueprint},ensure_ascii=False,
                         separators=(",",":"),allow_nan=False)
    return "0"+base64.b64encode(zlib.compress(payload.encode("utf-8"),6)).decode("ascii")


def surface_setup(rcon):
    lua=(
      "local ok,why=pcall(function() "
      "local s=game.surfaces['ae-benchmark-v3'] or "
      "game.create_surface('ae-benchmark-v3',{water=0});"
      "s.request_to_generate_chunks({0,0},5);"
      "s.force_generate_chunk_requests();"
      "local s2=game.surfaces['ae-benchmark-v3-direct'] or "
      "game.create_surface('ae-benchmark-v3-direct',{water=0});"
      "s2.request_to_generate_chunks({0,0},5);"
      "s2.force_generate_chunk_requests();"
      "for _,e in pairs(s2.find_entities_filtered{area={{-125,-125},{125,125}},"
      "type={'tree','simple-entity','resource','cliff'}}) do "
      "if e.valid then e.destroy() end end;"
      "for _,e in pairs(s.find_entities_filtered{area={{-125,-125},{125,125}},"
      "type={'tree','simple-entity','resource','cliff'}}) do "
      "if e.valid then e.destroy() end end;"
      "rcon.print('AE_V3_SURFACE:'..helpers.table_to_json({tick=game.tick})) "
      "end);if not ok then rcon.print('AE_V3_ERROR:'..tostring(why)) end"
    )
    return command_json(rcon,lua,"AE_V3_SURFACE:")


def place(rcon, row, blueprint):
    exchange = exchange_string(blueprint)
    transferred = transfer(rcon,exchange)
    lua = (
      "local ok,reason=pcall(function() "
      "local s=game.surfaces['ae-benchmark-v3'];"
      "local box={{-125,-125},{125,125}};"
      "for _,e in pairs(s.find_entities_filtered{area=box}) do "
      "if e.valid and e.type~='character' then e.destroy() end end;"
      "local inv=game.create_inventory(1);local stack=inv[1];"
      "local imported=stack.import_stack(storage.ae_benchmark_v3);"
      "if not stack.is_blueprint_setup() then "
      "rcon.print('AE_V3_PLACE:'..helpers.table_to_json({import_failed=true,"
      "import_result=tostring(imported)}));return end;"
      "local definitions=stack.get_blueprint_entities() or {};"
      "local ghosts=stack.build_blueprint{surface=s,force=game.forces.player,"
      "position={0,0},build_mode=defines.build_mode.superforced};"
      "local revived=0;local by_type={};"
      "for _,ghost in pairs(ghosts) do "
      "if ghost.valid and ghost.type=='entity-ghost' then "
      "local success,entity=ghost.silent_revive();"
      "if success and entity and entity.valid then "
      "revived=revived+1;by_type[entity.name]=(by_type[entity.name] or 0)+1 "
      "end end end;"
      "local entities=s.find_entities_filtered{area=box,force=game.forces.player};"
      "local assigned=0;local powered=0;local placed=0;"
      "for _,e in pairs(entities) do "
      "if e.valid and e.type~='entity-ghost' then "
      "placed=placed+1;"
      "local yes,r=pcall(function()return e.get_recipe() end);"
      "if yes and r then assigned=assigned+1 end;"
      "if e.energy and e.energy>0 then powered=powered+1 end end end;"
      "local s2=game.surfaces['ae-benchmark-v3-direct'];"
      "for _,e in pairs(s2.find_entities_filtered{area=box}) do "
      "if e.valid and e.type~='character' then e.destroy() end end;"
      "local x0=1e9;local y0=1e9;local x1=-1e9;local y1=-1e9;"
      "for _,v in pairs(definitions) do local p=v.position;"
      "x0=math.min(x0,p.x);y0=math.min(y0,p.y);"
      "x1=math.max(x1,p.x);y1=math.max(y1,p.y) end;"
      "local direct=0;local fail={};local recipe_ok=0;"
      "local allowed=0;local denied=0;local uncertain=0;"
      "if x1-x0<=160 and y1-y0<=160 then "
      "for _,v in pairs(definitions) do local p=v.position;"
      "local legal,yes=pcall(function()return s2.can_place_entity{"
      "name=v.name,position={-75+p.x-x0,-75+p.y-y0},"
      "direction=v.direction or 0,force=game.forces.player} end);"
      "if not legal then uncertain=uncertain+1 "
      "elseif yes then allowed=allowed+1 else denied=denied+1 end;"
      "local success,e=pcall(function()return s2.create_entity{"
      "name=v.name,position={-75+p.x-x0,-75+p.y-y0},"
      "direction=v.direction or 0,force=game.forces.player} end);"
      "if success and e and e.valid then direct=direct+1;"
      "if v.recipe then local ok=pcall(function()e.set_recipe(v.recipe)end);"
      "if ok then recipe_ok=recipe_ok+1 end end "
      "else fail[#fail+1]=v.name end end "
      "else fail[#fail+1]='bounded_area_exceeded' end;"
      "rcon.print('AE_V3_PLACE:'..helpers.table_to_json({"
      "imported=#definitions,ghosts=#ghosts,revived=revived,"
      "placed=placed,recipes_assigned=assigned,"
      "direct_created=direct,direct_failed=fail,"
      "can_place_true=allowed,can_place_false=denied,"
      "can_place_error=uncertain,"
      "direct_recipes_assigned=recipe_ok,"
      "entities_with_positive_energy=powered,by_type=by_type,tick=game.tick})) "
      "end);if not ok then rcon.print('AE_V3_ERROR:'..tostring(reason)) end"
    )
    raw = str(rcon.command("/c "+lua))
    if "AE_V3_ERROR:" in raw:
        return {"status":"lua_error","error":raw.split("AE_V3_ERROR:",1)[1][:350],
                "exchange_chars":transferred}
    if "AE_V3_PLACE:" not in raw:
        return {"status":"no_game_result","reply":raw[:350],
                "exchange_chars":transferred}
    result=json.loads(raw.split("AE_V3_PLACE:",1)[1])
    result["exchange_chars"]=transferred
    result["source_blueprint_id"]=row["blueprint_id"]
    result["status"]="placed" if result.get("revived")==len(blueprint["entities"]) else "partial_or_failed_placement"
    result["verified_production_rate_items_per_second"]=None
    result["power_consumption_watts"]=None
    return result


def start_isolated(work):
    for path in (EXE,ORIGINAL_CONFIG,ORIGINAL_SAVE,SETTINGS):
        if not path.is_file():
            raise FileNotFoundError(path)
    if not MODS.is_dir():
        raise FileNotFoundError(MODS)
    binary_data = EXE.parent.parent.parent / "data"
    if not (binary_data / "base/info.json").exists():
        raise RuntimeError("Isolated game binary missing its own base data")
    version = subprocess.run([str(EXE),"--version"],capture_output=True,text=True,
                             timeout=20,check=True).stdout
    if not re.search(r"Version:\s+2\.1\.23\b",version):
        raise RuntimeError("Unexpected game version: "+version[:150])
    copied_config = work / "config.ini"
    text = ORIGINAL_CONFIG.read_text(encoding="utf-8")
    text,n = re.subn(r"(?m)^read-data=.*$",lambda _: "read-data="+str(binary_data),text,count=1)
    if n != 1:
        raise RuntimeError("No read-data declaration found")
    text,n = re.subn(r"(?m)^write-data=.*$",lambda _: "write-data="+str(work),text,count=1)
    if n != 1:
        raise RuntimeError("No write-data declaration found")
    copied_config.write_text(text,encoding="utf-8")
    copied_save=work / "copied-disposable.zip"
    shutil.copy2(ORIGINAL_SAVE,copied_save)
    config = json.loads(SETTINGS.read_text(encoding="utf-8"))
    config["auto_pause"]=False
    config["visibility"]={"public":False,"lan":False}
    settings=work/"server-settings.json"
    settings.write_text(json.dumps(config,indent=2),encoding="utf-8")
    rport,gameport=open_port(),open_port()
    while gameport==rport:
        gameport=open_port()
    password=secrets.token_urlsafe(32)
    log=(work/"factorio.log").open("wb")
    try:
        process=subprocess.Popen([
            str(EXE),"--config",str(copied_config),
            "--mod-directory",str(MODS),
            "--start-server",str(copied_save),
            "--server-settings",str(settings),
            "--port",str(gameport),
            "--rcon-bind",f"127.0.0.1:{rport}",
            "--rcon-password",password
        ],cwd=str(EXE.parent),stdout=log,stderr=subprocess.STDOUT)
    finally:
        log.close()
    return process,rport,password,copied_save


def connect(process,port,password):
    deadline=time.monotonic()+200
    while time.monotonic()<deadline:
        if process.poll() is not None:
            raise RuntimeError("Isolated test server exited on startup")
        try:
            rcon=Rcon(port,password)
            rcon.sock.settimeout(40)
            return rcon
        except (OSError,ValueError,ConnectionError,TimeoutError):
            time.sleep(2)
    raise TimeoutError("Disposable server RCON timeout")


def main():
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--max-placements",type=int,default=12)
    args=parser.parse_args()
    if not 0 <= args.max_placements <= 40:
        parser.error("0 to 40 placements per bounded run")
    rows=[json.loads(x) for x in PREFLIGHT.open(encoding="utf-8")]
    OUT.mkdir(parents=True,exist_ok=True)
    work=OUT/("live-"+datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S"))
    work.mkdir(parents=True,exist_ok=False)
    summary={"game_version":"2.1.23", "isolation":"copied_disposable_pyanodons_save",
             "source_copy_only":True,"steam_client_or_save_touched":False,
             "queued":len(rows),"physical_limit":args.max_placements,
             "live_prototype_checks":0,"physical_placements":0,
             "production_verified":0, "warnings":[]}
    process=None
    rcon=None
    try:
        print("STARTING ISOLATED FACTORIO 2.1.23",flush=True)
        process,rport,password,copied_save=start_isolated(work)
        summary["disposable_copy"]=str(copied_save)
        rcon=connect(process,rport,password)
        response=str(rcon.command("/c rcon.print('AE_V3_GATE')"))
        if "AE_V3_GATE" not in response:
            response=str(rcon.command("/c rcon.print('AE_V3_GATE')"))
        if "AE_V3_GATE" not in response:
            raise RuntimeError("Creative console permission gate not confirmed")
        print("ISOLATED GAME READY",flush=True)
        name_set={k for row in rows for k in row.get("entity_types",{})}
        entities=check_live_prototypes(rcon,name_set,"entity")
        recipe_set={name for row in rows for name in row.get("unknown_recipe_names_vs_snapshot",[])}
        recipes=check_live_prototypes(rcon,recipe_set,"recipe")
        summary["live_prototype_checks"]=len(entities)
        summary["live_recipe_checks"]=len(recipes)
        all_unknown=Counter()
        eligible=[]
        for row in rows:
            absent=sorted(n for n in row.get("entity_types",{}) if not entities.get(n,False))
            bad_recipes=sorted(n for n in row.get("unknown_recipe_names_vs_snapshot",[])
                               if not recipes.get(n,False))
            for name in absent:
                all_unknown[name]+=1
            data=dict(row)
            data["missing_prototypes_in_actual_game"]=absent
            data["missing_recipes_in_actual_game"]=bad_recipes
            data["game_prototype_checked"]=True
            data["ready_for_placement_candidate"]=bool(
                not absent and not bad_recipes and not row.get("invalid_numbers")
                and not row.get("invalid_positions") and row.get("entity_count",0)<=300)
            if data["ready_for_placement_candidate"]:
                eligible.append(data)
            with (work/"live_prototype_checks.jsonl").open("a",encoding="utf-8") as out:
                out.write(json.dumps(data,separators=(",",":"))+"\n")
        summary["missing_prototype_frequency"]=dict(all_unknown.most_common(30))
        summary["zero_missing_prototype_designs"]=sum(
            not json.loads(x)["missing_prototypes_in_actual_game"]
            for x in (work/"live_prototype_checks.jsonl").open(encoding="utf-8"))
        summary["eligible_for_small_placement"]=len(eligible)
        print("LIVE PROTOTYPE CHECKS COMPLETE:",summary["live_prototype_checks"],
              "names; small candidates:",len(eligible),flush=True)
        if args.max_placements:
            summary["surface"]=surface_setup(rcon)
            eligible.sort(key=lambda row:(row["entity_count"],row["blueprint_id"]))
            with (work/"live_placements.jsonl").open("w",encoding="utf-8") as out:
                for row in eligible[:args.max_placements]:
                    id=row["blueprint_id"]
                    try:
                        blueprint=json.loads((BLUEPRINTS/(id+".json")).read_text(encoding="utf-8"))
                        started=time.perf_counter()
                        placement=place(rcon,row,blueprint)
                        placement["runtime_seconds"]=round(time.perf_counter()-started,3)
                    except Exception as exc:
                        placement={"status":"exception","source_blueprint_id":id,
                                   "error":f"{type(exc).__name__}: {str(exc)[:240]}"}
                    out.write(json.dumps(placement,separators=(",",":"))+"\n")
                    out.flush()
                    summary["physical_placements"]+=1
                    print("PLACEMENT",summary["physical_placements"],
                          row["entity_count"],placement["status"],flush=True)
        # Baseline tick rate is an observation, not proof of per-layout UPS.
        start_tick=command_json(rcon,
            "rcon.print('AE_V3_TICK:'..helpers.table_to_json({tick=game.tick}))",
            "AE_V3_TICK:")["tick"]
        t0=time.monotonic()
        time.sleep(4)
        end_tick=command_json(rcon,
            "rcon.print('AE_V3_TICK:'..helpers.table_to_json({tick=game.tick}))",
            "AE_V3_TICK:")["tick"]
        delta=time.monotonic()-t0
        summary["isolated_server_tick_rate_sample"]={
            "ticks":end_tick-start_tick,
            "elapsed_seconds":round(delta,3),
            "observed_ups":round((end_tick-start_tick)/delta,2),
            "not_per_design_or_production_ups":True}
    except Exception as exc:
        summary["warnings"].append(f"{type(exc).__name__}: {str(exc)[:400]}")
        print("BENCHMARK ERROR:",summary["warnings"][-1],flush=True)
    finally:
        if rcon:
            rcon.close()
        if process and process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=25)
            except subprocess.TimeoutExpired:
                summary["warnings"].append("Owned isolated server did not exit; termination incomplete")
        summary["finished_utc"]=datetime.now(timezone.utc).isoformat()
        (work/"summary.json").write_text(json.dumps(summary,indent=2),encoding="utf-8")
        print("EVIDENCE",work,flush=True)
        print("SUMMARY",json.dumps({k:v for k,v in summary.items()
                                   if k not in ("missing_prototype_frequency",)},indent=2),flush=True)
    return 0 if summary["live_prototype_checks"]>0 and not summary["warnings"] else 1


if __name__=="__main__":
    sys.exit(main())

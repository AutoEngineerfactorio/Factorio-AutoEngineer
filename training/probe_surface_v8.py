"""Diagnose placement surface tiles and chunks on isolated 2.1.23 server."""
import json
import sys
from datetime import datetime, timezone

import live_benchmark_disposable as base


def main():
    run=base.OUT/("surface-v8-"+datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S"))
    run.mkdir(parents=True,exist_ok=False)
    proc=rcon=None
    summary={"run":str(run),"warnings":[]}
    try:
        proc,port,password,copy=base.start_isolated(run)
        rcon=base.connect(proc,port,password)
        ready=str(rcon.command("/c rcon.print('AE_V8_GATE')"))
        if "AE_V8_GATE" not in ready:
            ready=str(rcon.command("/c rcon.print('AE_V8_GATE')"))
        if "AE_V8_GATE" not in ready:
            raise RuntimeError("Command gate not open")
        base.surface_setup(rcon)
        expression=(
            "local s=game.surfaces['ae-benchmark-v3'];"
            "local f=game.forces.player;"
            "local coords={{-64,0},{-32,0},{-16,0},{-8,0},"
            "{-6,0},{-5,0},{-4,0},{-3,0},{-2,0},{-1,0},"
            "{0,0},{1,0},{2,0},{3,0},{4,0},{5,0},"
            "{8,0},{16,0},{31,31},{32,32},{64,0}};"
            "local out={};"
            "for _,pos in ipairs(coords) do "
            "local x=pos[1];local y=pos[2];"
            "local chunk={x=math.floor(x/32),y=math.floor(y/32)};"
            "local ok,can=pcall(function()return s.can_place_entity{"
            "name='iron-chest',position={x+0.5,y+0.5},force=f} end);"
            "local chk,charted=pcall(function()return f.is_chunk_charted(s,chunk) end);"
            "out[#out+1]={x=x,y=y,tile=s.get_tile(x,y).name,"
            "generated=s.is_chunk_generated(chunk),"
            "charted=chk and charted or false,"
            "can_place=ok and can or false,can_place_error=not ok};"
            "end;"
            "rcon.print('AE_V8:'..helpers.table_to_json({"
            "samples=out,water=s.map_gen_settings.water}))"
        )
        output=base.command_json(rcon,expression,"AE_V8:")
        summary["evidence"]=output
        print(json.dumps(output,indent=2),flush=True)
    except Exception as exc:
        summary["warnings"].append(type(exc).__name__+": "+str(exc)[:300])
    finally:
        if rcon:
            rcon.close()
        if proc and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=25)
            except Exception as exc:
                summary["warnings"].append("shutdown "+str(exc)[:160])
        (run/"summary.json").write_text(json.dumps(summary,indent=2),encoding="utf-8")
        print("OUTPUT",run,flush=True)
        print("WARNINGS",summary["warnings"],flush=True)
    return 0 if not summary["warnings"] else 1


if __name__=="__main__":
    sys.exit(main())

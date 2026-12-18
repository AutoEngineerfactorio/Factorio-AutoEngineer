"""V17 inspect ordering/collisions for the last incomplete ghost revival case."""
import json
import sys
from datetime import datetime, timezone

import benchmark_flat_ground_v9 as ground
import diagnose_import_fidelity_v11 as source
import live_benchmark_disposable as base

IDENT="9b3d5b196361"


def attempt(rcon,blueprint,order):
    base.transfer(rcon,base.exchange_string(blueprint))
    lua=(
       "local s=game.surfaces['ae-benchmark-v3'];"
       "local area={{-125,-125},{125,125}};"
       "for _,e in pairs(s.find_entities_filtered{area=area}) do "
       "if e.valid and e.type~='character' then e.destroy() end end;"
       "local inv=game.create_inventory(1);local bp=inv[1];"
       "bp.import_stack(storage.ae_benchmark_v3);"
       "local defs=bp.get_blueprint_entities() or {};"
       "local ghosts=bp.build_blueprint{surface=s,force=game.forces.player,"
       "position={0,0},build_mode=defines.build_mode.superforced};"
       "local snapshots={};for idx,g in pairs(ghosts) do "
       "snapshots[#snapshots+1]={index=idx,"
       "name=g.ghost_name,x=g.position.x,y=g.position.y} end;"
       "local order='"+order+"';local trials={};local count=0;"
       "for j=1,#ghosts do "
       "local idx=order=='reverse' and (#ghosts-j+1) or j;"
       "local g=ghosts[idx];local before=snapshots[idx];"
       "local outcome={name=before.name,index=idx,x=before.x,y=before.y};"
       "if not g.valid then outcome.status='invalidated_before_revival' "
       "else "
       "local ok,yes,real=pcall(function()return g.silent_revive()end);"
       "outcome.status=not ok and 'exception' or (yes and real and real.valid "
       "and 'revived' or 'not_revived');"
       "if outcome.status=='revived' then count=count+1 end end;"
       "trials[#trials+1]=outcome end;"
       "rcon.print('AE_V17:'..helpers.table_to_json({"
       "order=order,expected=#defs,total_ghosts=#ghosts,revived=count,"
       "snapshots=snapshots,trials=trials}))"
    )
    return base.command_json(rcon,lua,"AE_V17:")


def main():
    root=base.OUT/("collision-v17-"+datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S"))
    root.mkdir(parents=True,exist_ok=False)
    summary={"version":"2.1.23","source_unchanged":True,"source_save_copy":True,
             "warnings":[]}
    bp,ident=source.get_case(IDENT)
    proc=rcon=None
    try:
        proc,port,password,copy=base.start_isolated(root)
        summary["copy"]=str(copy)
        rcon=base.connect(proc,port,password)
        gate=str(rcon.command("/c rcon.print('AE_V17_GATE')"))
        if "AE_V17_GATE" not in gate:
            gate=str(rcon.command("/c rcon.print('AE_V17_GATE')"))
        if "AE_V17_GATE" not in gate:
            raise RuntimeError("Console gate missing")
        base.surface_setup(rcon)
        summary["ground"]=ground.prepare_ground(rcon)
        with (root/"revive_order.jsonl").open("w",encoding="utf-8") as out:
            for order in ("forward","reverse"):
                result=attempt(rcon,bp,order)
                result["original_blueprint_id"]=ident
                out.write(json.dumps(result,ensure_ascii=False)+"\n")
                print(order,"revived",result["revived"],"/",result["expected"],
                      "failures",[(x["name"],x["status"]) for x in result["trials"]
                                  if x["status"]!="revived"],flush=True)
        summary["runs"]=2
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
                summary["warnings"].append("shutdown "+str(exc)[:100])
        (root/"summary.json").write_text(json.dumps(summary,indent=2),encoding="utf-8")
        print("RESULT",root,flush=True)
        print("WARNINGS",summary["warnings"],flush=True)
    return 0 if not summary["warnings"] else 1


if __name__=="__main__":
    sys.exit(main())

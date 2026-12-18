"""Inspect live Factorio entity prototypes and matching placeable items.

Only the isolated copied Factorio 2.1.23 save is used.
"""
import json
import sys
from datetime import datetime, timezone

import live_benchmark_disposable as base


def main():
    run=base.OUT/("prototype-v12-"+datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S"))
    run.mkdir(parents=True,exist_ok=False)
    names=[
       "beacon","assembling-machine-3","assembling-machine-2",
       "requester-chest","constant-combinator","iron-chest",
       "fast-inserter","medium-electric-pole","lab",
       "iron-gear-wheel","small-electric-pole",
    ]
    summary={"game":"Factorio 2.1.23","copied_disposable_save":True,"warnings":[]}
    proc=rcon=None
    try:
        proc,port,password,copy=base.start_isolated(run)
        summary["copy"]=str(copy)
        rcon=base.connect(proc,port,password)
        ready=str(rcon.command("/c rcon.print('AE_V12_GATE')"))
        if "AE_V12_GATE" not in ready:
            ready=str(rcon.command("/c rcon.print('AE_V12_GATE')"))
        if "AE_V12_GATE" not in ready:
            raise RuntimeError("RCON blocked")
        lua=(
            "local names="+ "{" +",".join(json.dumps(n) for n in names)+"};"
            "local result={};"
            "for _,name in ipairs(names) do "
            "local p=prototypes.entity[name];local item=prototypes.item[name];"
            "local record={entity_exists=p~=nil,item_exists=item~=nil};"
            "if p then "
            "local ok,v=pcall(function()return p.items_to_place_this end);"
            "record.items_to_place_this_ok=ok;"
            "if ok and v then local labels={};"
            "for _,k in pairs(v) do labels[#labels+1]=k.name or tostring(k) end;"
            "record.place_items=labels end;"
            "local ok2,v2=pcall(function()return p.hidden end);"
            "if ok2 then record.entity_hidden=v2 end;"
            "end;"
            "if item then "
            "local ok3,v3=pcall(function()return item.place_result end);"
            "if ok3 and v3 then record.item_place_result=v3.name end;"
            "local ok4,v4=pcall(function()return item.hidden end);"
            "if ok4 then record.item_hidden=v4 end;"
            "end;"
            "local recipe=prototypes.recipe[name];"
            "record.recipe_prototype_exists=recipe~=nil;"
            "result[name]=record end;"
            "rcon.print('AE_V12:'..helpers.table_to_json(result))"
        )
        report=base.command_json(rcon,lua,"AE_V12:")
        summary["prototypes"]=report
        print(json.dumps(report,indent=2),flush=True)
    except Exception as exc:
        summary["warnings"].append(type(exc).__name__+": "+str(exc)[:350])
        print("ERROR",summary["warnings"],flush=True)
    finally:
        if rcon:
            rcon.close()
        if proc and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=25)
            except Exception as exc:
                summary["warnings"].append("shutdown "+str(exc)[:150])
        (run/"summary.json").write_text(json.dumps(summary,indent=2),
                                          encoding="utf-8")
        print("OUTPUT",run,flush=True)
    return 0 if not summary["warnings"] else 1


if __name__=="__main__":
    sys.exit(main())

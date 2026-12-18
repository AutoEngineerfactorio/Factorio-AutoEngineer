"""V13: test all queued source entity types for actual in-game placeable items.

Saved as a separate classification; source blueprint and original save unchanged.
"""
import json
import sys
from datetime import datetime, timezone

import live_benchmark_disposable as base

ROOT=base.ROOT
QUEUED=ROOT/".local/factorio-training/v3-benchmarks/preflight_500.jsonl"


def main():
    inputs=[json.loads(s) for s in QUEUED.open(encoding="utf-8")]
    names=sorted({name for row in inputs for name in row.get("entity_types",{})})
    run=base.OUT/("placeability-v13-"+datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S"))
    run.mkdir(parents=True,exist_ok=False)
    summary={"game_version":"2.1.23","mod_profile":"isolated Pyanodons",
             "number_of_source_entity_types":len(names),
             "original_source_unchanged":True,"source_save_copied":True,
             "warnings":[]}
    proc=rcon=None
    try:
        proc,port,password,copy=base.start_isolated(run)
        summary["copy"]=str(copy)
        rcon=base.connect(proc,port,password)
        gate=str(rcon.command("/c rcon.print('AE_V13_GATE')"))
        if "AE_V13_GATE" not in gate:
            gate=str(rcon.command("/c rcon.print('AE_V13_GATE')"))
        if "AE_V13_GATE" not in gate:
            raise RuntimeError("Console gate not open")
        facts={}
        for start in range(0,len(names),26):
            batch=names[start:start+26]
            lua=(
                "local names={"+",".join(json.dumps(n) for n in batch)+"};"
                "local out={};"
                "for _,name in pairs(names) do "
                "local p=prototypes.entity[name];"
                "local record={prototype_exists=p~=nil};"
                "if p then "
                "record.hidden=p.hidden;"
                "local ok,items=pcall(function()return p.items_to_place_this end);"
                "local candidates={};"
                "if ok and items then "
                "for _,item in pairs(items) do "
                "candidates[#candidates+1]=item.name end end;"
                "record.item_names=candidates;"
                "local true_place=false;for _,item_name in pairs(candidates) do "
                "local item_p=prototypes.item[item_name];"
                "if item_p then local ok2,r=pcall(function()return item_p.place_result end);"
                "if ok2 and r and r.name==name then true_place=true end end end;"
                "record.placeable_as_named_entity=true_place;"
                "end;"
                "local item=prototypes.item[name];"
                "if item then "
                "local ok,r=pcall(function()return item.place_result end);"
                "if ok and r then record.same_named_item_places=r.name end end;"
                "out[name]=record end;"
                "rcon.print('AE_V13:'..helpers.table_to_json(out))"
            )
            facts.update(base.command_json(rcon,lua,"AE_V13:"))
            print("CHECKED",len(facts),"/",len(names),flush=True)
        (run/"prototypes.json").write_text(json.dumps(facts,indent=2),
                                             encoding="utf-8")
        counts={"placeable":0,"unplaceable_existing":0,"missing":0}
        for row in facts.values():
            if not row["prototype_exists"]:
                counts["missing"]+=1
            elif row.get("placeable_as_named_entity"):
                counts["placeable"]+=1
            else:
                counts["unplaceable_existing"]+=1
        summary["prototypes"]=counts
        summary["not_placeable"]={
            name:row for name,row in facts.items()
            if row["prototype_exists"] and not row.get("placeable_as_named_entity")
        }
        classified=[]
        for row in inputs:
            inaccessible=[n for n in row["entity_types"]
                          if not facts[n]["prototype_exists"]]
            unplaceable=[n for n in row["entity_types"]
                         if facts[n]["prototype_exists"]
                         and not facts[n].get("placeable_as_named_entity")]
            classified.append({
                "blueprint_id":row["blueprint_id"],
                "missing_entity_prototypes":inaccessible,
                "known_unplaceable_entities":unplaceable,
                "prototype_compatibility_only":not inaccessible,
                "all_entity_names_have_place_items":not inaccessible and not unplaceable,
                "game_version":"2.1.23",
                "source_blueprint_changed":False
            })
        with (run/"500_placeability.jsonl").open("w",encoding="utf-8") as out:
            for row in classified:
                out.write(json.dumps(row)+"\n")
        summary["all_500_placeable_by_item"] =sum(
            r["all_entity_names_have_place_items"] for r in classified)
        print("COMPATIBILITY",summary["prototypes"],
              "FULLY_PLACEABLE",summary["all_500_placeable_by_item"],flush=True)
        print("UNPLACEABLE",summary["not_placeable"],flush=True)
    except Exception as exc:
        summary["warnings"].append(type(exc).__name__+": "+str(exc)[:350])
    finally:
        if rcon:
            rcon.close()
        if proc and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=25)
            except Exception as exc:
                summary["warnings"].append("shutdown "+str(exc)[:100])
        (run/"summary.json").write_text(json.dumps(summary,indent=2),
                                           encoding="utf-8")
        print("RESULT",run,flush=True)
        print("WARNINGS",summary["warnings"],flush=True)
    return 0 if not summary["warnings"] else 1


if __name__=="__main__":
    sys.exit(main())

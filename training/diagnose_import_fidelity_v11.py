"""V11 isolated importer A/B audit for 17 source-blueprint fidelity failures.

Variants are memory-only copies, originals untouched. No factory production claims.
"""
import copy
import json
import sys
from collections import Counter
from datetime import datetime, timezone

import live_benchmark_disposable as base

CASES={
    "beacon-items":"e89fcb083677",
    "beacon-no-items":"1974175c533d",
    "parameterized-quality":"0ff16a32e04d",
    "nonbeacon-loss":"649ee8884763",
}


def get_case(prefix):
    files=list(base.BLUEPRINTS.glob(prefix+"*.json"))
    if len(files)!=1:
        raise RuntimeError("No unique case for "+prefix)
    return json.loads(files[0].read_text(encoding="utf-8")),files[0].stem


def vary(source,variation):
    bp=copy.deepcopy(source)
    if variation=="no-items":
        for e in bp["entities"]:
            e.pop("items",None)
    elif variation=="no-quality-or-parameters":
        for e in bp["entities"]:
            e.pop("items",None)
            e.pop("quality",None)
            e.pop("recipe_quality",None)
            if str(e.get("recipe","")).startswith("parameter-"):
                e.pop("recipe",None)
        bp.pop("parameters",None)
    elif variation=="version-2_1":
        bp["version"]=(2<<48)|(1<<32)
    elif variation=="only-missing-prototype":
        wanted={"beacon","assembling-machine-2","assembling-machine-3",
                "requester-chest","constant-combinator"}
        bp["entities"]=[e for e in bp["entities"] if e["name"] in wanted]
        for index,e in enumerate(bp["entities"],1):
            e["entity_number"]=index
        bp.pop("wires",None)
        bp.pop("schedules",None)
    elif variation=="only-missing-clean":
        wanted={"beacon","assembling-machine-2","assembling-machine-3",
                "requester-chest","constant-combinator"}
        bp["entities"]=[e for e in bp["entities"] if e["name"] in wanted]
        for index,e in enumerate(bp["entities"],1):
            e["entity_number"]=index
            e.pop("items",None)
            e.pop("quality",None)
            e.pop("recipe",None)
            e.pop("recipe_quality",None)
        bp.pop("parameters",None)
        bp.pop("wires",None)
        bp.pop("schedules",None)
    elif variation!="original":
        raise ValueError(variation)
    return bp


def inspect(rcon,blueprint):
    base.transfer(rcon,base.exchange_string(blueprint))
    expr=(
      "local inv=game.create_inventory(1);local bp=inv[1];"
      "local result=bp.import_stack(storage.ae_benchmark_v3);"
      "local ent=bp.is_blueprint_setup() and bp.get_blueprint_entities() or {};"
      "local names={};"
      "for _,e in pairs(ent) do names[e.name]=(names[e.name] or 0)+1 end;"
      "rcon.print('AE_V11:'..helpers.table_to_json({"
      "count=#ent,source_names=names,import_result=tostring(result),"
      "is_blueprint=bp.is_blueprint_setup()}))"
    )
    return base.command_json(rcon,expr,"AE_V11:")


def main():
    run=base.OUT/("import-v11-"+datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S"))
    run.mkdir(parents=True,exist_ok=False)
    summary={"cases":list(CASES),"game":"isolated Factorio 2.1.23 Pyanodons",
             "source_save_unchanged":True,"original_blueprints_unchanged":True,
             "warnings":[]}
    variants=("original","no-items","no-quality-or-parameters",
              "version-2_1","only-missing-prototype","only-missing-clean")
    proc=rcon=None
    try:
        proc,port,pwd,copy=base.start_isolated(run)
        summary["copied_save"]=str(copy)
        rcon=base.connect(proc,port,pwd)
        reply=str(rcon.command("/c rcon.print('AE_V11_GATE')"))
        if "AE_V11_GATE" not in reply:
            reply=str(rcon.command("/c rcon.print('AE_V11_GATE')"))
        if "AE_V11_GATE" not in reply:
            raise RuntimeError("No command gate")
        with (run/"comparisons.jsonl").open("w",encoding="utf-8") as out:
            for label,prefix in CASES.items():
                bp,identity=get_case(prefix)
                for variant in variants:
                    changed=vary(bp,variant)
                    expected=Counter(e["name"] for e in changed["entities"])
                    try:
                        result=inspect(rcon,changed)
                        missing=expected-Counter(result["source_names"])
                        status="matches_census" if not missing and not (
                            Counter(result["source_names"])-expected) else "changed_by_import"
                    except Exception as exc:
                        result={"error":type(exc).__name__+": "+str(exc)[:280]}
                        missing=Counter()
                        status="exception"
                    row={
                        "case":label,"source_id":identity,"variation":variant,
                        "status":status,"expected":len(changed["entities"]),
                        "returned":result.get("count"),
                        "expected_names":dict(expected),
                        "missing":dict(missing),
                        "result":result
                    }
                    out.write(json.dumps(row,ensure_ascii=False)+"\n")
                    out.flush()
                    print(label,variant,"result",row["returned"],
                          "/"+str(row["expected"]),"missing",dict(missing),
                          status,flush=True)
        summary["completed"]=len(CASES)*len(variants)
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
                summary["warnings"].append("shutdown: "+str(exc)[:140])
        (run/"summary.json").write_text(json.dumps(summary,indent=2),encoding="utf-8")
        print("OUTPUT",run,flush=True)
    return 0 if not summary["warnings"] else 1


if __name__=="__main__":
    sys.exit(main())

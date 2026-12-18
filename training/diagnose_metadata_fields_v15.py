"""V15 isolate exact metadata fields responsible for three blueprint imports."""
import copy
import json
import sys
from collections import Counter
from datetime import datetime, timezone

import diagnose_import_fidelity_v11 as v11
import live_benchmark_disposable as base

CASES={
    "parameterized-a":"0ff16a32e04d",
    "parameterized-b":"d4d5cb733533",
    "other-technology":"649ee8884763",
}
FIELDS=("control_behavior","items","quality","recipe_quality","recipe",
        "request_filters","filter","filters","connections")
VARIATIONS=["original",*[f"remove-{field}" for field in FIELDS],
            "remove-behavior-and-items","remove-unsupported-metadata"]


def clean(bp,variant):
    x=copy.deepcopy(bp)
    if variant=="original":
        return x
    if variant.startswith("remove-") and variant[7:] in FIELDS:
        fields=[variant[7:]]
    elif variant=="remove-behavior-and-items":
        fields=["control_behavior","items"]
    else:
        fields=["control_behavior","items","quality","recipe_quality","recipe",
                "request_filters","filter","filters","connections"]
    for entity in x["entities"]:
        for name in fields:
            entity.pop(name,None)
    return x


def main():
    path=base.OUT/("metadata-v15-"+datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S"))
    path.mkdir(parents=True,exist_ok=False)
    summary={"game_version":"2.1.23","source_blueprints_changed":False,
             "copied_disposable_save":True,"warnings":[]}
    proc=rcon=None
    try:
        proc,port,password,copy=base.start_isolated(path)
        summary["copy"]=str(copy)
        rcon=base.connect(proc,port,password)
        gate=str(rcon.command("/c rcon.print('AE_V15_GATE')"))
        if "AE_V15_GATE" not in gate:
            gate=str(rcon.command("/c rcon.print('AE_V15_GATE')"))
        if "AE_V15_GATE" not in gate:
            raise RuntimeError("Game console gate unavailable")
        result_count=0
        with (path/"field_isolation.jsonl").open("w",encoding="utf-8") as file:
            for name,prefix in CASES.items():
                bp,ident=v11.get_case(prefix)
                for variation in VARIATIONS:
                    candidate=clean(bp,variation)
                    source_count=Counter(e["name"] for e in candidate["entities"])
                    try:
                        result=v11.inspect(rcon,candidate)
                        lost=source_count-Counter(result["source_names"])
                    except Exception as exc:
                        result={"error":type(exc).__name__+": "+str(exc)[:200]}
                        lost=Counter()
                    result_count+=1
                    row={"id":ident,"case":name,"variation":variation,
                         "source_entities":len(candidate["entities"]),
                         "imported_entities":result.get("count"),
                         "missing_names":dict(lost),"error":result.get("error")}
                    file.write(json.dumps(row,ensure_ascii=False)+"\n")
                    print(name,variation,
                          row["imported_entities"],"/",row["source_entities"],
                          "missing",dict(lost),flush=True)
        summary["completed"]=result_count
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
                summary["warnings"].append("shutdown "+str(exc)[:120])
        (path/"summary.json").write_text(json.dumps(summary,indent=2),
                                          encoding="utf-8")
        print("REPORT",path,flush=True)
        print("WARNINGS",summary["warnings"],flush=True)
    return 0 if not summary["warnings"] else 1


if __name__=="__main__":
    sys.exit(main())

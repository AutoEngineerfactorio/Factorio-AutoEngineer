"""V14 distinguish source metadata/coordinates from prototype validity."""
import copy
import json
import sys
from collections import Counter
from datetime import datetime, timezone

import diagnose_import_fidelity_v11 as v11
import live_benchmark_disposable as base

CASES={"quality":"0ff16a32e04d","other":"649ee8884763"}
LOST={"assembling-machine-3","requester-chest","assembling-machine-2","constant-combinator"}


def make_cases(doc):
    missing=[e for e in doc["entities"] if e["name"] in LOST]
    for source in (doc,{"item":"blueprint","version":(2<<48)|(1<<32),
                        "entities":copy.deepcopy(missing)}):
        for kind in ("raw","clean","normalized"):
            bp=copy.deepcopy(source)
            if kind!="raw":
                for e in bp["entities"]:
                    for f in ("items","recipe","recipe_quality","quality","control_behavior"):
                        e.pop(f,None)
            if kind=="normalized":
                x=min(e["position"]["x"] for e in bp["entities"])
                y=min(e["position"]["y"] for e in bp["entities"])
                for e in bp["entities"]:
                    e["position"]={"x":e["position"]["x"]-x+0.5,
                                   "y":e["position"]["y"]-y+0.5}
            if source is not doc:
                for i,e in enumerate(bp["entities"],1):
                    e["entity_number"]=i
            yield ("full" if source is doc else "bare",kind),bp
    for name in sorted({e["name"] for e in missing}):
        e=next(e for e in missing if e["name"]==name)
        for kind in ("source-at-original-position","source-recentered",
                     "blank-at-zero"):
            en=copy.deepcopy(e)
            if kind=="blank-at-zero":
                en={"entity_number":1,"name":name,"position":{"x":0.5,"y":0.5}}
            elif kind=="source-recentered":
                en["position"]={"x":0.5,"y":0.5}
            en["entity_number"]=1
            yield (name,kind),{"item":"blueprint",
                 "version":(2<<48)|(1<<32),"entities":[en]}


def main():
    root=base.OUT/("minimum-v14-"+datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S"))
    root.mkdir(parents=True,exist_ok=False)
    summary={"game":"isolated 2.1.23 Pyanodons","source_modified":False,
             "game_save_modified":False,"warnings":[]}
    proc=rcon=None
    try:
        proc,port,password,copy=base.start_isolated(root)
        summary["copy"]=str(copy)
        rcon=base.connect(proc,port,password)
        ready=str(rcon.command("/c rcon.print('AE_V14_GATE')"))
        if "AE_V14_GATE" not in ready:
            ready=str(rcon.command("/c rcon.print('AE_V14_GATE')"))
        if "AE_V14_GATE" not in ready:
            raise RuntimeError("No RCON gate")
        count=0
        with (root/"minimal_imports.jsonl").open("w",encoding="utf-8") as out:
            for label,prefix in CASES.items():
                source,_=v11.get_case(prefix)
                for descriptor,bp in make_cases(source):
                    count+=1
                    expected=Counter(e["name"] for e in bp["entities"])
                    try:
                        reply=v11.inspect(rcon,bp)
                        missing=expected-Counter(reply["source_names"])
                    except Exception as exc:
                        reply={"error":type(exc).__name__+": "+str(exc)[:200]}
                        missing=Counter()
                    record={"case":label,"variant":descriptor,
                            "expected":len(bp["entities"]),
                            "got":reply.get("count"),
                            "missing":dict(missing),"result":reply}
                    out.write(json.dumps(record,ensure_ascii=False)+"\n")
                    print(label,descriptor,"got",record["got"],"/",record["expected"],
                          "missing",record["missing"],flush=True)
        summary["probes"]=count
    except Exception as exc:
        summary["warnings"].append(type(exc).__name__+": "+str(exc)[:250])
    finally:
        if rcon:
            rcon.close()
        if proc and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=25)
            except Exception as exc:
                summary["warnings"].append(str(exc)[:100])
        (root/"summary.json").write_text(json.dumps(summary,indent=2),encoding="utf-8")
        print("OUTPUT",root,flush=True)
        print("WARNINGS",summary["warnings"],flush=True)
    return 0 if not summary["warnings"] else 1


if __name__=="__main__":
    sys.exit(main())

"""V16 determine minimal metadata removal yielding complete entity import.

Only on-memory experiments in an isolated Factorio save copy; no source edits.
"""
import copy
import json
import sys
from collections import Counter
from datetime import datetime, timezone

import diagnose_import_fidelity_v11 as source
import live_benchmark_disposable as base

CASES={"quality-template-a":"0ff16a32e04d",
       "quality-template-b":"d4d5cb733533",
       "modded-control":"649ee8884763"}
FIELDS=("control_behavior","items","quality","recipe_quality","recipe",
        "request_filters","filter","filters","connections")


def candidate(original, removed):
    value=copy.deepcopy(original)
    for entity in value["entities"]:
        for field in removed:
            entity.pop(field,None)
    return value


def trial(rcon,original,fields):
    changed=candidate(original,fields)
    reply=source.inspect(rcon,changed)
    expected=Counter(x["name"] for x in changed["entities"])
    actual=Counter(reply["source_names"])
    return {
      "removed":sorted(fields),
      "expected":len(changed["entities"]),"retained":reply["count"],
      "missing":dict(expected-actual),
      "added":dict(actual-expected),
      "complete":actual==expected
    }


def main():
    path=base.OUT/("minimal-fields-v16-"+datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S"))
    path.mkdir(parents=True,exist_ok=False)
    summary={"game_version":"2.1.23","originals_changed":False,
             "save_copy_only":True,"warnings":[]}
    proc=rcon=None
    try:
        proc,port,password,copy=base.start_isolated(path)
        summary["copy"]=str(copy)
        rcon=base.connect(proc,port,password)
        gate=str(rcon.command("/c rcon.print('AE_V16_GATE')"))
        if "AE_V16_GATE" not in gate:
            gate=str(rcon.command("/c rcon.print('AE_V16_GATE')"))
        if "AE_V16_GATE" not in gate:
            raise RuntimeError("Console gate unavailable")
        records=[]
        for label,prefix in CASES.items():
            original,ident=source.get_case(prefix)
            removed=set(FIELDS)
            baseline=trial(rcon,original,removed)
            if not baseline["complete"]:
                raise RuntimeError("Baseline with metadata removed did not import: "+label)
            records.append(dict(case=label,source_id=ident,phase="baseline",**baseline))
            # Remove fields one by one from the removal set if not needed.
            # Never mutate the original file or the source blueprint object.
            for field in FIELDS:
                prospective=removed-{field}
                result=trial(rcon,original,prospective)
                records.append(dict(case=label,source_id=ident,phase="restore-"+field,**result))
                if result["complete"]:
                    removed=prospective
                    print(label,"preserved",field,"without losses",flush=True)
                else:
                    print(label,"must remove",field,"losses",result["missing"],flush=True)
            final=trial(rcon,original,removed)
            records.append(dict(case=label,source_id=ident,phase="minimal-removal",
                                **final))
            print(label,"MINIMUM_IN_TEST",sorted(removed),
                  "retained",final["retained"],"/",final["expected"],flush=True)
            summary[label]={"minimal_fields_to_remove":sorted(removed),
                            "full_entity_census_restored":final["complete"],
                            "behavior_semantics_preserved":not bool(removed)}
        with (path/"minimal_field_results.jsonl").open("w",encoding="utf-8") as out:
            for record in records:
                out.write(json.dumps(record,ensure_ascii=False)+"\n")
        summary["trials"]=len(records)
    except Exception as error:
        summary["warnings"].append(type(error).__name__+": "+str(error)[:250])
    finally:
        if rcon:
            rcon.close()
        if proc and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=25)
            except Exception as error:
                summary["warnings"].append("shutdown: "+str(error)[:100])
        (path/"summary.json").write_text(json.dumps(summary,indent=2),
                                          encoding="utf-8")
        print("RESULT_DIR",path,flush=True)
        print("WARNINGS",summary["warnings"],flush=True)
    return 0 if not summary["warnings"] else 1


if __name__=="__main__":
    sys.exit(main())

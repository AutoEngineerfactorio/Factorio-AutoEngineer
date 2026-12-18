"""Prepare only newly indexed Codex designs for native local Atlas admission."""
import json
import sqlite3
from collections import Counter
from concurrent.futures import ProcessPoolExecutor

from prepare_atlas_community_records import ROOT, STAGE, prepare

INDEX=ROOT/".local/factorio-training/community-index"
SOURCE=ROOT/".local/factorio-training/community-sources/factorio-codex"


def main():
    db=sqlite3.connect(INDEX/"catalog.sqlite")
    db.row_factory=sqlite3.Row
    query="SELECT id,label,entity_count,source,json_path FROM blueprints WHERE source LIKE ?"
    candidates=[]
    for record in db.execute(query,("%/factorio-codex/%",)):
        row=dict(record)
        sidecar=ROOT/row["source"]
        details=json.loads(sidecar.read_text(encoding="utf-8"))
        row["origin_url"]=details["post"]
        candidates.append(row)
    db.close()
    statuses=Counter()
    results=[]
    with ProcessPoolExecutor(max_workers=2) as pool:
        for result in pool.map(prepare,candidates,chunksize=4):
            results.append(result)
            statuses[result["status"]]+=1
    manifest=STAGE/"codex-native-preparation.jsonl"
    with manifest.open("w",encoding="utf-8") as stream:
        for row in results:
            stream.write(json.dumps(row)+"\n")
    print(json.dumps({"total_new_codex":len(candidates),"results":dict(statuses),
                      "manifest":str(manifest)},indent=2))


if __name__=="__main__":
    main()

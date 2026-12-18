"""Export only Codex additions as a supplemental v2 reference dataset.

Keeps the original v2-reference JSONL and fast index immutable (historical snapshot).
"""
import json
import sqlite3
from collections import Counter
from concurrent.futures import ProcessPoolExecutor

from export_blueprint_reference_dataset import INDEX, ROOT, summarise

DEST=ROOT/".local/factorio-training/v2-reference"
OUTPUT=DEST/"codex_reference_supplement.jsonl"
MANIFEST=DEST/"codex_reference_supplement_manifest.json"


def main():
    if OUTPUT.exists() or MANIFEST.exists():
        raise RuntimeError("Supplement already exists; preserve previous dataset")
    with sqlite3.connect(INDEX/"catalog.sqlite") as con:
        con.row_factory=sqlite3.Row
        query="SELECT id,label,entity_count,source FROM blueprints WHERE source LIKE ?"
        rows=[dict(r) for r in con.execute(query,("%/factorio-codex/%",))]
    for r in rows:
        r["license_status"]="review_required"
        r["training_allowed"]=False
        r["verified_in_game"]=False
    counts=Counter()
    with ProcessPoolExecutor(max_workers=4) as pool, OUTPUT.open("x",encoding="utf-8") as out:
        for features in pool.map(summarise,rows,chunksize=8):
            counts[features["status"]]+=1
            out.write(json.dumps(features,ensure_ascii=False,separators=(",",":"))+"\n")
    summary={
        "schema":"autoengineer-codex-reference-supplement-v2",
        "codex_source_blueprints":len(rows),
        "status_counts":dict(counts),
        "training_approved_count":0,
        "physically_verified_in_game":0,
        "base_v2_snapshot_unchanged":True,
        "note":"Search newly imported designs using community-index/catalog.sqlite; the older v2 feature index is a frozen snapshot.",
    }
    MANIFEST.write_text(json.dumps(summary,indent=2),encoding="utf-8")
    print(json.dumps(summary,indent=2))


if __name__=="__main__":
    main()

"""Export structural reference features for every newly indexed Codex blueprint.

No original reference JSONL is modified and no game is started.
"""
import json
import sqlite3
from collections import Counter
from concurrent.futures import ProcessPoolExecutor

from export_blueprint_reference_dataset import INDEX, ROOT, summarise

DEST=ROOT/".local/factorio-training/v2-reference"
OUTPUT=DEST/"codex_reference_full_2026-11-01.jsonl"
MANIFEST=DEST/"codex_reference_full_2026-11-01_manifest.json"


def main():
    if OUTPUT.exists() or MANIFEST.exists():
        raise RuntimeError("Do not replace an already exported snapshot")
    with sqlite3.connect(INDEX/"catalog.sqlite") as database:
        database.row_factory=sqlite3.Row
        records=[dict(row) for row in database.execute(
            "SELECT id,label,entity_count,source FROM blueprints WHERE source LIKE ?",
            ("%/factorio-codex/%",))]
    for item in records:
        item.update(license_status="review_required",training_allowed=False,
                    verified_in_game=False)
    counts=Counter()
    with ProcessPoolExecutor(max_workers=2) as pool, OUTPUT.open("x",encoding="utf-8") as target:
        for features in pool.map(summarise,records,chunksize=8):
            counts[features["status"]]+=1
            target.write(json.dumps(features,ensure_ascii=False,separators=(",",":"))+"\n")
    summary={"schema":"autoengineer-codex-full-reference-v1",
             "new_unique_codex_blueprints":len(records),
             "status_counts":dict(counts),
             "ship_platform_classification_file":
                 ".local/factorio-training/community-sources/factorio-codex/ships_and_platforms.jsonl",
             "source_version":"current public post revisions as of 2026-11-01",
             "source_rights_review_required":True,
             "training_approved_count":0,
             "physically_verified_count":0,
             "previous_v2_snapshots_unchanged":True}
    MANIFEST.write_text(json.dumps(summary,indent=2),encoding="utf-8")
    print(json.dumps(summary,indent=2))


if __name__=="__main__":
    main()

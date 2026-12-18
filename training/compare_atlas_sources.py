"""Compare AutoEngineer blueprint source records with the existing Atlas database."""
import collections
import json
import sqlite3
from pathlib import Path

atlas=Path(r"D:\AI\Factorio-Atlas\.wrangler\state\v3\d1")
dbfile=next(p for p in atlas.rglob("*.sqlite") if p.name!="metadata.sqlite")
index=Path(r"D:\AI\Factorio-AutoEngineer-Source\.local\factorio-training\community-index")
with sqlite3.connect(dbfile) as db:
    existing={row[0] for row in db.execute("select id from prints")}
by_source=collections.defaultdict(lambda: collections.Counter())
records_seen=set()
with (index/"index.jsonl").open(encoding="utf-8") as stream:
    for line in stream:
        record=json.loads(line)
        source=record["source"]
        if "factorio-prints-mirror" in source:
            category="mirror"
            source_id=Path(source.replace("\\","/")).stem
            records_seen.add(source_id)
            status="represented_by_atlas_print" if source_id in existing else "source_record_missing_in_atlas"
        else:
            category="other"
            status="external_source_not_checked_for_content_overlap"
        by_source[category][status]+=1
print(json.dumps({
    "atlas_print_records":len(existing),
    "mirror_source_records_referenced":len(records_seen),
    "source_records_atlas_has":len(existing & records_seen),
    "mirror_source_records_not_imported":sorted(records_seen-existing)[:30],
    "source_breakdown":{k:dict(v) for k,v in by_source.items()}
},indent=2))

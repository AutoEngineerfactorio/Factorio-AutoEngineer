"""Archive Codex blueprint leaves that contain zero entities, including tile-only platforms."""
import hashlib
import json
from collections import Counter

from sync_factorio_codex import SOURCE, atomic_json, walk_blueprints

OUT=SOURCE/"non_entity_blueprints"


def run():
    OUT.mkdir(parents=True,exist_ok=True)
    seen={}
    counts=Counter()
    provenance=[]
    for path in sorted((SOURCE/"staged").glob("codex-*-v*.json")):
        obj=json.loads(path.read_text(encoding="utf-8"))
        for route,bp in walk_blueprints(obj["root"]):
            entities=bp.get("entities")
            if isinstance(entities,list) and entities:
                continue
            raw=json.dumps(bp,ensure_ascii=False,sort_keys=True,
                           separators=(",",":"),allow_nan=False).encode("utf-8")
            key=hashlib.sha256(raw).hexdigest()
            has_tiles=isinstance(bp.get("tiles"),list) and bool(bp["tiles"])
            item={
                "blueprint_id":key,"post_id":obj["source_id"],
                "revision":obj["revision"],
                "source_url":obj["source_url"],
                "book_path":list(route),
                "entity_count":0,
                "tile_count":len(bp.get("tiles") or []),
                "category":"tiles_only" if has_tiles else "empty_entity_blueprint",
                "canonical_entity_index_eligible":False,
                "license_status":"review_required",
                "training_allowed":False,
            }
            provenance.append(item)
            counts[item["category"]]+=1
            if key not in seen:
                atomic_json(OUT/f"{key}.json",{
                    "blueprint":bp,
                    "blueprint_id":key,
                    "example_source_url":item["source_url"],
                    "license_status":"review_required",
                    "training_allowed":False
                })
                seen[key]=True
    with (OUT/"source_links.jsonl").open("w",encoding="utf-8") as stream:
        for item in provenance:
            stream.write(json.dumps(item,ensure_ascii=False)+"\n")
    summary={
        "source_non_entity_leaves":len(provenance),
        "unique_non_entity_blueprint_content":len(seen),
        "category_counts":dict(counts),
        "all_source_records_preserved":True,
        "canonical_entity_index_intentionally_excludes":True,
        "source_rights_review_required":True,
    }
    atomic_json(OUT/"manifest.json",summary)
    print(json.dumps(summary,indent=2))


if __name__=="__main__":
    run()

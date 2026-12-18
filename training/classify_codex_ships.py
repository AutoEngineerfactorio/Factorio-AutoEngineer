"""Create a reference-only ship and space-platform catalog from Codex staged posts.

Works offline. It does not alter original blueprint content or claim that any ship
is operational in Factorio.
"""
import hashlib
import json
from collections import Counter

from sync_factorio_codex import SOURCE, walk_blueprints

OUT=SOURCE/"ships_and_platforms.jsonl"
MANIFEST=SOURCE/"ship_catalog_manifest.json"
SHIP_TYPES={"thruster","asteroid-collector","space-platform-hub",
            "cargo-bay","crusher"}
PLATFORM_TILES={"space-platform-foundation","space-platform-foundation-tile"}
ROCKET_TYPES={"rocket-silo","cargo-landing-pad"}


def classify(source):
    metadata=source["metadata"]
    text=" ".join(str(metadata.get(key) or "") for key in ("title","description")).lower()
    items=[]
    for index,bp in walk_blueprints(source["root"]):
        names=Counter(
            e.get("name") for e in bp.get("entities",[])
            if isinstance(e,dict) and isinstance(e.get("name"),str))
        tiles=Counter(
            t.get("name") for t in bp.get("tiles",[])
            if isinstance(t,dict) and isinstance(t.get("name"),str))
        label=str(bp.get("label") or "").lower()
        has_ship=bool(names["thruster"])
        has_platform=bool(names["space-platform-hub"] or
                          names["asteroid-collector"] or
                          any(x in tiles for x in PLATFORM_TILES))
        text_hint=any(x in text+" "+label for x in (
            "spaceship","space ship","shattered planet","space platform",
            "interplanetary","asteroid ship","ship blueprint"))
        if not (has_ship or has_platform or text_hint):
            continue
        category=("spacecraft_with_thrusters" if has_ship else
                  "space_platform_without_thrusters" if has_platform else
                  "ship_keyword_candidate")
        serialized=json.dumps(bp,ensure_ascii=False,sort_keys=True,
                              separators=(",",":"),allow_nan=False).encode("utf-8")
        blueprint_id=hashlib.sha256(serialized).hexdigest()
        items.append({
            "blueprint_id":blueprint_id,
            "post_id":source["source_id"],
            "revision":source["revision"],
            "source_url":source["source_url"],
            "post_title":metadata.get("title"),
            "blueprint_label":bp.get("label"),
            "book_path":list(index),
            "category":category,
            "classifier_evidence":{
                "thrusters":names["thruster"],
                "platform_hubs":names["space-platform-hub"],
                "asteroid_collectors":names["asteroid-collector"],
                "cargo_bays":names["cargo-bay"],
                "crushers":names["crusher"],
                "foundation_tiles":sum(tiles[t] for t in PLATFORM_TILES),
                "keyword_candidate_only":not (has_ship or has_platform),
            },
            "entity_count":sum(names.values()),
            "tiles_count":sum(tiles.values()),
            "physically_verified":False,
            "source_rights_review_required":True,
            "training_allowed":False,
        })
    return items


def main():
    all_rows=[]
    by_source={}
    for path in sorted((SOURCE/"staged").glob("codex-*-v*.json")):
        obj=json.loads(path.read_text(encoding="utf-8"))
        all_rows.extend(classify(obj))
        by_source[obj["source_id"]]=path.name
    counters=Counter(row["category"] for row in all_rows)
    OUT.parent.mkdir(exist_ok=True,parents=True)
    with OUT.open("w",encoding="utf-8") as out:
        for row in all_rows:
            out.write(json.dumps(row,ensure_ascii=False,separators=(",",":"))+"\n")
    manifest={
        "version":"codex-space-age-ship-discovery-v1",
        "staged_public_posts_reviewed":len(by_source),
        "ship_related_blueprint_leaves":len(all_rows),
        "posts_with_ship_related_blueprints":len({x["post_id"] for x in all_rows}),
        "categories":dict(counters),
        "not_verified":{"real_game_placement":True,"production":True,
                        "fuel_supply":True,"asteroid_processing":True,
                        "thrust_and_navigation":True},
        "rights_review_required":True,
        "original_blueprints_unchanged":True
    }
    MANIFEST.write_text(json.dumps(manifest,indent=2),encoding="utf-8")
    print(json.dumps(manifest,indent=2))


if __name__=="__main__":
    main()

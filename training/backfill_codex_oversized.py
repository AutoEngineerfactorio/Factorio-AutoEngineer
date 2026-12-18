"""Backfill 11 previously capped, safely bounded Codex blueprint leaves.

The five affected posts are already linked; originals remain untouched.  Each
large leaf stays capped at 250k entities and 160 MB canonical JSON.
"""
import hashlib
import json
import sqlite3
from collections import Counter

from sync_factorio_codex import INDEX, MAX_DECODE, ROOT, SOURCE, atomic_json, walk_blueprints

MAX_ENTITIES=250_000


def backfill():
    reviews=json.loads((SOURCE/"oversize_review.json").read_text(encoding="utf-8"))
    paths={(r["post_id"],tuple(r["book_path"])) for r in reviews}
    if len(paths)!=11 or not all(r["within_safe_limit"] for r in reviews):
        raise RuntimeError("Unexpected oversize review; manual check required")
    posts=sorted({post for post,_ in paths})
    count=Counter()
    with sqlite3.connect(INDEX/"catalog.sqlite",timeout=30) as con:
        con.execute("PRAGMA busy_timeout=30000")
        for post in posts:
            staged=list((SOURCE/"staged").glob(f"codex-{post}-v*.json"))
            if len(staged)!=1:
                raise RuntimeError(f"Expected one staged current revision for {post}")
            src=json.loads(staged[0].read_text(encoding="utf-8"))
            revision=src["revision"]
            sidecar=SOURCE/f"codex-{post}-v{revision}.source.json"
            if not sidecar.is_file():
                raise FileNotFoundError(sidecar)
            linked_path=SOURCE/f"linked-{post}.json"
            linked=json.loads(linked_path.read_text(encoding="utf-8"))
            mapped={(tuple(x["book_path"]),x["leaf_hash"]) for x in linked["leaves"]}
            new_rows=[]
            appended=[]
            for route,bp in walk_blueprints(src["root"]):
                entities=bp.get("entities")
                if (post,tuple(route)) not in paths:
                    continue
                if not isinstance(entities,list) or len(entities)>MAX_ENTITIES:
                    raise RuntimeError("Unsafe entity count")
                payload=json.dumps(bp,ensure_ascii=False,sort_keys=True,
                                   separators=(",",":"),allow_nan=False).encode("utf-8")
                if len(payload)>MAX_DECODE:
                    raise RuntimeError("Unsafe canonical blueprint size")
                digest=hashlib.sha256(payload).hexdigest()
                if (tuple(route),digest) in mapped:
                    count["already_mapped"]+=1
                    continue
                previous=con.execute("SELECT id,source FROM blueprints WHERE id=?",
                                     (digest,)).fetchone()
                duplicate=previous is not None
                if not duplicate:
                    target=INDEX/f"{digest}.json"
                    if not target.exists():
                        temp=target.with_suffix(".json.tmp")
                        temp.write_bytes(payload)
                        temp.replace(target)
                    label=str(bp.get("label") or src["metadata"].get("title") or "")[:300]
                    source_path=str(sidecar.relative_to(ROOT)).replace("\\","/")
                    game_version=bp.get("version")
                    with con:
                        cursor=con.execute(
                            "INSERT INTO blueprints(id,label,entity_count,game_version,"
                            "source,book_path,license_status,training_allowed,"
                            "verified_in_game,json_path) VALUES(?,?,?,?,?,?,?,?,?,?)",
                            (digest,label,len(entities),str(game_version or ""),
                             source_path,json.dumps(route),"review_required",0,0,
                             str(target))
                        )
                        con.execute(
                            "INSERT INTO blueprint_fts(rowid,label,source) VALUES(?,?,?)",
                            (cursor.lastrowid,label,source_path)
                        )
                    new_rows.append({"id":digest,"label":label,
                        "entity_count":len(entities),"version":game_version,
                        "source":source_path,"book_path":list(route),
                        "license_status":"review_required",
                        "training_allowed":False,"verified_in_game":False})
                appended.append({
                    "leaf_hash":digest,"book_path":list(route),
                    "duplicate_of_existing":duplicate,
                    "original_index_source":previous[1] if previous else None,
                    "large_blueprint_verified_within_bounds":True,
                })
                count["backfilled_new" if not duplicate else "backfilled_existing"]+=1
            if new_rows:
                with (INDEX/"index.jsonl").open("a",encoding="utf-8") as out:
                    for row in new_rows:
                        out.write(json.dumps(row,ensure_ascii=False,separators=(",",":"))+"\n")
            linked["leaves"].extend(appended)
            linked["new_indexed"]+=len(new_rows)
            linked["duplicate_or_existing"]+=sum(x["duplicate_of_existing"] for x in appended)
            linked["oversized_backfill_leaves"]=len(appended)
            atomic_json(linked_path,linked)
            count["posts_processed"]+=1
            print("OVERSIZE_POST",post,"mapped",len(appended),
                  "new",len(new_rows),flush=True)
        current=json.loads((INDEX/"manifest.json").read_text(encoding="utf-8"))
        current["unique_blueprints"]=con.execute("SELECT COUNT(*) FROM blueprints").fetchone()[0]
        current["codex_new"]=current.get("codex_new",0)+count["backfilled_new"]
        current["codex_existing_links"]=(
            current.get("codex_existing_links",0)+count["backfilled_existing"])
        current["duplicates"]=current.get("duplicates",0)+count["backfilled_existing"]
        current["license_review_required"]=current["unique_blueprints"]
        atomic_json(INDEX/"manifest.json",current)
    summary={"counts":dict(count),
             "new_unique_library_total":current["unique_blueprints"],
             "source_blueprints_unchanged":True,
             "rights_review_required":True}
    atomic_json(SOURCE/"oversized_backfill_manifest.json",summary)
    print(json.dumps(summary,indent=2))
    return summary


if __name__=="__main__":
    backfill()

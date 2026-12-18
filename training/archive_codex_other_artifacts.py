"""Preserve public Codex non-blueprint planners as source-linked reference artifacts."""
import hashlib
import json
import time

from sync_factorio_codex import SOURCE, atomic_json, decode_exchange, request_json, walk_blueprints

IDS=(43,75,76,144)
DEST=SOURCE/"non_blueprint_artifacts"


def run():
    discoveries={x["id"]:x for x in map(json.loads,
                        (SOURCE/"discovered.jsonl").open(encoding="utf-8"))}
    summary=[]
    for id in IDS:
        obj=request_json(f"/blueprints/{id}?skip_view=true")
        if obj.get("id")!=id or obj.get("is_public") is not True:
            raise ValueError("Not expected public Codex post")
        versions=obj.get("versions") or []
        version=next((v for v in versions if v.get("version_number")==obj["current_version"]),
                     versions[-1] if versions else None)
        if not isinstance(version,dict):
            raise ValueError("No version details")
        exchange=version.get("blueprint_string")
        root=decode_exchange(exchange)
        if list(walk_blueprints(root)):
            raise RuntimeError("Unexpected blueprint leaf: should use canonical importer")
        revision=version["version_number"]
        url=f"https://factoriocodex.com/blueprints/{id}"
        record={
            "source_id":id,"revision":revision,"source_url":url,
            "title":discoveries[id].get("title"),
            "root_types":list(root),
            "root":root,
            "exchange_sha256":hashlib.sha256(exchange.encode("utf-8")).hexdigest(),
            "content_type":"non_blueprint_planner_or_empty_book",
            "added_to_entity_blueprint_index":False,
            "license_status":"review_required",
            "training_allowed":False,
        }
        DEST.mkdir(parents=True,exist_ok=True)
        target=DEST/f"codex-{id}-v{revision}.json"
        atomic_json(target,record)
        sidecar={
            "post":url,"revision":revision,"title":record["title"],
            "leaves":[],"new_indexed":0,"duplicate_or_existing":0,
            "rights_review_required":True,"training_allowed":False,
            "archived_special_artifact":str(target),
            "non_blueprint_root_types":record["root_types"],
        }
        atomic_json(SOURCE/f"linked-{id}.json",sidecar)
        summary.append({"id":id,"revision":revision,"root_types":record["root_types"]})
        print("ARCHIVED_SPECIAL",id,record["root_types"],flush=True)
        time.sleep(1.1)
    atomic_json(SOURCE/"special_artifacts_summary.json",
                {"archived_posts":summary,"all_public_posts_accounted_for":True})
    return summary


if __name__=="__main__":
    run()

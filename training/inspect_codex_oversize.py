"""Find Codex blueprint leaves skipped only because of entity-count cap."""
import json

from sync_factorio_codex import SOURCE, walk_blueprints


def main():
    skipped=[]
    for path in sorted((SOURCE/"staged").glob("codex-*-v*.json")):
        source=json.loads(path.read_text(encoding="utf-8"))
        for book_path,bp in walk_blueprints(source["root"]):
            entities=bp.get("entities")
            if isinstance(entities,list) and len(entities)>50_000:
                payload=json.dumps(bp,ensure_ascii=False,sort_keys=True,
                                   separators=(",",":"),allow_nan=False).encode("utf-8")
                skipped.append({
                    "post_id":source["source_id"],
                    "revision":source["revision"],
                    "post":source["source_url"],
                    "book_path":list(book_path),
                    "entities":len(entities),
                    "tiles":len(bp.get("tiles") or []),
                    "json_bytes":len(payload),
                    "within_safe_limit":len(entities)<=250_000 and len(payload)<=160_000_000
                })
    out=SOURCE/"oversize_review.json"
    out.write_text(json.dumps(skipped,indent=2),encoding="utf-8")
    print(json.dumps({"entries":len(skipped),"total_entities":sum(x["entities"] for x in skipped),
                      "eligible":sum(x["within_safe_limit"] for x in skipped),
                      "details":skipped},indent=2))


if __name__=="__main__":
    main()

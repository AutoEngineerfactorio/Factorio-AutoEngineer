"""Audit all public Codex post links, canonical hashes and ship references.

Read-only audit; does not mark third-party data as training approved.
"""
import json
import sqlite3
from collections import Counter

from sync_factorio_codex import INDEX, SOURCE


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def audit():
    discovered=[
        json.loads(line) for line in
        (SOURCE/"discovered.jsonl").open(encoding="utf-8")
    ]
    discovered_ids={row["id"] for row in discovered}
    linked=list(SOURCE.glob("linked-*.json"))
    linked_ids=set()
    leaf_records=0
    incomplete=[]
    missing_paths=[]
    rights_mismatch=0
    unmatched_hashes=0
    counts=Counter()
    with sqlite3.connect(INDEX/"catalog.sqlite") as db:
        for path in linked:
            data=read_json(path)
            id=int(path.stem.split("-")[1])
            linked_ids.add(id)
            if id not in discovered_ids or data["post"]!=f"https://factoriocodex.com/blueprints/{id}":
                incomplete.append({"post":id,"reason":"source mismatch"})
            if not data["rights_review_required"] or data["training_allowed"]:
                rights_mismatch+=1
            for bp in data["leaves"]:
                leaf_records+=1
                digest=bp["leaf_hash"]
                if db.execute("SELECT 1 FROM blueprints WHERE id=?",(digest,)).fetchone() is None:
                    unmatched_hashes+=1
                elif not (INDEX/(digest+".json")).is_file():
                    missing_paths.append(digest)
            counts["new"]+=data["new_indexed"]
            counts["existing_or_duplicates"]+=data["duplicate_or_existing"]
        indexed=db.execute("SELECT COUNT(*) FROM blueprints").fetchone()[0]
        codex=db.execute("SELECT COUNT(*) FROM blueprints WHERE source LIKE ?",
                         ("%/factorio-codex/%",)).fetchone()[0]
        quick=db.execute("PRAGMA quick_check").fetchone()[0]
    summary={
        "discovered_posts":len(discovered_ids),
        "source_linked_posts":len(linked_ids),
        "not_yet_linked_ids":sorted(discovered_ids-linked_ids),
        "source_blueprint_leaf_links":leaf_records,
        "new_codex_hashes_from_links":counts["new"],
        "duplicate_links":counts["existing_or_duplicates"],
        "current_total_library":indexed,
        "source_codex_rows":codex,
        "database_integrity":quick,
        "missing_canonical_blueprint_paths":len(missing_paths),
        "source_link_mismatches":incomplete[:15],
        "unmatched_leaf_hashes":unmatched_hashes,
        "rights_flag_errors":rights_mismatch,
        "training_approved":False,
        "complete_across_all_discovered_posts":len(discovered_ids-linked_ids)==0,
    }
    (SOURCE/"full_import_audit.json").write_text(json.dumps(summary,indent=2),
                                                 encoding="utf-8")
    print(json.dumps(summary,indent=2))
    return summary


if __name__=="__main__":
    audit()

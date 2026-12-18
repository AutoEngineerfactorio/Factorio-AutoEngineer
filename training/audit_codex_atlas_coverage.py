"""Inventory the exact Codex designs not yet admitted to local Factorio Atlas.

Read-only comparison between AutoEngineer catalog and native Atlas source links.
"""
import json
import sqlite3
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
INDEX=ROOT/".local/factorio-training/community-index/catalog.sqlite"
ATLAS=Path(r"D:\AI\Factorio-Atlas\.wrangler\state\v3\d1")
STAGE=ROOT/".local/factorio-training/atlas-cpu-stage"


def main():
    db=next(x for x in ATLAS.rglob("*.sqlite") if x.name!="metadata.sqlite")
    with sqlite3.connect(INDEX) as codex, sqlite3.connect(
        "file:"+db.as_posix()+"?mode=ro",uri=True
    ) as atlas:
        rows=codex.execute(
            "SELECT id,label,source FROM blueprints WHERE source LIKE ?",
            ("%/factorio-codex/%",)
        ).fetchall()
        admitted={r[0] for r in atlas.execute(
            "SELECT site_id FROM print_sources WHERE site='community'"
        )}
    pending=[r for r in rows if r[0] not in admitted]
    already=len(rows)-len(pending)
    if len(rows)!=7858 or already<=0 or not pending:
        raise RuntimeError("Unexpected Codex/Atlas coverage; manual review required")
    output=STAGE/"codex-atlas-pending.jsonl"
    with output.open("w",encoding="utf-8") as dest:
        for key,label,source in pending:
            provenance=json.loads((ROOT/source).read_text(encoding="utf-8"))
            dest.write(json.dumps({
                "blueprint_id":key,
                "title":label,
                "source_url":provenance["post"],
                "state":"ready_for_native_atlas_import",
                "training_allowed":False,
                "license_status":"review_required",
            },ensure_ascii=False)+"\n")
    summary={
        "codex_canonical_designs":len(rows),
        "codex_designs_already_linked_in_local_atlas":already,
        "codex_designs_remaining_atlas_native_import":len(pending),
        "pending_file":str(output),
        "source_library_fully_imported":True,
        "atlas_import_still_partial":True,
        "atlas_local_only":True,
    }
    (STAGE/"codex-atlas-coverage.json").write_text(json.dumps(summary,indent=2),
                                                  encoding="utf-8")
    print(json.dumps(summary,indent=2))


if __name__=="__main__":
    main()

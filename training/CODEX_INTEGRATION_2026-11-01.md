# Factorio Codex Integration — AutoEngineer and Atlas

Date: 2026-11-01
Workspaces: D:\AI\Factorio-AutoEngineer-Source and D:\AI\Factorio-Atlas
Website: https://factoriocodex.com/

## Completed results

- Found 476 public Codex post records from the public API; cached all discovery metadata.
- Fetched a bounded selection of 40 posts (rate-limited, 1.2 seconds between requests).
- Successfully staged 36 posts containing 254 blueprint leaves.
- 4 large/decompression-limited responses were held for review, not falsely marked invalid.
- AutoEngineer canonical hash dedupe: 244 new designs, 10 existing/duplicate mappings.
- AutoEngineer library total: **79,003 distinct indexed blueprint JSON records**.
- All 244 new records passed the six-worker native Atlas preflight.
- Atlas initial 5-record smoke test: 5 analyzed, 0 failed.
- Full Atlas Codex batch: 244 processed, 237 newly analyzed, 2 linked, 5 skipped as already handled, 0 failed.
- Final local Atlas database: **18,998 print records** (952 community), 968 community source links, 137,141 nested blueprint entries, SQLite integrity OK.
- Created 244 additional structural reference examples without rewriting the previous 78,759-record reference snapshot.
- Typechecker: 0 errors, 0 warnings. Ruff and Codex unit tests passed. Atlas source/ID tests: 8 passed.

## Public source cache

D:\AI\Factorio-AutoEngineer-Source\.local\factorio-training\community-sources\factorio-codex

discovered.jsonl: all 476 public Codex posts, including titles, versions, tags, and public metadata
staged\codex-N-vR.json: bounded downloaded source post and decoded book
codex-N-vR.source.json: provenance, public source URL, site fork flag, no training permission
linked-N.json: per-post mapping from each leaf hash to canonical indexed blueprint; includes duplicates
discovery_summary.json, fetch_summary.json, import_summary.json

## Canonical library

D:\AI\Factorio-AutoEngineer-Source\.local\factorio-training\community-index

catalog.sqlite, index.jsonl, manifest.json, SHA256.json files

## Atlas

Atlas staging:
D:\AI\Factorio-AutoEngineer-Source\.local\factorio-training\atlas-cpu-stage\codex-native-preparation.jsonl

Local Atlas import:
D:\AI\Factorio-Atlas\scripts\import-community-local.ts
Option: --codex-only
Atlas journal:
D:\AI\Factorio-AutoEngineer-Source\.local\factorio-training\atlas-cpu-stage\atlas-native-import.jsonl

## Dataset supplement

D:\AI\Factorio-AutoEngineer-Source\.local\factorio-training\v2-reference\codex_reference_supplement.jsonl
D:\AI\Factorio-AutoEngineer-Source\.local\factorio-training\v2-reference\codex_reference_supplement_manifest.json

All 244 structural records extracted. These are references, not verified functioning production factories.

## Repeatable commands

From D:\AI\Factorio-AutoEngineer-Source:

    python training\sync_factorio_codex.py discover
    python training\search_codex_discovery.py science
    python training\sync_factorio_codex.py fetch --limit 40
    python training\sync_factorio_codex.py commit
    python training\stage_codex_atlas.py
    python -m unittest training.test_sync_factorio_codex -v

From D:\AI\Factorio-Atlas:

    bun scripts/import-community-local.ts --codex-only

The importer only updates local Wrangler Atlas, never a production website.

## Rights and quality limitations

- Public discovery does not imply a blanket training or redistribution license. The site's allow_forks field is preserved as site metadata, not treated as AI-training permission.
- All third-party samples are recorded with license_status=review_required and training_allowed=false.
- Only 36 posts have been downloaded as full strings; 476 post metadata entries are searchable locally. Some larger books were intentionally skipped under safety caps.
- Blueprint source game versions and source URLs are retained. No new design is claimed to have passed live physical factory testing.
- Avoid parallel indexing, large Atlas imports, and live Factorio benchmarks on the user's mechanical D: drive.
- Original AutoEngineer source blueprints and existing Atlas records were preserved.

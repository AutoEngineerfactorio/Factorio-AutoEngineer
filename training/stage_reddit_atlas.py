"""Prepare Reddit discovery blueprints for Atlas's native provenance-aware importer."""
import json
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from prepare_atlas_community_records import ROOT, STAGE, prepare

REDDIT = ROOT / ".local/factorio-training/community-sources/reddit"


def main():
    originals = ROOT / ".local/factorio-training/community-index/index.jsonl"
    candidates = []
    with originals.open(encoding="utf-8") as f:
        for line in f:
            row = json.loads(line)
            source = row["source"].replace("\\", "/")
            if "/community-sources/reddit/" not in source:
                continue
            source_id = Path(source).stem
            sidecar = REDDIT / (source_id + ".source.json")
            if not sidecar.is_file():
                continue
            details = json.loads(sidecar.read_text(encoding="utf-8"))
            row["json_path"] = str(ROOT / ".local/factorio-training/community-index" / (row["id"] + ".json"))
            row["origin_url"] = details["post"]
            candidates.append(row)
    results = []
    with ProcessPoolExecutor(max_workers=6) as pool:
        for result in pool.map(prepare, candidates, chunksize=4):
            results.append(result)
    output = STAGE / "reddit-native-preparation.jsonl"
    with output.open("w", encoding="utf-8") as f:
        for row in results:
            f.write(json.dumps(row) + "\n")
    print(json.dumps({"reddits": len(candidates),
                      "results": dict(Counter(row["status"] for row in results)),
                      "stage": str(output)}, indent=2))


if __name__ == "__main__":
    main()

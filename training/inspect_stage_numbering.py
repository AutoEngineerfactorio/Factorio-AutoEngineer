import collections
import json
from pathlib import Path

root=Path(r"D:\AI\Factorio-AutoEngineer-Source\.local\factorio-training\atlas-cpu-stage")
counts=collections.Counter()
examples={}
for line in (root/"manifest.jsonl").open(encoding="utf-8"):
    row=json.loads(line)
    if row["status"]!="needs_review":
        continue
    blueprint=json.loads(Path(row["json_path"]).read_text(encoding="utf-8"))
    entities=blueprint.get("entities",[])
    numbers=[e.get("entity_number") for e in entities]
    category="all_missing" if all(x is None for x in numbers) else "mixed_or_duplicates"
    counts[category]+=1
    examples.setdefault(category,row["id"])
print(dict(counts))
print(examples)

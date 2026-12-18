import base64
import json
import sqlite3
import urllib.request
import zlib
from pathlib import Path

root = Path(r"D:\AI\Factorio-AutoEngineer-Source")
library = root / ".local/factorio-training/community-index"
with sqlite3.connect(library / "catalog.sqlite") as db:
    key = db.execute(
        "SELECT id FROM blueprints WHERE entity_count BETWEEN 1 AND 12 LIMIT 1"
    ).fetchone()[0]
url = f"http://127.0.0.1:5181/download?id={key}"
with urllib.request.urlopen(url, timeout=15) as response:
    payload = response.read().decode("utf-8")
assert payload.startswith("0")
obj = json.loads(zlib.decompress(base64.b64decode(payload[1:])))
assert isinstance(obj["blueprint"]["entities"], list)
assert obj["blueprint"] == json.loads((library / (key + ".json")).read_text(encoding="utf-8"))
print("ON_DEMAND_EXPORT_ROUND_TRIP: PASS", len(payload), "bytes", len(obj["blueprint"]["entities"]), "entities")

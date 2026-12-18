"""Inspect the real observed recipe and machine rows of the compiled catalog."""
import gzip
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
out = []
path = ROOT / ".local" / "factorio-profiles" / "pyanodons-2-1-23" / "cache" / \
    "autoengineer" / "catalog" / "9464-519638285" / "g12.json.gz"
with gzip.open(path, "rt", encoding="utf-8") as handle:
    document = json.load(handle)

capabilities = document.get("capabilities") or {}
out.append("capabilities keys=%s" % sorted(capabilities))
recipes = capabilities.get("recipes") or []
machines = capabilities.get("machines") or []
out.append("recipes=%d machines=%d" % (len(recipes), len(machines)))
out.append("catalog_status=%s" % json.dumps(document.get("catalog_status"),
                                             sort_keys=True)[:400])

if recipes:
    keys = set()
    for row in recipes:
        keys |= set(row.keys())
    out.append("recipe keys=%s" % sorted(keys))
    # A recipe with several products and a fluid ingredient.
    for row in recipes:
        products = row.get("products") or []
        ingredients = row.get("ingredients") or []
        if len(products) > 1 and any(
                part.get("type") == "fluid" for part in ingredients + products):
            out.append("multi-output recipe=%s" % json.dumps(
                row, sort_keys=True)[:1800])
            break
    out.append("sample recipe=%s" % json.dumps(recipes[0], sort_keys=True)[:1200])

if machines:
    keys = set()
    for row in machines:
        keys |= set(row.keys())
    out.append("machine keys=%s" % sorted(keys))
    out.append("sample machine=%s" % json.dumps(machines[0], sort_keys=True)[:1200])
    for row in machines:
        if len(row.get("crafting_categories") or ()) > 1:
            out.append("multi-category machine=%s" % json.dumps(
                row, sort_keys=True)[:800])
            break

Path(__file__).with_name("_probe_c_catalog.out").write_text(
    "\n".join(out), encoding="utf-8")
print("ok")

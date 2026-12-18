"""Throwaway probe: confirm exact Factorio 2.1.23 signatures for R08-C."""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
API = os.path.join(ROOT, ".local", "factorio-api-offline", "2.1.23", "files", "runtime-api.json")

with open(API, encoding="utf-8") as handle:
    doc = json.load(handle)

out = []
out.append(f"application_version={doc.get('application_version')}")
out.append(f"top_keys={sorted(doc.keys())}")

defs = doc.get("definitions") or doc.get("types") or {}
out.append(f"definitions_keys_sample={list(defs)[:10]}")

def find(cls, fn):
    node = defs.get(cls)
    if node is None:
        return None
    return (node.get("functions") or {}).get(fn)

for cls, fn in [
    ("LuaForce", "is_chunk_visible"),
    ("LuaForce", "is_chunk_charted"),
    ("LuaSurface", "find_entities_filtered"),
    ("LuaSurface", "get_tile"),
    ("LuaSurface", "get_tile_count"),
]:
    f = find(cls, fn)
    out.append(f"===== {cls}.{fn}")
    if f is None:
        out.append("MISSING")
        continue
    for p in f.get("parameters") or []:
        out.append(
            "  param {} : {} {}".format(
                p.get("name"),
                p.get("type"),
                p.get("description", "")[:110],
            )
        )
    r = f.get("return") or {}
    out.append(f"  returns: {r.get('type')} {r.get('name','')} :: {r.get('description','')[:110]}")
    if f.get("optional"):
        out.append("  optional=True")

with open(os.path.join(ROOT, "memory", "_r08c_api_probe.txt"), "w", encoding="utf-8") as handle:
    handle.write("\n".join(out))
print("written")

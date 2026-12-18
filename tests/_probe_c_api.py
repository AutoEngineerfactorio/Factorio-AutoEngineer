"""Verify the 2.1.23 item-to-entity placement mapping and machine prototype API."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agent"))
import factorio_api_2123 as api  # noqa: E402

out = []
runtime = api.runtime_api()

# The runtime entity prototype: does it carry the placement mapping?
for cls in ("LuaEntityPrototype", "LuaItemPrototype"):
    try:
        entry = api.find_class(cls, "runtime")
    except api.UnknownApiError as exc:
        out.append("MISSING %s: %s" % (cls, exc))
        continue
    out.append("=== runtime %s ===" % cls)
    for group in ("attributes", "properties"):
        for a in entry.get(group, []):
            name = a.get("name") or ""
            if any(word in name for word in ("place", "craft", "result", "item",
                                             "entity", "module", "speed",
                                             "energy", "category", "fluid")):
                out.append("  [%s] %s :: %s optional=%s"
                           % (group, name, a.get("read_type"), a.get("optional")))

# The data-stage ItemPrototype carries place_result.
protos = api.prototype_api()
types = {t.get("name"): t for t in protos.get("types", [])}
for name in ("ItemPrototype", "EntityPrototype"):
    entry = types.get(name)
    if entry is None:
        out.append("MISSING type %s" % name)
        continue
    out.append("=== prototype type %s ===" % name)
    for p in entry.get("properties", []):
        prop = p.get("name") or ""
        if any(word in prop for word in ("place", "craft", "result", "module",
                                         "speed", "energy", "categor",
                                         "fluid", "quality")):
            out.append("  %s :: %s optional=%s"
                       % (prop, p.get("type"), p.get("optional")))

# The defines that name the placement and machine types.
for define in runtime.get("defines", []) or []:
    name = define.get("name") or ""
    if any(word in name.lower() for word in ("item", "entity", "craft",
                                             "quality", "module")):
        values = [v.get("name") for v in (define.get("values") or [])][:12]
        out.append("define %s :: %s values=%s" % (name, define.get("type"),
                                                   values))

Path(__file__).with_name("_probe_c_api.out").write_text(
    "\n".join(out), encoding="utf-8")
print("ok")

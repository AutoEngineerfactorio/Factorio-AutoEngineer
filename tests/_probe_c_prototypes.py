"""Verify the 2.1.23 LuaPrototypes table and the item place_result chain."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agent"))
import factorio_api_2123 as api  # noqa: E402

out = []
runtime = api.runtime_api()
for entry in runtime["classes"]:
    name = entry.get("name") or ""
    if name in ("LuaPrototypes", "LuaPrototypeBase", "LuaEntityPrototype",
                 "LuaItemPrototype"):
        out.append("=== runtime %s ===" % name)
        for group in ("attributes", "properties"):
            for a in entry.get(group, []):
                out.append("  [%s] %s :: %s"
                           % (group, a.get("name"), a.get("read_type")))
        for m in entry.get("methods", []):
            out.append("  (method) %s" % m.get("name"))

Path(__file__).with_name("_probe_c_prototypes.out").write_text(
    "\n".join(out), encoding="utf-8")
print("ok")

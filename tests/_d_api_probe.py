"""One-off: inspect the 2.1.23 FluidBox / pipe connection definitions."""
from __future__ import annotations

import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from agent import factorio_api_2123 as api  # noqa: E402

out: list[str] = []
proto = api.prototype_api()

for entry in proto["prototypes"]:
    name = entry.get("name", "")
    if name in ("FluidBox", "FluidBoxPrototype", "PipeConnectionDefinition",
                "ProductionType", "EnergySource", "ElectricEnergySource",
                "BurnerEnergySource", "FluidEnergySource"):
        out.append(f"== PROTOTYPE {name} ==")
        out.append(json.dumps(entry, indent=1)[:6000])

for entry in proto["types"]:
    name = entry.get("name", "")
    if name in ("ProductionType", "FluidBox", "PipeConnectionDefinition"):
        out.append(f"== TYPE {name} ==")
        out.append(json.dumps(entry, indent=1)[:6000])

runtime = api.runtime_api()
for cls in runtime["classes"]:
    if cls["name"] in ("LuaFluidBoxPrototype", "PipeConnectionDefinition",
                       "LuaElectricEnergySourcePrototype", "LuaEntityPrototype"):
        out.append(f"== RUNTIME CLASS {cls['name']} ==")
        if cls["name"] == "LuaEntityPrototype":
            for attr in cls.get("attributes", []):
                if attr["name"] in ("direction", "supports_direction",
                                     "fluidbox_prototypes", "tile_width",
                                     "tile_height", "filter"):
                    out.append(f"  attr {attr['name']}: {attr.get('read_type')} :: "
                               f"{str(attr.get('description'))[:300]}")
            continue
        out.append(json.dumps(cls, indent=1)[:6000])

pathlib.Path("tests/_d_api.txt").write_text("\n".join(out), encoding="utf-8")
print("written", len(out))

"""Debug the planner's result mapping."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "agent"))
sys.path.insert(0, str(ROOT / "tests"))

from production_planner import plan_production  # noqa: E402
from test_production_planner import index_of, machine, recipe  # noqa: E402

out = []
index = index_of(
    [recipe("plate", [("iron-plate", 1.0, "item")],
             [("iron-ore", 1.0, "item")], crafting_time=2.0)],
    [machine("assembler", placed_by="assembler-item")])
result = plan_production(index, __import__(
    "production_planner").PlanRequest(target="iron-plate", per_minute=60.0))
out.append("status=%s" % result.status)
out.append("recipes=%s" % (result.recipes,))
out.append("machines=%s" % (result.machines,))
out.append("machine_options=%s" % (result.machine_options,))
out.append("placements=%s" % (result.placements,))
out.append("byproducts=%s" % (result.byproducts,))
out.append("external=%s" % (result.external_inputs,))
out.append("power=%s" % (result.power_watts,))

Path(__file__).with_name("_probe_c_units.out").write_text(
    "\n".join(out), encoding="utf-8")
print("ok")

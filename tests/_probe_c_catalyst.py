"""Debug the aromatics plan through the solver."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "agent"))
sys.path.insert(0, str(ROOT / "tests"))

from production_flow import FlowProcess, FlowRequest, solve_flow  # noqa: E402

out = []
process = FlowProcess(
    name="aromatics @ distiller",
    inputs={"fluid:olefin": 200.0, "fluid:water": 200.0},
    outputs={"fluid:aromatics": 200.0, "fluid:water": 100.0},
    crafts_per_second=0.5,
    source_observed=True,
    machine_group="distiller")

result = solve_flow(
    [process],
    FlowRequest(
        demands={"fluid:aromatics": 1.0},
        supplies={"fluid:olefin": 1e9, "fluid:water": 1e9},
        surplus_capacity={"fluid:water": 1000.0}))
out.append("direct=%s" % result)

# The same without the disposal capacity.
result = solve_flow(
    [process],
    FlowRequest(
        demands={"fluid:aromatics": 1.0},
        supplies={"fluid:olefin": 1e9, "fluid:water": 1e9}))
out.append("no disposal=%s" % result)

Path(__file__).with_name("_probe_c_catalyst.out").write_text(
    "\n".join(out), encoding="utf-8")
print("ok")

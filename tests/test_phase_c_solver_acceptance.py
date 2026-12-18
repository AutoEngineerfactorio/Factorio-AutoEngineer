"""Small concrete Phase C solver acceptance cases, no game mutation."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agent"))
from production_flow import FlowProcess, FlowRequest, solve_flow


class UniversalSolverAcceptance(unittest.TestCase):
    def test_raw_resource_objective_selects_efficient_alternative(self):
        processes = [
            FlowProcess("inefficient", {"item:ore": 3}, {"item:plate": 1}, 10),
            FlowProcess("efficient", {"item:ore": 1}, {"item:plate": 1}, 10),
        ]
        request = FlowRequest({"item:plate": 2}, {"item:ore": 10})
        result = solve_flow(processes, request, objective="raw_resource")
        self.assertEqual(result["status"], "estimated")
        self.assertGreater(result["crafts_per_second"].get("efficient", 0), 0)
        self.assertLess(result["imports_per_second"]["item:ore"], 2.01)

    def test_catalyst_recovers_itself_but_requires_startup_stock(self):
        process = FlowProcess("catalytic-reaction",
            {"fluid:catalyst": 1, "item:ore": 1},
            {"fluid:catalyst": 1, "item:product": 1}, 5)
        no_stock = solve_flow([process], FlowRequest(
            {"item:product": 1}, {"item:ore": 5}))
        self.assertEqual(no_stock["status"], "infeasible")
        seeded = solve_flow([process], FlowRequest(
            {"item:product": 1}, {"item:ore": 5},
            seed_inventory={"fluid:catalyst": 1}))
        self.assertEqual(seeded["status"], "estimated")
        self.assertGreater(seeded["crafts_per_second"]["catalytic-reaction"], 0)

    def test_byproduct_requires_declared_disposal_or_consumer(self):
        process = FlowProcess("mixed-output", {"item:ore": 1},
                              {"item:product": 1, "item:slag": 2}, 5)
        request = FlowRequest({"item:product": 1}, {"item:ore": 3})
        self.assertEqual(solve_flow([process], request)["status"], "infeasible")
        result = solve_flow([process], FlowRequest(
            {"item:product": 1}, {"item:ore": 3},
            surplus_capacity={"item:slag": 3}), objective="waste")
        self.assertEqual(result["status"], "estimated")
        self.assertGreater(result["surplus_per_second"]["item:slag"], 0)


if __name__ == "__main__":
    unittest.main()

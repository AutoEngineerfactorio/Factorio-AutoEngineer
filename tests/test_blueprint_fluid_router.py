"""Fluid stubs originate only from observed fluidbox ports."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agent"))
from blueprint_fluid_router import FluidRoutingUnavailable, route_fluid_ports
from blueprint_spatial_layout import plan_layout


class FluidRouterTests(unittest.TestCase):
    def setUp(self):
        self.recipe = {"name": "recipe", "crafting_time": 1,
                       "ingredients": [{"name": "water", "type": "fluid", "amount": 10}],
                       "products": [{"name": "plate", "type": "item", "amount": 1}]}
        self.machine = {"name": "machine", "size": {"width": 3, "height": 3},
                        "crafting_speed": 1, "energy_usage": 1000,
                        "fluid_ports": [{"index": 1, "production_type": "input",
                            "flow_direction": "input", "positions": [
                                {"x": 0, "y": -2}, {"x": 2, "y": 0},
                                {"x": 0, "y": 2}, {"x": -2, "y": 0}]}]}
        self.pipe = [{"name": "modded-pipe", "type": "pipe",
                      "size": {"width": 1, "height": 1},
                      "placed_by": "pipe-item"}]

    def test_pipe_stubs_from_observed_fluidbox(self):
        layout = plan_layout(self.recipe, self.machine, machine_count=2,
                             columns=2, gap=5)
        result = route_fluid_ports(layout, self.recipe, self.machine, self.pipe,
                                   {"pipe-item"}, first_entity_number=3)
        self.assertEqual(result["status"], "fluid_port_stubs_geometry_validated")
        self.assertEqual(len(result["entities"]), 4)
        self.assertEqual(len(result["external_endpoints"]), 2)
        self.assertEqual(result["fluid_connection"], "unconnected")

    def test_missing_fluidbox_ports_refused(self):
        layout = plan_layout(self.recipe, self.machine, machine_count=1)
        with self.assertRaises(FluidRoutingUnavailable):
            route_fluid_ports(layout, self.recipe, {}, self.pipe,
                              {"pipe-item"}, first_entity_number=2)


if __name__ == "__main__":
    unittest.main()

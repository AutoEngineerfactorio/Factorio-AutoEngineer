"""Electrical preflight is geometry-only and fails closed."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agent"))
from blueprint_power_router import PowerRoutingUnavailable, route_power_poles
from blueprint_spatial_layout import plan_layout


class PowerRoutingTests(unittest.TestCase):
    def setUp(self):
        recipe = {"name": "plate", "crafting_time": 1,
                  "ingredients": [{"name": "ore", "type": "item", "amount": 1}],
                  "products": [{"name": "plate", "type": "item", "amount": 1}]}
        machine = {"name": "modded-machine", "size": {"width": 3, "height": 3},
                   "crafting_speed": 1, "energy_usage": 1000}
        self.layout = plan_layout(recipe, machine, machine_count=3, columns=3, gap=5)
        self.pole = {"name": "modded-pole", "type": "electric-pole",
                     "placed_by": "modded-pole-item",
                     "size": {"width": 1, "height": 1},
                     "supply_area_distance": 5, "max_wire_distance": 12}

    def test_placeable_poles_cover_machines_without_collision(self):
        result = route_power_poles(self.layout, (), [self.pole],
                                   {"modded-pole-item"}, first_entity_number=4)
        self.assertEqual(result["status"], "internal_pole_reach_geometry_validated")
        self.assertEqual(result["machine_coverage"], 3)
        self.assertEqual(result["external_power"], "not_connected_or_verified")
        machine_tiles = set().union(*(p.occupied_tiles for p in self.layout.placements))
        for pole in result["entities"]:
            tile = (int(pole["position"]["x"] - .5),
                    int(pole["position"]["y"] - .5))
            self.assertNotIn(tile, machine_tiles)

    def test_refuses_partial_power_coverage_on_large_machine(self):
        pole = dict(self.pole)
        pole["supply_area_distance"] = 1
        with self.assertRaises(PowerRoutingUnavailable):
            route_power_poles(self.layout, (), [pole], {"modded-pole-item"},
                              first_entity_number=4)

    def test_refuses_unknown_wire_distance(self):
        pole = dict(self.pole)
        del pole["max_wire_distance"]
        with self.assertRaises(PowerRoutingUnavailable):
            route_power_poles(self.layout, (), [pole], {"modded-pole-item"},
                              first_entity_number=4)


if __name__ == "__main__":
    unittest.main()

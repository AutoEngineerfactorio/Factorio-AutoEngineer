"""Physical copper wire blueprint regression checks for Factorio 2.x."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agent"))
from blueprint_power_router import PowerRoutingUnavailable, build_generator_network
from blueprint_spatial_layout import plan_layout


class GeneratorNetworkTests(unittest.TestCase):
    def setUp(self):
        recipe = {"name": "plate", "crafting_time": 1,
                  "ingredients": [{"name": "ore", "type": "item", "amount": 1}],
                  "products": [{"name": "plate", "type": "item", "amount": 1}]}
        machine = {"name": "machine", "size": {"width": 3, "height": 3},
                   "crafting_speed": 1, "energy_usage": 1000}
        self.layout = plan_layout(recipe, machine, machine_count=1, columns=1, gap=4)
        self.pole = {"name": "pole", "type": "electric-pole",
                     "size": {"width": 1, "height": 1},
                     "max_wire_distance": 10, "supply_area_distance": 5,
                     "placed_by": "pole-item"}
        self.generator = {"name": "mod-solar", "type": "solar-panel",
                          "size": {"width": 2, "height": 2},
                          "max_energy_production_watts": 1000,
                          "placed_by": "solar-item"}
        self.poles = [
            {"entity_number": 40, "name": "pole",
             "position": {"x": 6.5, "y": 0.5}},
            {"entity_number": 41, "name": "pole",
             "position": {"x": 12.5, "y": 0.5}},
        ]

    def test_emits_root_wires_not_copper_cable_entities(self):
        out = build_generator_network(
            self.layout, self.poles, [self.pole, self.generator],
            {"pole-item", "solar-item"}, demand_watts=2500,
            first_entity_number=42, occupied_entities=self.poles)
        self.assertEqual(out["wires"], [[40, 5, 41, 5]])
        self.assertEqual(out["generators"], 3)
        self.assertEqual(len(out["entities"]), 3)
        self.assertTrue(all(e["name"] == "mod-solar" for e in out["entities"]))
        self.assertEqual(out["copper_cables"], 0)
        self.assertFalse(out["insufficient_power"])
        numbers = [e["entity_number"] for e in out["entities"]]
        self.assertEqual(numbers, [42, 43, 44])

    def test_generator_uses_pole_supply_area_not_wire_reach(self):
        narrow = dict(self.pole)
        narrow["supply_area_distance"] = 2
        broad = dict(self.pole)
        broad["max_wire_distance"] = 50
        broad["supply_area_distance"] = 2
        placed = build_generator_network(
            self.layout, self.poles, [broad, self.generator],
            {"pole-item", "solar-item"}, demand_watts=1000,
            first_entity_number=42, occupied_entities=self.poles)
        self.assertEqual(placed["generators"], 1)
        generator = placed["entities"][0]["position"]
        self.assertTrue(any(
            max(abs(generator["x"]-pole["position"]["x"]),
                abs(generator["y"]-pole["position"]["y"])) <= 2
            for pole in self.poles
        ))
        narrow["supply_area_distance"] = None
        with self.assertRaisesRegex(PowerRoutingUnavailable, "supply area"):
            build_generator_network(
                self.layout, self.poles, [narrow, self.generator],
                {"pole-item", "solar-item"}, demand_watts=1000,
                first_entity_number=42)

    def test_disconnect_poles_rejected(self):
        poles = [self.poles[0],
                 {"entity_number": 41, "name": "pole",
                  "position": {"x": 100.5, "y": 0.5}}]
        with self.assertRaisesRegex(PowerRoutingUnavailable, "connected"):
            build_generator_network(
                self.layout, poles, [self.pole, self.generator],
                {"pole-item", "solar-item"}, demand_watts=1000,
                first_entity_number=42)

    def test_missing_generation_refused(self):
        with self.assertRaises(PowerRoutingUnavailable):
            build_generator_network(
                self.layout, self.poles, [self.pole],
                {"pole-item"}, demand_watts=1000,
                first_entity_number=42)


if __name__ == "__main__":
    unittest.main()

"""Multi-input and byproduct geometry remains explicit and fail-closed."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agent"))
from blueprint_item_router import RoutingUnavailable
from blueprint_multi_item_router import route_multi_item_taps
from blueprint_spatial_layout import plan_layout


class MultiItemTapTests(unittest.TestCase):
    def setUp(self):
        self.recipe = {
            "name": "blend", "crafting_time": 1,
            "ingredients": [{"name": n, "type": "item", "amount": 1}
                            for n in ("a", "b")],
            "products": [{"name": n, "type": "item", "amount": 1}
                         for n in ("main", "waste")],
        }
        self.machine = {"name": "modded-machine",
                        "size": {"width": 3, "height": 3},
                        "crafting_speed": 1, "energy_usage": 1000,
                        "direction": 0}
        self.infra = [
            {"name": "belt", "type": "transport-belt", "placed_by": "belt-item",
             "belt_speed": 0.125, "size": {"width": 1, "height": 1}},
            {"name": "inserter", "type": "inserter",
             "placed_by": "inserter-item",
             "size": {"width": 1, "height": 1},
             "inserter_pickup_position": {"x": 0, "y": -1},
             "inserter_drop_position": {"x": 0, "y": 1}},
        ]
        self.items = {"belt-item", "inserter-item"}

    def test_distinct_input_output_taps(self):
        layout = plan_layout(self.recipe, self.machine, machine_count=1)
        result = route_multi_item_taps(
            layout, self.recipe, self.infra, self.items, first_entity_number=2)
        self.assertEqual(len(result["entities"]), 8)
        self.assertEqual(len(result["endpoints"]), 4)
        self.assertEqual({e["item"] for e in result["endpoints"]},
                         {"a", "b", "main", "waste"})
        self.assertEqual(result["byproduct_disposal"], "not_verified")
        lane_tiles = [
            (int(e["position"]["x"] - .5), int(e["position"]["y"] - .5))
            for e in result["entities"] if e["name"] == "belt"
        ]
        for i, a in enumerate(lane_tiles):
            for b in lane_tiles[i + 1:]:
                self.assertGreater(abs(a[0] - b[0]) + abs(a[1] - b[1]), 1)
        self.assertEqual(
            {e["side"] for e in result["endpoints"]},
            {"north", "west", "south", "east"})
        self.assertEqual(
            sorted(e["direction"] for e in result["entities"]
                   if e["name"] == "inserter"), [0, 0, 12, 12])

    def test_four_inputs_have_separate_perimeter_taps(self):
        for n in ("c", "d"):
            self.recipe["ingredients"].append(
                {"name": n, "type": "item", "amount": 1})
        layout = plan_layout(self.recipe, self.machine, machine_count=1)
        routed = route_multi_item_taps(layout, self.recipe, self.infra,
                                       self.items, first_entity_number=2)
        self.assertEqual(len(routed["endpoints"]), 6)
        self.assertEqual(len(routed["entities"]), 12)
        inputs = [row for row in routed["endpoints"] if row["kind"] == "input"]
        self.assertEqual({row["item"] for row in inputs}, {"a", "b", "c", "d"})
        north = [row for row in inputs if row["side"] == "north"]
        self.assertEqual(len(north), 2)
        self.assertEqual(abs(north[0]["position"]["x"]
                             - north[1]["position"]["x"]), 2)
        self.assertEqual(len({tuple(row["position"].values())
                              for row in inputs}), 4)

    def test_more_inputs_than_isolated_edge_slots_refused(self):
        for n in ("c", "d", "e"):
            self.recipe["ingredients"].append(
                {"name": n, "type": "item", "amount": 1})
        layout = plan_layout(self.recipe, self.machine, machine_count=1)
        with self.assertRaisesRegex(RoutingUnavailable, "enough isolated"):
            route_multi_item_taps(layout, self.recipe, self.infra, self.items,
                                  first_entity_number=2)


if __name__ == "__main__":
    unittest.main()

"""Multi-item belts are rated by material and continued across feeder tails."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agent"))

from blueprint_input_supply import route_input_supplies
from blueprint_item_router import RoutingUnavailable
from blueprint_multi_item_router import route_multi_item_taps
from blueprint_output_storage import route_output_storage
from blueprint_spatial_layout import plan_layout


def fixture():
    recipe = {
        "name": "mixed-smelting", "crafting_time": 1,
        "ingredients": [{"name": "fast-ore", "type": "item", "amount": 30},
                        {"name": "fuel", "type": "item", "amount": 1}],
        "products": [{"name": "main", "type": "item", "amount": 10},
                     {"name": "waste", "type": "item", "amount": 1}],
    }
    machine = {
        "name": "modded-furnace", "size": {"width": 3, "height": 3},
        "direction": 0, "crafting_speed": 1, "energy_usage": 1000,
    }
    infra = [
        {"name": "slow-belt", "type": "transport-belt", "belt_speed": .03125,
         "size": {"width": 1, "height": 1}, "placed_by": "slow-item"},
        {"name": "fast-belt", "type": "transport-belt", "belt_speed": .2,
         "size": {"width": 1, "height": 1}, "placed_by": "fast-item"},
        {"name": "inserter", "type": "inserter", "placed_by": "inserter-item",
         "size": {"width": 1, "height": 1},
         "inserter_pickup_position": {"x": 0, "y": -1},
         "inserter_drop_position": {"x": 0, "y": 1.2}},
        {"name": "chest", "type": "container", "placed_by": "chest-item",
         "size": {"width": 1, "height": 1}},
    ]
    available = {r["placed_by"] for r in infra}
    return recipe, machine, infra, available


class PerMaterialCapacityTests(unittest.TestCase):
    def setUp(self):
        self.recipe, self.machine, self.infra, self.available = fixture()
        self.layout = plan_layout(
            self.recipe, self.machine, machine_count=1
        )

    def test_high_rate_input_gets_fast_lane_while_waste_gets_slow(self):
        result = route_multi_item_taps(
            self.layout, self.recipe, self.infra, self.available,
            first_entity_number=2,
            target_per_minute=600, target_product="main",
        )
        lanes = {e["item"]: e for e in result["endpoints"]}
        self.assertEqual(lanes["fast-ore"]["belt_name"], "fast-belt")
        self.assertEqual(lanes["main"]["belt_name"], "fast-belt")
        self.assertEqual(lanes["fuel"]["belt_name"], "slow-belt")
        self.assertEqual(lanes["waste"]["belt_name"], "slow-belt")
        self.assertGreaterEqual(
            lanes["fast-ore"]["belt_single_lane_capacity_per_minute"],
            lanes["fast-ore"]["rate_per_minute_estimate"] * 1.1)
        self.assertIn("not verified", result["capacity_note"])

    def test_input_and_output_tails_keep_same_belt_tier(self):
        result = route_multi_item_taps(
            self.layout, self.recipe, self.infra, self.available,
            first_entity_number=2, target_per_minute=600, target_product="main")
        occupied = set().union(
            *(place.occupied_tiles for place in self.layout.placements))
        occupied.update(
            (int(row["position"]["x"] - .5), int(row["position"]["y"] - .5))
            for row in result["entities"]
        )
        supply = route_input_supplies(
            result["endpoints"], occupied, self.infra, self.available,
            first_entity_number=100)
        storage = route_output_storage(
            result["endpoints"], occupied, self.infra, self.available,
            first_entity_number=200)
        self.assertEqual(
            [row["name"] for row in supply["entities"] if
             row["name"].endswith("-belt")],
            ["fast-belt", "slow-belt"])
        self.assertEqual(
            [row["name"] for row in storage["entities"] if
             row["name"].endswith("-belt")],
            ["fast-belt", "slow-belt"])

    def test_small_target_does_not_waste_fast_belts(self):
        result = route_multi_item_taps(
            self.layout, self.recipe, self.infra, self.available,
            first_entity_number=2, target_per_minute=10, target_product="main")
        self.assertEqual(
            {e["belt_name"] for e in result["endpoints"]}, {"slow-belt"})

    def test_capacity_shortage_fails_closed(self):
        items = self.available - {"fast-item"}
        with self.assertRaisesRegex(RoutingUnavailable, "one-lane"):
            route_multi_item_taps(
                self.layout, self.recipe, self.infra, items,
                first_entity_number=2,
                target_per_minute=600, target_product="main")

    def test_claimed_belt_tier_without_observed_speed_fails(self):
        ends = [{
            "kind": "input", "material": "item:ore",
            "position": {"x": 10.5, "y": 0.5},
            "belt_name": "slow-belt",
            "rate_per_minute_estimate": 1000,
        }]
        with self.assertRaisesRegex(RoutingUnavailable, "capacity"):
            route_input_supplies(
                ends, {(10, 0)}, self.infra, self.available,
                first_entity_number=2)


if __name__ == "__main__":
    unittest.main()

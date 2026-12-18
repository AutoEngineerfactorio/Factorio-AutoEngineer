"""Route modded inserters only when observed pickup and drop match tiles."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agent"))
from blueprint_input_supply import route_input_supplies
from blueprint_inserter_ports import choose_inserter_for_ports
from blueprint_item_router import RoutingUnavailable, _rotate_vector
from blueprint_multi_item_router import route_multi_item_taps
from blueprint_output_storage import route_output_storage
from blueprint_spatial_layout import plan_layout


def inserter(name, pickup=(0, -1), drop=(0, 1.2)):
    return {
        "name": name, "type": "inserter", "placed_by": name + "-item",
        "size": {"width": 1, "height": 1},
        "inserter_pickup_position": {"x": pickup[0], "y": pickup[1]},
        "inserter_drop_position": {"x": drop[0], "y": drop[1]},
    }


def reference():
    return [
        {"name": "belt", "type": "transport-belt",
         "placed_by": "belt-item", "belt_speed": .03125,
         "size": {"width": 1, "height": 1}},
        {"name": "crate", "type": "container", "placed_by": "crate-item",
         "size": {"width": 1, "height": 1}},
        {"name": "active-provider", "type": "logistic-container",
         "placed_by": "active-item", "size": {"width": 1, "height": 1}},
        inserter("a-long-arm", (0, -2), (0, 2.2)),
        inserter("z-short-arm"),
    ]


def tile(entity):
    return int(entity["position"]["x"] - .5), int(entity["position"]["y"] - .5)


class ObservedInserterPortTests(unittest.TestCase):
    def setUp(self):
        self.rows = reference()
        self.available = {row["placed_by"] for row in self.rows}

    def test_long_arm_never_masks_placeable_short_arm(self):
        for pick, drop, direction in (
            ((0, -1), (0, 1), 0),
            ((-1, 0), (1, 0), 12),
            ((1, 0), (-1, 0), 4),
            ((0, 1), (0, -1), 8),
        ):
            row, got = choose_inserter_for_ports(
                self.rows, self.available, pick, drop)
            self.assertEqual(row["name"], "z-short-arm")
            self.assertEqual(got, direction)

    def test_sideways_default_is_rotated_from_observation(self):
        rows = [inserter("sideways", (-1, 0), (1.2, 0))]
        row, direction = choose_inserter_for_ports(
            rows, {"sideways-item"}, (0, -1), (0, 1))
        self.assertEqual(row["name"], "sideways")
        self.assertEqual(direction, 4)

    def test_diagonal_or_unbounded_request_rejected(self):
        for pickup in ((1, 1), (0, 0), (2, 0)):
            with self.assertRaises(RoutingUnavailable):
                choose_inserter_for_ports(
                    self.rows, self.available, pickup, (1, 0))

    def test_incompatible_prototypes_fail_closed(self):
        with self.assertRaisesRegex(RoutingUnavailable, "one-tile"):
            choose_inserter_for_ports(
                [inserter("long", (0, -3), (0, 3))],
                {"long-item"}, (-1, 0), (1, 0))
        with self.assertRaises(RoutingUnavailable):
            choose_inserter_for_ports(self.rows, {"a-long-arm-item"},
                                      (-1, 0), (1, 0))

    def test_input_chest_to_belt_uses_actual_one_tile_ports(self):
        end = [{"kind": "input", "material": "item:ore",
                "position": {"x": 6.5, "y": 3.5}}]
        route = route_input_supplies(
            end, {(6, 3)}, self.rows, self.available, first_entity_number=3)
        names = [row["name"] for row in route["entities"]]
        self.assertEqual(names, ["belt", "z-short-arm", "crate"])
        self.assertEqual(route["entities"][1]["direction"], 12)
        self.assertEqual(
            route["entities"][1]["position"]["x"]
            - route["entities"][2]["position"]["x"], 1)
        self.assertEqual(
            route["entities"][0]["position"]["x"]
            - route["entities"][1]["position"]["x"], 1)

    def test_north_and_east_output_chests_use_real_prototype(self):
        ends = [
            {"kind": "output", "material": "item:one",
             "position": {"x": 10.5, "y": 10.5}, "direction": 0},
            {"kind": "output", "material": "item:two",
             "position": {"x": 20.5, "y": 20.5}, "direction": 4},
        ]
        storage = route_output_storage(
            ends, {(10, 10), (20, 20)},
            self.rows, self.available, first_entity_number=1)
        arms = [x for x in storage["entities"] if x["name"] == "z-short-arm"]
        self.assertEqual([x["direction"] for x in arms], [8, 12])
        self.assertNotIn("a-long-arm",
                         [x["name"] for x in storage["entities"]])
        self.assertNotIn("active-provider",
                         [x["name"] for x in storage["entities"]])

    def test_multi_material_taps_use_valid_rotations_per_side(self):
        recipe = {
            "name": "blend", "crafting_time": 1,
            "ingredients": [{"name": n, "type": "item", "amount": 1}
                            for n in ("ore", "coal")],
            "products": [{"name": n, "type": "item", "amount": 1}
                         for n in ("plate", "ash")],
        }
        machine = {
            "name": "furnace", "size": {"width": 3, "height": 3},
            "crafting_speed": 1, "energy_usage": 1000, "direction": 0,
        }
        layout = plan_layout(recipe, machine, machine_count=1)
        result = route_multi_item_taps(
            layout, recipe, self.rows, self.available, first_entity_number=2)
        belts = {tile(e) for e in result["entities"] if e["name"] == "belt"}
        machine_tiles = layout.placements[0].occupied_tiles
        arms = [e for e in result["entities"] if e["name"] == "z-short-arm"]
        self.assertEqual(len(arms), 4)
        self.assertEqual({e["direction"] for e in arms}, {0, 12})
        prototype = self.rows[-1]
        for arm in arms:
            pos = tile(arm)
            pick = _rotate_vector(
                prototype["inserter_pickup_position"], arm["direction"])
            drop = _rotate_vector(
                prototype["inserter_drop_position"], arm["direction"])
            src = (pos[0] + round(pick[0]), pos[1] + round(pick[1]))
            dst = (pos[0] + round(drop[0]), pos[1] + round(drop[1]))
            self.assertTrue(
                (src in belts and dst in machine_tiles)
                or (src in machine_tiles and dst in belts),
                (pos, src, dst),
            )


if __name__ == "__main__":
    unittest.main()

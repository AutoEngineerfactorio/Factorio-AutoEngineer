"""Item-only route geometry is based on observed transport prototypes."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agent"))
from blueprint_item_router import RoutingUnavailable, route_single_item_block
from blueprint_spatial_layout import plan_layout


def fixture():
    recipe = {"name": "make-plate", "crafting_time": 1,
              "ingredients": [{"name": "ore", "type": "item", "amount": 1}],
              "products": [{"name": "plate", "type": "item", "amount": 1}]}
    machine = {"name": "modded-machine", "size": {"width": 3, "height": 3},
               "crafting_speed": 1, "energy_usage": 1000, "direction": 0}
    infrastructure = [
        {"name": "modded-belt", "type": "transport-belt",
         "placed_by": "modded-belt-item", "belt_speed": 0.125,
         "size": {"width": 1, "height": 1}},
        {"name": "modded-inserter", "type": "inserter",
         "placed_by": "modded-inserter-item",
         "size": {"width": 1, "height": 1},
         "inserter_pickup_position": {"x": 0, "y": -1},
         "inserter_drop_position": {"x": 0, "y": 1}},
    ]
    return recipe, machine, infrastructure


class ItemRouterTests(unittest.TestCase):
    def test_item_lanes_only_use_observed_modded_prototypes(self):
        recipe, machine, infra = fixture()
        layout = plan_layout(recipe, machine, machine_count=3, columns=3, gap=5)
        route = route_single_item_block(
            layout, recipe, infra,
            {"modded-belt-item", "modded-inserter-item"},
            first_entity_number=4)
        self.assertEqual(route.input_lanes, 1)
        self.assertEqual(len(route.endpoints), 2)
        self.assertEqual(route.entities[0]["entity_number"], 4)
        self.assertTrue(all(e["name"] in {"modded-belt", "modded-inserter"}
                            for e in route.entities))
        cells = [(e["position"]["x"], e["position"]["y"]) for e in route.entities]
        self.assertEqual(len(cells), len(set(cells)))

    def test_standard_drop_offset_is_routable(self):
        recipe, machine, infra = fixture()
        infra[1]["inserter_drop_position"]["y"] = 1.2
        layout = plan_layout(recipe, machine, machine_count=1)
        route = route_single_item_block(
            layout, recipe, infra,
            {"modded-belt-item", "modded-inserter-item"},
            first_entity_number=2)
        self.assertTrue(route.entities)

    def test_extended_inserter_does_not_mask_compatible_short_inserter(self):
        recipe, machine, infra = fixture()
        extended = dict(infra[1], name="a-extended-inserter",
                        placed_by="a-extended-item",
                        inserter_pickup_position={"x": 0, "y": -2},
                        inserter_drop_position={"x": 0, "y": 2.2})
        infra.insert(1, extended)
        layout = plan_layout(recipe, machine, machine_count=1)
        route = route_single_item_block(
            layout, recipe, infra,
            {"modded-belt-item", "modded-inserter-item", "a-extended-item"},
            first_entity_number=2)
        self.assertTrue(any(e["name"] == "modded-inserter" for e in route.entities))
        self.assertFalse(any(e["name"] == "a-extended-inserter" for e in route.entities))

    def test_long_reach_inserter_routes_actual_pickup_and_drop_tiles(self):
        recipe, machine, infra = fixture()
        infra[1]["name"] = "long-handed-example"
        infra[1]["inserter_pickup_position"] = {"x": 0, "y": -2}
        infra[1]["inserter_drop_position"] = {"x": 0, "y": 2.2}
        layout = plan_layout(recipe, machine, machine_count=1)
        route = route_single_item_block(
            layout, recipe, infra,
            {"modded-belt-item", "modded-inserter-item"},
            first_entity_number=2)
        arms = [e for e in route.entities if e["name"] == "long-handed-example"]
        belts = [e for e in route.entities if e["name"] == "modded-belt"]
        self.assertEqual(len(arms), 2)
        self.assertEqual(len({e["position"]["y"] for e in belts}), 2)
        self.assertEqual(arms[0]["position"]["y"] - min(e["position"]["y"] for e in belts), 2)
        self.assertEqual(max(e["position"]["y"] for e in belts) - arms[1]["position"]["y"], 2)

    def test_rotated_sideways_inserter_routed(self):
        recipe, machine, infra = fixture()
        infra[1]["inserter_pickup_position"] = {"x": -2, "y": 0}
        infra[1]["inserter_drop_position"] = {"x": 2.2, "y": 0}
        layout = plan_layout(recipe, machine, machine_count=1)
        route = route_single_item_block(layout, recipe, infra,
            {"modded-belt-item", "modded-inserter-item"},
            first_entity_number=2)
        arms = [e for e in route.entities if e["name"] == "modded-inserter"]
        self.assertEqual(len(arms), 2)
        self.assertEqual({e["direction"] for e in arms}, {4})

    def test_diagonal_inserter_picks_from_belt_and_drops_to_machine(self):
        recipe, machine, infra = fixture()
        infra[1]["inserter_pickup_position"] = {"x": -2, "y": -2}
        infra[1]["inserter_drop_position"] = {"x": 2, "y": 2}
        layout = plan_layout(recipe, machine, machine_count=1)
        route = route_single_item_block(layout, recipe, infra,
            {"modded-belt-item", "modded-inserter-item"},
            first_entity_number=2)
        arms = [e for e in route.entities if e["name"] == "modded-inserter"]
        belt_tiles = {(int(e["position"]["x"] - .5),
                       int(e["position"]["y"] - .5)) for e in route.entities
                      if e["name"] == "modded-belt"}
        machine_tiles = layout.placements[0].occupied_tiles
        self.assertEqual(len(arms), 2)
        self.assertEqual({e["direction"] for e in arms}, {0})
        for arm, pickup, drop in ((arms[0], (-2, -2), (2, 2)),
                                  (arms[1], (-2, -2), (2, 2))):
            tile = (int(arm["position"]["x"] - .5),
                    int(arm["position"]["y"] - .5))
            source = (tile[0] + pickup[0], tile[1] + pickup[1])
            dest = (tile[0] + drop[0], tile[1] + drop[1])
            self.assertTrue((source in belt_tiles and dest in machine_tiles)
                            or (source in machine_tiles and dest in belt_tiles))

    def test_same_side_inserter_without_valid_direction_fails(self):
        recipe, machine, infra = fixture()
        infra[1]["inserter_pickup_position"] = {"x": 1, "y": 1}
        infra[1]["inserter_drop_position"] = {"x": 2, "y": 2}
        layout = plan_layout(recipe, machine, machine_count=1)
        with self.assertRaises(RoutingUnavailable):
            route_single_item_block(layout, recipe, infra,
                {"modded-belt-item", "modded-inserter-item"},
                first_entity_number=2)

    def test_configured_diagonal_inserter_exports_actual_vectors(self):
        recipe, machine, infra = fixture()
        infra[1]["allow_custom_vectors"] = True
        layout = plan_layout(recipe, machine, machine_count=1)
        configured = {"name": "modded-inserter",
                      "pickup_position": {"x": -2, "y": -2},
                      "drop_position": {"x": 2, "y": 2}}
        route = route_single_item_block(layout, recipe, infra,
            {"modded-belt-item", "modded-inserter-item"},
            first_entity_number=2, configured_inserter=configured)
        arms = [e for e in route.entities if e["name"] == "modded-inserter"]
        self.assertEqual(len(arms), 2)
        self.assertTrue(all(e["pickup_position"] == [-2, -2]
                            and e["drop_position"] == [2, 2] for e in arms))

    def test_custom_vectors_forbidden_without_prototype_permission(self):
        recipe, machine, infra = fixture()
        layout = plan_layout(recipe, machine, machine_count=1)
        with self.assertRaisesRegex(RoutingUnavailable, "cannot use custom vectors"):
            route_single_item_block(layout, recipe, infra,
                {"modded-belt-item", "modded-inserter-item"},
                first_entity_number=2,
                configured_inserter={"name": "modded-inserter",
                    "pickup_position": {"x": -2, "y": -2},
                    "drop_position": {"x": 2, "y": 2}})

    def test_missing_placement_item_fails_closed(self):
        recipe, machine, infra = fixture()
        layout = plan_layout(recipe, machine, machine_count=1)
        with self.assertRaises(RoutingUnavailable):
            route_single_item_block(layout, recipe, infra, set(),
                                    first_entity_number=2)

    def test_fluid_recipe_fails_closed(self):
        recipe, machine, infra = fixture()
        recipe["ingredients"][0]["type"] = "fluid"
        layout = plan_layout(recipe, machine, machine_count=1)
        with self.assertRaises(RoutingUnavailable):
            route_single_item_block(layout, recipe, infra,
                {"modded-belt-item", "modded-inserter-item"},
                first_entity_number=2)


if __name__ == "__main__":
    unittest.main()

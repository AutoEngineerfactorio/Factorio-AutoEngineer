"""Prototype-driven belt and fluid path emission tests."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agent"))
from blueprint_grid_router import PathUnavailable
from blueprint_route_emitter import emit_routes


class EmitRoutesTests(unittest.TestCase):
    def setUp(self):
        self.prototypes = [
            {"name": "custom-belt", "type": "transport-belt",
             "placed_by": "belt-item", "belt_speed": .125,
             "size": {"width": 1, "height": 1}},
            {"name": "custom-pipe", "type": "pipe", "placed_by": "pipe-item",
             "size": {"width": 1, "height": 1}},
        ]
        self.available = {"belt-item", "pipe-item"}

    def test_emits_disjoint_item_and_fluid_routes(self):
        result = emit_routes([
            ("item:iron", (0, 0), (3, 0)),
            ("fluid:water", (0, 2), (3, 2)),
        ], set(), self.prototypes, self.available)
        self.assertEqual(len(result["entities"]), 8)
        self.assertEqual(result["entities"][0]["name"], "custom-belt")
        self.assertEqual(result["entities"][0]["direction"], 4)
        self.assertEqual(result["entities"][-1]["name"], "custom-pipe")
        self.assertEqual(result["physical_buildability"], "not_verified")

    def test_belts_face_next_tile_at_every_turn(self):
        result = emit_routes([("item:ore", (0, 0), (2, 2))],
                             {(2, 0), (2, 1)}, self.prototypes, self.available)
        entities = result["entities"]
        vectors = {0: (0, -1), 4: (1, 0), 8: (0, 1), 12: (-1, 0)}
        for i, entity in enumerate(entities[:-1]):
            following = entities[i + 1]
            dx = int(following["position"]["x"] - entity["position"]["x"])
            dy = int(following["position"]["y"] - entity["position"]["y"])
            self.assertEqual(vectors[entity["direction"]], (dx, dy))

    def test_missing_pipe_fails_closed(self):
        with self.assertRaises(PathUnavailable):
            emit_routes([("fluid:water", (0, 0), (1, 0))],
                        set(), self.prototypes, {"belt-item"})

    def test_corner_belt_directions_are_cardinal(self):
        result = emit_routes([("item:iron", (0, 0), (2, 2))],
                             {(2, 0), (2, 1)}, self.prototypes, self.available)
        self.assertTrue(all(e["direction"] in (0, 4, 8, 12)
                            for e in result["entities"]))


if __name__ == "__main__":
    unittest.main()

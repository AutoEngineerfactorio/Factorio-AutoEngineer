"""Typed multi-material route matching tests."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agent"))
from blueprint_grid_router import PathUnavailable
from blueprint_material_connector import connect_material_endpoints


class MaterialConnectorTests(unittest.TestCase):
    def setUp(self):
        self.infra = [
            {"name": "custom-belt", "type": "transport-belt",
             "placed_by": "belt-item", "belt_speed": 0.125,
             "size": {"width": 1, "height": 1}},
            {"name": "custom-pipe", "type": "pipe",
             "placed_by": "pipe-item", "size": {"width": 1, "height": 1}},
        ]

    def test_mixed_material_routes_do_not_share_tiles(self):
        result = connect_material_endpoints(
            [{"material": "item:ore", "tile": (0, 0)},
             {"material": "fluid:water", "tile": (0, 2)}],
            [{"material": "item:ore", "tile": (5, 0)},
             {"material": "fluid:water", "tile": (5, 2)}],
            {(3, 2)}, self.infra, {"belt-item", "pipe-item"},
            first_entity_number=5)
        self.assertEqual(result["matched_materials"], ["fluid:water", "item:ore"])
        self.assertEqual(result["status"], "typed_material_routes_geometry_only")
        self.assertFalse(result["connections_verified"])
        a, b = (set(map(tuple, route["tiles"])) for route in result["routes"])
        self.assertFalse(a & b)

    def test_unmatched_byproduct_requires_destination(self):
        with self.assertRaisesRegex(PathUnavailable, "Unmatched"):
            connect_material_endpoints(
                [{"material": "fluid:sludge", "tile": (0, 0)}], [],
                set(), self.infra, {"pipe-item"}, first_entity_number=1)


if __name__ == "__main__":
    unittest.main()

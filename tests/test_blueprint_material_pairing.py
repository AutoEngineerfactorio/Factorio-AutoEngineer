"""Regression checks for optimal pairing and fail-closed endpoint validation."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agent"))
from blueprint_grid_router import PathUnavailable
from blueprint_material_connector import connect_material_endpoints


class ConnectorPairingTests(unittest.TestCase):
    def setUp(self):
        self.infrastructure = [
            {"name": "test-belt", "type": "transport-belt", "placed_by": "belt",
             "belt_speed": .125, "size": {"width": 1, "height": 1}},
            {"name": "test-pipe", "type": "pipe", "placed_by": "pipe",
             "size": {"width": 1, "height": 1}},
        ]

    def test_reversed_order_pairs_nearest_matching_ports(self):
        result = connect_material_endpoints(
            [{"material": "item:iron", "tile": (0, 0)},
             {"material": "item:iron", "tile": (0, 10)}],
            [{"material": "item:iron", "tile": (5, 10)},
             {"material": "item:iron", "tile": (5, 0)}],
            set(), self.infrastructure, {"belt"}, first_entity_number=1)
        ends = {(tuple(r["tiles"][0]), tuple(r["tiles"][-1]))
                for r in result["routes"]}
        self.assertEqual(ends, {((0, 0), (5, 0)), ((0, 10), (5, 10))})

    def test_reused_or_occupied_port_rejected(self):
        producers = [{"material": "item:iron", "tile": (0, 0)}]
        with self.assertRaisesRegex(PathUnavailable, "distinct and vacant"):
            connect_material_endpoints(
                producers, [{"material": "item:iron", "tile": (0, 0)}],
                set(), self.infrastructure, {"belt"}, first_entity_number=1)
        with self.assertRaisesRegex(PathUnavailable, "distinct and vacant"):
            connect_material_endpoints(
                producers, [{"material": "item:iron", "tile": (5, 0)}],
                {(0, 0)}, self.infrastructure, {"belt"}, first_entity_number=1)

    def test_large_matching_refuses_unbounded_optimization(self):
        producers = [{"material": "fluid:water", "tile": (0, i * 2)}
                     for i in range(13)]
        consumers = [{"material": "fluid:water", "tile": (5, i * 2)}
                     for i in range(13)]
        with self.assertRaisesRegex(PathUnavailable, "explicit pairing"):
            connect_material_endpoints(
                producers, consumers, set(), self.infrastructure,
                {"pipe"}, first_entity_number=1)


if __name__ == "__main__":
    unittest.main()

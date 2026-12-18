"""Belt throughput preflight regression tests."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agent"))
from blueprint_capacity_check import check_item_lane_capacity


class CapacityTests(unittest.TestCase):
    def test_observed_base_belt_full_capacity(self):
        result = check_item_lane_capacity(
            [{"material": "item:ore", "items_per_second": 15}],
            {"belt_speed": 0.03125})
        self.assertTrue(result["capacity_feasible"])
        self.assertEqual(result["lanes"][0]["theoretical_capacity_per_second"], 15)
        self.assertEqual(result["actual_game_throughput"], "not_verified")

    def test_over_capacity_fails_preflight(self):
        result = check_item_lane_capacity(
            [{"material": "item:ore", "items_per_second": 20}],
            {"belt_speed": 0.03125})
        self.assertEqual(result["over_capacity"], ["item:ore"])
        self.assertFalse(result["capacity_feasible"])

    def test_unknown_speed_is_rejected(self):
        with self.assertRaises(ValueError):
            check_item_lane_capacity(
                [{"material": "item:ore", "items_per_second": 1}], {})


if __name__ == "__main__":
    unittest.main()

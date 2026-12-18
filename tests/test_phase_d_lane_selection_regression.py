"""Regression for physical factory belt selector integration."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agent"))
from blueprint_capacity_check import select_belt_lane_count


class LaneSelectionTests(unittest.TestCase):
    def test_rate_exceeding_single_lane_requires_multiple(self):
        choice = select_belt_lane_count(
            [{"material": "item:ore", "items_per_second": 38}],
            [{"name": "standard-belt", "belt_speed": 0.03125}])
        self.assertEqual(choice["lanes"][0]["belts"], 3)
        self.assertEqual(choice["lanes"][0]["theoretical_capacity_per_second"], 45)

    def test_prefers_fewer_lanes_then_slower_belt_for_tie(self):
        choice = select_belt_lane_count(
            [{"material": "item:ore", "items_per_second": 18}],
            [{"name": "fast-belt", "belt_speed": 0.0625},
             {"name": "slow-belt", "belt_speed": 0.03125}])
        self.assertEqual(choice["lanes"][0]["belts"], 1)
        self.assertEqual(choice["lanes"][0]["belt_prototype"], "fast-belt")


if __name__ == "__main__":
    unittest.main()

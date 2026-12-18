"""Power pole graph correctness: connected reach differs from live power."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agent"))
from blueprint_power_network import audit_pole_network


class PoleNetworkTests(unittest.TestCase):
    def test_connects_bounded_poles_by_wire_distance(self):
        poles = [{"name": "pole", "position": {"x": x, "y": 0}}
                 for x in (0, 5, 10)]
        result = audit_pole_network(poles, {"pole": {"max_wire_distance": 6}})
        self.assertTrue(result["geometrically_connected"])
        self.assertEqual(len(result["potential_edges"]), 2)
        self.assertEqual(result["generator_connected"], "not_verified")

    def test_separated_power_network_is_detected(self):
        poles = [{"name": "pole", "position": {"x": x, "y": 0}}
                 for x in (0, 10)]
        result = audit_pole_network(poles, {"pole": {"max_wire_distance": 6}})
        self.assertFalse(result["geometrically_connected"])
        self.assertEqual(len(result["components"]), 2)

    def test_missing_observation_fails_closed(self):
        with self.assertRaises(ValueError):
            audit_pole_network(
                [{"name": "unknown", "position": {"x": 0, "y": 0}}], {})


if __name__ == "__main__":
    unittest.main()

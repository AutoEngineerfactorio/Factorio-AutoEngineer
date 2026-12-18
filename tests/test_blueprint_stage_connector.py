"""Regression coverage for bounded two-stage item belt composition."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agent"))
from blueprint_document import decode
from blueprint_stage_connector import connect_two_stages


def fixtures():
    infrastructure = (
        {"name": "mod-belt", "type": "transport-belt",
         "size": {"width": 1, "height": 1}, "placed_by": "belt-item",
         "belt_speed": 0.15},
        {"name": "mod-inserter", "type": "inserter",
         "size": {"width": 1, "height": 1}, "placed_by": "inserter-item",
         "inserter_pickup_position": {"x": 0, "y": -1},
         "inserter_drop_position": {"x": 0, "y": 1}},
    )
    def plan(name, source, output):
        return {"status": "estimated", "machine_count": 1,
                "source_fingerprint": "observed-test-catalog",
                "game_version": "2.1.23",
                "recipe": {"name": name, "category": "crafting",
                           "crafting_time": 1,
                           "ingredients": [{"name": source, "type": "item", "amount": 1}],
                           "products": [{"name": output, "type": "item", "amount": 1}]},
                "machine": {"name": "mod-machine", "size": {"width": 3, "height": 3},
                            "direction": 0, "crafting_speed": 1,
                            "energy_usage": 1000,
                            "crafting_categories": ["crafting"]},
                "target": {"name": output}}
    return plan("make-intermediate", "ore", "intermediate"), plan(
        "make-final", "intermediate", "final"), infrastructure


class StageConnectorTests(unittest.TestCase):
    def test_connects_matching_stages_without_collision(self):
        first, second, infra = fixtures()
        result = connect_two_stages(
            first, second, infra, frozenset({"belt-item", "inserter-item"}))
        self.assertEqual(result["status"], "connected_item_stages_geometry_validated")
        self.assertEqual(result["geometry_preflight"]["status"], "geometry_validated")
        self.assertEqual(decode(result["exchange"]), result["document"])
        self.assertGreater(result["belt_bridge_tiles"], 2)
        self.assertEqual(result["live_buildability"], "not_verified")

    def test_rejects_unmatched_material(self):
        first, second, infra = fixtures()
        second["recipe"]["ingredients"][0]["name"] = "wrong"
        with self.assertRaisesRegex(ValueError, "does not match"):
            connect_two_stages(first, second, infra,
                               frozenset({"belt-item", "inserter-item"}))

    def test_rejects_mismatched_catalog(self):
        first, second, infra = fixtures()
        second["source_fingerprint"] = "other-catalog"
        with self.assertRaisesRegex(ValueError, "fingerprint"):
            connect_two_stages(first, second, infra,
                               frozenset({"belt-item", "inserter-item"}))

    def test_rejects_missing_transport(self):
        first, second, infra = fixtures()
        with self.assertRaises(ValueError):
            connect_two_stages(first, second, infra, frozenset())


if __name__ == "__main__":
    unittest.main()

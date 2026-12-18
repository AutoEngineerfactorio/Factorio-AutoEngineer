"""Connected electric pole clusters and 2.1 copper-wire blueprint regressions."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agent"))
from blueprint_document import decode
from blueprint_encoder import encode_document
from blueprint_pole_bridge import PoleBridgeUnavailable, bridge_pole_clusters


class PoleBridgeTests(unittest.TestCase):
    def setUp(self):
        self.proto = {"name": "small-pole", "type": "electric-pole",
                      "placed_by": "small-pole-item",
                      "max_wire_distance": 8,
                      "supply_area_distance": 3,
                      "size": {"width": 1, "height": 1}}
        self.poles = [
            {"entity_number": 1, "name": "small-pole",
             "position": {"x": .5, "y": .5}},
            {"entity_number": 2, "name": "small-pole",
             "position": {"x": 25.5, "y": .5}},
        ]

    def route(self, *, blocked=()):
        return bridge_pole_clusters(
            self.poles, [self.proto], {"small-pole-item"},
            blocked, first_entity_number=3)

    def test_builds_bridge_poles_and_exportable_copper_tree(self):
        result = self.route()
        self.assertEqual(result["status"], "connected_pole_wire_geometry")
        self.assertGreaterEqual(result["bridge_poles"], 2)
        self.assertEqual(len(result["wires"]), len(self.poles)+
                         result["bridge_poles"]-1)
        all_entities = self.poles+result["entities"]
        by_id = {e["entity_number"]: e["position"] for e in all_entities}
        for a, port_a, b, port_b in result["wires"]:
            self.assertEqual((port_a, port_b), (5, 5))
            pos_a, pos_b = by_id[a], by_id[b]
            self.assertLessEqual(
                ((pos_a["x"]-pos_b["x"])**2
                 +(pos_a["y"]-pos_b["y"])**2)**.5, 8)
        doc = {"blueprint": {"version": 1, "entities": all_entities,
                             "wires": result["wires"]}}
        self.assertEqual(decode(encode_document(doc)), doc)

    def test_obstacles_are_never_occupied(self):
        blocked = {(12, y) for y in range(-4, 5)}
        result = self.route(blocked=blocked)
        new_tiles = {(int(e["position"]["x"]-.5),
                      int(e["position"]["y"]-.5))
                     for e in result["entities"]}
        self.assertFalse(new_tiles.intersection(blocked))

    def test_missing_available_pole_fails_closed(self):
        with self.assertRaisesRegex(PoleBridgeUnavailable, "placeable"):
            bridge_pole_clusters(
                self.poles, [self.proto], set(), set(),
                first_entity_number=3)

    def test_already_connected_needs_no_new_poles(self):
        poles = [self.poles[0],
                 {"entity_number": 2, "name": "small-pole",
                  "position": {"x": 5.5, "y": .5}}]
        result = bridge_pole_clusters(
            poles, [self.proto], {"small-pole-item"},
            set(), first_entity_number=3)
        self.assertEqual(result["bridge_poles"], 0)
        self.assertEqual(result["wires"], [[1, 5, 2, 5]])


if __name__ == "__main__":
    unittest.main()

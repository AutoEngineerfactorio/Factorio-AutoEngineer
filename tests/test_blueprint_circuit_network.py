"""Strict observed-connectors-only Factorio 2.1 circuit wiring tests."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agent"))
from blueprint_circuit_network import CircuitRoutingUnavailable, emit_circuit_links
from blueprint_document import decode
from blueprint_encoder import encode_document


def fixture():
    entities = [
        {"entity_number": 1, "name": "sensor", "position": {"x": .5, "y": .5}},
        {"entity_number": 2, "name": "controller", "position": {"x": 3.5, "y": .5}},
    ]
    prototypes = {
        "sensor": {
            "circuit_wire_max_distance": 9,
            "circuit_connectors": {
                "output": {"red": 1, "green": 2},
            },
        },
        "controller": {
            "circuit_wire_max_distance": 9,
            "circuit_connectors": {
                "input": {"red": 3, "green": 4},
                "output": {"red": 5, "green": 6},
            },
        },
    }
    link = {"source_entity": 1, "target_entity": 2, "wire": "red",
            "source_connector": "output", "target_connector": "input"}
    return entities, prototypes, link


class CircuitNetworkTests(unittest.TestCase):
    def test_red_input_output_wire_roundtrips_native_document(self):
        entities, prototypes, link = fixture()
        out = emit_circuit_links(entities, prototypes, [link])
        self.assertEqual(out["wires"], [[1, 1, 2, 3]])
        self.assertEqual(out["signals"], "not_verified")
        doc = {"blueprint": {"version": 1, "entities": entities,
                             "wires": out["wires"]}}
        self.assertEqual(decode(encode_document(doc)), doc)

    def test_green_input_output_connectors_are_distinct(self):
        entities, prototypes, link = fixture()
        out = emit_circuit_links(
            entities, prototypes, [{**link, "wire": "green"}])
        self.assertEqual(out["wires"], [[1, 2, 2, 4]])

    def test_missing_observations_do_not_fallback_to_guessed_pins(self):
        entities, prototypes, link = fixture()
        prototypes["sensor"].pop("circuit_connectors")
        with self.assertRaisesRegex(CircuitRoutingUnavailable, "connector"):
            emit_circuit_links(entities, prototypes, [link])

    def test_wrong_color_or_role_fails_closed(self):
        entities, prototypes, link = fixture()
        with self.assertRaises(CircuitRoutingUnavailable):
            emit_circuit_links(entities, prototypes, [{**link, "wire": "copper"}])
        with self.assertRaises(CircuitRoutingUnavailable):
            emit_circuit_links(entities, prototypes, [
                {**link, "source_connector": "input"}])

    def test_insufficient_reach_and_duplicate_link_fail(self):
        entities, prototypes, link = fixture()
        prototypes["controller"]["circuit_wire_max_distance"] = 2
        with self.assertRaisesRegex(CircuitRoutingUnavailable, "reach"):
            emit_circuit_links(entities, prototypes, [link])
        prototypes["controller"]["circuit_wire_max_distance"] = 9
        with self.assertRaisesRegex(CircuitRoutingUnavailable, "Duplicate"):
            emit_circuit_links(entities, prototypes, [link, link])

    def test_not_requested_is_distinct_from_verified_live(self):
        entities, prototypes, _ = fixture()
        result = emit_circuit_links(entities, prototypes, [])
        self.assertEqual(result["status"], "not_requested")
        self.assertEqual(result["game_buildability"], "not_verified")


if __name__ == "__main__":
    unittest.main()

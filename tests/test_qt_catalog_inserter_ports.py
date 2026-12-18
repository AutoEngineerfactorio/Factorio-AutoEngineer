"""Verified, signature-bound inserter metadata must fail closed."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agent"))
from qt_catalog_inserter_ports import enrich_inserter_ports


class InserterPortsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.evidence = Path(self.temp.name) / "ports.json"
        self.evidence.write_text(json.dumps({
            "mod_signature": "base=2.1.24;other=1.0",
            "game_version": "2.1.24",
            "inserters": [
                {"name": "long-arm", "pickup": {"x": -2, "y": -2},
                 "drop": {"x": 2, "y": 2.2}, "custom": True}
            ],
        }))
        self.frame = {
            "catalog_status": {"status": "ok", "total_count": 1},
            "capabilities": {"infrastructure": [
                {"name": "long-arm", "type": "inserter", "placed_by": "long-arm"},
                {"name": "stone-furnace", "type": "furnace"},
            ], "recipes": [{"name": "gear"}]},
        }

    def test_exact_identity_merges_observed_vectors(self):
        result = enrich_inserter_ports(
            self.frame, signature="base=2.1.24;other=1.0",
            game_version="2.1.24", evidence=self.evidence)
        row = result["capabilities"]["infrastructure"][0]
        self.assertEqual(row["inserter_pickup_position"], {"x": -2, "y": -2})
        self.assertEqual(row["inserter_drop_position"], {"x": 2, "y": 2.2})
        self.assertTrue(row["allow_custom_vectors"])
        self.assertNotIn("inserter_pickup_position",
                         self.frame["capabilities"]["infrastructure"][0])
        self.assertEqual(result["capabilities"]["recipes"],
                         self.frame["capabilities"]["recipes"])

    def test_different_mod_signature_does_not_merge(self):
        result = enrich_inserter_ports(
            self.frame, signature="base=2.1.24;other=2.0",
            game_version="2.1.24", evidence=self.evidence)
        self.assertIs(result, self.frame)

    def test_other_game_version_does_not_merge(self):
        result = enrich_inserter_ports(
            self.frame, signature="base=2.1.24;other=1.0",
            game_version="2.1.23", evidence=self.evidence)
        self.assertIs(result, self.frame)

    def test_malformed_coordinates_does_not_merge(self):
        doc = json.loads(self.evidence.read_text())
        doc["inserters"][0]["pickup"]["x"] = 99
        self.evidence.write_text(json.dumps(doc))
        result = enrich_inserter_ports(
            self.frame, signature="base=2.1.24;other=1.0",
            game_version="2.1.24", evidence=self.evidence)
        self.assertIs(result, self.frame)


if __name__ == "__main__":
    unittest.main()

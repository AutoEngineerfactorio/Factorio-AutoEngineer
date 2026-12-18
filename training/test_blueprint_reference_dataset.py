"""Regression checks for reference-only blueprint feature extraction."""
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

import training.export_blueprint_reference_dataset as reference
import training.search_blueprint_reference_dataset as lookup


class ReferenceDatasetTests(unittest.TestCase):
    def test_same_source_book_keeps_split(self):
        a = {"source": ".local/community/book.txt", "book_path": [0]}
        b = {"source": ".local/community/book.txt", "book_path": [8, 3]}
        self.assertEqual(reference.family(a), reference.family(b))
        self.assertEqual(reference.split_for(reference.family(a)),
                         reference.split_for(reference.family(b)))

    def test_finite_position(self):
        self.assertEqual(reference.finite_position({"x": 1.5, "y": -2}), (1.5, -2))
        self.assertIsNone(reference.finite_position({"x": float("nan"), "y": 2}))
        self.assertIsNone(reference.finite_position({"x": "1", "y": 0}))

    def test_decoded_structural_features_and_rights(self):
        blueprint = {
            "version": (2 << 48),
            "entities": [
                {"entity_number": 1, "name": "assembling-machine-3",
                 "recipe": "electronic-circuit", "position": {"x": 0, "y": 0},
                 "items": {"speed-module-3": 2},
                 "connections": {"1": {"red": [{"entity_id": 2}]}}},
                {"entity_number": 2, "name": "medium-electric-pole",
                 "position": {"x": 5, "y": 2}}
            ]
        }
        raw = json.dumps(blueprint, sort_keys=True, separators=(",", ":")).encode()
        key = hashlib.sha256(raw).hexdigest()
        with tempfile.TemporaryDirectory() as temp:
            previous = reference.INDEX
            reference.INDEX = Path(temp)
            try:
                (reference.INDEX / (key + ".json")).write_bytes(raw)
                row = reference.summarise({
                    "id": key, "source": "sample/book",
                    "entity_count": 2, "label": "Circuits",
                    "license_status": "review_required",
                    "training_allowed": True,
                })
            finally:
                reference.INDEX = previous
        self.assertEqual(row["status"], "extracted")
        self.assertEqual(row["game_major"], 2)
        self.assertEqual(row["prototypes"]["assembling-machine-3"], 1)
        self.assertEqual(row["recipes"]["electronic-circuit"], 1)
        self.assertEqual(row["modules"]["speed-module-3"], 2)
        self.assertEqual(row["circuit_link_endpoints"], 1)
        self.assertEqual(row["position_bounds"], [0, 0, 5, 2])
        self.assertFalse(row["training_allowed"])
        self.assertFalse(row["outcome_verified"])

    def test_search_index_is_populated(self):
        if not lookup.DEST.is_file():
            self.skipTest("Build feature index first")
        with __import__("sqlite3").connect(lookup.DEST) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM blueprints").fetchone()[0], 78759)
        matches = lookup.search("green circuits", game_major=2, limit=5)
        self.assertTrue(matches)
        self.assertTrue(all(row["game_major"] == 2 for row in matches))


if __name__ == "__main__":
    unittest.main()

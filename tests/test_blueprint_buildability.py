"""Phase D geometry checks distinguish proof from unverified routes."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agent"))
from blueprint_buildability import validate_blueprint_geometry


class BuildabilityGeometryTests(unittest.TestCase):
    def setUp(self):
        self.prototypes = {"pymachine": {"name": "pymachine",
            "size": {"width": 3, "height": 2}}}

    def test_non_overlapping_machines_are_geometry_validated_only(self):
        doc = {"blueprint": {"entities": [
            {"entity_number": 1, "name": "pymachine", "position": {"x": 1.5, "y": 1}},
            {"entity_number": 2, "name": "pymachine", "position": {"x": 5.5, "y": 1}},
        ]}}
        result = validate_blueprint_geometry(doc, self.prototypes)
        self.assertEqual(result["status"], "geometry_validated")
        self.assertEqual(result["occupied_tiles"], 12)
        self.assertEqual(result["live_buildability"], "not_verified")

    def test_overlap_fails(self):
        doc = {"blueprint": {"entities": [
            {"entity_number": 1, "name": "pymachine", "position": {"x": 1.5, "y": 1}},
            {"entity_number": 2, "name": "pymachine", "position": {"x": 3.5, "y": 1}},
        ]}}
        self.assertEqual(validate_blueprint_geometry(doc, self.prototypes)["status"], "invalid")

    def test_missing_prototype_fails_closed(self):
        doc = {"blueprint": {"entities": [
            {"entity_number": 1, "name": "invented", "position": {"x": 1.5, "y": 1}},
        ]}}
        self.assertEqual(validate_blueprint_geometry(doc, self.prototypes)["status"], "invalid")

    def test_missing_footprint_is_unverified_not_collision(self):
        doc = {"blueprint": {"entities": [
            {"entity_number": 1, "name": "pymachine", "position": {"x": 1.5, "y": 1}},
        ]}}
        result = validate_blueprint_geometry(doc, {"pymachine": {"name": "pymachine"}})
        self.assertEqual(result["status"], "unverified_geometry")
        self.assertEqual(result["errors"], [])
        self.assertTrue(result["unverified"])

    def test_duplicate_entity_id_fails(self):
        doc = {"blueprint": {"entities": [
            {"entity_number": 1, "name": "pymachine", "position": {"x": 1.5, "y": 1}},
            {"entity_number": 1, "name": "pymachine", "position": {"x": 6.5, "y": 1}},
        ]}}
        self.assertEqual(validate_blueprint_geometry(doc, self.prototypes)["status"], "invalid")


if __name__ == "__main__":
    unittest.main()

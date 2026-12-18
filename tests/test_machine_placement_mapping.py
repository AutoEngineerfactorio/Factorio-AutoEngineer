"""Runtime placement mapping survives the strict observed-machine boundary."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agent"))
from read_only_planning import validate_machines


class PlacementMappingValidationTests(unittest.TestCase):
    def test_preserves_differently_named_placement_item(self):
        source = {"machines": [{"name": "py-special-assembler",
            "placed_by": "py-special-assembler-item",
            "crafting_categories": ["crafting"],
            "crafting_speed": 1, "energy_usage": 100}]}
        result = validate_machines(source)
        self.assertEqual(result[0]["placed_by"], "py-special-assembler-item")

    def test_invalid_placement_item_fails_closed(self):
        source = {"machines": [{"name": "machine", "placed_by": "",
            "crafting_categories": ["crafting"], "crafting_speed": 1,
            "energy_usage": 100}]}
        with self.assertRaises(ValueError):
            validate_machines(source)

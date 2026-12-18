"""Verify physical routing gaps are explicit for multi-material chains."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agent"))
from physical_routing_requirements import physical_requirements


class RequirementsTests(unittest.TestCase):
    def test_mixed_fluid_item_and_electric_requirements(self):
        stages = [
            {"crafts_per_second": 2, "machine": {"energy_source": "electric"},
             "recipe": {"name": "blend", "ingredients": [
                 {"name": "water", "type": "fluid", "amount": 3},
                 {"name": "ore", "type": "item", "amount": 2}],
                 "products": [{"name": "product", "type": "item", "amount": 1},
                              {"name": "waste", "type": "fluid", "amount": 4}]}},
        ]
        result = physical_requirements(stages, [
            {"type": "pipe", "placed_by": "pipe-item"},
            {"type": "transport-belt", "placed_by": "belt-item"},
        ], {"pipe-item", "belt-item"})
        self.assertEqual(result["missing_observed_infrastructure_types"],
                         ["electric-pole"])
        rates = {(row["material"], row["purpose"]): row["rate_per_second"]
                 for row in result["material_requirements"]}
        self.assertEqual(rates[("fluid:water", "supply")], 6)
        self.assertEqual(rates[("fluid:waste", "storage_or_consumption")], 8)
        self.assertFalse(result["routing_verified"])
        self.assertFalse(result["waste_disposal_verified"])


if __name__ == "__main__":
    unittest.main()

"""Multi-stage rate accounting never infers free disposal or physical transport."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agent"))
from recipe_chain_audit import RecipeChainError
from recipe_chain_rates import audit_stage_rates


class StageRateTests(unittest.TestCase):
    def test_multi_input_fluid_byproduct_balances_per_second(self):
        stages = [
            {"crafts_per_second": 2, "recipe": {
                "name": "extract", "ingredients": [
                    {"name": "ore", "amount": 3, "type": "item"},
                    {"name": "water", "amount": 10, "type": "fluid"}],
                "products": [
                    {"name": "intermediate", "amount": 2, "type": "item"},
                    {"name": "sludge", "amount": 4, "type": "fluid"}]}},
            {"crafts_per_second": 4, "recipe": {
                "name": "finish", "ingredients": [
                    {"name": "intermediate", "amount": 1, "type": "item"}],
                "products": [{"name": "final", "amount": 1, "type": "item"}]}},
        ]
        report = audit_stage_rates(stages)
        ledger = {r["material"]: r for r in report["rate_ledger"]}
        self.assertEqual(ledger["item:intermediate"]["net_per_second"], 0)
        self.assertEqual(ledger["fluid:sludge"]["surplus_requires_destination_per_second"], 8)
        self.assertEqual(ledger["fluid:water"]["external_input_per_second"], 20)
        self.assertEqual(report["physical_routing"], "not_verified")

    def test_invalid_rates_fail_closed(self):
        stage = {"crafts_per_second": float("nan"), "recipe": {
            "name": "a", "ingredients": [],
            "products": [{"name": "b", "type": "item", "amount": 1}]}}
        with self.assertRaises(RecipeChainError):
            audit_stage_rates([stage])


if __name__ == "__main__":
    unittest.main()

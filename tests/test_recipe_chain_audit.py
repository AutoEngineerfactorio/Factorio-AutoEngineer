"""Recipe adjacency and byproduct audit regression tests."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agent"))
from recipe_chain_audit import RecipeChainError, audit_recipe_chain


class RecipeChainAuditTests(unittest.TestCase):
    def test_multi_input_multi_product_and_byproduct(self):
        stages = [
            {"name": "crack", "ingredients": [
                {"name": "oil", "type": "fluid", "amount": 10},
                {"name": "catalyst", "type": "item", "amount": 1}],
             "products": [
                {"name": "gas", "type": "fluid", "amount": 5},
                {"name": "sludge", "type": "fluid", "amount": 2}]},
            {"name": "consume", "ingredients": [
                {"name": "gas", "type": "fluid", "amount": 4}],
             "products": [{"name": "plastic", "type": "item", "amount": 2}]},
        ]
        result = audit_recipe_chain(stages)
        self.assertIn({"producer": 0, "consumer": 1,
                       "material": "fluid:gas"}, result["edges"])
        self.assertIn("fluid:sludge", result["byproduct_candidates"])
        net = {m["material"]: m["net"] for m in result["per_one_craft_each"]}
        self.assertEqual(net["fluid:gas"], 1.0)
        self.assertEqual(result["craft_rate_balance"], "not_computed")

    def test_rejects_probabilistic_outputs(self):
        with self.assertRaises(RecipeChainError):
            audit_recipe_chain([{"name": "chance", "ingredients": [],
                "products": [{"name": "rare", "type": "item", "amount": 1,
                              "probability": 0.5}]}])

    def test_rejects_unobserved_amount(self):
        with self.assertRaises(RecipeChainError):
            audit_recipe_chain([{"name": "bad", "ingredients": [],
                                "products": [{"name": "item"}]}])


if __name__ == "__main__":
    unittest.main()

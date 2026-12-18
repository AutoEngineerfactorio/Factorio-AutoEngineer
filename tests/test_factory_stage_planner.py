"""Regression tests for the multi-stage factory stage planner."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agent"))

from factory_stage_planner import (
    FactoryPlan,
    StagePlanningError,
    plan_factory,
)


def recipe(name, ingredients, products, crafting_time=1.0, categories=None):
    """Return an observed-style recipe row."""
    return {
        "name": name,
        "enabled": True,
        "hidden": False,
        "category": (categories or ["crafting"])[0],
        "categories": categories or ["crafting"],
        "crafting_time": crafting_time,
        "ingredients": [
            {"name": item, "type": kind, "amount": amount}
            for item, kind, amount in ingredients
        ],
        "products": [
            {"name": item, "type": kind, "amount": amount}
            for item, kind, amount in products
        ],
        "unlock_technologies": {},
    }


def machine(name, categories=("crafting",), speed=1.0, usage=100000.0,
            width=3, height=3, placed_by=None):
    """Return an observed-style machine row."""
    return {
        "name": name,
        "placed_by": placed_by if placed_by is not None else name,
        "size": {"width": width, "height": height},
        "crafting_speed": speed,
        "energy_usage": usage,
        "crafting_categories": list(categories),
        "module_slots": 0,
        "fluid_boxes": [],
    }


IRON = recipe("iron-plate", [("iron-ore", "item", 1)],
              [("iron-plate", "item", 1)], categories=["smelting"])
GEAR = recipe("iron-gear-wheel", [("iron-plate", "item", 2)],
              [("iron-gear-wheel", "item", 1)])
COPPER = recipe("copper-plate", [("copper-ore", "item", 1)],
                [("copper-plate", "item", 1)], categories=["smelting"])
WATER = recipe("simple-processing", [("water", "fluid", 100)],
               [("petroleum", "fluid", 50)],
               categories=["chemistry"])
ASM = machine("assembling-machine-1", ("crafting",), speed=1.0, usage=75000.0)
FURNACE = machine("stone-furnace", ("smelting",), speed=1.0, usage=200000.0,
                   width=2, height=2)
CHEM = machine("chemical-plant", ("chemistry",), speed=1.0, usage=210000.0)


class StagePlannerTests(unittest.TestCase):
    """The planner must derive every stage from the observed catalog."""

    def plan(self, **overrides):
        """Build a two-stage factory plan."""
        kwargs = {
            "recipes": [IRON, GEAR, COPPER],
            "machines": [ASM, FURNACE],
            "selected": {"iron-plate": 60.0, "iron-gear-wheel": 30.0},
            "machine_of_recipe": {
                "iron-plate": "stone-furnace",
                "iron-gear-wheel": "assembling-machine-1",
            },
            "source_fingerprint": "poly31x131-v1:1-2",
            "game_version": "2.1.23",
            "target": "iron-gear-wheel",
            "target_type": "item",
            "target_per_minute": 30.0,
        }
        kwargs.update(overrides)
        return plan_factory(**kwargs)

    def test_multi_stage_plan_has_one_stage_per_selected_recipe(self):
        plan = self.plan()
        self.assertEqual(len(plan.stages), 2)
        self.assertIsInstance(plan, FactoryPlan)
        self.assertEqual(plan.machine_count, plan.stages[0].machine_count
                         + plan.stages[1].machine_count)

    def test_machine_count_is_smallest_whole_number_meeting_rate(self):
        plan = self.plan()
        # stone-furnace: speed 1 / time 1 -> 60 crafts/min each.
        iron = plan.stage("iron-plate")
        assert iron is not None
        self.assertEqual(iron.machine_count, 1)
        self.assertAlmostEqual(iron.crafts_per_minute, 60.0)
        gear = plan.stage("iron-gear-wheel")
        assert gear is not None
        self.assertEqual(gear.machine_count, 1)

    def test_machine_count_scales_with_rate(self):
        plan = self.plan(selected={"iron-plate": 150.0, "iron-gear-wheel": 30.0},
                         machine_of_recipe={
                             "iron-plate": "stone-furnace",
                             "iron-gear-wheel": "assembling-machine-1"})
        iron = plan.stage("iron-plate")
        assert iron is not None
        self.assertEqual(iron.machine_count, 3)
        # The stage reports the solver's proven rate, not the rounded-up
        # machine capacity, so the whole factory stays on one balance.
        self.assertAlmostEqual(iron.crafts_per_minute, 150.0)

    def test_flows_use_observed_amounts_and_stage_craft_rate(self):
        plan = self.plan()
        gear = plan.stage("iron-gear-wheel")
        assert gear is not None
        ingredient = gear.ingredients[0]
        self.assertEqual(ingredient.material, "item:iron-plate")
        self.assertEqual(ingredient.amount, 2.0)
        # 30 gears/min need 2 plates each.
        self.assertAlmostEqual(ingredient.per_minute, 60.0)
        product = gear.products[0]
        self.assertEqual(product.material, "item:iron-gear-wheel")
        self.assertAlmostEqual(product.per_minute, 30.0)

    def test_intermediate_is_consumed_and_raw_is_external(self):
        plan = self.plan()
        self.assertNotIn("item:iron-plate", plan.external_inputs)
        self.assertIn("item:iron-ore", plan.external_inputs)
        self.assertEqual(plan.external_inputs, ("item:iron-ore",))

    def test_byproduct_without_consumer_is_reported(self):
        plan = self.plan()
        self.assertEqual(plan.byproducts, ("item:iron-gear-wheel",))

    def test_fluid_material_is_typed(self):
        plan = self.plan(
            recipes=[WATER], machines=[CHEM],
            selected={"simple-processing": 10.0},
            machine_of_recipe={"simple-processing": "chemical-plant"},
            target="petroleum", target_type="fluid", target_per_minute=500.0)
        stage = plan.stage("simple-processing")
        assert stage is not None
        self.assertEqual(stage.ingredients[0].material, "fluid:water")
        self.assertEqual(stage.products[0].material, "fluid:petroleum")

    def test_power_demand_is_summed_over_all_machines(self):
        plan = self.plan()
        expected = sum(
            stage.machine["energy_usage"] * stage.machine_count
            for stage in plan.stages)
        self.assertAlmostEqual(plan.power_watts, expected)

    def test_summary_is_json_safe_and_complete(self):
        plan = self.plan()
        summary = plan.summary()
        self.assertEqual(summary["stage_count"], 2)
        self.assertEqual(summary["source_fingerprint"], "poly31x131-v1:1-2")
        self.assertEqual(summary["game_version"], "2.1.23")
        self.assertEqual(len(summary["stages"]), 2)
        self.assertIn("warnings", summary)

    def test_unknown_recipe_is_refused(self):
        with self.assertRaises(StagePlanningError):
            self.plan(selected={"not-in-catalog": 10.0},
                      machine_of_recipe={"not-in-catalog": "stone-furnace"})

    def test_unknown_machine_is_refused(self):
        with self.assertRaises(StagePlanningError):
            self.plan(machine_of_recipe={
                "iron-plate": "stone-furnace",
                "iron-gear-wheel": "not-a-machine"})

    def test_machine_without_crafting_category_match_is_refused(self):
        with self.assertRaises(StagePlanningError):
            self.plan(machine_of_recipe={
                "iron-plate": "assembling-machine-1",
                "iron-gear-wheel": "assembling-machine-1"})

    def test_machine_without_observed_size_is_refused(self):
        # A machine with no observed footprint cannot be laid out, so the
        # planner must refuse it instead of inventing a size.
        broken = dict(ASM)
        broken.pop("size")
        broken["crafting_categories"] = ["smelting"]
        with self.assertRaises(StagePlanningError):
            self.plan(machines=[broken, FURNACE], selected={
                "iron-plate": 60.0},
                machine_of_recipe={"iron-plate": "assembling-machine-1"})

    def test_non_positive_rate_is_refused(self):
        for bad in (0.0, -1.0, float("nan"), float("inf")):
            with self.subTest(rate=bad):
                with self.assertRaises(StagePlanningError):
                    self.plan(selected={"iron-plate": bad},
                             machine_of_recipe={"iron-plate": "stone-furnace"})

    def test_missing_selected_recipe_is_refused(self):
        with self.assertRaises(StagePlanningError):
            self.plan(selected={})

    def test_missing_machine_mapping_is_refused(self):
        with self.assertRaises(StagePlanningError):
            self.plan(machine_of_recipe={"iron-plate": "stone-furnace"})

    def test_missing_fingerprint_is_refused(self):
        with self.assertRaises(StagePlanningError):
            self.plan(source_fingerprint="")

    def test_bad_target_type_is_refused(self):
        with self.assertRaises(StagePlanningError):
            self.plan(target_type="entity")

    def test_stage_budget_is_enforced(self):
        selected = {f"recipe-{index}": 1.0 for index in range(200)}
        with self.assertRaises(StagePlanningError):
            self.plan(selected=selected,
                      machine_of_recipe={k: "stone-furnace" for k in selected})

    def test_probabilistic_or_typeless_row_is_refused(self):
        broken = dict(IRON)
        broken["ingredients"] = [{"name": "iron-ore", "amount": 1,
                                  "type": "ore"}]
        with self.assertRaises(StagePlanningError):
            self.plan(recipes=[broken], machines=[FURNACE],
                      selected={"iron-plate": 60.0},
                      machine_of_recipe={"iron-plate": "stone-furnace"})

    def test_deterministic_stage_order(self):
        first = self.plan()
        second = self.plan()
        self.assertEqual([s.recipe_name for s in first.stages],
                         [s.recipe_name for s in second.stages])


if __name__ == "__main__":
    unittest.main()

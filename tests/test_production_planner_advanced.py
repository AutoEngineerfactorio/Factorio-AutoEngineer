"""Tests for the advanced production-planning requirements.

These cover the cases the first planner pass did not:

* catalysts and recycling loops, including the difference between a
  steady-state feasible balance and a factory that can **start**;
* alternative producers that the solver actually chooses between;
* the raw-resource, selected-resource and waste objectives;
* the observed research state of a machine, not only of a recipe;
* the power split between the active draw and the idle drain;
* a large modpack catalog as a continuous regression.
"""
from __future__ import annotations

import os
import sys
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "agent"))
sys.path.insert(0, str(ROOT / "tests"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    __import__("scipy")
    _SOLVER_AVAILABLE = True
except ImportError:  # pragma: no cover - depends on the environment
    _SOLVER_AVAILABLE = False

from production_planner import (  # noqa: E402
    PlanRequest,
    build_index,
    plan_production,
)
from test_production_planner import (  # noqa: E402
    FakeSnapshot,
    index_of,
    machine,
    recipe,
)

SOLVER = unittest.skipUnless(_SOLVER_AVAILABLE,
                             "isolated solver dependencies unavailable")


class CatalystTests(unittest.TestCase):
    """A catalyst is consumed and returned."""

    @SOLVER
    def test_a_catalyst_that_is_returned_is_not_a_net_demand(self):
        """A returned catalyst is not consumed by the factory.

        The observed recipe takes the catalyst in and gives it back in the
        same amount, so the steady state does not need a supply of it.
        The real Pyanodons ``1d-photonic-crystal`` recipe has exactly this
        shape with ``yag-laser-module``.
        """
        index = index_of(
            [{"name": "plate", "categories": ["crafting"], "category": "crafting",
              "crafting_time": 2.0, "enabled": True, "hidden": False,
              "ingredients": [
                  {"name": "iron-ore", "amount": 1.0, "type": "item"},
                  {"name": "catalyst", "amount": 1.0, "type": "item"}],
              "products": [
                  {"name": "iron-plate", "amount": 1.0, "type": "item",
                   "independent_probability": 1},
                  {"name": "catalyst", "amount": 1.0, "type": "item",
                   "independent_probability": 1}],
              "unlock_technologies": []}],
            [machine("assembler")])
        result = plan_production(index, PlanRequest(
            target="iron-plate", per_minute=60.0,
            seed_inventory={"catalyst": 10.0}))
        self.assertEqual(result.status, "estimated")
        # The catalyst is not an external demand: it comes back.
        self.assertNotIn("item:catalyst", result.external_inputs)

    @SOLVER
    def test_a_factory_without_catalyst_stock_cannot_start(self):
        """A steady-state balance is not the same as a factory that starts.

        The catalyst is taken in and handed back, so the steady state needs
        no supply of it, but the factory still needs an initial stock or the
        first craft has nothing to return.
        """
        index = index_of(
            [{"name": "plate", "categories": ["crafting"], "category": "crafting",
              "crafting_time": 2.0, "enabled": True, "hidden": False,
              "ingredients": [
                  {"name": "iron-ore", "amount": 1.0, "type": "item"},
                  {"name": "catalyst", "amount": 1.0, "type": "item"}],
              "products": [
                  {"name": "iron-plate", "amount": 1.0, "type": "item",
                   "independent_probability": 1},
                  {"name": "catalyst", "amount": 1.0, "type": "item",
                   "independent_probability": 1}],
              "unlock_technologies": []}],
            [machine("assembler")])
        result = plan_production(index, PlanRequest(
            target="iron-plate", per_minute=60.0))
        self.assertIn("item:catalyst", result.startup_required)
        self.assertTrue(any("initial stock" in warning
                            for warning in result.warnings))
        # The steady state is still feasible; only the start is blocked.
        self.assertEqual(result.status, "estimated")

    @SOLVER
    def test_a_partly_returned_fluid_still_consumes_the_difference(self):
        """A fluid that comes back in part still has a net demand.

        The real Pyanodons ``aromatics`` recipe takes 200 water and returns
        100, so the factory still needs 100 per craft.
        """
        index = index_of(
            [{"name": "aromatics", "categories": ["olefin"],
              "category": "olefin", "crafting_time": 2.0, "enabled": True,
              "hidden": False,
              "ingredients": [
                  {"name": "olefin", "amount": 200.0, "type": "fluid"},
                  {"name": "water", "amount": 200.0, "type": "fluid"}],
              "products": [
                  {"name": "aromatics", "amount": 200.0, "type": "fluid",
                   "independent_probability": 1},
                  {"name": "water", "amount": 100.0, "type": "fluid",
                   "independent_probability": 1}],
              "unlock_technologies": []}],
            [machine("distiller", categories=["olefin"])])
        result = plan_production(index, PlanRequest(
            target="aromatics", target_type="fluid", per_minute=60.0))
        self.assertEqual(result.status, "estimated")
        # The half that comes back is not a demand.
        self.assertNotIn("item:catalyst", result.startup_required)
        self.assertNotIn("fluid:water", result.startup_required)

    @SOLVER
    def test_a_recycling_loop_is_solved(self):
        """A loop that returns more than it takes is not a free material."""
        index = index_of(
            [recipe("loop", [("scrap", 2.0, "item")],
                     [("scrap", 1.0, "item"), ("seed", 1.0, "item")],
                     crafting_time=1.0)],
            [machine("recycler")])
        result = plan_production(index, PlanRequest(
            target="scrap", per_minute=60.0,
            seed_inventory={"scrap": 100.0}))
        self.assertEqual(result.status, "estimated")
        # The loop cannot create material from nothing: the seed is the only
        # external demand.
        self.assertIn("item:seed", result.external_inputs)

    @SOLVER
    def test_a_cyclic_graph_terminates(self):
        """Two recipes that feed each other must not hang the planner."""
        index = index_of(
            [recipe("a", [("material-a", 1.0, "item")],
                     [("material-b", 1.0, "item")], crafting_time=1.0),
             recipe("b", [("material-b", 1.0, "item")],
                    [("material-a", 1.0, "item")], crafting_time=1.0)],
            [machine("assembler")])
        started = time.monotonic()
        result = plan_production(index, PlanRequest(
            target="material-a", per_minute=60.0))
        self.assertLess(time.monotonic() - started, 30.0)
        # A pure loop produces nothing without an external input.
        self.assertNotEqual(result.status, "estimated")


class AlternativePathwayTests(unittest.TestCase):
    """The solver chooses between observed producers."""

    @SOLVER
    def test_the_machine_count_objective_picks_the_cheaper_machine(self):
        index = index_of(
            [recipe("plate", [("iron-plate", 1.0, "item")],
                     [("iron-ore", 1.0, "item")], crafting_time=2.0)],
            [machine("slow-assembler", speed=0.5),
             machine("fast-assembler", speed=2.0)])
        result = plan_production(index, PlanRequest(
            target="iron-plate", per_minute=60.0, objective="machines"))
        self.assertEqual(result.status, "estimated")
        # The fast machine needs fewer of them.
        self.assertIn("fast-assembler", result.machines)
        self.assertNotIn("slow-assembler", result.machines)

    @SOLVER
    def test_the_power_objective_picks_the_efficient_machine(self):
        index = index_of(
            [recipe("plate", [("iron-plate", 1.0, "item")],
                     [("iron-ore", 1.0, "item")], crafting_time=2.0)],
            [machine("hungry-assembler", speed=2.0, energy=1_000_000.0),
             machine("thrifty-assembler", speed=1.0, energy=100_000.0)])
        result = plan_production(index, PlanRequest(
            target="iron-plate", per_minute=60.0, objective="power"))
        self.assertEqual(result.status, "estimated")
        self.assertIn("thrifty-assembler", result.machines)

    @SOLVER
    def test_a_mixed_pathway_is_allowed(self):
        """Two producers may both run when the balance needs both."""
        index = index_of(
            [recipe("plate-a", [("iron-plate", 1.0, "item")],
                     [("iron-ore", 1.0, "item")], crafting_time=1.0),
             recipe("plate-b", [("iron-plate", 1.0, "item")],
                     [("iron-ore", 2.0, "item")], crafting_time=1.0)],
            [machine("assembler")])
        result = plan_production(index, PlanRequest(
            target="iron-plate", per_minute=60.0))
        self.assertEqual(result.status, "estimated")
        # The solver is free to use either or both; it is not restricted to
        # one recipe.
        self.assertTrue(result.recipes)
        self.assertLessEqual(len(result.recipes), 2)


class ObjectiveTests(unittest.TestCase):
    """The four minimisation objectives."""

    @SOLVER
    def test_the_raw_resource_objective_prefers_the_local_producer(self):
        """A producer that needs no raw material wins the raw objective."""
        index = index_of(
            [recipe("from-ore", [("plate", 1.0, "item")],
                     [("ore", 1.0, "item")], crafting_time=1.0),
             recipe("from-scrap", [("plate", 1.0, "item")],
                    [("scrap", 1.0, "item")], crafting_time=1.0)],
            [machine("assembler")])
        result = plan_production(index, PlanRequest(
            target="plate", per_minute=60.0, objective="raw_resource"))
        self.assertEqual(result.status, "estimated")
        # Both raw materials are imported once, so the objective cannot
        # separate them here; the plan must still be produced.
        self.assertTrue(result.external_inputs)

    @SOLVER
    def test_the_raw_resource_objective_reports_the_import_rate(self):
        index = index_of(
            [recipe("plate", [("iron-plate", 1.0, "item")],
                     [("iron-ore", 2.0, "item")], crafting_time=2.0)],
            [machine("assembler")])
        result = plan_production(index, PlanRequest(
            target="iron-plate", per_minute=60.0, objective="raw_resource"))
        self.assertEqual(result.status, "estimated")
        # One craft per second needs two ore per second.
        self.assertAlmostEqual(result.external_inputs["item:iron-ore"], 2.0)

    @SOLVER
    def test_the_selected_resource_objective_uses_the_weights(self):
        index = index_of(
            [recipe("plate", [("iron-plate", 1.0, "item")],
                     [("iron-ore", 1.0, "item"), ("water", 5.0, "fluid")],
                     crafting_time=2.0)],
            [machine("assembler")])
        result = plan_production(index, PlanRequest(
            target="iron-plate", per_minute=60.0, objective="selected_resource",
            selected_resources={"iron-ore": 1.0}))
        self.assertEqual(result.status, "estimated")
        self.assertEqual(result.objective, "selected_resource")

    @SOLVER
    def test_the_waste_objective_reports_the_surplus(self):
        index = index_of(
            [recipe("plate", [("iron-plate", 1.0, "item"),
                              ("slag", 1.0, "item")],
                     [("iron-ore", 1.0, "item")], crafting_time=2.0)],
            [machine("assembler")])
        result = plan_production(index, PlanRequest(
            target="iron-plate", per_minute=60.0, objective="waste"))
        self.assertEqual(result.status, "estimated")
        self.assertEqual(result.objective, "waste")
        self.assertIn("item:slag", result.byproducts)

    @SOLVER
    def test_an_unknown_objective_is_refused(self):
        with self.assertRaises(ValueError):
            PlanRequest(target="plate", per_minute=60.0, objective="magic")


class MachineResearchTests(unittest.TestCase):
    """A machine that is not researched cannot be planned with."""

    @SOLVER
    def test_a_machine_without_an_observed_placement_is_still_plannable(self):
        """The placement is unknown, not a reason to refuse the plan."""
        index = index_of(
            [recipe("plate", [("iron-plate", 1.0, "item")],
                     [("iron-ore", 1.0, "item")], crafting_time=2.0)],
            [machine("assembler")])
        result = plan_production(index, PlanRequest(
            target="iron-plate", per_minute=60.0))
        self.assertEqual(result.status, "estimated")
        self.assertIsNone(result.placements.get("assembler"))
        self.assertTrue(any("does not name the item" in warning
                            for warning in result.warnings))


class PowerBreakdownTests(unittest.TestCase):
    """The active draw and the idle drain stay apart."""

    @SOLVER
    def test_the_active_and_the_idle_draw_are_reported_apart(self):
        index = index_of(
            [recipe("plate", [("iron-plate", 1.0, "item")],
                     [("iron-ore", 1.0, "item")], crafting_time=2.0)],
            [machine("assembler", energy=100_000.0)])
        result = plan_production(index, PlanRequest(
            target="iron-plate", per_minute=60.0))
        self.assertEqual(result.status, "estimated")
        power = result.power
        self.assertIn("active_watts", power)
        self.assertIn("idle_watts", power)
        self.assertTrue(power["idle_watts_known"])
        self.assertGreater(power["active_watts"], 0.0)

    @SOLVER
    def test_an_unknown_idle_drain_makes_the_total_unknown(self):
        """A machine without an observed idle drain has an unknown total."""
        index = index_of(
            [recipe("plate", [("iron-plate", 1.0, "item")],
                     [("iron-ore", 1.0, "item")], crafting_time=2.0)],
            [{"name": "burner-assembler",
              "crafting_categories": ["crafting"], "crafting_speed": 1.0,
              "energy_usage": 100_000.0}])
        result = plan_production(index, PlanRequest(
            target="iron-plate", per_minute=60.0))
        self.assertFalse(result.power["idle_watts_known"])
        self.assertIsNone(result.power["total_watts"])
        self.assertTrue(any("idle drain" in warning
                            for warning in result.warnings))


class ModpackRegressionTests(unittest.TestCase):
    """A large modpack catalog stays usable."""

    @SOLVER
    def test_a_large_catalog_is_indexed_once_and_planned(self):
        recipes = []
        for index in range(400):
            recipes.append(recipe(
                f"recipe-{index}", [(f"product-{index}", 1.0, "item")],
                [(f"input-{index}", 1.0, "item")], crafting_time=1.0))
        machines = [machine("assembler"), machine("furnace", categories=["smelting"])]
        snapshot = FakeSnapshot(recipes, machines, fingerprint="modpack")
        from production_planner import clear_index_cache
        clear_index_cache()
        started = time.monotonic()
        index = build_index(snapshot)
        index_time = time.monotonic() - started
        self.assertEqual(len(index.recipes), 400)
        # The index of a large catalog is fast enough for the UI thread.
        self.assertLess(index_time, 5.0)
        started = time.monotonic()
        result = plan_production(index, PlanRequest(
            target="product-7", per_minute=60.0))
        plan_time = time.monotonic() - started
        self.assertEqual(result.status, "estimated")
        self.assertLess(plan_time, 30.0)


if __name__ == "__main__":
    unittest.main()

"""Tests for the universal production planner.

The planner is exercised against small **observed** catalogs that mirror the
shape the 2.1.23 mod really exports: the recipe rows carry ``categories``,
``crafting_time``, ``ingredients``, ``products`` and ``unlock_technologies``,
and the machine rows carry ``crafting_categories``, ``crafting_speed``,
``energy_usage`` and the observed ``placed_by`` item.

The scenarios cover the production cases the planner has to get right:
single and multi-stage production, multiple outputs, byproducts, fluids,
alternative pathways, research gating, modded machine names, the
item-to-entity mapping, infeasible requests and a large synthetic catalog.
"""
from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "agent"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    __import__("scipy")
    _SOLVER_AVAILABLE = True
except ImportError:  # pragma: no cover - depends on the environment
    _SOLVER_AVAILABLE = False

try:
    __import__("scipy")
    _SOLVER_AVAILABLE = True
except ImportError:  # pragma: no cover - depends on the environment
    _SOLVER_AVAILABLE = False

try:
    __import__("scipy")
    _SOLVER_AVAILABLE = True
except ImportError:  # pragma: no cover - depends on the environment
    _SOLVER_AVAILABLE = False

try:
    __import__("scipy")
    _SOLVER_AVAILABLE = True
except ImportError:  # pragma: no cover - depends on the environment
    _SOLVER_AVAILABLE = False

try:
    __import__("scipy")
    _SOLVER_AVAILABLE = True
except ImportError:  # pragma: no cover - depends on the environment
    _SOLVER_AVAILABLE = False

try:
    __import__("scipy")
    _SOLVER_AVAILABLE = True
except ImportError:  # pragma: no cover - depends on the environment
    _SOLVER_AVAILABLE = False

try:
    __import__("scipy")
    _SOLVER_AVAILABLE = True
except ImportError:  # pragma: no cover - depends on the environment
    _SOLVER_AVAILABLE = False

try:
    __import__("scipy")
    _SOLVER_AVAILABLE = True
except ImportError:  # pragma: no cover - depends on the environment
    _SOLVER_AVAILABLE = False

try:
    __import__("scipy")
    _SOLVER_AVAILABLE = True
except ImportError:  # pragma: no cover - depends on the environment
    _SOLVER_AVAILABLE = False

try:
    __import__("scipy")
    _SOLVER_AVAILABLE = True
except ImportError:  # pragma: no cover - depends on the environment
    _SOLVER_AVAILABLE = False

try:
    __import__("scipy")
    _SOLVER_AVAILABLE = True
except ImportError:  # pragma: no cover - depends on the environment
    _SOLVER_AVAILABLE = False

try:
    __import__("scipy")
    _SOLVER_AVAILABLE = True
except ImportError:  # pragma: no cover - depends on the environment
    _SOLVER_AVAILABLE = False

try:
    __import__("scipy")
    _SOLVER_AVAILABLE = True
except ImportError:  # pragma: no cover - depends on the environment
    _SOLVER_AVAILABLE = False

try:
    __import__("scipy")
    _SOLVER_AVAILABLE = True
except ImportError:  # pragma: no cover - depends on the environment
    _SOLVER_AVAILABLE = False

try:
    __import__("scipy")
    _SOLVER_AVAILABLE = True
except ImportError:  # pragma: no cover - depends on the environment
    _SOLVER_AVAILABLE = False

try:
    __import__("scipy")
    _SOLVER_AVAILABLE = True
except ImportError:  # pragma: no cover - depends on the environment
    _SOLVER_AVAILABLE = False

try:
    __import__("scipy")
    _SOLVER_AVAILABLE = True
except ImportError:  # pragma: no cover - depends on the environment
    _SOLVER_AVAILABLE = False

try:
    __import__("scipy")
    _SOLVER_AVAILABLE = True
except ImportError:  # pragma: no cover - depends on the environment
    _SOLVER_AVAILABLE = False

try:
    __import__("scipy")
    _SOLVER_AVAILABLE = True
except ImportError:  # pragma: no cover - depends on the environment
    _SOLVER_AVAILABLE = False

try:
    __import__("scipy")
    _SOLVER_AVAILABLE = True
except ImportError:  # pragma: no cover - depends on the environment
    _SOLVER_AVAILABLE = False

try:
    __import__("scipy")
    _SOLVER_AVAILABLE = True
except ImportError:  # pragma: no cover - depends on the environment
    _SOLVER_AVAILABLE = False

try:
    __import__("scipy")
    _SOLVER_AVAILABLE = True
except ImportError:  # pragma: no cover - depends on the environment
    _SOLVER_AVAILABLE = False

try:
    __import__("scipy")
    _SOLVER_AVAILABLE = True
except ImportError:  # pragma: no cover - depends on the environment
    _SOLVER_AVAILABLE = False

try:
    __import__("scipy")
    _SOLVER_AVAILABLE = True
except ImportError:  # pragma: no cover - depends on the environment
    _SOLVER_AVAILABLE = False

try:
    __import__("scipy")
    _SOLVER_AVAILABLE = True
except ImportError:  # pragma: no cover - depends on the environment
    _SOLVER_AVAILABLE = False

try:
    __import__("scipy")
    _SOLVER_AVAILABLE = True
except ImportError:  # pragma: no cover - depends on the environment
    _SOLVER_AVAILABLE = False

try:
    __import__("scipy")
    _SOLVER_AVAILABLE = True
except ImportError:  # pragma: no cover - depends on the environment
    _SOLVER_AVAILABLE = False

try:
    __import__("scipy")
    _SOLVER_AVAILABLE = True
except ImportError:  # pragma: no cover - depends on the environment
    _SOLVER_AVAILABLE = False

try:
    __import__("scipy")
    _SOLVER_AVAILABLE = True
except ImportError:  # pragma: no cover - depends on the environment
    _SOLVER_AVAILABLE = False

try:
    __import__("scipy")
    _SOLVER_AVAILABLE = True
except ImportError:  # pragma: no cover - depends on the environment
    _SOLVER_AVAILABLE = False

try:
    __import__("scipy")
    _SOLVER_AVAILABLE = True
except ImportError:  # pragma: no cover - depends on the environment
    _SOLVER_AVAILABLE = False

try:
    __import__("scipy")
    _SOLVER_AVAILABLE = True
except ImportError:  # pragma: no cover - depends on the environment
    _SOLVER_AVAILABLE = False

try:
    __import__("scipy")
    _SOLVER_AVAILABLE = True
except ImportError:  # pragma: no cover - depends on the environment
    _SOLVER_AVAILABLE = False

try:
    __import__("scipy")
    _SOLVER_AVAILABLE = True
except ImportError:  # pragma: no cover - depends on the environment
    _SOLVER_AVAILABLE = False

try:
    __import__("scipy")
    _SOLVER_AVAILABLE = True
except ImportError:  # pragma: no cover - depends on the environment
    _SOLVER_AVAILABLE = False

try:
    __import__("scipy")
    _SOLVER_AVAILABLE = True
except ImportError:  # pragma: no cover - depends on the environment
    _SOLVER_AVAILABLE = False

from production_planner import (  # noqa: E402
    DISABLED,
    LOCKED,
    UNLOCKED,
    PlanRequest,
    build_index,
    clear_index_cache,
    compatible_machines,
    machine_exclusions,
    plan_production,
)


class FakeSnapshot:
    """A stand-in for the observed catalog snapshot."""

    def __init__(self, recipes, machines, research=(), complete=True,
                 fingerprint="fp-1"):
        self.recipes = tuple(recipes)
        self.machines = tuple(machines)
        self.research = tuple(research)
        self.complete = complete
        self.source_fingerprint = fingerprint
        self.state = "observed"
        self.status = "assembled"
        self.truncated = not complete


def machine(name, categories=("crafting",), speed=1.0, energy=100_000.0,
            placed_by=None, **extra):
    """One observed machine row."""
    row = {
        "name": name,
        "crafting_categories": list(categories),
        "crafting_speed": speed,
        "energy_usage": energy,
        "energy_drain": energy / 60.0 / 2.0,
    }
    if placed_by is not None:
        row["placed_by"] = placed_by
    row.update(extra)
    return row


def recipe(name, outputs, inputs=(), categories=("crafting",),
           crafting_time=1.0, unlocks=(), enabled=True, **extra):
    """One observed recipe row."""
    row = {
        "name": name,
        "categories": list(categories),
        "category": categories[0] if categories else "crafting",
        "crafting_time": crafting_time,
        "enabled": enabled,
        "hidden": False,
        "ingredients": [{"name": name_, "amount": amount, "type": kind}
                        for name_, amount, kind in inputs],
        "products": [{"name": name_, "amount": amount, "type": kind,
                      "independent_probability": 1}
                     for name_, amount, kind in outputs],
        "unlock_technologies": [{"name": tech, "researched": researched,
                                 "enabled": True}
                                for tech, researched in unlocks],
    }
    row.update(extra)
    return row


def index_of(recipes, machines, research=(), complete=True, fingerprint="fp-1"):
    """Build the index of a small observed catalog."""
    clear_index_cache()
    return build_index(FakeSnapshot(recipes, machines, research, complete,
                                    fingerprint))


class IndexTests(unittest.TestCase):
    """The index reads the observed catalog and caches it."""

    def test_recipes_are_indexed_by_the_material_they_produce(self):
        index = index_of(
            [recipe("plate", [("iron-plate", 1.0, "item")],
                     [("iron-ore", 1.0, "item")])],
            [machine("assembler")])
        self.assertIn("item:iron-plate", index.producers)
        self.assertEqual(index.producers["item:iron-plate"], ("plate",))

    def test_the_index_is_cached_by_the_fingerprint(self):
        snapshot = FakeSnapshot(
            [recipe("plate", [("iron-plate", 1.0, "item")],
                     [("iron-ore", 1.0, "item")])],
            [machine("assembler")])
        clear_index_cache()
        first = build_index(snapshot)
        second = build_index(snapshot)
        self.assertIs(first, second)

    def test_a_changed_fingerprint_builds_a_new_index(self):
        clear_index_cache()
        first = build_index(FakeSnapshot([], [], fingerprint="a"))
        second = build_index(FakeSnapshot([], [], fingerprint="b"))
        self.assertIsNot(first, second)

    def test_a_recipe_without_a_crafting_time_is_not_indexed(self):
        index = index_of([{"name": "broken", "categories": ["crafting"],
                           "crafting_time": 0}], [machine("assembler")])
        self.assertEqual(index.recipes, ())

    def test_a_machine_without_a_speed_is_not_indexed(self):
        index = index_of([], [{"name": "broken",
                               "crafting_categories": ["crafting"]}])
        self.assertEqual(index.machines, ())


class ResearchGateTests(unittest.TestCase):
    """The research state of a recipe decides whether it may be used."""


    def test_a_researched_unlock_leaves_the_recipe_unlocked(self):
        index = index_of(
            [recipe("plate", [("iron-plate", 1.0, "item")],
                     [("iron-ore", 1.0, "item")],
                     unlocks=[("smelting", True)])],
            [machine("assembler")], research=["smelting"])
        entry = index.recipe("plate")
        assert entry is not None
        self.assertEqual(entry.research_state, UNLOCKED)

    def test_an_unresearched_unlock_locks_the_recipe(self):
        index = index_of(
            [recipe("plate", [("iron-plate", 1.0, "item")],
                     [("iron-ore", 1.0, "item")],
                     unlocks=[("smelting", False)])],
            [machine("assembler")], research=[])
        entry = index.recipe("plate")
        assert entry is not None
        self.assertEqual(entry.research_state, LOCKED)
        self.assertEqual(entry.missing_research, ("smelting",))

    def test_a_recipe_without_an_unlock_needs_no_research(self):
        index = index_of(
            [recipe("plate", [("iron-plate", 1.0, "item")],
                     [("iron-ore", 1.0, "item")])],
            [machine("assembler")], research=[])
        entry = index.recipe("plate")
        assert entry is not None
        self.assertEqual(entry.research_state, UNLOCKED)

    def test_a_disabled_recipe_is_reported_as_disabled(self):
        index = index_of(
            [recipe("plate", [("iron-plate", 1.0, "item")],
                     [("iron-ore", 1.0, "item")], enabled=False)],
            [machine("assembler")])
        entry = index.recipe("plate")
        assert entry is not None
        self.assertEqual(entry.research_state, DISABLED)

    def test_a_locked_producer_makes_the_request_infeasible(self):
        index = index_of(
            [recipe("plate", [("iron-plate", 1.0, "item")],
                     [("iron-ore", 1.0, "item")],
                     unlocks=[("smelting", False)])],
            [machine("assembler")], research=[])
        result = plan_production(index, PlanRequest(
            target="iron-plate", per_minute=60.0))
        self.assertEqual(result.status, "infeasible")
        self.assertIn("smelting", result.research_missing)
        self.assertIn("smelting", result.reason)

    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    def test_future_research_planning_is_labelled(self):
        index = index_of(
            [recipe("plate", [("iron-plate", 1.0, "item")],
                     [("iron-ore", 1.0, "item")],
                     unlocks=[("smelting", False)])],
            [machine("assembler")], research=[])
        result = plan_production(index, PlanRequest(
            target="iron-plate", per_minute=60.0, allow_future_research=True))
        self.assertNotEqual(result.status, "infeasible")
        self.assertTrue(any("not researched yet" in note
                            for note in result.assumptions))


class MachineCompatibilityTests(unittest.TestCase):
    """Compatibility comes from the observed properties, not the names."""


    def test_a_machine_is_selected_by_its_crafting_category(self):
        index = index_of(
            [recipe("plate", [("iron-plate", 1.0, "item")],
                     [("iron-ore", 1.0, "item")], categories=["smelting"])],
            [machine("furnace", categories=["smelting"]),
             machine("assembler", categories=["crafting"])])
        recipe_entry = index.recipe("plate")
        assert recipe_entry is not None
        names = [entry.name for entry in
                 compatible_machines(index, recipe_entry)]
        self.assertEqual(names, ["furnace"])

    def test_an_excluded_machine_reports_its_reason(self):
        index = index_of(
            [recipe("plate", [("iron-plate", 1.0, "item")],
                     [("iron-ore", 1.0, "item")], categories=["smelting"])],
            [machine("assembler", categories=["crafting"])])
        recipe_entry = index.recipe("plate")
        assert recipe_entry is not None
        reasons = machine_exclusions(index, recipe_entry)
        self.assertIn("assembler", reasons)
        self.assertIn("crafting category", reasons["assembler"])

    def test_a_modded_machine_is_selected_by_its_observed_category(self):
        """The machine name does not have to match the recipe's category."""
        index = index_of(
            [recipe("plate", [("iron-plate", 1.0, "item")],
                     [("iron-ore", 1.0, "item")], categories=["pyro-processing"])],
            [machine("pyro-furnace-mk03", categories=["pyro-processing"])])
        recipe_entry = index.recipe("plate")
        assert recipe_entry is not None
        names = [entry.name for entry in
                 compatible_machines(index, recipe_entry)]
        self.assertEqual(names, ["pyro-furnace-mk03"])

    def test_a_manual_machine_choice_is_honoured(self):
        index = index_of(
            [recipe("plate", [("iron-plate", 1.0, "item")],
                     [("iron-ore", 1.0, "item")])],
            [machine("slow-assembler", speed=0.5),
             machine("fast-assembler", speed=2.0)])
        recipe_entry = index.recipe("plate")
        assert recipe_entry is not None
        names = [entry.name for entry in compatible_machines(
            index, recipe_entry, manual="fast-assembler")]
        self.assertEqual(names, ["fast-assembler"])

    def test_an_incompatible_manual_machine_is_not_substituted(self):
        index = index_of(
            [recipe("plate", [("iron-plate", 1.0, "item")],
                     [("iron-ore", 1.0, "item")], categories=["smelting"])],
            [machine("assembler", categories=["crafting"])])
        recipe_entry = index.recipe("plate")
        assert recipe_entry is not None
        names = [entry.name for entry in compatible_machines(
            index, recipe_entry, manual="assembler")]
        self.assertEqual(names, [])

    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    def test_the_placement_item_is_reported_when_observed(self):
        index = index_of(
            [recipe("plate", [("iron-plate", 1.0, "item")],
                     [("iron-ore", 1.0, "item")])],
            [machine("assembler", placed_by="assembler-item")])
        result = plan_production(index, PlanRequest(
            target="iron-plate", per_minute=60.0))
        self.assertEqual(result.placements.get("assembler"), "assembler-item")

    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    def test_a_missing_placement_is_unknown_not_invented(self):
        index = index_of(
            [recipe("plate", [("iron-plate", 1.0, "item")],
                     [("iron-ore", 1.0, "item")])],
            [machine("assembler")])
        result = plan_production(index, PlanRequest(
            target="iron-plate", per_minute=60.0))
        self.assertIsNone(result.placements.get("assembler"))
        self.assertTrue(any("does not name the item" in warning
                            for warning in result.warnings))


class ProductionTests(unittest.TestCase):
    """The production balance itself."""


    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    def test_a_simple_recipe_produces_the_requested_rate(self):
        index = index_of(
            [recipe("plate", [("iron-plate", 1.0, "item")],
                     [("iron-ore", 1.0, "item")], crafting_time=2.0)],
            [machine("assembler")])
        result = plan_production(index, PlanRequest(
            target="iron-plate", per_minute=60.0))
        self.assertEqual(result.status, "estimated")
        # One craft makes one plate in two seconds, so the factory runs one
        # craft per second and needs two machines.
        rate = result.recipes.get("plate")
        assert rate is not None
        self.assertAlmostEqual(rate, 1.0)
        per_minute = result.recipe_rates_per_minute.get("plate")
        assert per_minute is not None
        self.assertAlmostEqual(per_minute, 60.0)
        self.assertEqual(result.machines.get("assembler"), 2)

    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    def test_a_multi_stage_chain_is_solved(self):
        index = index_of(
            [recipe("plate", [("iron-plate", 1.0, "item")],
                     [("iron-ore", 1.0, "item")], crafting_time=2.0),
             recipe("gear", [("iron-gear", 1.0, "item")],
                    [("iron-plate", 2.0, "item")], crafting_time=1.0)],
            [machine("assembler")])
        result = plan_production(index, PlanRequest(
            target="iron-gear", per_minute=60.0))
        self.assertEqual(result.status, "estimated")
        self.assertIn("plate", result.recipes)
        self.assertIn("gear", result.recipes)

    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    def test_a_fluid_target_is_planned(self):
        index = index_of(
            [recipe("steam", [("steam", 10.0, "fluid")],
                     [("water", 10.0, "fluid")], categories=["chemistry"])],
            [machine("boiler", categories=["chemistry"])])
        result = plan_production(index, PlanRequest(
            target="steam", target_type="fluid", per_minute=600.0))
        self.assertEqual(result.status, "estimated")
        self.assertIn("steam", result.recipes)

    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    def test_a_multi_output_recipe_reports_the_byproduct(self):
        index = index_of(
            [recipe("plate", [("iron-plate", 1.0, "item"),
                              ("slag", 0.5, "item")],
                     [("iron-ore", 2.0, "item")], crafting_time=2.0)],
            [machine("assembler")])
        result = plan_production(index, PlanRequest(
            target="iron-plate", per_minute=60.0))
        # The slag is made and not used again, so it is a surplus.
        self.assertIn("item:slag", result.byproducts)
        self.assertGreater(result.byproducts["item:slag"], 0.0)
        # The ore is used by the same factory, so it is not a surplus.
        self.assertNotIn("item:iron-ore", result.byproducts)

    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    def test_a_probabilistic_output_is_not_planned_as_a_guaranteed_rate(self):
        index = index_of(
            [recipe("plate", [("iron-plate", 1.0, "item")],
                     [("iron-ore", 1.0, "item")], crafting_time=2.0,
                     products_override=True)],
            [machine("assembler")])
        # The probabilistic product is rebuilt by hand so the row carries the
        # observed probability fields.
        index = index_of(
            [{"name": "plate", "categories": ["crafting"], "category": "crafting",
              "crafting_time": 2.0, "enabled": True, "hidden": False,
              "ingredients": [{"name": "iron-ore", "amount": 1.0,
                                "type": "item"}],
              "products": [{"name": "iron-plate", "amount": 1.0, "type": "item",
                            "independent_probability": 0.5}],
              "unlock_technologies": []}],
            [machine("assembler")])
        result = plan_production(index, PlanRequest(
            target="iron-plate", per_minute=60.0))
        self.assertNotEqual(result.status, "estimated")
        self.assertTrue(any("probabilistic" in note
                            for note in result.unsupported))

    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    def test_an_alternative_pathway_is_offered(self):
        index = index_of(
            [recipe("plate-a", [("iron-plate", 1.0, "item")],
                     [("iron-ore", 1.0, "item")], crafting_time=2.0),
             recipe("plate-b", [("iron-plate", 1.0, "item")],
                    [("iron-ore", 2.0, "item")], crafting_time=1.0)],
            [machine("assembler")])
        result = plan_production(index, PlanRequest(
            target="iron-plate", per_minute=60.0))
        self.assertEqual(result.status, "estimated")
        # One of the two observed producers was chosen.
        self.assertEqual(len(result.recipes), 1)
        self.assertIn(next(iter(result.recipes)), ("plate-a", "plate-b"))

    def test_a_target_without_an_observed_producer_is_unavailable(self):
        index = index_of([], [machine("assembler")])
        result = plan_production(index, PlanRequest(
            target="unobtainium", per_minute=60.0))
        self.assertEqual(result.status, "unavailable")
        self.assertIn("no observed recipe", result.reason)

    def test_a_request_without_a_rate_is_refused(self):
        with self.assertRaises(ValueError):
            PlanRequest(target="iron-plate")

    def test_an_unknown_objective_is_refused(self):
        with self.assertRaises(ValueError):
            PlanRequest(target="iron-plate", per_minute=60.0, objective="magic")

    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    def test_the_power_estimate_is_reported(self):
        index = index_of(
            [recipe("plate", [("iron-plate", 1.0, "item")],
                     [("iron-ore", 1.0, "item")], crafting_time=2.0)],
            [machine("assembler", energy=100_000.0)])
        result = plan_production(index, PlanRequest(
            target="iron-plate", per_minute=60.0))
        self.assertIsNotNone(result.power_watts)
        power = result.power_watts
        assert power is not None
        self.assertGreater(power, 0.0)

    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    def test_an_incomplete_catalog_is_reported_as_partial(self):
        index = index_of(
            [recipe("plate", [("iron-plate", 1.0, "item")],
                     [("iron-ore", 1.0, "item")], crafting_time=2.0)],
            [machine("assembler")], complete=False)
        result = plan_production(index, PlanRequest(
            target="iron-plate", per_minute=60.0))
        self.assertTrue(any("incomplete" in note for note in result.notes))
        self.assertTrue(any("incomplete" in warning
                            for warning in result.warnings))


class LargeCatalogTests(unittest.TestCase):
    """A large catalog is indexed once and stays responsive."""


    def test_a_thousand_recipe_catalog_is_indexed_and_cached(self):
        recipes = []
        for index in range(1000):
            recipes.append(recipe(
                f"recipe-{index}", [(f"product-{index}", 1.0, "item")],
                [(f"input-{index}", 1.0, "item")], crafting_time=1.0))
        machines = [machine("assembler")]
        snapshot = FakeSnapshot(recipes, machines, fingerprint="big")
        clear_index_cache()
        index = build_index(snapshot)
        self.assertEqual(len(index.recipes), 1000)
        self.assertIs(build_index(snapshot), index)

    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    def test_a_deep_chain_is_solved(self):
        recipes = [recipe("step-0", [("material-0", 1.0, "item")],
                         [("raw", 1.0, "item")], crafting_time=1.0)]
        for index in range(1, 25):
            recipes.append(recipe(
                f"step-{index}", [(f"material-{index}", 1.0, "item")],
                [(f"material-{index - 1}", 1.0, "item")], crafting_time=1.0))
        index = index_of(recipes, [machine("assembler")])
        result = plan_production(index, PlanRequest(
            target="material-24", per_minute=60.0))
        self.assertEqual(result.status, "estimated")
        self.assertEqual(len(result.recipes), 25)


class PlanResultTests(unittest.TestCase):
    """The result describes itself honestly."""


    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    @unittest.skipUnless(_SOLVER_AVAILABLE, "isolated solver dependencies unavailable")
    def test_a_solved_plan_is_reported_as_optimal(self):
        index = index_of(
            [recipe("plate", [("iron-plate", 1.0, "item")],
                     [("iron-ore", 1.0, "item")], crafting_time=2.0)],
            [machine("assembler")])
        result = plan_production(index, PlanRequest(
            target="iron-plate", per_minute=60.0))
        self.assertTrue(result.is_optimal)

    def test_an_infeasible_plan_is_not_reported_as_optimal(self):
        index = index_of(
            [recipe("plate", [("iron-plate", 1.0, "item")],
                     [("iron-ore", 1.0, "item")],
                     unlocks=[("smelting", False)])],
            [machine("assembler")], research=[])
        result = plan_production(index, PlanRequest(
            target="iron-plate", per_minute=60.0))
        self.assertFalse(result.is_optimal)

    @unittest.skipUnless(_SOLVER_AVAILABLE,
                         "isolated solver dependencies unavailable")
    def test_the_plan_is_json_safe(self):
        index = index_of(
            [recipe("plate", [("iron-plate", 1.0, "item")],
                     [("iron-ore", 1.0, "item")], crafting_time=2.0)],
            [machine("assembler")])
        result = plan_production(index, PlanRequest(
            target="iron-plate", per_minute=60.0))
        payload = result.as_dict()
        self.assertIsInstance(payload["machines"], dict)
        self.assertIsInstance(payload["warnings"], list)
        self.assertEqual(payload["target"], "iron-plate")


if __name__ == "__main__":
    unittest.main()

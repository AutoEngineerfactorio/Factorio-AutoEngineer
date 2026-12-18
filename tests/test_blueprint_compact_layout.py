"""Regression guard for compact, shared-lane single-recipe blueprints."""
from __future__ import annotations

import sys
import unittest
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agent"))

from blueprint_design_engine import generate_draft
from blueprint_spatial_layout import plan_layout


def fixture():
    recipe = {"name": "iron-plate", "crafting_time": 48, "category": "smelting",
              "categories": ["smelting"],
              "ingredients": [{"name": "iron-ore", "type": "item", "amount": 20}],
              "products": [{"name": "iron-plate", "type": "item", "amount": 15}]}
    machine = {"name": "stone-furnace", "crafting_speed": 1,
               "crafting_categories": ["smelting"],
               "energy_usage": 90000, "size": {"width": 2, "height": 2},
               "direction": 0}
    infrastructure = (
        {"name": "transport-belt", "type": "transport-belt",
         "placed_by": "transport-belt", "belt_speed": 0.03125,
         "size": {"width": 1, "height": 1}},
        {"name": "burner-inserter", "type": "inserter",
         "placed_by": "burner-inserter", "size": {"width": 1, "height": 1},
         "inserter_pickup_position": {"x": 0, "y": -1},
         "inserter_drop_position": {"x": 0, "y": 1.2}},
    )
    return recipe, machine, infrastructure


class CompactBlueprintTests(unittest.TestCase):
    def test_separate_horizontal_and_vertical_spacing(self):
        recipe, machine, _ = fixture()
        layout = plan_layout(recipe, machine, machine_count=4, columns=2,
                             column_gap=1, row_gap=5)
        self.assertEqual([p.position for p in layout.placements],
                         [{"x": 0, "y": 0}, {"x": 3, "y": 0},
                          {"x": 0, "y": 7}, {"x": 3, "y": 7}])

    def test_compact_straight_row_has_short_shared_belts(self):
        recipe, machine, infrastructure = fixture()
        plan = {"recipe": recipe, "machine": machine, "machine_count": 4,
                "status": "estimated", "game_version": "2.1.24",
                "source_fingerprint": "compact-iron-plate-test",
                "target": {"name": "iron-plate", "type": "item",
                           "per_minute": 60}}
        result = generate_draft(plan, columns=4, infrastructure=infrastructure,
                                available_items=frozenset(
                                    {"transport-belt", "burner-inserter"}))
        counts = Counter(e["name"] for e in result["document"]["blueprint"]["entities"])
        self.assertEqual(counts["stone-furnace"], 4)
        self.assertEqual(counts["burner-inserter"], 8)
        self.assertEqual(counts["transport-belt"], 22)
        self.assertEqual(result["geometry_preflight"]["status"], "geometry_validated")
        self.assertEqual(result["routing_preflight"]["status"],
                         "item_lanes_geometry_validated")
        x = [e["position"]["x"] for e in result["document"]["blueprint"]["entities"]
             if e["name"] == "stone-furnace"]
        self.assertEqual(x, [1, 4, 7, 10])

    def test_user_clearance_changes_observed_machine_grid(self):
        recipe, machine, _ = fixture()
        plan = {"recipe": recipe, "machine": machine, "machine_count": 4,
                "status": "estimated", "game_version": "2.1.24",
                "source_fingerprint": "clearance-test",
                "target": {"name": "iron-plate", "per_minute": 60}}
        compact = generate_draft(plan, columns=2, spacing=8)
        roomy = generate_draft(plan, columns=2, spacing=12)
        def positions(result):
            return [(e["position"]["x"], e["position"]["y"])
                    for e in result["document"]["blueprint"]["entities"]
                    if e["name"] == "stone-furnace"]
        short, wide = positions(compact), positions(roomy)
        self.assertGreater(wide[1][0], short[1][0])
        self.assertGreater(wide[2][1], short[2][1])
        self.assertEqual(roomy["geometry_preflight"]["status"],
                         "geometry_validated")

    def test_invalid_custom_clearance_rejected(self):
        recipe, machine, _ = fixture()
        with self.assertRaisesRegex(ValueError, "Column gap"):
            plan_layout(recipe, machine, machine_count=1, column_gap=-1)
        with self.assertRaisesRegex(ValueError, "Row gap"):
            plan_layout(recipe, machine, machine_count=1, row_gap=17)


if __name__ == "__main__":
    unittest.main()

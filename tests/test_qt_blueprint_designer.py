"""Observed recipe to generated exchange string, end-to-end in Qt."""
from __future__ import annotations

import os
import sys
import unittest
from importlib import import_module
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agent"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
try:
    QApplication = import_module("PySide6.QtWidgets").QApplication
    from blueprint_document import decode
    from qt_blueprint_designer import BlueprintDesigner
    from qt_catalog import catalog_snapshot
    ENABLED = True
except ImportError:
    ENABLED = False


def frame():
    return catalog_snapshot({
        "catalog_status": {"status": "assembled", "total_count": 2, "total_pages": 1},
        "capabilities": {
            "source_fingerprint": "observed-fp",
            "game_version": "2.1.23",
            "recipes": [{"name": "iron-gear-wheel", "enabled": True,
                         "category": "crafting", "categories": ["crafting"],
                         "crafting_time": 0.5,
                         "ingredients": [{"name": "iron-plate", "type": "item", "amount": 2}],
                         "products": [{"name": "iron-gear-wheel", "type": "item",
                                      "amount": 1, "deterministic": True}]},
                        {"name": "assembling-machine-2", "enabled": True,
                         "hidden": False, "category": "crafting",
                         "crafting_time": 1,
                         "ingredients": [{"name": "iron-plate", "type": "item", "amount": 3}],
                         "products": [{"name": "assembling-machine-2", "type": "item",
                                      "amount": 1, "deterministic": True}]}],
            "machines": [{"name": "assembling-machine-2",
                          "placed_by": "assembling-machine-2",
                          "crafting_categories": ["crafting"],
                          "crafting_speed": 0.75, "energy_usage": 150000}],
            "research": ["automation"],
        },
    })


@unittest.skipUnless(ENABLED, "PySide6 unavailable")
class BlueprintDesignerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.widget = BlueprintDesigner()
        self.widget.set_snapshot(frame())

    def tearDown(self):
        self.widget.close()

    def test_user_target_creates_real_exportable_layout(self):
        received = []
        self.widget.generated.connect(received.append)
        self.widget.search.setText("iron-gear")
        self.assertEqual(self.widget.recipe.count(), 1)
        result = self.widget.generate()
        assert result is not None
        self.assertEqual(len(received), 1)
        entities = decode(result["exchange"])["blueprint"]["entities"]
        self.assertEqual(len(entities), 2)
        self.assertTrue(all(x["name"] == "assembling-machine-2" for x in entities))
        self.assertIn("physical construction and throughput not tested", self.widget.status.text())

    def test_candidate_comparison_preserves_user_blueprint(self):
        self.assertFalse(self.widget.compare_button.isEnabled())
        generated = self.widget.generate()
        self.assertIsNotNone(generated)
        self.assertTrue(self.widget.compare_button.isEnabled())
        before = self.widget.last_generated
        self.widget.spacing.setValue(12)
        report = self.widget.compare_layout_alternatives()
        self.assertIsNotNone(report)
        assert report is not None
        self.assertIs(self.widget.last_generated, before)
        self.assertFalse(report["selection_applied"])
        self.assertEqual(report["selected_spacing"], 12)
        self.assertIn("LAYOUT ALTERNATIVES", self.widget.preview.toPlainText())
        self.assertIn("original blueprint preserved", self.widget.status.text())
        self.widget.set_snapshot(frame())
        self.assertFalse(self.widget.compare_button.isEnabled())

    def test_ui_exports_selected_custom_diagonal_inserter(self):
        from dataclasses import replace
        snapshot = frame()
        machines = tuple({**dict(row), "size": {"width": 3, "height": 3},
                          "direction": 0} for row in snapshot.machines)
        recipes = list(snapshot.recipes)
        for item in ("transport-belt", "long-handed-inserter"):
            recipes.append({"name": item, "enabled": True, "hidden": False,
                            "products": [{"name": item, "type": "item"}]})
        infrastructure = (
            {"name": "transport-belt", "type": "transport-belt",
             "size": {"width": 1, "height": 1},
             "placed_by": "transport-belt", "belt_speed": .03125},
            {"name": "long-handed-inserter", "type": "inserter",
             "size": {"width": 1, "height": 1},
             "placed_by": "long-handed-inserter",
             "allow_custom_vectors": True,
             "inserter_pickup_position": {"x": 0, "y": -2},
             "inserter_drop_position": {"x": 0, "y": 2.2}},
        )
        self.widget.set_snapshot(replace(snapshot, machines=machines,
                                         recipes=tuple(recipes), total_count=len(recipes),
                                         infrastructure=infrastructure))
        self.widget.search.setText("iron-gear")
        self.assertEqual(self.widget.inserter_choice.count(), 2)
        self.widget.inserter_choice.setCurrentIndex(1)
        for axis, value in (("pickup_x", -2), ("pickup_y", -2),
                            ("drop_x", 2), ("drop_y", 2)):
            self.widget.inserter_vector_inputs[axis].setValue(value)
        result = self.widget.generate()
        self.assertIsNotNone(result, self.widget.status.text())
        assert result is not None
        self.assertEqual(result["routing_preflight"]["status"],
                         "item_lanes_geometry_validated")
        self.assertIn("item-belt/inserter layout geometry passed",
                      self.widget.status.text())
        self.assertNotIn("Routing NOT verified", self.widget.status.text())
        self.assertIn("Physical buildability: not tested",
                      self.widget.preview.toPlainText())
        entities = decode(result["exchange"])["blueprint"]["entities"]
        arms = [row for row in entities if row["name"] == "long-handed-inserter"]
        self.assertTrue(arms)
        self.assertTrue(all(row["pickup_position"] == [-2, -2]
                            and row["drop_position"] == [2, 2] for row in arms))

    def test_received_plan_preserves_selected_byproduct_and_rate(self):
        from dataclasses import replace
        base = frame()
        recipes = [dict(row) for row in base.recipes]
        recipes[0]["products"] = list(recipes[0]["products"]) + [
            {"name": "scrap", "type": "item", "amount": 1, "deterministic": True}]
        self.widget.set_snapshot(replace(base, recipes=tuple(recipes)))
        plan = {"recipe": {"name": "iron-gear-wheel"},
                "machine": {"name": "assembling-machine-2"},
                "target": {"type": "item", "name": "scrap", "per_minute": 37.5},
                "status": "estimated", "partial_catalog": False,
                "source_fingerprint": base.source_fingerprint,
                "game_version": base.game_version}
        self.assertTrue(self.widget.load_plan(plan))
        self.assertEqual(self.widget.target.currentData(), ("item", "scrap"))
        self.assertAlmostEqual(self.widget.rate.value(), 37.5)
        self.assertFalse(self.widget.load_plan({
            **plan, "target": {"type": "item", "name": "unknown", "per_minute": 37.5}}))
        self.assertIn("selected output", self.widget.status.text())

    def test_locked_machine_cannot_generate_blueprint(self):
        from dataclasses import replace
        snapshot = frame()
        rows = tuple(dict(r) for r in snapshot.recipes)
        rows[1]["enabled"] = False
        self.widget.set_snapshot(replace(snapshot, recipes=rows))
        self.widget.search.setText("iron-gear")
        self.assertFalse(self.widget.generate_button.isEnabled())
        self.assertIsNone(self.widget.generate())

    def test_locked_recipe_does_not_appear_in_creator(self):
        from dataclasses import replace
        snapshot = frame()
        rows = tuple(dict(r) for r in snapshot.recipes)
        rows[0]["enabled"] = False
        self.widget.set_snapshot(replace(snapshot, recipes=rows))
        self.widget.search.setText("iron-gear")
        self.assertEqual(self.widget.recipe.count(), 0)

    def test_rejects_plan_from_other_catalog_generation(self):
        self.widget.search.setText("iron-gear")
        plan = {"source_fingerprint": "different", "game_version": "2.1.23",
                "status": "estimated", "recipe": {"name": "iron-gear-wheel"},
                "machine": {"name": "assembling-machine-2"}}
        self.widget.load_plan(plan)
        self.assertFalse(self.widget.generate_button.isEnabled())
        self.assertIn("Plan rejected", self.widget.status.text())

    def test_stage_queue_generator_requires_two_stages(self):
        self.widget.search.setText("iron-gear")
        self.widget.add_stage_button.click()
        with self.assertRaisesRegex(ValueError, "Exactly two"):
            self.widget.generate_stage_queue()
        self.widget.build_stages_button.click()
        self.assertIn("Cannot generate stage queue", self.widget.status.text())

    def test_stage_queue_inspects_and_clears(self):
        self.widget.search.setText("iron-gear")
        self.widget.add_stage_button.click()
        self.assertEqual(len(self.widget.stage_queue), 1)
        report = self.widget.inspect_stage_queue()
        self.assertEqual(len(report["recipes"]), 1)
        self.widget.clear_stages_button.click()
        self.assertEqual(self.widget.stage_queue, [])

    def test_recipe_inspector_shows_observed_parts(self):
        self.widget.search.setText("iron-gear")
        report = self.widget.inspect_selected_recipe()
        assert report is not None
        self.assertIn("item:iron-plate", self.widget.preview.toPlainText())
        self.assertIn("item:iron-gear-wheel", self.widget.preview.toPlainText())

    def test_connected_stage_rejects_stale_catalog(self):
        upstream = {"source_fingerprint": "different", "game_version": "2.1.23"}
        downstream = {"source_fingerprint": "different", "game_version": "2.1.23"}
        with self.assertRaisesRegex(ValueError, "stale"):
            self.widget.generate_connected_stages(upstream, downstream)

    def test_unobserved_recipe_is_not_available(self):
        self.widget.search.setText("no-such-custom-machine")
        self.assertFalse(self.widget.generate_button.isEnabled())
        self.assertIsNone(self.widget.generate())


if __name__ == "__main__":
    unittest.main()

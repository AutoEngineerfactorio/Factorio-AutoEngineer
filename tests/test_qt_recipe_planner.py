"""Observed recipe production planner UI regressions."""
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
    from qt_catalog import catalog_snapshot
    from qt_recipe_planner import RecipePlannerWidget, compatible_machines
    ENABLED = True
except ImportError:
    ENABLED = False


def snapshot():
    return catalog_snapshot({
        "catalog_status": {"status": "assembled", "total_count": 1, "page": 1, "total_pages": 1},
        "capabilities": {
            "recipes": [{
                "name": "iron-gear-wheel", "enabled": True, "hidden": False,
                "category": "crafting", "categories": ["crafting"],
                "crafting_time": 0.5,
                "ingredients": [{"name": "iron-plate", "type": "item", "amount": 2}],
                "products": [{"name": "iron-gear-wheel", "type": "item", "amount": 1,
                              "deterministic": True},
                             {"name": "assembling-machine-2", "type": "item", "amount": 1,
                              "deterministic": True}],
            }],
            "machines": [{"name": "assembling-machine-2",
                          "placed_by": "assembling-machine-2",
                          "crafting_categories": ["crafting"],
                          "crafting_speed": 0.75, "energy_usage": 150000}],
            "research": [],
            "source_fingerprint": "observed-fixture",
            "game_version": "2.1.23",
        },
    })


@unittest.skipUnless(ENABLED, "PySide6 unavailable")
class RecipePlannerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.widget = RecipePlannerWidget()
        self.widget.set_snapshot(snapshot())

    def tearDown(self):
        self.widget.close()
        self.widget.deleteLater()

    def test_recipe_menu_is_balanced_scrollable_and_blueprint_action_visible(self):
        widget = self.widget
        widget.resize(1260, 760)
        widget.show()
        self.app.processEvents()
        self.assertFalse(widget.catalog.machine_table.isVisible())
        self.assertEqual(widget.main_splitter.count(), 2)
        self.assertFalse(widget.main_splitter.childrenCollapsible())
        self.assertGreaterEqual(widget.main_splitter.sizes()[1], 400)
        self.assertLessEqual(widget.limitations_scroll.maximumHeight(), 140)
        self.assertTrue(widget.create_blueprint_button.isVisible())
        self.assertGreater(widget.flow.viewport().height(), 35)

    def test_genuinely_incomplete_catalog_disables_send_without_crash(self):
        from dataclasses import replace

        incomplete = replace(snapshot(), total_count=9, status="partial",
                             state="stale", truncated=True)
        self.widget.set_snapshot(incomplete)
        self.widget.catalog.recipe_table.selectRow(0)
        self.assertIsNone(self.widget.calculate())
        self.assertIsNone(self.widget.last_plan)
        self.assertFalse(self.widget.create_blueprint_button.isEnabled())

    def test_only_observed_compatible_machines_are_used(self):
        self.assertEqual(len(compatible_machines(
            {"category": "crafting"},
            tuple(snapshot().machines))), 1)
        self.assertEqual(compatible_machines(
            {"category": "chemistry"}, tuple(snapshot().machines)), [])

    def test_rate_calculation_uses_observed_recipe_and_machine(self):
        self.widget.catalog.recipe_table.selectRow(0)
        result = self.widget.calculate()
        assert result is not None
        self.assertEqual(result["machine_count"], 1)
        self.assertEqual(result["machine"]["name"], "assembling-machine-2")
        self.assertEqual(result["recipe"]["name"], "iron-gear-wheel")
        self.assertTrue(self.widget.create_blueprint_button.isEnabled())
        self.assertIn("Power", self.widget.summary.text())

    def test_observed_infrastructure_is_not_reported_missing(self):
        from dataclasses import replace

        observed = replace(snapshot(), infrastructure=(
            {"name": "transport-belt", "type": "transport-belt"},
            {"name": "inserter", "type": "inserter"},
        ))
        self.widget.set_snapshot(observed)
        self.widget.catalog.recipe_table.selectRow(0)
        message = self.widget.limitations.text()
        self.assertIn("1 belt types and 1 inserter types", message)
        self.assertIn("Send Plan checks actual blueprint routing", message)
        self.assertIn("live buildability requires", message)
        self.assertNotIn("No belts, inserters", message)

    def test_accounted_exclusions_are_not_called_missing_recipes(self):
        from dataclasses import replace

        historical = replace(
            snapshot(), excluded=({"name": "hidden-recipe"},),
            total_count=2, truncated=True, status="partial", state="stale")
        self.widget.set_snapshot(historical)
        self.widget.catalog.recipe_table.selectRow(0)
        self.assertIsNotNone(self.widget.calculate())
        self.assertIn(
            "1 usable + 1 explicitly excluded = 2/2 accounted for",
            self.widget.limitations.text())
        self.assertNotIn("Catalog incomplete: 1 of 2", self.widget.limitations.text())
        self.assertIn("cached/stale", self.widget.limitations.text())
        self.assertTrue(self.widget.create_blueprint_button.isEnabled())
        self.assertIn("Cached plan", self.widget.create_blueprint_button.toolTip())

    def test_completed_catalog_refreshes_selected_machine_and_rate(self):
        from dataclasses import replace

        complete = snapshot()
        self.widget.set_snapshot(replace(complete, machines=()))
        self.widget.catalog.recipe_table.selectRow(0)
        self.assertEqual(self.widget._machines, [])
        self.widget.set_snapshot(complete)
        assert self.widget.selected is not None
        self.assertEqual(self.widget.selected["name"], "iron-gear-wheel")
        self.assertEqual(self.widget._machines[0]["name"], "assembling-machine-2")
        self.assertIsNotNone(self.widget.last_plan)
        self.assertNotIn("unknown", self.widget.summary.text().lower())

    def test_rate_unit_switch_preserves_production_target(self):
        self.widget.catalog.recipe_table.selectRow(0)
        baseline = self.widget.calculate()
        assert baseline is not None
        self.widget.rate_unit.setCurrentIndex(1)
        self.assertAlmostEqual(self.widget.rate.value(), 1.0)
        result = self.widget.calculate()
        assert result is not None
        self.assertEqual(result["target"]["per_minute"],
                         baseline["target"]["per_minute"])
        self.assertEqual(result["machine_count"], baseline["machine_count"])
        self.assertEqual(self.widget.flow.horizontalHeaderItem(2).text(), "Units/s")
        self.widget.rate_unit.setCurrentIndex(0)
        self.assertAlmostEqual(self.widget.rate.value(), 60.0)

    def test_plan_is_forwarded_for_blueprint_generation(self):
        output = []
        self.widget.planReady.connect(output.append)
        self.widget.catalog.recipe_table.selectRow(0)
        self.widget.send_plan()
        self.assertEqual(len(output), 1)
        self.assertEqual(output[0]["recipe"]["name"], "iron-gear-wheel")

    def test_incompatible_machine_stays_unavailable(self):
        source = snapshot()
        widget = self.widget
        payload = {
            "catalog_status": {"status": "assembled", "total_count": 1},
            "capabilities": {
                "recipes": list(source.recipes), "machines": [],
                "research": [], "source_fingerprint": "other",
            },
        }
        widget.catalog.set_frame(payload)
        widget.catalog.recipe_table.selectRow(0)
        widget.calculate()
        self.assertFalse(widget.create_blueprint_button.isEnabled())
        self.assertIn("unknown", widget.summary.text().lower())

    def test_stale_catalog_cannot_forward_a_previous_plan(self):
        from dataclasses import replace
        self.widget.catalog.recipe_table.selectRow(0)
        self.widget.calculate()
        output=[]
        self.widget.planReady.connect(output.append)
        self.widget.catalog.set_snapshot(replace(
            snapshot(), state="stale", total_count=2, status="partial"))
        self.widget.send_plan()
        self.assertEqual(output,[])
        self.assertFalse(self.widget.create_blueprint_button.isEnabled())
        self.assertIsNone(self.widget.last_plan)


if __name__ == "__main__":
    unittest.main()

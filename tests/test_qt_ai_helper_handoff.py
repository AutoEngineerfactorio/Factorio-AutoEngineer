"""Recipes -> Blueprint Studio real Qt signal, selection and export acceptance."""
from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agent"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from blueprint_document import decode
from PySide6.QtWidgets import QApplication
from qt_shell import ShellWindow


def frame():
    def part(name, amount=1):
        return {"name": name, "type": "item", "amount": amount, "deterministic": True}
    return {
        "catalog_status": {"status": "assembled", "page": 1,
                           "total_pages": 1, "total_count": 4},
        "capabilities": {
            "source_fingerprint": "test-current-catalog-1",
            "game_version": "2.1.24", "truncated": False,
            "recipes": [
                {"name": "iron-gear-wheel", "enabled": True, "hidden": False,
                 "category": "crafting", "categories": ["crafting"],
                 "crafting_time": 0.5,
                 "ingredients": [part("iron-plate", 2)],
                 "products": [part("iron-gear-wheel")]},
                {"name": "assembling-machine-1", "enabled": True, "hidden": False,
                 "category": "crafting", "categories": ["crafting"],
                 "crafting_time": 1, "ingredients": [part("iron-plate", 9)],
                 "products": [part("assembling-machine-1")]},
                {"name": "transport-belt", "enabled": True, "hidden": False,
                 "category": "crafting", "categories": ["crafting"],
                 "crafting_time": 0.5, "ingredients": [part("iron-plate", 2)],
                 "products": [part("transport-belt", 2)]},
                {"name": "inserter", "enabled": True, "hidden": False,
                 "category": "crafting", "categories": ["crafting"],
                 "crafting_time": 0.5, "ingredients": [part("iron-plate")],
                 "products": [part("inserter")]},
            ],
            "machines": [
                {"name": "assembling-machine-1", "placed_by": "assembling-machine-1",
                 "crafting_categories": ["crafting"], "crafting_speed": 0.5,
                 "energy_usage": 75000,
                 "size": {"width": 3, "height": 3}, "direction": 0},
            ],
            "infrastructure": [
                {"name": "transport-belt", "type": "transport-belt",
                 "placed_by": "transport-belt", "size": {"width": 1, "height": 1},
                 "belt_speed": 0.03125},
                {"name": "inserter", "type": "inserter", "placed_by": "inserter",
                 "size": {"width": 1, "height": 1},
                 "inserter_pickup_position": {"x": 0, "y": -1},
                 "inserter_drop_position": {"x": 0, "y": 1.2}},
            ],
            "research": [],
        },
    }


class AIHelperHandoffTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.shell = ShellWindow()
        self.shell.set_catalog(frame())
        self.recipes = self.shell.recipe_widget()
        for row in range(self.recipes.catalog.recipe_table.rowCount()):
            item = self.recipes.catalog.recipe_table.item(row, 0)
            if item is not None and item.text() == "iron-gear-wheel":
                self.recipes.catalog.recipe_table.selectRow(row)
                break

    def tearDown(self):
        self.shell.close()
        self.shell.deleteLater()

    def test_send_plan_opens_generated_export_and_editor(self):
        self.recipes.rate.setValue(90)
        self.assertIsNotNone(self.recipes.calculate())
        self.assertTrue(self.recipes.create_blueprint_button.isEnabled())
        self.recipes.create_blueprint_button.click()
        self.assertEqual(self.shell.current_workspace, "Blueprint Studio")
        studio = self.shell.blueprint_workspace().studio
        self.assertTrue(studio.tabs.tabBar().isVisible() or not studio.tabs.tabBar().isHidden())
        self.assertEqual(studio.tabs.currentWidget(), studio.inspector)
        self.assertIsNotNone(studio.document)
        self.assertEqual(studio.designer.rate.value(), 90)
        self.assertEqual(studio.designer.recipe.currentText(), "iron-gear-wheel")
        self.assertEqual(studio.designer.machine.currentText().split(" •")[0], "assembling-machine-1")
        decoded = decode(studio.export_text)
        names = [entity["name"] for entity in decoded["blueprint"]["entities"]]
        self.assertIn("assembling-machine-1", names)
        self.assertIn("transport-belt", names)
        self.assertIn("inserter", names)

    def test_rejected_mismatched_fingerprint_stays_in_recipes(self):
        plan = self.recipes.calculate()
        self.assertIsNotNone(plan)
        assert isinstance(plan, dict)
        wrong = {**plan, "source_fingerprint": "another-save"}
        self.shell._send_plan_to_studio(wrong)
        self.assertEqual(self.shell.current_workspace, "Overview")
        self.assertIsNone(self.shell.blueprint_workspace().studio.document)
        self.assertIn("handoff failed", self.recipes.limitations.text().lower())


if __name__ == "__main__":
    unittest.main()

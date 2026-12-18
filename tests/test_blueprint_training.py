"""The Training tab: items come from the game, judgments are kept privately."""
from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import factorio_offline as offline
from blueprint_training import TrainingStore, check_own_blueprint, items_in
from qt_catalog import catalog_snapshot

try:
    from PySide6.QtWidgets import QApplication
except ImportError:
    QApplication = None

MOD = offline.ROOT / "factorio-mod/autoengineer-input_2.1.25"


class StoreTests(unittest.TestCase):
    def test_ratings_survive_a_reload_and_merge(self):
        with tempfile.TemporaryDirectory() as folder:
            TrainingStore(Path(folder)).update("iron-gear-wheel", verdict="rejected", reason="Too big")
            TrainingStore(Path(folder)).update("iron-gear-wheel", notes="one row")
            record = TrainingStore(Path(folder)).get("iron-gear-wheel")
        self.assertEqual((record["verdict"], record["reason"], record["notes"]),
                         ("rejected", "Too big", "one row"))

    def test_a_damaged_file_is_never_overwritten(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "ratings.json"
            path.write_text("{broken", encoding="utf-8")
            with self.assertRaises(ValueError):
                TrainingStore(Path(folder))
            self.assertEqual(path.read_text("utf-8"), "{broken")

    def test_unknown_verdict_and_bad_blueprint_are_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(ValueError):
                TrainingStore(Path(folder)).update("x", verdict="great")
        with self.assertRaises(ValueError):
            check_own_blueprint("not a blueprint", "iron-gear-wheel")


@unittest.skipUnless(offline.game_root() and QApplication, "needs game data and PySide6")
class PanelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        assert QApplication is not None
        cls.app = QApplication.instance() or QApplication([])
        pages = offline.Game(offline.game_root(), MOD).pages()
        frame = dict(pages[0])
        capabilities = dict(frame["capabilities"])
        capabilities["recipes"] = [row for page in pages for row in (page["capabilities"]["recipes"] or [])]
        frame["capabilities"] = capabilities
        cls.snapshot = catalog_snapshot(frame)

    def setUp(self):
        from qt_blueprint_training import TrainingPanel

        self.temp = tempfile.TemporaryDirectory()
        self.panel = TrainingPanel(home=Path(self.temp.name))
        self.panel.set_snapshot(self.snapshot)

    def tearDown(self):
        self.panel.close()
        self.panel.deleteLater()
        self.temp.cleanup()

    def test_sets_split_vanilla_from_space_age(self):
        catalog = self.panel.catalog
        assert catalog is not None
        vanilla, space = items_in(catalog, "Vanilla"), items_in(catalog, "Space Age")
        self.assertIn("iron-gear-wheel", vanilla)
        self.assertIn("holmium-plate", space)
        self.assertFalse(set(vanilla) & set(space))
        self.assertEqual(items_in(catalog, "Mods"), [])
        self.assertEqual(self.panel.items, vanilla)

    def test_vanilla_layouts_use_only_vanilla_parts(self):
        def machines(chosen):
            self.panel.set_choice.setCurrentText(chosen)
            entities = self.panel.result_for("electronic-circuit")["document"]["blueprint"]["entities"]
            return {entity["name"] for entity in entities}

        vanilla = machines("Vanilla")
        self.assertIn("electric-furnace", vanilla)             # plates are still made
        self.assertNotIn("electromagnetic-plant", vanilla)
        self.assertIn("electromagnetic-plant", machines("Everything"))

    def test_rating_saves_the_judged_blueprint_and_moves_on(self):
        self.panel.select("iron-gear-wheel")
        self.assertTrue(self.panel.verdict_buttons[0].isEnabled())
        self.assertTrue(self.panel.scene.items())
        shown = self.panel.results["iron-gear-wheel"]["blueprint"]
        self.panel.reason.setCurrentText("Too big")
        self.panel.rate("needs_fixing")
        record = TrainingStore(Path(self.temp.name)).get("iron-gear-wheel")
        self.assertEqual((record["verdict"], record["reason"], record["generated"]),
                         ("needs_fixing", "Too big", shown))
        self.assertNotEqual(self.panel.item, "iron-gear-wheel")
        self.panel.filter_choice.setCurrentText("Needs fixing")
        self.assertEqual(self.panel.list.count(), 1)

    def test_an_item_that_cannot_be_built_says_why_and_cannot_be_accepted(self):
        self.panel.select("uranium-235")
        self.assertIn("Cannot be built", self.panel.info.text())
        self.assertFalse(self.panel.verdict_buttons[0].isEnabled())
        self.assertTrue(self.panel.verdict_buttons[2].isEnabled())

    def test_your_own_blueprint_is_kept(self):
        self.panel.select("iron-gear-wheel")
        mine = self.panel.results["iron-gear-wheel"]["blueprint"]
        self.panel.better.setPlainText(mine)
        self.panel.save_better()
        self.assertEqual(self.panel.message.text(), "Saved.")
        self.assertEqual(TrainingStore(Path(self.temp.name)).get("iron-gear-wheel")["better"], mine)

    def test_background_check_marks_items(self):
        for _ in range(5):
            self.panel.check_next()
        self.assertGreaterEqual(len(self.panel.results), 5)
        self.assertIn("Checked", self.panel.progress.text())


if __name__ == "__main__":
    unittest.main()

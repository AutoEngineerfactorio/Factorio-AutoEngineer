"""The Training tab: items come from the game, judgments are kept privately."""
from __future__ import annotations

import io
import json
import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import factorio_offline as offline
from blueprint_assistant import AssistantError, ask, shortlist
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


class AssistantTests(unittest.TestCase):
    ITEMS = ["iron-gear-wheel", "iron-plate", "electronic-circuit", "advanced-circuit"]

    def _reply(self, content):
        body = io.BytesIO(json.dumps({"choices": [{"message": {"content": content}}]}).encode())
        return mock.patch("urllib.request.urlopen", return_value=body)

    def test_plural_words_find_the_item(self):
        self.assertEqual(shortlist("make 90 iron gear wheels", self.ITEMS)[0], "iron-gear-wheel")
        self.assertEqual(shortlist("something else", self.ITEMS), self.ITEMS)

    def test_nicknames_reach_the_model_as_game_names(self):
        items = ["automation-science-pack", "cryogenic-science-pack"]
        with self._reply('{"item": "automation-science-pack", "per_minute": 0}') as call:
            ask("I need Red Science", items)
        sent = json.loads(call.call_args.args[0].data)
        self.assertEqual(sent["messages"][1]["content"], "I need automation science pack")
        self.assertEqual(sent["response_format"]["json_schema"]["schema"]["properties"]["item"]["enum"][0],
                         "automation-science-pack")

    def test_the_answer_is_checked_against_what_was_said(self):
        with self._reply('{"item": "iron-gear-wheel", "per_minute": 90, "belt": "made-up"}'):
            self.assertEqual(ask("90 iron gears a minute", self.ITEMS, ["transport-belt"]),
                             {"item": "iron-gear-wheel", "per_minute": 90, "belt": None})
        with self._reply('{"item": "iron-gear-wheel", "per_minute": 60, "belt": ""}'):
            self.assertIsNone(ask("some iron gears", self.ITEMS)["per_minute"])

    def test_a_missing_or_confused_model_is_explained(self):
        with mock.patch("urllib.request.urlopen", side_effect=OSError):
            with self.assertRaisesRegex(AssistantError, "not answering"):
                ask("iron gears", self.ITEMS)
        for content in ("not json", '{"item": "uranium", "per_minute": 0}'):
            with self._reply(content), self.assertRaises(AssistantError):
                ask("iron gears", self.ITEMS)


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
        self.panel.select("uranium-ore")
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

    def test_an_ai_answer_opens_that_blueprint(self):
        self.panel.apply_answer({"item": "holmium-plate", "per_minute": 45.0, "belt": None})
        self.assertEqual((self.panel.item, self.panel.rate_box.value()), ("holmium-plate", 45.0))
        self.assertEqual(self.panel.set_choice.currentText(), "Everything")
        self.assertEqual(self.panel.ai_status.text(), "AI: connected")

    def test_a_catalog_from_the_old_mod_is_named_as_such(self):
        catalog = dict(self.panel.catalog or {})
        catalog["infrastructure"] = [{k: v for k, v in row.items() if k != "max_distance"}
                                     for row in catalog["infrastructure"]]
        self.panel.set_catalog(catalog)
        self.assertIn("older AutoEngineer mod", self.panel.progress.text())

    def test_background_check_marks_items(self):
        for _ in range(5):
            self.panel.check_next()
        self.assertGreaterEqual(len(self.panel.results), 5)
        self.assertIn("Checked", self.panel.progress.text())

    def test_checking_items_does_not_block_the_window(self):
        self.panel.rebuild()
        assert QApplication is not None
        before = len(self.panel.results)
        self.panel.check_later()
        self.assertTrue(self.panel.checking)         # the call returned at once
        end = time.monotonic() + 30
        while self.panel.checking and time.monotonic() < end:
            QApplication.processEvents()
            time.sleep(0.01)
        self.assertEqual(len(self.panel.results), before + 1)


if __name__ == "__main__":
    unittest.main()

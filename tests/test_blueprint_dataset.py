"""The automatic blueprint database and dataset."""
from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agent"))

import blueprint_dataset as dataset  # noqa: E402
from blueprint_encoder import encode_document  # noqa: E402
from blueprint_training import TrainingStore  # noqa: E402

#: A real Factorio blueprint version, so the encoded string is a real one.
VERSION_2_0_10 = 562949954076672
CATALOG = {"game_version": "2.1.25",
           "recipes": [{"name": "gear", "category": "crafting", "products": [{"name": "gear"}],
                        "ingredients": [{"name": "iron-plate"}]}],
           "machines": [],
           "infrastructure": [{"name": "transport-belt", "type": "transport-belt"},
                              {"name": "pole", "type": "electric-pole", "supply_area_distance": 2.5}]}
STRING = encode_document({"blueprint": {"item": "blueprint", "version": VERSION_2_0_10, "entities": [
    {"entity_number": 1, "name": "pole", "position": {"x": 0.5, "y": 0.5}},
    {"entity_number": 2, "name": "pole", "position": {"x": 4.5, "y": 2.5}}]}})


def fake_build(catalog, item, rate, belt):
    if rate > 30:
        return {"status": "unsupported", "reason": "too fast"}
    return {"status": "ok", "blueprint": STRING, "stages": [{"count": 3}]}


class DatasetTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)
        self.database = self.home / "dataset.sqlite"
        patcher = mock.patch.object(dataset, "build", fake_build)
        patcher.start()
        self.addCleanup(patcher.stop)

    def run_once(self, catalog=None, **extra):
        return dataset.generate_all(catalog or CATALOG, self.database, sets=("Mods",), rates=(30, 60),
                                    items=["gear"], **{"generator": "one", **extra})

    def lines(self):
        dataset.export(self.database, self.home / "dataset.jsonl", TrainingStore(self.home))
        return [json.loads(line) for line in (self.home / "dataset.jsonl").read_text("utf-8").splitlines()]

    def test_builds_and_refusals_are_both_recorded_once(self):
        self.assertEqual(self.run_once(), {"built": 1, "refused": 1, "skipped": 0})
        self.assertEqual(self.run_once(), {"built": 0, "refused": 0, "skipped": 2})
        built, refused = self.lines()
        self.assertEqual((built["status"], built["width"], built["height"], built["machines"]),
                         ("built", 5, 3, 3))
        self.assertEqual((refused["status"], refused["reason"]), ("refused", "too fast"))

    def test_a_changed_generator_tries_again_and_exports_only_the_new_run(self):
        self.run_once()
        self.assertEqual(self.run_once(generator="two")["skipped"], 0)
        self.assertEqual({row["generator"] for row in self.lines()}, {"two"})
        connection = sqlite3.connect(self.database)
        self.addCleanup(connection.close)
        self.assertEqual(connection.execute("SELECT COUNT(*) FROM attempts").fetchone()[0], 4)

    def test_changed_game_data_is_a_new_run(self):
        self.run_once()
        self.assertEqual(self.run_once(catalog=CATALOG | {"game_version": "2.1.24"})["skipped"], 0)
        self.assertEqual(len(self.lines()), 2)

    def test_a_rating_follows_only_the_layout_that_was_rated(self):
        self.run_once()
        TrainingStore(self.home).update("gear", verdict="accepted", generated="something else")
        self.assertNotIn("rating", self.lines()[0])
        TrainingStore(self.home).update("gear", verdict="accepted", generated=STRING)
        self.assertEqual(self.lines()[0]["rating"]["verdict"], "accepted")

    def test_a_refused_attempt_is_never_rated(self):
        self.run_once()
        TrainingStore(self.home).update("gear", verdict="rejected", generated="")
        refused = [row for row in self.lines() if row["status"] == "refused"]
        self.assertEqual(len(refused), 1)
        self.assertNotIn("rating", refused[0])

    def test_a_built_layout_is_never_called_verified(self):
        self.run_once()
        row = [line for line in self.lines() if line["status"] == "built"][0]
        self.assertIn("not yet built and measured in a game", row["not_verified"])
        self.assertFalse([key for key in row if key != "not_verified" and "verified" in key])

    def test_data_from_the_old_mod_is_refused(self):
        old = {**CATALOG, "infrastructure": [{"name": "pole", "type": "electric-pole"}]}
        with self.assertRaisesRegex(ValueError, "pole reach"):
            dataset.generate_all(old, self.database)
        self.assertFalse(self.database.exists())

    def test_only_a_finished_export_is_used(self):
        with self.assertRaises(FileNotFoundError):
            dataset.latest_export(self.home)
        for name, finished in (("g1", True), ("g2", False)):
            folder = self.home / "save" / name
            folder.mkdir(parents=True)
            if finished:
                (folder / "complete.json").write_text("{}")
                os.utime(folder / "complete.json", (1000, 1000))
        self.assertEqual(dataset.latest_export(self.home).name, "g1")

    def test_the_watch_mode_runs_in_a_new_process_when_something_changed(self):
        folder = self.home / "save" / "g1"
        folder.mkdir(parents=True)
        (folder / "complete.json").write_text("{}")
        args = argparse.Namespace(catalog=None, home=self.home, sets=["Mods"], rates=[30.0], test=False, no_max=True, modules=False)
        started: list[list[str]] = []
        with mock.patch.object(dataset, "latest_export", return_value=folder):
            with mock.patch.object(dataset, "generator_id", return_value="one"):
                state = dataset.watch_step(args, None, started.append)
                # Nothing changed, so nothing is run again.
                dataset.watch_step(args, state, started.append)
            with mock.patch.object(dataset, "generator_id", return_value="two"):
                dataset.watch_step(args, state, started.append)
        self.assertEqual(len(started), 2)
        self.assertEqual(started[0][0], sys.executable)
        self.assertIn("--home", started[0])
        self.assertIn(str(self.home), started[0])

    def test_the_database_and_the_dataset_stay_private(self):
        self.assertEqual(dataset.TRAINING_HOME.parent.name, "blueprints")
        ignore = (Path(__file__).resolve().parents[1] / ".gitignore").read_text("utf-8")
        self.assertIn("/blueprints/", ignore)
        self.assertIn("*.sqlite", ignore)


if __name__ == "__main__":
    unittest.main()

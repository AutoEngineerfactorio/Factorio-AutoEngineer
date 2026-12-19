"""Automatic in-game testing of generated blueprints."""
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

import blueprint_dataset as dataset
import blueprint_verify as verify
from blueprint_encoder import encode_document
from blueprint_training import TrainingStore

STRING = encode_document({"blueprint": {"item": "blueprint", "version": 1, "entities": [
    {"entity_number": 1, "name": "pole", "position": {"x": 0.5, "y": 0.5}},
    {"entity_number": 2, "name": "pole", "position": {"x": 4.5, "y": 2.5}}]}})
ROW = {"item": "gear", "per_minute": 30.0, "result": json.dumps(
    {"blueprint": STRING, "stages": [{"recipe": "gear"}], "inputs": [], "outputs": []})}


class VerifyTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.database = Path(folder.name) / "dataset.sqlite"
        connection = sqlite3.connect(self.database)
        connection.execute(dataset.SCHEMA)
        connection.execute("CREATE TABLE current (generator TEXT, catalog TEXT)")
        connection.execute("INSERT INTO current VALUES ('g','c')")
        connection.execute("INSERT INTO attempts (generator,catalog,item,per_minute,belt,status,result)"
                           " VALUES ('g','c','gear',30,'belt','built',?)", (ROW["result"],))
        connection.commit()
        connection.close()

    def test_layouts_never_overlap_in_the_test_world(self):
        job = verify.job_for(ROW)
        jobs = [{**job, "id": str(n), "width": 900, "height": 40 + n} for n in range(20)]
        for run in verify.batches(jobs):
            boxes = [(j["at_x"] - j["width"] / 2, j["at_y"] - j["height"] / 2,
                      j["width"], j["height"]) for j in run]
            for i, (x, y, w, h) in enumerate(boxes):
                for a, b, c, d in boxes[i + 1:]:
                    self.assertFalse(x < a + c and a < x + w and y < b + d and b < y + h)
        self.assertEqual(sum(len(run) for run in verify.batches(jobs)), 20)

    def test_only_a_complete_powered_layout_at_rate_passes(self):
        job = verify.job_for(ROW)
        good = {"placed": 2, "unconnected_poles": 0, "per_minute": 29}
        self.assertEqual(verify.verdict(job, good), ("pass", None))
        for change in ({"placed": 1}, {"unconnected_poles": 1}, {"per_minute": 20},
                       {"error": "nothing at an input"}):
            with self.subTest(change=change):
                self.assertEqual(verify.verdict(job, {**good, **change})[0], "fail")

    def test_results_are_saved_and_not_repeated(self):
        def run(batch, game):
            return {"game_version": "2.1.25", "results": [
                {"id": job["id"], "placed": 2, "per_minute": 31} for job in batch]}

        self.assertEqual(verify.verify(self.database, run=run), {"pass": 1, "fail": 0})
        self.assertEqual(verify.verify(self.database, run=run), {"pass": 0, "fail": 0})

    def test_the_dataset_carries_each_test_result(self):
        verify.verify(self.database, run=lambda batch, game: {"game_version": "2.1.25", "results": [
            {"id": job["id"], "placed": 2, "per_minute": 31} for job in batch]})
        target = self.database.with_name("dataset.jsonl")
        connection = sqlite3.connect(self.database)
        connection.execute("UPDATE attempts SET item_set='Mods'")
        connection.commit()
        connection.close()
        dataset.export(self.database, target, TrainingStore(self.database.parent))
        record = json.loads(target.read_text("utf-8"))
        self.assertEqual((record["game_test"]["verdict"], record["game_test"]["measured"]), ("pass", 31))

    def test_the_steam_copy_is_refused(self):
        with self.assertRaises(FileNotFoundError):
            verify.run_game([], Path("C:/Program Files (x86)/Steam/steamapps/common/Factorio"))


if __name__ == "__main__":
    unittest.main()

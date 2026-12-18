"""Regression checks for source-faithful blueprint placement benchmark."""
import json
import unittest
from collections import Counter
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/".local/factorio-training/v3-benchmarks"


class SourceFidelityV10Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest=json.loads(
            (BASE/"benchmark_500_source_fidelity_v10_manifest.json").read_text(encoding="utf-8"))
        with (BASE/"benchmark_500_source_fidelity_v10.jsonl").open(encoding="utf-8") as source:
            cls.rows=[json.loads(s) for s in source]

    def test_500_unique_and_strict_counts(self):
        self.assertEqual(len(self.rows),500)
        self.assertEqual(len({r["blueprint_id"] for r in self.rows}),500)
        counts=Counter(r["status"] for r in self.rows)
        self.assertEqual(dict(counts),self.manifest["status_counts"])
        self.assertEqual(counts["source_census_revived_on_flat_ground"],79)
        self.assertEqual(counts["source_census_revived_with_artificial_ore"],1)
        self.assertEqual(counts["import_dropped_or_changed_source_entities"],17)
        self.assertEqual(counts["source_entities_not_fully_revived"],1)
        self.assertEqual(counts["awaiting_suitable_mod_profile"],324)
        self.assertEqual(counts["not_selected_for_small_placement_test"],78)

    def test_source_census_and_no_false_rate_data(self):
        passed=0
        failed_import=0
        for row in self.rows:
            self.assertIsNone(row["items_per_second_measured"])
            self.assertIsNone(row["power_watts_measured"])
            self.assertIsNone(row["per_design_ups_measured"])
            self.assertFalse(row["training_approved"])
            self.assertFalse(row["physical_production_verified"])
            if row["source_faithful_revival"]:
                passed+=1
                self.assertTrue(row["source_name_census_preserved"])
                self.assertTrue(row["source_blueprint_file_hash_verified"])
                self.assertEqual(row["game_entities_revived"],row["source_entities"])
                self.assertEqual(row["source_entities_dropped_by_import"],0)
            if row["status"]=="import_dropped_or_changed_source_entities":
                failed_import+=1
                self.assertGreater(row["source_entities_dropped_by_import"],0)
        self.assertEqual(passed,80)
        self.assertEqual(failed_import,17)

    def test_control_and_tile_ghosts_not_counted_as_source_entities(self):
        with (BASE/"live-v9-20261101-124304/placements.jsonl").open(encoding="utf-8") as source:
            data=[json.loads(s) for s in source]
        controls=[x for x in data if x["id"]=="synthetic-control"]
        self.assertEqual(len(controls),2)
        self.assertTrue(all(x["revived"]==4 and x["ghost_valid"]==4 for x in controls))
        extra=sum(x["ghost_returned"]-x["ghost_valid"] for x in data)
        self.assertEqual(extra,515)


if __name__=="__main__":
    unittest.main()

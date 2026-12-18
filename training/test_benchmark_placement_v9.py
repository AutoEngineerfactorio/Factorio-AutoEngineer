"""Validate every record in the corrected Factorio 2.1.23 benchmark."""
import json
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / ".local/factorio-training/v3-benchmarks"


class PlacementV9Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest=json.loads((BASE/"benchmark_500_placement_v9_manifest.json").read_text(encoding="utf-8"))
        with (BASE/"benchmark_500_placement_v9.jsonl").open(encoding="utf-8") as src:
            cls.rows=[json.loads(line) for line in src]

    def test_500_unique_records_and_counts(self):
        self.assertEqual(len(self.rows),500)
        self.assertEqual(len({r["blueprint_id"] for r in self.rows}),500)
        counts=Counter(r["status"] for r in self.rows)
        self.assertEqual(dict(counts),self.manifest["status_counts"])
        self.assertEqual(counts["full_entity_revival_flat_ground"],96)
        self.assertEqual(counts["full_entity_revival_with_supplied_ore"],1)
        self.assertEqual(counts["incomplete_entity_revival"],1)
        self.assertEqual(counts["awaiting_suitable_mod_profile"],324)
        self.assertEqual(counts["not_selected_for_small_placement_test"],78)

    def test_actual_placement_evidence_distinct_from_production(self):
        for row in self.rows:
            self.assertFalse(row["training_approved"])
            self.assertFalse(row["physical_production_verified"])
            self.assertIsNone(row["items_per_second_measured"])
            self.assertIsNone(row["power_watts_measured"])
            self.assertIsNone(row["per_design_ups_measured"])
            if row["complete_source_entity_revival"]:
                self.assertTrue(row["flat_ground_prepared"])
                self.assertEqual(row["game_entities_revived"],row["game_entity_ghosts_created"])
                self.assertLessEqual(row["game_entity_ghosts_created"],row["entity_count"])
        self.assertEqual(sum(x["complete_source_entity_revival"] for x in self.rows),97)

    def test_two_synthetic_controls_and_tile_ghost_separation(self):
        source=BASE/"live-v9-20261101-124304/placements.jsonl"
        with source.open(encoding="utf-8") as stream:
            observations=[json.loads(line) for line in stream]
        controls=[r for r in observations if r["id"]=="synthetic-control"]
        self.assertEqual(len(controls),2)
        for control in controls:
            self.assertEqual(control["revived"],4)
            self.assertEqual(control["ghost_valid"],4)
        auxiliary=[r for r in observations if r["ghost_returned"]>r["ghost_valid"]]
        self.assertEqual(len(auxiliary),4)
        self.assertEqual(
            sum(x["ghost_returned"]-x["ghost_valid"] for x in observations),515)


if __name__=="__main__":
    unittest.main()

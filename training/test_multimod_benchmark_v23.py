"""QA gates for multi-profile live placement benchmark and training eligibility."""
import json
import unittest
from collections import Counter
from pathlib import Path

BASE=Path(__file__).resolve().parents[1]/".local/factorio-training/v3-benchmarks"


class MultimodBenchmarkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report=json.loads((BASE/"benchmark_500_multimod_v23_manifest.json").read_text(encoding="utf-8"))
        with (BASE/"benchmark_500_multimod_v23.jsonl").open(encoding="utf-8") as f:
            cls.rows=[json.loads(line) for line in f]

    def test_exactly_500_unique_and_aggregated_categories(self):
        self.assertEqual(len(self.rows),500)
        self.assertEqual(len({x["blueprint_id"] for x in self.rows}),500)
        c=Counter(x["test_category"] for x in self.rows)
        self.assertEqual(dict(c),self.report["classifications"])
        self.assertEqual(c["source_entity_census_revived_in_live_game"],244)
        self.assertEqual(c["placed_or_imported_but_source_fidelity_failed"],65)
        self.assertEqual(c["prototype_available_but_no_full_physical_test"],165)
        self.assertEqual(c["prototypes_absent_from_both_test_modsets"],26)

    def test_profile_results_and_source_isolation(self):
        profiles=Counter()
        physically_tested=0
        for row in self.rows:
            tested=(row["pyanodons"]["physical_tested"]
                    or row["space_age"]["physical_tested"])
            physically_tested+=bool(tested)
            self.assertTrue(row["source_unchanged"])
            self.assertTrue(row["original_game_save_unchanged"])
            for profile in row["passing_profiles"]:
                profiles[profile]+=1
                self.assertTrue(tested)
            self.assertLessEqual(len(row["passing_profiles"]),1)
            if row["test_category"]=="source_entity_census_revived_in_live_game":
                self.assertTrue(row["passing_profiles"])
        self.assertEqual(profiles["Pyanodons_2.1.23"],123)
        self.assertEqual(profiles["SpaceAge_2.1.23"],121)
        self.assertEqual(physically_tested,309)

    def test_no_unmeasured_production_or_unapproved_training(self):
        self.assertTrue(all(not x["training_approved"] for x in self.rows))
        self.assertTrue(all(not x["actual_factory_production_verified"] for x in self.rows))
        self.assertTrue(all(x["production_rate_items_per_second"] is None
                            and x["power_watts_measured"] is None
                            and x["per_design_ups_measured"] is None
                            for x in self.rows))
        self.assertTrue(all(not x["geometry_and_metadata_exact_parity_verified"]
                            and not x["recipe_and_circuit_behavior_verified"]
                            for x in self.rows))


if __name__=="__main__":
    unittest.main()

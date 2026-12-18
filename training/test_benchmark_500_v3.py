"""Regression checks for the evidence-backed 500-case benchmark report."""
import json
import unittest
from collections import Counter
from pathlib import Path

BASE = (Path(__file__).resolve().parents[1]
        / ".local/factorio-training/v3-benchmarks")


class BenchmarkReportTests(unittest.TestCase):
    def test_evidence_counts_and_no_fabricated_rates(self):
        manifest=json.loads((BASE/"benchmark_manifest.json").read_text(encoding="utf-8"))
        with (BASE/"benchmark_500_results.jsonl").open(encoding="utf-8") as stream:
            records=[json.loads(line) for line in stream]
        self.assertEqual(len(records),500)
        self.assertEqual(len({x["blueprint_id"] for x in records}),500)
        self.assertEqual(sum(x["physical_placement_attempted"] for x in records),40)
        self.assertEqual(Counter(bool(x["missing_live_entity_prototypes"]) for x in records),
                         Counter({True:324,False:176}))
        self.assertEqual(sum(x.get("normal_can_place_false",0) for x in records),434)
        self.assertEqual(sum(x.get("status")=="ghost_placement_complete" for x in records),0)
        self.assertTrue(all(x["measured_items_per_second"] is None for x in records))
        self.assertTrue(all(x["measured_power_watts"] is None for x in records))
        self.assertTrue(all(x["measured_per_design_ups"] is None for x in records))
        self.assertTrue(all(not x["training_approved"] for x in records))
        self.assertEqual(manifest["unverified_third_party_production_cases"],500)
        self.assertEqual(manifest["verified_full_community_factories"],0)

    def test_control_evidence_distinct(self):
        obj=json.loads((BASE/"production_controls.json").read_text(encoding="utf-8"))
        self.assertTrue(obj["not_attributable_to_500_third_party_blueprints"])
        self.assertTrue(obj["no_steam_save_modified"])
        gear=obj["generated_gear_factory"]
        self.assertEqual(gear["physical_blueprint_entities"],18)
        self.assertTrue(gear["generated_blueprint_placement_complete"])
        self.assertEqual(gear["output_gears_on_belts_at_observation"],5)
        self.assertFalse(gear["sustained_target_rate_verified"])
        py=obj["pyanodons_multi_material"]
        self.assertTrue(py["physical_blueprint_placement_complete"])
        self.assertTrue(py["product_stored"] and py["byproduct_stored"])
        self.assertEqual(py["coke_stored_at_observation"],40)
        self.assertEqual(py["phenol_stored_at_observation"],20)
        self.assertFalse(py["steady_state_rate_verified"])
        self.assertFalse(obj["actual_watts_measured"])


if __name__=="__main__":
    unittest.main()

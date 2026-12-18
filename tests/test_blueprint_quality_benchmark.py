"""Blueprint structural alternatives and measured human-baseline safeguards."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agent"))

from blueprint_design_engine import generate_draft
from blueprint_layout_search import explore_layouts
from blueprint_quality_benchmark import (
    audit_design,
    compare_human_performance,
    compare_structural_variants,
)


def observed_case():
    recipe = {
        "name": "plate", "category": "smelting", "categories": ["smelting"],
        "crafting_time": 48,
        "ingredients": [{"name": "ore", "type": "item", "amount": 20}],
        "products": [{"name": "plate", "type": "item", "amount": 15}],
    }
    machine = {
        "name": "stone-furnace", "crafting_speed": 1, "energy_usage": 90000,
        "crafting_categories": ["smelting"], "size": {"width": 2, "height": 2},
        "direction": 0,
    }
    infra = (
        {"name": "transport-belt", "type": "transport-belt",
         "placed_by": "transport-belt", "size": {"width": 1, "height": 1},
         "belt_speed": .03125},
        {"name": "burner-inserter", "type": "inserter",
         "placed_by": "burner-inserter", "size": {"width": 1, "height": 1},
         "inserter_pickup_position": {"x": 0, "y": -1},
         "inserter_drop_position": {"x": 0, "y": 1.2}},
    )
    plan = {
        "recipe": recipe, "machine": machine, "machine_count": 4,
        "status": "estimated", "game_version": "2.1.24",
        "source_fingerprint": "mod-signature-and-catalog-test",
        "target": {"name": "plate", "type": "item", "per_minute": 60},
    }
    return plan, infra


def measurement(label, *, rate=66, entities=34, area=130):
    return {
        "source_fingerprint": "same-mods-and-research",
        "game_version": "2.1.24", "product": "plate",
        "target_per_minute": 60, "simulated_seconds": 360,
        "measured_per_minute": rate, "entity_count": entities,
        "footprint_area": area, "evidence_path": f"tests/{label}.json",
    }


class QualityBenchmarkTests(unittest.TestCase):
    def test_malformed_geometry_cannot_enter_structural_ranking(self):
        plan, infra = observed_case()
        draft = generate_draft(
            plan, columns=4, infrastructure=infra,
            available_items=frozenset({"transport-belt", "burner-inserter"}),
        )
        entities = draft["document"]["blueprint"]["entities"]
        for coordinate in (float("nan"), float("inf"), -float("inf")):
            mutated = dict(draft, document={"blueprint": {"entities": [
                {**entities[0], "position": {"x": coordinate, "y": 0}},
            ]}})
            self.assertEqual(audit_design(mutated, infra)["status"], "invalid")
            self.assertEqual(compare_structural_variants([mutated], infra), [])
        duplicate = dict(draft, document={"blueprint": {"entities": [
            entities[0], {**entities[1], "entity_number": entities[0]["entity_number"]},
        ]}})
        self.assertEqual(audit_design(duplicate, infra)["status"], "invalid")

    def test_four_furnace_layout_has_explicit_gates(self):
        plan, infra = observed_case()
        draft = generate_draft(
            plan, columns=4, infrastructure=infra,
            available_items=frozenset({"transport-belt", "burner-inserter"}),
        )
        audit = audit_design(draft, infra)
        self.assertEqual(audit["status"], "routed_geometry_only")
        self.assertEqual(audit["metrics"]["transport_belt_count"], 22)
        self.assertEqual(audit["metrics"]["inserter_count"], 8)
        self.assertEqual(audit["metrics"]["machine_count"], 4)
        self.assertFalse(audit["gates"]["sustained_target_rate"])
        self.assertFalse(audit["gates"]["in_game_buildability"])
        self.assertEqual(draft["design_quality"]["status"], audit["status"])

    def test_bounded_comparison_does_not_override_user_selected_columns(self):
        plan, infra = observed_case()
        results = explore_layouts(
            plan, infra,
            frozenset({"transport-belt", "burner-inserter"}),
            preferred_columns=4,
        )
        self.assertEqual(results["selected_columns"], 4)
        self.assertGreaterEqual(len(results["candidates"]), 2)
        self.assertFalse(results["selection_applied"])
        self.assertEqual(results["human_superiority"], "not_verified")
        self.assertEqual(results["candidates"][0]["rank"], 1)
        self.assertEqual(results["best_structural_columns"], 4)
        self.assertEqual(results["candidates"][0]["metrics"]["external_lane_ports"], 2)
        self.assertTrue(results["candidates"][0]["pareto_candidate"])
        self.assertTrue(all(x["verdict"] == "requires_actual_throughput_and_human_baseline"
                            for x in results["candidates"]))

    def test_belt_tier_respects_actual_target_and_row_capacity(self):
        plan, base = observed_case()
        plan["machine_count"] = 12
        plan["recipe"]["crafting_time"] = 0.1
        plan["recipe"]["ingredients"][0]["amount"] = 1
        plan["recipe"]["products"][0]["amount"] = 1
        fast = {**base[0], "name": "observed-fast-belt",
                "placed_by": "observed-fast-belt", "belt_speed": 0.3}
        infrastructure = (*base, fast)
        available = frozenset({"transport-belt", "burner-inserter",
                               "observed-fast-belt"})
        plan["target"]["per_minute"] = 3000
        quick = generate_draft(plan, columns=12,
                               infrastructure=infrastructure,
                               available_items=available)
        self.assertEqual(quick["routing_preflight"]["status"],
                         "item_lanes_geometry_validated")
        names = [row["name"] for row in quick["document"]["blueprint"]["entities"]]
        self.assertIn("observed-fast-belt", names)
        self.assertNotIn("transport-belt", names)
        self.assertGreaterEqual(
            quick["routing_preflight"]["belt_capacity_per_minute_estimate"],
            quick["routing_preflight"]["busiest_row_rate_per_minute"] * 1.1)
        plan["target"]["per_minute"] = 60
        slow = generate_draft(plan, columns=12,
                              infrastructure=infrastructure,
                              available_items=available)
        slow_names = [r["name"] for r in slow["document"]["blueprint"]["entities"]]
        self.assertIn("transport-belt", slow_names)
        self.assertNotIn("observed-fast-belt", slow_names)
        plan["target"]["per_minute"] = 3000
        blocked = generate_draft(plan, columns=12, infrastructure=base,
                                 available_items=frozenset(
                                     {"transport-belt", "burner-inserter"}))
        self.assertNotEqual(blocked["routing_preflight"]["status"],
                            "item_lanes_geometry_validated")

    def test_unrouted_candidate_cannot_beat_valid_connected_geometry(self):
        plan, infra = observed_case()
        valid = generate_draft(
            plan, infrastructure=infra, columns=4,
            available_items=frozenset({"transport-belt", "burner-inserter"}),
        )
        unconnected = generate_draft(plan, columns=4)
        results = compare_structural_variants([unconnected, valid], infra)
        self.assertEqual(results[0]["candidate"], 1)
        self.assertEqual(results[0]["status"], "routed_geometry_only")

    def test_different_provenance_rejected(self):
        plan, infra = observed_case()
        valid = generate_draft(plan, columns=4)
        changed = dict(valid, source_fingerprint="different-mod")
        with self.assertRaisesRegex(ValueError, "unequal source"):
            compare_structural_variants([valid, changed], infra)

    def test_human_outperformance_requires_real_comparable_evidence(self):
        human = measurement("human", rate=68, entities=35, area=150)
        candidate = measurement("auto", rate=66, entities=34, area=130)
        # Without independent, readable native-acceptance records even
        # plausible numbers must not be considered comparative evidence.
        self.assertEqual(compare_human_performance(candidate, human)["verdict"],
                         "not_comparable")
        with tempfile.TemporaryDirectory() as folder:
            def save(record, name):
                record["evidence_path"] = str(Path(folder) / f"{name}.json")
                proof = {k: value for k, value in record.items()
                         if k != "evidence_path"}
                proof.update(protocol="factorio_2_1_physical_acceptance_v1",
                             native_build_passed=True,
                             external_supply_and_sink=True)
                Path(record["evidence_path"]).write_text(json.dumps(proof))

            save(human, "human")
            save(candidate, "candidate")
            self.assertEqual(compare_human_performance(candidate, human)["verdict"],
                             "human_faster")
            candidate["measured_per_minute"] = 68
            self.assertEqual(compare_human_performance(candidate, human)["verdict"],
                             "not_comparable")
            save(candidate, "candidate")
            self.assertEqual(compare_human_performance(candidate, human)["verdict"],
                             "meets_selected_human_baseline")
            candidate["simulated_seconds"] = 10
            save(candidate, "candidate")
            self.assertEqual(compare_human_performance(candidate, human)["verdict"],
                             "not_comparable")
            candidate["simulated_seconds"] = 360
            candidate["source_fingerprint"] = "different-mod"
            save(candidate, "candidate")
            self.assertEqual(compare_human_performance(candidate, human)["verdict"],
                             "not_comparable")


if __name__ == "__main__":
    unittest.main()

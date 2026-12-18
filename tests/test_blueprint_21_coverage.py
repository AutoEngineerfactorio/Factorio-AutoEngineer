"""Cross-check 2.1-specific blueprint research gates without claiming live proof."""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "agent"))
from blueprint_design_knowledge import (  # noqa: E402
    PATTERNS_PATH,
    observe_design_context,
    recommend_patterns,
)


def plan(*, ingredients=None, products=None, flags=None):
    record = {
        "recipe": {
            "name": "production-example",
            "ingredients": ingredients if ingredients is not None else [
                {"name": "iron-ore", "type": "item"}],
            "products": products if products is not None else [
                {"name": "plate", "type": "item"}],
        },
        "target": {"name": "plate", "type": "item", "per_minute": 60},
        "machine_count": 4,
    }
    if flags is not None:
        record["observed_features"] = flags
    return record


class Blueprint21CoverageTests(unittest.TestCase):
    def test_authoritative_research_and_22_domain_coverage(self):
        folder = PATTERNS_PATH.parent
        note = (folder / "factorio-2.1-official-coverage-20261030.md").read_text()
        guide = (folder.parent / "SKILL.md").read_text()
        coverage = json.loads((folder / "factorio-2.1-coverage.json").read_text())
        self.assertEqual(coverage["schema_version"], 1)
        self.assertEqual(len(coverage["coverage"]), 22)
        self.assertEqual(len({x["id"] for x in coverage["coverage"]}), 22)
        self.assertIn("factorio-2.1-coverage.json", guide)
        self.assertIn("https://www.factorio.com/blog/post/fff-449", note)
        self.assertIn("https://www.factorio.com/blog/post/fff-443", note)
        self.assertIn("https://mods.factorio.com/mod/bobinserters/changelog", note)
        self.assertIn("https://mods.factorio.com/mod/pycoalprocessing", note)
        self.assertTrue(all(
            x["research_status"] == "documented"
            and x["source"].startswith("https://")
            and x["validation_required"]
            and x["claim_level"] == "advisory_until_P0_to_P6_proof"
            for x in coverage["coverage"]
        ))

    def test_specialized_rules_are_explicitly_observation_gated(self):
        basic = {x["id"] for x in recommend_patterns(plan(), limit=24)}
        specialized = {
            "circuit_read_write_separation_21",
            "robot_requester_provider_network_21",
            "orbital_mixed_rockets_21",
            "quality_productivity_recycling_21",
            "spoilage_time_sensitive_chain",
            "heat_power_startup_grid",
            "rail_elevated_signal_blocks_21",
            "stacked_belt_and_drop_21",
        }
        self.assertFalse(basic & specialized)
        flags = {key: True for key in (
            "circuit_controls", "robot_logistics", "space_platform",
            "quality_enabled", "spoilage", "heat_network",
            "rail_logistics", "stacked_transport")}
        # Recommendation UI intentionally caps results at eight; exercise
        # each observed capability independently instead of assuming all
        # specialized candidates fit in one visible shortlist.
        for feature in flags:
            selected = {x["id"] for x in recommend_patterns(
                plan(flags={feature: True}), limit=8)}
            self.assertTrue(selected & specialized, feature)
        all_options = recommend_patterns(plan(flags=flags), limit=8)
        self.assertTrue(all(
            x["confidence"] == "research_pattern_only"
            for x in all_options
        ))

    def test_strings_and_nonobserved_flags_do_not_grant_specialized_patterns(self):
        flags: dict[str, str | int | bool] = {
            key: "true" for key in ("space_platform", "quality_enabled")}
        flags["robot_logistics"] = 1
        flags["circuit_controls"] = False
        found = {x["id"] for x in recommend_patterns(plan(flags=flags), limit=24)}
        self.assertNotIn("orbital_mixed_rockets_21", found)
        self.assertNotIn("quality_productivity_recycling_21", found)
        self.assertNotIn("robot_requester_provider_network_21", found)
        self.assertNotIn("circuit_read_write_separation_21", found)

    def test_fluid_outputs_require_explicit_sink_guidance(self):
        recipe = plan(products=[
            {"name": "plate", "type": "item"},
            {"name": "used-acid", "type": "fluid"},
        ])
        context = observe_design_context(recipe)
        self.assertEqual(context["fluid_outputs"], 1)
        found = {x["id"] for x in recommend_patterns(recipe, limit=24)}
        self.assertIn("fluid_output_sinks_21", found)
        self.assertNotIn("orbital_mixed_rockets_21", found)

    def test_rules_remain_advice_not_implemented_proof(self):
        catalog = json.loads(PATTERNS_PATH.read_text())
        self.assertEqual(len(catalog["candidate_patterns"]), 23)
        self.assertEqual(catalog["factorio_21_reference"]["version"], "2.1.24")
        ids = {entry["id"] for entry in catalog["candidate_patterns"]}
        self.assertIn("fluid_output_sinks_21", ids)
        for entry in catalog["candidate_patterns"]:
            self.assertTrue(entry["sources"])
            self.assertTrue(entry["verify"])


if __name__ == "__main__":
    unittest.main()

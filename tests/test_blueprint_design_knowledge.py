"""Evidence-aware blueprint design skill and AI Helper integration tests."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agent"))
import blueprint_design_knowledge as knowledge
from blueprint_design_engine import generate_draft


def plan(*, ingredients=None, products=None, count=4):
    ingredients = ingredients if ingredients is not None else [
        {"name": "iron-ore", "type": "item", "amount": 20}]
    products = products if products is not None else [
        {"name": "iron-plate", "type": "item", "amount": 15}]
    return {
        "recipe": {"name": "iron-plate", "category": "smelting",
                   "categories": ["smelting"], "crafting_time": 48,
                   "ingredients": ingredients, "products": products},
        "machine": {"name": "stone-furnace",
                    "crafting_categories": ["smelting"],
                    "size": {"width": 2, "height": 2},
                    "crafting_speed": 1, "energy_usage": 200000},
        "machine_count": count, "status": "estimated",
        "target": {"type": "item", "name": "iron-plate", "per_minute": 60},
        "game_version": "2.1.24", "source_fingerprint": "observed-test",
    }


class DesignKnowledgeTests(unittest.TestCase):
    def test_skill_and_research_sources_exist(self):
        skill_root = knowledge.PATTERNS_PATH.parent.parent
        self.assertTrue((skill_root / "SKILL.md").is_file())
        research = (skill_root / "references/research.md").read_text()
        self.assertIn("https://www.youtube.com/watch?v=wb4JAX9QWuA", research)
        self.assertIn("https://www.youtube.com/watch?v=z050M9RWdME", research)
        self.assertIn("https://www.reddit.com/r/factorio", research)
        self.assertGreaterEqual(len(knowledge.load_design_patterns()), 8)

    def test_youtube_research_is_available_as_advisory_skill_data(self):
        skill_root = knowledge.PATTERNS_PATH.parent.parent
        guide = (
            skill_root / "references/youtube-blueprint-workflows.md"
        ).read_text(encoding="utf-8")
        skill = (skill_root / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("youtube-blueprint-workflows.md", skill)
        for video_id in (
            "JXHsegWYaHY", "v1BgZlF2RvY", "T9kVLAPd7Z8",
            "lVb01xdfJwA", "vvE-I5VAGoY", "atD8tVTFxD4"
        ):
            self.assertIn(video_id, guide)
        self.assertIn("The videos were not watched", guide)
        self.assertIn("two placed adjacent copies", guide)

        data = json.loads(knowledge.PATTERNS_PATH.read_text(encoding="utf-8"))
        self.assertEqual(len(data["youtube_discovery_queries"]), 2)
        self.assertEqual(len(data["workflow_references"]), 4)
        self.assertTrue(all(
            topic["implemented_by_skill"] is False
            and topic["validation"] and topic["source"].startswith("https://")
            for topic in data["workflow_references"]
        ))
        modular = next(
            row for row in knowledge.recommend_patterns(plan(), limit=8)
            if row["id"] == "modular_tileable"
        )
        self.assertIn(
            "https://www.youtube.com/watch?v=JXHsegWYaHY",
            modular["sources"],
        )

    def test_user_video_playlists_extend_research_and_pattern_advice(self):
        skill_root = knowledge.PATTERNS_PATH.parent.parent
        notes = (
            skill_root / "references/user-video-playlists-20261030.md"
        ).read_text(encoding="utf-8")
        skill = (skill_root / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("user-video-playlists-20261030.md", skill)
        video_ids = (
            "NuzVNLc6Hi0", "LfGOywTuFnk", "h3zceLuCNoM",
            "H2Pd20UjiTs", "_KIzlfOg3v0", "ECCiOjfIjXs",
            "43gxIi6WrYU"
        )
        self.assertTrue(all(video_id in notes for video_id in video_ids))
        data = json.loads(knowledge.PATTERNS_PATH.read_text(encoding="utf-8"))
        new_source = data["user_supplied_video_research"]
        self.assertEqual(len(new_source["videos"]), 7)
        self.assertEqual(len(new_source["playlists"]), 2)
        all_patterns = {r["id"] for r in knowledge.load_design_patterns()}
        self.assertTrue({
            "progression_smelting_tiers", "main_bus_taps",
            "city_block_boundaries", "megabase_repeated_cells"
        } <= all_patterns)
        simple = {row["id"] for row in knowledge.recommend_patterns(
            plan(), limit=16
        )}
        self.assertIn("progression_smelting_tiers", simple)
        self.assertNotIn("city_block_boundaries", simple)
        multi = {row["id"] for row in knowledge.recommend_patterns(
            plan(ingredients=[
                {"name": "iron", "type": "item"},
                {"name": "copper", "type": "item"}
            ]), limit=16
        )}
        self.assertIn("main_bus_taps", multi)
        large = {row["id"] for row in knowledge.recommend_patterns(
            plan(count=32), limit=16
        )}
        self.assertIn("city_block_boundaries", large)
        self.assertIn("megabase_repeated_cells", large)

    def test_school_and_tips_sources_are_versioned_advisory_data(self):
        base = knowledge.PATTERNS_PATH.parent.parent
        skill = (base / "SKILL.md").read_text(encoding="utf-8")
        school = (base / "references/factorio-school-trupen-playlists-20261030.md").read_text(encoding="utf-8")
        tips = (base / "references/five-factory-tips-videos-20261030.md").read_text(encoding="utf-8")
        self.assertIn("factorio-school-trupen-playlists-20261030.md", skill)
        self.assertIn("five-factory-tips-videos-20261030.md", skill)
        for video in ("u-AFp_gZ3x0", "GJcV18QzKWI",
                      "2smJOtPXhIU", "vPdUjLqC15Q", "kFkv3lk9Ijs"):
            self.assertIn(video, tips)
        for playlist in ("PLdmTzXEEUupTNeJEZ68zdTbgdZ8bE8zBg",
                         "PLdmTzXEEUupQhHvpiLLnlHEzsAp1dbRBZ",
                         "PLdmTzXEEUupTMPNlxYegNu3csfiKSUSx6"):
            self.assertIn(playlist, school)
        data = json.loads(knowledge.PATTERNS_PATH.read_text(encoding="utf-8"))
        self.assertEqual(len(data["factorio_school_research"]["examples"]), 7)
        self.assertEqual(len(data["trupen_playlist_research"]["playlists"]), 3)
        self.assertEqual(len(data["five_factory_tips_videos"]["video_ids"]), 5)
        self.assertTrue(all(
            row["url"].startswith("https://www.factorio.school/view/")
            and "version" in row
            for row in data["factorio_school_research"]["examples"]
        ))
        self.assertEqual(
            len(knowledge.load_design_patterns()), 23
        )

    def test_human_benchmark_uses_real_measurements_not_looks(self):
        skill_root = knowledge.PATTERNS_PATH.parent.parent
        guide = (skill_root / "references/human-quality-benchmark-20261031.md").read_text()
        self.assertIn("human-quality-benchmark-20261031.md",
                      (skill_root / "SKILL.md").read_text())
        self.assertIn("https://arxiv.org/abs/2310.01505", guide)
        self.assertIn("https://mods.factorio.com/mod/blueprint-from-helmod/changelog", guide)
        self.assertIn("production rate", guide.lower())
        self.assertIn("same", guide.lower())
        self.assertIn("No superiority verdict", guide)

    def test_simple_smelting_recommends_rated_feed_without_fluid(self):
        options = knowledge.recommend_patterns(plan(), limit=10)
        names = {entry["id"] for entry in options}
        self.assertIn("dedicated_input_lanes", names)
        self.assertIn("shared_lane_row", names)
        self.assertNotIn("fluid_ports_network", names)
        self.assertNotIn("parallel_ingredients", names)
        self.assertTrue(all(entry["proof"] == "not_routed_or_physically_verified"
                            for entry in options))

    def test_multi_input_fluid_byproducts_patterns(self):
        ingredients = [
            {"name": "ore", "type": "item"},
            {"name": "fuel", "type": "item"},
            {"name": "water", "type": "fluid"}]
        products = [
            {"name": "iron-plate", "type": "item"},
            {"name": "slag", "type": "item"}]
        options = knowledge.recommend_patterns(
            plan(ingredients=ingredients, products=products), limit=10)
        names = {entry["id"] for entry in options}
        self.assertIn("parallel_ingredients", names)
        self.assertIn("fluid_ports_network", names)
        self.assertIn("byproduct_closed_loop", names)
        self.assertNotIn("shared_lane_row", names)

    def test_custom_inserter_rule_from_observed_prototype(self):
        infra = [{"name": "observed-long-arm", "type": "inserter",
                  "allow_custom_vectors": True}]
        options = knowledge.recommend_patterns(plan(), infra, limit=10)
        self.assertIn("custom_inserter_reach", {x["id"] for x in options})

    def test_incomplete_recipe_has_no_hallucinated_advice(self):
        p = plan()
        p["recipe"].pop("ingredients")
        self.assertEqual(knowledge.recommend_patterns(p), [])

    def test_malformed_rules_fail_closed(self):
        with tempfile.TemporaryDirectory() as folder:
            dest = Path(folder) / "patterns.json"
            dest.write_text(json.dumps({"schema_version": 1, "candidate_patterns": [
                {"id": "bad", "title": "bad", "priority": 50,
                 "when": {"execute_python_min": 1}, "verify": ["anything"]}]}))
            knowledge.load_design_patterns.cache_clear()
            with patch.object(knowledge, "PATTERNS_PATH", dest):
                self.assertEqual(knowledge.load_design_patterns(), ())
            knowledge.load_design_patterns.cache_clear()

    def test_design_engine_includes_safe_skill_recommendations(self):
        output = generate_draft(plan())
        self.assertIn("design_guidance", output)
        self.assertIn("dedicated_input_lanes",
                      [x["id"] for x in output["design_guidance"]])
        self.assertTrue(all(x["confidence"] == "research_pattern_only"
                            for x in output["design_guidance"]))
        self.assertTrue(output["status"].startswith("draft_"))
        self.assertIn("NOT verified", " ".join(output["warnings"]))


if __name__ == "__main__":
    unittest.main()

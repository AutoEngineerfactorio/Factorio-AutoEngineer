"""Tests for the observed research model and the research observation reader.

The document shape used here mirrors the **observed** live export of the
``autoengineer-input_2.1.25`` mod, captured from the Pyanodons 2.1.23
profile (``script-output/autoengineer/research/current.json``). Every field
name and value type matches that capture.
"""
from __future__ import annotations

import json
import os
import sys
import time
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "agent"))

from research_model import (
    AVAILABLE,
    BLOCKED,
    DISABLED,
    QUEUED,
    RESEARCHED,
    UNKNOWN,
    ResearchDataError,
    ResearchModel,
)
from research_observation import (
    ResearchObservationError,
    build_observation,
    load_research_observation,
    matches_marker,
    read_catalog_marker,
)


def technology(name: str, **overrides) -> dict:
    """One observed technology record."""
    record = {
        "name": name,
        "researched": False,
        "enabled": True,
        "visible": False,
        "level": 1,
        "prerequisites": [],
        "ingredients": [{"name": "automation-science-pack", "amount": 1}],
        "count": 100,
        "time": 600.0,
    }
    record.update(overrides)
    return record


def document(*technologies, **overrides) -> dict:
    """One observed research document."""
    payload = {
        "save_id": "9464-519638285",
        "mod_signature": "base=2.1.23;autoengineer-input=2.1.23",
        "tick": 217140,
        "active": None,
        "progress": 0,
        "queue": [],
        "technologies": list(technologies),
    }
    payload.update(overrides)
    return payload


class TechnologyParsingTests(unittest.TestCase):
    def test_observed_fields_are_parsed(self):
        model = ResearchModel.from_observation(document(
            technology("automation", researched=True, level=1)))
        record = model.technologies["automation"]
        self.assertTrue(record.researched)
        self.assertTrue(record.enabled)
        self.assertEqual(record.level, 1)
        self.assertEqual(record.count, 100)
        self.assertEqual(record.time, 600.0)
        self.assertEqual(record.ingredients[0].name, "automation-science-pack")
        self.assertEqual(record.ingredients[0].amount, 1)

    def test_a_repeatable_technology_is_recognised_by_its_level(self):
        model = ResearchModel.from_observation(document(
            technology("artillery-shell-range-10", level=10)))
        self.assertTrue(model.technologies["artillery-shell-range-10"].is_repeatable)

    def test_multiple_science_packs_are_kept_separately(self):
        model = ResearchModel.from_observation(document(technology(
            "acrylic", ingredients=[
                {"name": "automation-science-pack", "amount": 10},
                {"name": "py-science-pack-1", "amount": 6},
            ])))
        record = model.technologies["acrylic"]
        self.assertEqual(len(record.ingredients), 2)
        self.assertEqual(record.total_ingredients, 16)

    def test_a_malformed_ingredient_is_dropped_not_invented(self):
        model = ResearchModel.from_observation(document(technology(
            "x", ingredients=[{"name": "pack", "amount": "many"},
                              {"amount": 3}, "junk",
                              {"name": "good", "amount": 2}])))
        record = model.technologies["x"]
        self.assertEqual([i.name for i in record.ingredients], ["good"])

    def test_a_record_without_a_name_is_ignored(self):
        model = ResearchModel.from_observation(document(
            technology("real"), {"researched": True}))
        self.assertEqual(list(model.technologies), ["real"])

    def test_a_duplicated_technology_is_rejected(self):
        with self.assertRaises(ResearchDataError):
            ResearchModel.from_observation(document(
                technology("dup"), technology("dup")))

    def test_a_document_without_technologies_is_rejected(self):
        with self.assertRaises(ResearchDataError):
            ResearchModel.from_observation({"save_id": "1"})
        with self.assertRaises(ResearchDataError):
            ResearchModel.from_observation({"technologies": "not-a-list"})

    def test_an_oversized_technology_list_is_rejected(self):
        payload = document(*[technology(f"t{index}") for index in range(16385)])
        with self.assertRaises(ResearchDataError):
            ResearchModel.from_observation(payload)


class DerivedStateTests(unittest.TestCase):
    def setUp(self):
        self.model = ResearchModel.from_observation(document(
            technology("automation", researched=True),
            technology("logistics", prerequisites=["automation"]),
            technology("electronics", prerequisites=["logistics"]),
            technology("locked-down", enabled=False),
            technology("queued-one", prerequisites=["automation"]),
            queue=["queued-one"],
        ))

    def test_a_researched_technology_is_reported_as_researched(self):
        self.assertEqual(self.model.state_of("automation").state, RESEARCHED)

    def test_a_technology_whose_prerequisites_are_met_is_available(self):
        state = self.model.state_of("logistics")
        self.assertEqual(state.state, AVAILABLE)
        self.assertTrue(state.is_queueable)

    def test_a_technology_with_an_unmet_prerequisite_is_blocked(self):
        state = self.model.state_of("electronics")
        self.assertEqual(state.state, BLOCKED)
        self.assertEqual(state.missing_prerequisites, ("logistics",))

    def test_a_disabled_technology_is_reported_as_disabled(self):
        self.assertEqual(self.model.state_of("locked-down").state, DISABLED)

    def test_a_queued_technology_is_reported_as_queued(self):
        self.assertEqual(self.model.state_of("queued-one").state, QUEUED)

    def test_an_unobserved_technology_is_unknown_not_available(self):
        state = self.model.state_of("never-heard-of-it")
        self.assertEqual(state.state, UNKNOWN)
        self.assertFalse(state.is_queueable)

    def test_an_unobserved_prerequisite_blocks_instead_of_being_assumed(self):
        model = ResearchModel.from_observation(document(
            technology("needs-missing", prerequisites=["absent-tech"])))
        state = model.state_of("needs-missing")
        self.assertEqual(state.state, BLOCKED)
        self.assertEqual(state.unresolved_prerequisites, ("absent-tech",))
        self.assertEqual(state.missing_prerequisites, ())

    def test_counts_cover_every_derived_state(self):
        counts = self.model.counts()
        self.assertEqual(counts[RESEARCHED], 1)
        self.assertEqual(counts[AVAILABLE], 1)
        self.assertEqual(counts[BLOCKED], 1)
        self.assertEqual(counts[DISABLED], 1)
        self.assertEqual(counts[QUEUED], 1)

    def test_grouping_lists_every_technology_once(self):
        grouped = self.model.by_state()
        listed = [name for names in grouped.values() for name in names]
        self.assertEqual(sorted(listed), sorted(self.model.technologies))


class SearchAndSortTests(unittest.TestCase):
    def setUp(self):
        self.model = ResearchModel.from_observation(document(
            technology("automation", researched=True, time=100.0),
            technology("advanced-circuitry", time=900.0, level=2),
            technology("zzz-last", time=50.0),
        ))

    def test_search_matches_case_insensitively(self):
        found = self.model.search("CIRCUIT")
        self.assertEqual([item.name for item in found], ["advanced-circuitry"])

    def test_search_can_be_restricted_to_states(self):
        found = self.model.search(states=[RESEARCHED])
        self.assertEqual([item.name for item in found], ["automation"])

    def test_an_unknown_state_filter_returns_nothing(self):
        self.assertEqual(self.model.search(states=["Nonsense"]), [])

    def test_sorting_by_cost_uses_the_observed_time(self):
        found = self.model.search(sort="cost")
        self.assertEqual([item.name for item in found],
                         ["zzz-last", "automation", "advanced-circuitry"])

    def test_sorting_by_level_puts_the_highest_level_first(self):
        found = self.model.search(sort="level")
        self.assertEqual(found[0].name, "advanced-circuitry")

    def test_sorting_by_state_groups_the_states(self):
        found = self.model.search(sort="state")
        self.assertEqual(found[0].state, RESEARCHED)


class DependencyTests(unittest.TestCase):
    def setUp(self):
        self.model = ResearchModel.from_observation(document(
            technology("automation", researched=True),
            technology("logistics", prerequisites=["automation"]),
            technology("circuit", prerequisites=["logistics"]),
        ))

    def test_the_dependency_chain_lists_prerequisites_in_order(self):
        chain = self.model.dependency_chain("circuit")
        self.assertEqual(chain, ["automation", "logistics"])

    def test_dependents_lists_the_technologies_that_need_a_technology(self):
        self.assertEqual(self.model.dependents("automation"), ["logistics"])

    def test_a_cycle_terminates_instead_of_hanging(self):
        model = ResearchModel.from_observation(document(
            technology("a", prerequisites=["b"]),
            technology("b", prerequisites=["a"]),
        ))
        # The root is not one of its own prerequisites; the cycle is broken
        # by refusing to revisit a name.
        self.assertEqual(model.dependency_chain("a"), ["b"])

    def test_the_chain_is_bounded(self):
        model = ResearchModel.from_observation(document(
            *[technology(f"t{index}", prerequisites=[f"t{index + 1}"])
               for index in range(50)],
            technology("t50"),
        ))
        self.assertLessEqual(len(model.dependency_chain("t0", limit=5)), 5)


class ObservationReaderTests(unittest.TestCase):
    def setUp(self):
        self._tmp = TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.research = (self.root / "script-output" / "autoengineer" /
                         "research" / "current.json")
        self.research.parent.mkdir(parents=True, exist_ok=True)
        self.catalog = (self.root / "script-output" / "autoengineer" /
                        "catalog" / "current.json")
        self.catalog.parent.mkdir(parents=True, exist_ok=True)
        self.addCleanup(self._tmp.cleanup)

    def _write_research(self, payload: dict) -> None:
        self.research.write_text(json.dumps(payload), encoding="utf-8")

    def _write_marker(self, payload: dict) -> None:
        self.catalog.write_text(json.dumps(payload), encoding="utf-8")

    def test_a_matching_observation_is_accepted(self):
        self._write_research(document(technology("automation", researched=True)))
        self._write_marker({"save_id": "9464-519638285",
                            "mod_signature": "base=2.1.23;autoengineer-input=2.1.23"})
        observation = load_research_observation(self.root)
        self.assertIn("automation", observation.model.technologies)
        self.assertFalse(observation.is_stale)

    def test_an_observation_of_another_save_is_rejected(self):
        self._write_research(document(technology("automation")))
        self._write_marker({"save_id": "other-save",
                            "mod_signature": "base=2.1.23;autoengineer-input=2.1.23"})
        with self.assertRaises(ResearchObservationError):
            load_research_observation(self.root)

    def test_an_observation_of_another_mod_set_is_rejected(self):
        self._write_research(document(technology("automation")))
        self._write_marker({"save_id": "9464-519638285",
                            "mod_signature": "base=2.1.23;different-mod=1.0"})
        with self.assertRaises(ResearchObservationError):
            load_research_observation(self.root)

    def test_a_missing_catalog_marker_rejects_a_strict_read(self):
        self._write_research(document(technology("automation")))
        with self.assertRaises(ResearchObservationError):
            load_research_observation(self.root)
        # The observation is still usable while the catalog is generating.
        observation = load_research_observation(self.root, require_marker=False)
        self.assertIn("automation", observation.model.technologies)

    def test_a_stale_observation_is_rejected(self):
        self._write_research(document(technology("automation")))
        self._write_marker({"save_id": "9464-519638285",
                            "mod_signature": "base=2.1.23;autoengineer-input=2.1.23"})
        old = time.time() - 600.0
        os.utime(self.research, (old, old))
        with self.assertRaises(ResearchObservationError):
            load_research_observation(self.root)

    def test_an_observation_without_a_save_id_is_rejected(self):
        self._write_research({"technologies": [], "mod_signature": "x"})
        with self.assertRaises(ResearchObservationError):
            build_observation({"technologies": [], "mod_signature": "x"},
                              path=self.research)

    def test_an_observation_without_a_mod_signature_is_rejected(self):
        with self.assertRaises(ResearchObservationError):
            build_observation({"technologies": [], "save_id": "1"},
                              path=self.research)

    def test_a_missing_file_is_reported_not_silently_empty(self):
        with self.assertRaises(ResearchObservationError):
            load_research_observation(self.root)

    def test_broken_json_is_reported(self):
        self.research.write_text("{not json", encoding="utf-8")
        with self.assertRaises(ResearchObservationError):
            load_research_observation(self.root)

    def test_the_marker_reader_returns_none_for_a_broken_marker(self):
        self.catalog.write_text("{not json", encoding="utf-8")
        self.assertIsNone(read_catalog_marker(self.root))

    def test_matches_marker_requires_both_identifiers(self):
        self._write_research(document(technology("automation")))
        self._write_marker({"save_id": "9464-519638285",
                            "mod_signature": "base=2.1.23;autoengineer-input=2.1.23"})
        observation = build_observation(
            json.loads(self.research.read_text(encoding="utf-8")),
            path=self.research)
        self.assertTrue(matches_marker(observation, read_catalog_marker(self.root)))
        self.assertFalse(matches_marker(observation, None))
        self.assertFalse(matches_marker(observation, {"save_id": "9464-519638285"}))


class ExporterDocumentShapeTests(unittest.TestCase):
    """The model must read the current exporter's document shape."""

    def test_the_visibility_flag_is_read_from_its_documented_name(self):
        model = ResearchModel.from_observation(document(
            technology("automation", researched=True,
                       visible_when_disabled=True)))
        self.assertTrue(model.technologies["automation"].visible_when_disabled)
        self.assertTrue(model.technologies["automation"].visible)

    def test_the_older_visibility_name_is_still_accepted(self):
        """An observation written before the rename keeps working."""
        model = ResearchModel.from_observation(document(
            technology("automation", researched=True, visible=True)))
        self.assertTrue(model.technologies["automation"].visible)

    def test_the_repeatable_fields_are_read(self):
        model = ResearchModel.from_observation(document(
            technology("automation", max_level=5, upgrade=True,
                       repeatable=False)))
        record = model.technologies["automation"]
        self.assertEqual(record.max_level, 5)
        self.assertTrue(record.upgrade)
        self.assertFalse(record.is_repeatable)

    def test_an_unbounded_technology_is_repeatable_without_a_bound(self):
        model = ResearchModel.from_observation(document(
            technology("automation", max_level=None, upgrade=True,
                       repeatable=True)))
        record = model.technologies["automation"]
        self.assertIsNone(record.max_level)
        self.assertTrue(record.is_repeatable)

    def test_a_missing_repeatable_flag_falls_back_to_the_level(self):
        model = ResearchModel.from_observation(document(
            technology("automation", level=3)))
        self.assertIsNone(model.technologies["automation"].repeatable)
        self.assertTrue(model.technologies["automation"].is_repeatable)

    def test_the_unlock_map_is_read_from_the_document(self):
        payload = document(technology("automation", researched=True))
        payload["unlocks"] = {"automation": {
            "recipes": ["advanced-gear", "basic-gear"],
            "qualities": ["legendary"], "locations": []}}
        model = ResearchModel.from_observation(payload)
        self.assertEqual(model.unlock_names("automation"),
                         ("advanced-gear", "basic-gear"))

    def test_the_older_plain_unlock_list_is_still_accepted(self):
        payload = document(technology("automation", researched=True))
        payload["unlocks"] = {"automation": ["advanced-gear"]}
        model = ResearchModel.from_observation(payload)
        self.assertEqual(model.unlock_names("automation"), ("advanced-gear",))


class LiveCaptureShapeTests(unittest.TestCase):
    """The model must accept the shape of the real captured export."""

    CAPTURE = Path(__file__).resolve().parents[1] / (
        ".local/factorio-profiles/pyanodons-2-1-23/script-output/autoengineer/"
        "research/current.json")

    @unittest.skipUnless(CAPTURE.is_file(),
                         "live research capture is not present")
    def test_the_live_capture_models_without_error(self):
        document = json.loads(self.CAPTURE.read_text(encoding="utf-8"))
        model = ResearchModel.from_observation(document)
        self.assertGreater(len(model.technologies), 100)
        self.assertTrue(model.technologies)
        # Every prerequisite that the capture lists must itself be observed,
        # because the capture writes the whole technology table.
        for technology in model.technologies.values():
            for prerequisite in technology.prerequisites:
                self.assertIn(prerequisite, model.technologies)


if __name__ == "__main__":
    unittest.main()

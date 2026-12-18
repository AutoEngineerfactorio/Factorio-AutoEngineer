"""Offline research workspace and observed technology integration checks."""
from __future__ import annotations

import os
import sys
import tempfile
import unittest
from importlib import import_module
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "agent"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    QApplication: Any = import_module("PySide6.QtWidgets").QApplication
    ENABLED = True
except ImportError:
    QApplication = None
    ENABLED = False

from qt_catalog import catalog_snapshot
from research_model import (
    AVAILABLE,
    BLOCKED,
    RESEARCHED,
    ResearchModel,
    ResearchPlan,
    model_from_snapshot,
    observed_technologies,
    unlocks_from_snapshot,
)
from research_observation import build_observation

if ENABLED:
    from qt_research_queue import MAX_VISIBLE_ROWS, ResearchQueueWidget


def snapshot():
    return catalog_snapshot({
        "catalog_status": {"status": "ok", "page": 1, "total": 10},
        "capabilities": {
            "recipes": [{"name": "advanced-gear", "unlock_technologies": [
                {"name": "automation-2", "researched": False}]}],
            "research": ["automation"],
            "machines": [],
            "source_fingerprint": "test-fingerprint",
        },
    })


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


def observation_document(*technologies, **overrides) -> dict:
    """One observed research document."""
    payload = {
        "save_id": "9464-519638285",
        "mod_signature": "base=2.1.23;autoengineer-input=2.1.23",
        "tick": 217140,
        "active": "logistics",
        "progress": 0.25,
        "queue": ["logistics", "electronics"],
        "technologies": list(technologies),
    }
    payload.update(overrides)
    return payload


class ResearchPlanTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "plan.json"
        self.addCleanup(self.tmp.cleanup)

    def test_persistence_dedupe_order_and_removal(self):
        plan = ResearchPlan(self.path)
        self.assertTrue(plan.add("automation-2"))
        self.assertFalse(plan.add("automation-2"))
        self.assertTrue(plan.add("logistics"))
        plan.move(1, -1)
        self.assertEqual(ResearchPlan(self.path).queue, ["logistics", "automation-2"])
        plan.remove(0)
        self.assertEqual(ResearchPlan(self.path).queue, ["automation-2"])


class CatalogFallbackTests(unittest.TestCase):
    def test_only_observed_unlock_tech_is_searchable(self):
        techs = observed_technologies(snapshot())
        self.assertIn(("automation", "Researched"), techs)
        self.assertIn(("automation-2", "Not confirmed researched"), techs)
        self.assertNotIn(("made-up-research", "Not confirmed researched"), techs)

    def test_the_unlock_map_lists_the_observed_recipes(self):
        unlocks = unlocks_from_snapshot(snapshot())
        self.assertEqual(unlocks.get("automation-2"), ("advanced-gear",))

    def test_a_catalog_only_model_never_claims_a_technology_is_available(self):
        model = model_from_snapshot(snapshot())
        self.assertIsNotNone(model)
        assert model is not None
        # The catalog does not know the prerequisites, so an unresearched
        # technology must not be presented as queueable.
        self.assertFalse(model.state_of("automation-2").is_queueable)
        self.assertEqual(model.state_of("automation").state, RESEARCHED)


@unittest.skipUnless(ENABLED, "PySide6 unavailable")
class ResearchQueueWidgetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "plan.json"
        self.addCleanup(self.tmp.cleanup)

    def _widget(self) -> ResearchQueueWidget:
        widget = ResearchQueueWidget(queue_file=self.path)
        self.addCleanup(widget.close)
        return widget

    def test_ui_queue_does_not_touch_game(self):
        widget = self._widget()
        widget.set_snapshot(snapshot())
        self.assertGreaterEqual(widget.available.rowCount(), 2)
        names = [widget.available.item(i, 0).text()
                 for i in range(widget.available.rowCount())]
        widget.available.selectRow(names.index("automation-2"))
        widget.add_selected()
        self.assertEqual(widget.plan.queue, ["automation-2"])
        self.assertEqual(widget.queue_list.count(), 1)
        self.assertIn("plan only", widget.banner.text().lower())

    def test_the_observed_document_replaces_the_catalog_fallback(self):
        widget = self._widget()
        widget.set_snapshot(snapshot())
        widget.set_observation(build_observation(
            observation_document(
                technology("automation", researched=True),
                technology("logistics", prerequisites=["automation"]),
                technology("electronics", prerequisites=["logistics"]),
            ),
            path=Path(self.tmp.name) / "research.json"))
        names = [widget.available.item(i, 0).text()
                 for i in range(widget.available.rowCount())]
        self.assertIn("logistics", names)
        self.assertIn("electronics", names)
        # The catalog-only technology is no longer listed.
        self.assertNotIn("automation-2", names)

    def test_the_observed_states_are_rendered(self):
        widget = self._widget()
        widget.set_observation(build_observation(
            observation_document(
                technology("automation", researched=True),
                technology("logistics", prerequisites=["automation"]),
                technology("electronics", prerequisites=["logistics"]),
                technology("switched-off", enabled=False),
            ),
            path=Path(self.tmp.name) / "research.json"))
        states = {widget.available.item(i, 0).text():
                  widget.available.item(i, 1).text()
                  for i in range(widget.available.rowCount())}
        self.assertEqual(states["automation"], RESEARCHED)
        # The observation's queue lists logistics and electronics, so both are
        # reported as queued rather than merely available.
        self.assertEqual(states["logistics"], "Queued")
        self.assertEqual(states["electronics"], "Queued")
        self.assertEqual(states["switched-off"], "Disabled")

    def test_an_unqueued_available_technology_is_reported_as_available(self):
        widget = self._widget()
        widget.set_observation(build_observation(
            observation_document(
                technology("automation", researched=True),
                technology("logistics", prerequisites=["automation"]),
                technology("electronics", prerequisites=["logistics"]),
                technology("switched-off", enabled=False),
                queue=[],
                active=None,
            ),
            path=Path(self.tmp.name) / "research.json"))
        states = {widget.available.item(i, 0).text():
                  widget.available.item(i, 1).text()
                  for i in range(widget.available.rowCount())}
        self.assertEqual(states["logistics"], AVAILABLE)
        self.assertEqual(states["electronics"], BLOCKED)

    def test_the_details_show_the_observed_cost_and_prerequisites(self):
        widget = self._widget()
        widget.set_observation(build_observation(
            observation_document(
                technology("automation", researched=True),
                technology("logistics", prerequisites=["automation"],
                           count=250, time=1200.0,
                           ingredients=[
                               {"name": "automation-science-pack", "amount": 10},
                               {"name": "logistic-science-pack", "amount": 2}]),
            ),
            path=Path(self.tmp.name) / "research.json"))
        names = [widget.available.item(i, 0).text()
                 for i in range(widget.available.rowCount())]
        widget.available.selectRow(names.index("logistics"))
        text = widget.details.toPlainText()
        self.assertIn("automation-science-pack", text)
        self.assertIn("logistic-science-pack", text)
        self.assertIn("1200", text)
        self.assertIn("250", text)
        self.assertIn("automation", text)

    def test_the_dependency_tree_lists_the_prerequisites(self):
        widget = self._widget()
        widget.set_observation(build_observation(
            observation_document(
                technology("automation", researched=True),
                technology("logistics", prerequisites=["automation"]),
                technology("electronics", prerequisites=["logistics"]),
            ),
            path=Path(self.tmp.name) / "research.json"))
        names = [widget.available.item(i, 0).text()
                 for i in range(widget.available.rowCount())]
        widget.available.selectRow(names.index("electronics"))
        tree_names = [widget.tree.topLevelItem(i).text(0)
                      for i in range(widget.tree.topLevelItemCount())]
        self.assertIn("automation", tree_names)
        self.assertIn("logistics", tree_names)

    def test_the_search_filters_the_table(self):
        widget = self._widget()
        widget.set_observation(build_observation(
            observation_document(
                technology("automation", researched=True),
                technology("logistics", prerequisites=["automation"]),
                technology("electronics", prerequisites=["logistics"]),
            ),
            path=Path(self.tmp.name) / "research.json"))
        widget.search.setText("electron")
        names = [widget.available.item(i, 0).text()
                 for i in range(widget.available.rowCount())]
        self.assertEqual(names, ["electronics"])

    def test_a_state_filter_narrows_the_table(self):
        widget = self._widget()
        widget.set_observation(build_observation(
            observation_document(
                technology("automation", researched=True),
                technology("logistics", prerequisites=["automation"]),
                technology("electronics", prerequisites=["logistics"]),
            ),
            path=Path(self.tmp.name) / "research.json"))
        widget.state_buttons[RESEARCHED].setChecked(True)
        widget._toggle_state(RESEARCHED)
        names = [widget.available.item(i, 0).text()
                 for i in range(widget.available.rowCount())]
        self.assertEqual(names, ["automation"])

    def test_the_observed_game_queue_is_shown_separately_from_the_plan(self):
        widget = self._widget()
        widget.set_observation(build_observation(
            observation_document(
                technology("automation", researched=True),
                technology("logistics", prerequisites=["automation"]),
            ),
            path=Path(self.tmp.name) / "research.json"))
        rendered = [widget.game_queue.item(i).text()
                    for i in range(widget.game_queue.count())]
        self.assertTrue(any("logistics" in line for line in rendered))
        self.assertTrue(any("electronics" in line for line in rendered))
        self.assertTrue(any("logistics (active)" in line for line in rendered))
        # The local plan is empty; the observed queue is not the plan.
        self.assertEqual(widget.queue_list.count(), 0)
        self.assertIn("plan only", widget.banner.text().lower())

    def test_a_large_observed_set_does_not_render_every_row(self):
        technologies = [technology(f"tech-{index:04d}") for index in range(1200)]
        widget = self._widget()
        widget.set_observation(build_observation(
            observation_document(*technologies),
            path=Path(self.tmp.name) / "research.json"))
        self.assertEqual(widget.available.rowCount(), MAX_VISIBLE_ROWS)
        self.assertIn("1200 observed technologies", widget.status.text())

    def test_the_status_reports_the_observation_identity(self):
        widget = self._widget()
        widget.set_observation(build_observation(
            observation_document(technology("automation")),
            path=Path(self.tmp.name) / "research.json"))
        self.assertIn("9464-519638285", widget.status.text())


class ModelIntegrationTests(unittest.TestCase):
    def test_the_model_reads_the_observed_document_shape(self):
        model = ResearchModel.from_observation(observation_document(
            technology("automation", researched=True),
            technology("logistics", prerequisites=["automation"]),
        ))
        self.assertEqual(model.active, "logistics")
        self.assertEqual(model.progress, 0.25)
        self.assertEqual(model.queue, ("logistics", "electronics"))


if __name__ == "__main__":
    unittest.main()

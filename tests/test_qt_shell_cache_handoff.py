"""Guard against dropping completed compressed catalog frames."""
import unittest
from pathlib import Path


class CatalogHandoffSourceTest(unittest.TestCase):
    def test_compiled_dictionary_is_accepted(self):
        source = (Path(__file__).resolve().parents[1] / "agent/qt_shell.py").read_text(encoding="utf-8")
        self.assertIn("isinstance(pages, (list, dict))", source)
        self.assertIn('snapshot = replace(snapshot, status="assembled")', source)
        self.assertIn("self.recipe_widget().set_snapshot(snapshot)", source)
        self.assertIn('state="observed" if live else "stale"', source)
        self.assertIn('live_telemetry_matches(', source)
        self.assertIn('self._save_catalog_live = live', source)
        self.assertIn('root, max_pages=1, game_version=profile.game_version', source)
        self.assertNotIn('root, max_pages=0, game_version=profile.game_version', source)


if __name__ == "__main__":
    unittest.main()


class LiveCatalogPromotionTests(unittest.TestCase):
    def test_truncated_complete_page_set_is_not_reported_ready(self):
        import os
        import sys
        from types import SimpleNamespace
        from typing import Any, cast
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agent"))
        from qt_shell import ShellWindow

        snapshots = []
        banners = []
        pane = SimpleNamespace(set_snapshot=snapshots.append,
                               banner=SimpleNamespace(setText=banners.append))
        window = SimpleNamespace(
            _save_catalog_busy=False, _save_catalog_key=None,
            _save_catalog_pages=0, _save_catalog_live=False,
            profile_bar=SimpleNamespace(manager=SimpleNamespace(
                selected="py", restore_selection=lambda: "py")),
            catalog_widget=lambda: SimpleNamespace(set_pager=lambda _: None),
            recipe_widget=lambda: pane, research_widget=lambda: pane,
            blueprint_widget=lambda: SimpleNamespace(set_catalog_snapshot=lambda _: None),
            blueprint_workspace=lambda: SimpleNamespace(set_observed_catalog=lambda _: None),
            game_data_state=SimpleNamespace(setText=lambda _: None))
        frame = {
            "catalog_status": {"status": "ok", "total_count": 1,
                               "total_pages": 1, "page": 1},
            "capabilities": {"recipes": [{"name": "iron-plate", "enabled": True}],
                             "excluded": [], "research": [], "machines": [],
                             "truncated": True, "source_fingerprint": "fingerprint",
                             "game_version": "2.1.24"}}
        ShellWindow._apply_save_catalog(
            cast(Any, window), ("py", "save", "g1", 1, frame, True))
        self.assertFalse(snapshots[-1].complete)
        self.assertEqual(snapshots[-1].status, "partial")
        self.assertIn("not verified", banners[-1].lower())

    def test_live_completed_frame_promotes_and_offline_frame_stales(self):
        import os
        import sys
        from types import SimpleNamespace
        from typing import Any, cast

        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agent"))
        try:
            from qt_shell import ShellWindow
        except ImportError as exc:
            self.skipTest(f"Qt shell unavailable: {exc}")
        snapshots = []
        banners = []
        row = SimpleNamespace(set_snapshot=snapshots.append,
                              banner=SimpleNamespace(setText=banners.append))
        catalog = SimpleNamespace(set_pager=lambda _: None)
        blueprint = SimpleNamespace(set_catalog_snapshot=lambda _: None)
        workspace = SimpleNamespace(set_observed_catalog=lambda _: None)
        manager = SimpleNamespace(selected="py", restore_selection=lambda: "py")
        window = SimpleNamespace(
            _save_catalog_busy=False, _save_catalog_key=None,
            _save_catalog_pages=0, _save_catalog_live=False,
            profile_bar=SimpleNamespace(manager=manager),
            catalog_widget=lambda: catalog, recipe_widget=lambda: row,
            research_widget=lambda: row, blueprint_widget=lambda: blueprint,
            blueprint_workspace=lambda: workspace,
            game_data_state=SimpleNamespace(setText=lambda _: None),
        )
        frame = {
            "catalog_status": {
                "status": "ok", "total_count": 1, "total_pages": 1, "page": 1,
            },
            "capabilities": {
                "recipes": [{"name": "example", "enabled": True}],
                "excluded": [], "machines": [], "research": [],
                "source_fingerprint": "verified", "game_version": "2.1.23",
            },
        }
        ShellWindow._apply_save_catalog(cast(Any, window), ("py", "save", "g1", 1, frame, True))
        self.assertTrue(snapshots[-1].complete)
        self.assertEqual(snapshots[-1].state, "observed")
        ShellWindow._apply_save_catalog(cast(Any, window), ("py", "save", "g1", 1, frame, False))
        self.assertFalse(snapshots[-1].complete)
        self.assertEqual(snapshots[-1].state, "stale")

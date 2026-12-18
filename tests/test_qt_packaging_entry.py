"""Package the Qt shell as the primary executable, not the Tk launcher."""
import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_primary_gui_uses_qt_and_separate_worker():
    source = (ROOT / "packaging/AutoEngineer.spec").read_text(encoding="utf8")
    ast.parse(source)
    assert "gui = Analysis([str(agent / 'qt_desktop_entry.py')]" in source
    assert "worker_analysis = Analysis([str(agent / 'qt_worker_entry.py')]" in source
    assert "excludes=['tkinter']" in source
    assert "console=True" in source

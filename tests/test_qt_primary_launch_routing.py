"""Source launcher uses Qt and no Tk fallback is dispatched."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"agent"))
from app_runtime import component_command


def test_dashboard_routes_to_qt():
    cmd=component_command("dashboard")
    assert cmd[-1].endswith("qt_desktop_entry.py")
    assert "--component" not in cmd


def test_no_tk_source_launcher():
    assert not (ROOT/"agent/launcher_app.py").exists()
    assert (ROOT/"agent/qt_worker_entry.py").exists()

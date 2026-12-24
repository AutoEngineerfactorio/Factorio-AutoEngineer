"""The Training tab can start, follow and stop the dataset work."""
import os
import sys
import tempfile
import time
import unittest
from importlib import import_module
from pathlib import Path

import blueprint_dataset as dataset
import qt_dataset_controls as controls

qtw = import_module("PySide6.QtWidgets")


class DatasetControlTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = qtw.QApplication.instance() or qtw.QApplication([])

    def wait(self, done):
        end = time.monotonic() + 20
        while not done() and time.monotonic() < end:
            self.app.processEvents()
            time.sleep(0.02)
        self.assertTrue(done())

    def panel(self, code):
        panel = controls.DatasetControls(command=lambda modules: [sys.executable, "-u", "-c", code])
        self.addCleanup(panel.stop)
        return panel

    def test_it_shows_progress_and_stops(self):
        panel = self.panel("import time; print('building: 1 of 2'); time.sleep(60)")
        panel.start()
        self.wait(lambda: panel.status.text() == "building: 1 of 2")
        self.assertFalse(panel.start_button.isEnabled())
        panel.stop()
        self.wait(lambda: not panel.running())
        self.assertTrue(panel.start_button.isEnabled())
        self.assertIn("kept", panel.status.text())

    def test_a_failure_is_shown(self):
        panel = self.panel("print('no export yet'); raise SystemExit(1)")
        panel.start()
        self.wait(lambda: not panel.running())
        self.assertIn("no export yet", panel.status.text())

    def test_only_one_watcher_may_run(self):
        with tempfile.TemporaryDirectory() as folder:
            first = dataset.lock_home(Path(folder))
            self.assertIsNotNone(first)
            self.assertIsNone(dataset.lock_home(Path(folder)))
            if first:
                first.close()
            again = dataset.lock_home(Path(folder))
            self.assertIsNotNone(again)
            if again:
                again.close()

    def test_training_runs_behind_everything_else(self):
        script = Path(controls.__file__).with_name("low_priority.py")
        panel = self.panel("")
        with tempfile.TemporaryDirectory() as folder:
            probe = Path(folder) / "probe.py"
            probe.write_text(
                "import ctypes, os, subprocess, sys\n"
                "def level():\n"
                "    if os.name != 'nt': return os.nice(0)\n"
                "    k = ctypes.windll.kernel32\n"
                "    k.GetCurrentProcess.restype = ctypes.c_void_p\n"
                "    k.GetPriorityClass.argtypes = [ctypes.c_void_p]\n"
                "    return k.GetPriorityClass(k.GetCurrentProcess())\n"
                "if sys.argv[-1] == 'child': print(level())\n"
                "else: subprocess.run([sys.executable, __file__, 'child'])\n", "utf-8")
            panel.command = lambda modules: [sys.executable, "-u", str(script), str(probe)]
            panel.start()
            self.wait(lambda: not panel.running())
        self.assertEqual(panel.status.text(), "16384" if os.name == "nt" else "10")

    def test_the_arena_row_runs_the_arena_quietly(self):
        panel = controls.ArenaControls()
        self.addCleanup(panel.stop)
        self.assertEqual(panel.start_button.text(), "Start AI arena")
        self.assertTrue(panel.modules_box.isHidden())
        command = controls.arena_command()
        self.assertTrue(command[-2].endswith("low_priority.py"))
        self.assertTrue(command[-1].endswith("blueprint_arena.py"))

    def test_the_command_tests_every_layout(self):
        self.assertIn("--test", controls.dataset_command(False))
        self.assertIn("--modules", controls.dataset_command(True))


if __name__ == "__main__":
    unittest.main()

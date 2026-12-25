"""Start and stop dataset building and in-game testing from the Training tab."""
from __future__ import annotations

import os
import subprocess
import sys
from importlib import import_module
from pathlib import Path
from typing import Sequence

qtw = import_module("PySide6.QtWidgets")
qtc = import_module("PySide6.QtCore")

SCRIPT = Path(__file__).with_name("blueprint_dataset.py")
ARENA = Path(__file__).with_name("blueprint_arena.py")
QUIETLY = Path(__file__).with_name("low_priority.py")


def dataset_command(modules: bool) -> list[str]:
    """The watcher that builds every layout and tests it in the spare game."""
    command = [sys.executable, "-u", str(QUIETLY), str(SCRIPT), "--watch", "--test"]
    return command + ["--modules"] if modules else command


def arena_command(_modules: bool = False) -> list[str]:
    """Let the local AI design blueprints, measured in the spare game."""
    return [sys.executable, "-u", str(QUIETLY), str(ARENA)]


def stop_tree(pid: int) -> None:
    """End a process this panel started, with the test games it opened."""
    if os.name == "nt":
        subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True,
                       check=False, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


class DatasetControls(qtw.QWidget):
    """One row: start, stop and the latest thing the work said."""

    START = "Start training"
    TIP = ("Builds every item's layouts and tests them in a separate copy of Factorio. "
           "Keeps running and repeats when your recipes change.")
    IDLE = "Training is not running."
    OPTION = True

    def __init__(self, parent=None, *, command=dataset_command):
        super().__init__(parent)
        self.command = command
        self.process = None
        self.stopping = False
        row = qtw.QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        self.start_button = qtw.QPushButton(self.START)
        self.start_button.setToolTip(self.TIP)
        self.start_button.clicked.connect(self.start)
        self.stop_button = qtw.QPushButton("Stop")
        self.stop_button.setEnabled(False)
        self.stop_button.clicked.connect(self.stop)
        self.modules_box = qtw.QCheckBox("Also with modules and beacons")
        self.modules_box.setVisible(self.OPTION)
        self.status = qtw.QLabel(self.IDLE)
        self.status.setWordWrap(True)
        for widget in (self.start_button, self.stop_button, self.modules_box):
            row.addWidget(widget)
        row.addWidget(self.status, 1)
        if getattr(sys, "frozen", False):
            self.start_button.setEnabled(False)
            self.status.setText("Training runs only from the source version of the app.")
        application = qtc.QCoreApplication.instance()
        if application:
            application.aboutToQuit.connect(self.stop)

    def running(self) -> bool:
        return self.process is not None

    def start(self) -> None:
        if self.process is not None:
            return
        command: Sequence[str] = self.command(self.modules_box.isChecked())
        self.stopping = False
        self.process = qtc.QProcess(self)
        self.process.setProcessChannelMode(qtc.QProcess.MergedChannels)
        self.process.readyReadStandardOutput.connect(self._read)
        self.process.finished.connect(self._finished)
        self.process.errorOccurred.connect(self._failed)
        self.start_button.setEnabled(False)
        self.modules_box.setEnabled(False)
        self.stop_button.setEnabled(True)
        self.status.setText("Starting…")
        self.process.start(command[0], list(command[1:]))

    def _read(self) -> None:
        if self.process is None:
            return
        text = bytes(self.process.readAllStandardOutput().data()).decode("utf-8", "replace")
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        if lines:
            self.status.setText(lines[-1][:300])

    def stop(self) -> None:
        if self.process is None:
            return
        self.stopping = True
        process = self.process
        stop_tree(int(process.processId()))
        process.kill()
        process.waitForFinished(5000)

    def _failed(self, _error) -> None:
        if self.process is not None and self.process.state() == qtc.QProcess.NotRunning:
            self._finished(1)

    def _finished(self, code: int = 0, *_status) -> None:
        if self.process is None:
            return
        self._read()
        self.process = None
        self.start_button.setEnabled(True)
        self.modules_box.setEnabled(True)
        self.stop_button.setEnabled(False)
        if self.stopping:
            self.status.setText("Stopped. Finished work and test results are kept.")
        elif code:
            self.status.setText(f"Stopped with a problem: {self.status.text()}")


class ArenaControls(DatasetControls):
    """The same row for the arena, where the local AI designs the blueprints."""

    START = "Start AI arena"
    TIP = ("The local AI designs layouts for simple items, the spare game builds and measures each "
           "one, and every attempt is saved as data. Needs the local AI running (Launch game).")
    IDLE = "The AI arena is not running."
    OPTION = False

    def __init__(self, parent=None, *, command=arena_command):
        super().__init__(parent, command=command)

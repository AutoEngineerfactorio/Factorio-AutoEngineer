"""Local non-secret UI preferences and honest configuration status."""
from __future__ import annotations

import json
import os
from pathlib import Path

from PySide6.QtWidgets import QCheckBox, QLabel, QPushButton, QVBoxLayout, QWidget  # pyright: ignore[reportMissingImports]

ROOT=Path(__file__).resolve().parents[1]
PREF=ROOT/".local"/"qt-user-preferences.json"

def load_preferences()->dict:
    try:
        data=json.loads(PREF.read_text(encoding="utf-8"))
        if isinstance(data,dict) and type(data.get("start_maximized")) is bool:
            return {"start_maximized":data["start_maximized"]}
    except (ValueError,OSError):
        pass
    return {"start_maximized":False}

def save_preferences(data:dict)->None:
    value={"start_maximized":data["start_maximized"] is True}
    PREF.parent.mkdir(parents=True,exist_ok=True)
    import tempfile
    fd,tmp=tempfile.mkstemp(prefix="qt-preferences-",suffix=".tmp",dir=PREF.parent)
    try:
        with os.fdopen(fd,"w",encoding="utf-8") as f:
            json.dump(value,f,indent=2)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp,PREF)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)

class SettingsWorkspace(QWidget):
    def __init__(self):
        super().__init__()
        layout=QVBoxLayout(self)
        layout.setContentsMargins(24,20,24,20)
        layout.setSpacing(16)
        title=QLabel("Settings — AutoEngineer")
        title.setStyleSheet("font-size:20px;font-weight:700")
        layout.addWidget(title)
        self.start_maximized=QCheckBox("Open AutoEngineer maximized next time")
        self.start_maximized.setChecked(load_preferences()["start_maximized"])
        layout.addWidget(self.start_maximized)
        self.feedback=QLabel("")
        button=QPushButton("Save preferences")
        button.clicked.connect(self.save)
        layout.addWidget(button)
        layout.addWidget(self.feedback)
        for heading,detail in (
            ("Factorio and mod profiles","Universal profile management is under development. The launcher does not yet offer safe arbitrary modpack switching."),
            ("AI models","Provider selection and model credentials remain managed outside this screen; keys are never stored here."),
            ("Telemetry and performance","Observation scheduling and UPS safeguards are managed by the existing services; editable limits are not yet connected."),
            ("Safety and permissions","Game launch, Stop, and autonomous permissions remain locked until supervised controls are verified."),
        ):
            label=QLabel(f"<b>{heading}</b><p>{detail}</p>")
            label.setWordWrap(True)
            layout.addWidget(label)
        layout.addStretch()
    def save(self):
        try:
            save_preferences({"start_maximized":self.start_maximized.isChecked()})
            self.feedback.setText("Preferences saved locally. Restart to apply window startup.")
        except OSError:
            self.feedback.setText("Could not save preferences; settings unchanged.")

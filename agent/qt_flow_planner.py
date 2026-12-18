"""Editable observed production chains; optimization stays off the GUI thread."""
from __future__ import annotations

import json
import threading
from importlib import import_module
from pathlib import Path

from observed_flow import solve_observed_flow
from production_flow import FlowRequest

w = import_module("PySide6.QtWidgets")
c = import_module("PySide6.QtCore")


def parse_materials(text: str, divisor: float = 60) -> dict[str, float]:
    result = {}
    for line in text.splitlines():
        if not line.strip():
            continue
        name, separator, value = line.partition("=")
        name = name.strip()
        if not separator or not name.startswith(("item:", "fluid:")) or name in result:
            raise ValueError("Use one unique item:name = amount or fluid:name = amount per line")
        result[name] = float(value.strip()) / divisor
    return result


class FlowPlannerWidget(w.QWidget):
    finished = c.Signal(int, object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.snapshot = None
        self.last_result = None
        self._generation = 0
        self._busy = False
        root = w.QVBoxLayout(self)
        form = w.QFormLayout()
        self.output = w.QLineEdit()
        self.output.setPlaceholderText("item:prototype-name or fluid:prototype-name")
        self.rate = w.QDoubleSpinBox()
        self.rate.setRange(.01, 100000000)
        self.rate.setValue(60)
        self.rate.setSuffix(" / min")
        form.addRow("Output", self.output)
        form.addRow("Target", self.rate)
        self.rate_unit = w.QComboBox()
        self.rate_unit.addItems(["items/min", "items/s"])
        self.rate_unit.currentIndexChanged.connect(self._change_rate_unit)
        form.addRow("Rate unit", self.rate_unit)
        self.objective = w.QComboBox()
        self.objective.addItems([
            "Fewest machines", "Lowest working energy",
            "Lowest imported resources", "Least discarded surplus",
            "Minimize weighted selected resources"])
        form.addRow("Optimize", self.objective)
        root.addLayout(form)
        self.editors = {}
        for key, title in (("supplies", "Sustained inputs / min"),
                           ("surplus", "Allowed surplus removal / min"),
                           ("seeds", "Startup inventory (item counts, not rates)"),
                           ("weights", "Selected resource weights (material = weight)")):
            root.addWidget(w.QLabel(title))
            edit = w.QPlainTextEdit()
            edit.setPlaceholderText("item:prototype-name = amount")
            edit.setMaximumHeight(75)
            self.editors[key] = edit
            root.addWidget(edit)
        self.expected = w.QCheckBox("Allow known expected yields (not guaranteed output)")
        root.addWidget(self.expected)
        self.calculate_button = w.QPushButton("Solve production chain")
        self.calculate_button.clicked.connect(self.calculate)
        self.calculate_button.setEnabled(False)
        root.addWidget(self.calculate_button)
        saved = w.QHBoxLayout()
        self.save_button = w.QPushButton("Save plan")
        self.load_button = w.QPushButton("Load plan")
        self.save_button.clicked.connect(self.save_plan_dialog)
        self.load_button.clicked.connect(self.load_plan_dialog)
        saved.addWidget(self.save_button)
        saved.addWidget(self.load_button)
        root.addLayout(saved)
        self.summary = w.QLabel("Load a complete current catalog to plan production chains.")
        self.summary.setWordWrap(True)
        root.addWidget(self.summary)
        self.table = w.QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["Process / material", "Machines / flow", "Amount"])
        self.table.setEditTriggers(w.QAbstractItemView.NoEditTriggers)
        self.table.horizontalHeader().setStretchLastSection(True)
        root.addWidget(self.table, 1)
        self.finished.connect(self._finished)

    def _change_rate_unit(self, _index):
        per_second = self.rate_unit.currentIndex() == 1
        self.rate.setValue(self.rate.value() / 60 if per_second else self.rate.value() * 60)
        self.rate.setSuffix(" / s" if per_second else " / min")
        for key, caption in (("supplies", "Sustained inputs"), ("surplus", "Allowed surplus removal")):
            self.editors[key].setToolTip(f"{caption}: values are per {'second' if per_second else 'minute'}")

    def set_catalog(self, snapshot):
        self.snapshot = snapshot
        self._generation += 1
        self.last_result = None
        self.table.setRowCount(0)
        valid = bool(snapshot and snapshot.recipes and snapshot.machines
                     and (snapshot.state != "stale" or snapshot.status == "partial"))
        self.calculate_button.setEnabled(valid and not self._busy)
        self.summary.setText(
            ("Catalog ready." if snapshot.complete else
             "Partial catalog: estimates may omit unexported recipes.")
            + " Enter sustained inputs and explicit surplus limits."
            if valid else "Recipe and machine observations required.")

    def plan_state(self) -> dict:
        """Portable user inputs with catalog fingerprint for invalidation."""
        snapshot = self.snapshot
        if snapshot is None or not snapshot.source_fingerprint:
            raise ValueError("No observed catalog for plan")
        return {
            "schema": 1, "game_version": snapshot.game_version,
            "source_fingerprint": snapshot.source_fingerprint,
            "output": self.output.text(), "rate": self.rate.value(),
            "rate_unit": self.rate_unit.currentIndex(),
            "objective": self.objective.currentIndex(),
            "expected": self.expected.isChecked(),
            "editors": {key: editor.toPlainText()
                        for key, editor in self.editors.items()},
        }

    def restore_plan(self, data: dict) -> None:
        snapshot = self.snapshot
        if (not isinstance(data, dict) or snapshot is None
                or data.get("schema") != 1
                or data.get("game_version") != snapshot.game_version
                or data.get("source_fingerprint") != snapshot.source_fingerprint):
            raise ValueError("Saved plan requires its matching observed catalog")
        if (not isinstance(data.get("output"), str)
                or data.get("rate_unit") not in (0, 1)
                or data.get("objective") not in range(self.objective.count())
                or type(data.get("rate")) not in (int, float)
                or not .01 <= data["rate"] <= 100000000
                or type(data.get("expected")) is not bool
                or not isinstance(data.get("editors"), dict)
                or set(data["editors"]) != set(self.editors)
                or any(not isinstance(value, str) or len(value) > 100000
                       for value in data["editors"].values())):
            raise ValueError("Invalid saved plan")
        self.rate_unit.setCurrentIndex(data["rate_unit"])
        self.rate.setValue(data["rate"])
        self.output.setText(data["output"])
        self.objective.setCurrentIndex(data["objective"])
        self.expected.setChecked(data["expected"])
        for key, value in data["editors"].items():
            self.editors[key].setPlainText(value)

    def save_plan_dialog(self) -> None:
        try:
            state = self.plan_state()
            path, _ = w.QFileDialog.getSaveFileName(self, "Save production plan",
                                                   "", "AutoEngineer plan (*.json)")
            if path:
                Path(path).write_text(json.dumps(state, indent=2), encoding="utf-8")
        except (ValueError, OSError) as exc:
            self.summary.setText("Save failed: " + str(exc))

    def load_plan_dialog(self) -> None:
        path, _ = w.QFileDialog.getOpenFileName(self, "Load production plan",
                                               "", "AutoEngineer plan (*.json)")
        if not path:
            return
        try:
            file = Path(path)
            if file.stat().st_size > 1024 * 1024:
                raise ValueError("Plan file too large")
            self.restore_plan(json.loads(file.read_text(encoding="utf-8")))
        except (ValueError, OSError, TypeError, KeyError) as exc:
            self.summary.setText("Load failed: " + str(exc))

    def calculate(self):
        snapshot = self.snapshot
        if (self._busy or snapshot is None or not snapshot.recipes
                or not snapshot.machines
                or (snapshot.state == "stale" and snapshot.status != "partial")):
            return False
        try:
            factor = 1 if self.rate_unit.currentIndex() == 1 else 60
            request = FlowRequest({self.output.text().strip(): self.rate.value()/factor},
                {k: v * 60 / factor for k, v in parse_materials(self.editors["supplies"].toPlainText()).items()},
                {k: v * 60 / factor for k, v in parse_materials(self.editors["surplus"].toPlainText()).items()},
                parse_materials(self.editors["seeds"].toPlainText(), 1))
        except (ValueError, TypeError) as exc:
            self.summary.setText(str(exc))
            return False
        generation = self._generation
        expected = self.expected.isChecked()
        objective = ("machines", "power", "raw_resource", "waste",
                     "selected_resource")[self.objective.currentIndex()]
        try:
            weights = parse_materials(self.editors["weights"].toPlainText(), 1)
        except ValueError as exc:
            self.summary.setText(str(exc))
            return False
        self._busy = True
        self.calculate_button.setEnabled(False)
        self.summary.setText("Solving observed alternatives…")

        def work():
            try:
                result = solve_observed_flow(
                    snapshot, request, allow_expected=expected,
                    objective=objective, allow_partial=True,
                    selected_resources=weights)
            except Exception as exc:
                result = {"status": "unavailable", "reason": str(exc)}
            try:
                self.finished.emit(generation, result)
            except RuntimeError:
                pass  # Widget closed while the bounded solver was finishing.

        threading.Thread(target=work, name="production-flow", daemon=True).start()
        return True

    def _finished(self, generation, result):
        self._busy = False
        self.calculate_button.setEnabled(bool(
            self.snapshot and self.snapshot.recipes and self.snapshot.machines
            and (self.snapshot.state != "stale" or self.snapshot.status == "partial")))
        if generation != self._generation:
            return
        self.last_result = result
        rows = []
        for name, count in result.get("machines", {}).items():
            rows.append((name, "machines", str(count)))
        factor = 1 if self.rate_unit.currentIndex() == 1 else 60
        unit = "s" if factor == 1 else "min"
        for field, label in (("imports_per_second", f"input / {unit}"),
                             ("surplus_per_second", f"surplus / {unit}")):
            rows.extend((name, label, f"{amount*factor:g}") for name, amount in result.get(field, {}).items())
        self.table.setRowCount(len(rows))
        for row, values in enumerate(rows):
            for column, value in enumerate(values):
                self.table.setItem(row, column, w.QTableWidgetItem(value))
        message = result.get("reason") or result.get("scope", "")
        self.summary.setText(
            ("PARTIAL CATALOG - result cannot prove optimality.\n"
             if self.snapshot is not None and not self.snapshot.complete else "")
            + f"{result['status']} • {result.get('basis', 'no accepted solution')}\n{message}\n"
                             + result.get("assumptions", ""))

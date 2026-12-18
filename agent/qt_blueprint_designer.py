"""AI Helper blueprint draft designer backed by the observed R06 calculator.

This is the first physically explicit creator: user target, observed recipe,
observed machine, bounded throughput arithmetic and valid Factorio export.
A separate LLM layout-planning/transport validation pipeline is NOT present.
"""
from __future__ import annotations

import json
import math
import os
import tempfile
import threading
from importlib import import_module
from pathlib import Path
from typing import Any, Mapping

from blueprint_design_engine import generate_draft
from blueprint_stage_connector import connect_two_stages
from factory_blueprint_builder import build_factory_blueprint
from factory_stage_planner import plan_from_solver_result
from production_planner import (
    CatalogIndex,
    PlanRequest,
    PlanResult,
    build_index,
    plan_production,
)
from production_solver import compute_target_production
from qt_catalog import CatalogSnapshot
from qt_catalog_widget import unlocked_machines
from qt_recipe_planner import compatible_machines, product_targets
from recipe_chain_audit import audit_recipe_chain

qtw = import_module("PySide6.QtWidgets")
qtc = import_module("PySide6.QtCore")
Signal = qtc.Signal


class BlueprintDesigner(qtw.QWidget):
    generated = Signal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.snapshot: CatalogSnapshot | None = None
        self._recipes: list[dict[str, Any]] = []
        self._machines: list[dict[str, Any]] = []
        self.last_generated: dict[str, Any] | None = None
        self.stage_queue: list[dict[str, Any]] = []
        self.project: dict[str, Any] = {"schema": 1, "factory": None}
        self._index_cache: CatalogIndex | None = None
        self._index_cache_key: tuple[str | None, str | None] | None = None
        self._factory_thread: threading.Thread | None = None
        self._factory_cancel = threading.Event()
        self._factory_result: dict[str, Any] | None = None
        self._factory_error: str | None = None

        layout = qtw.QVBoxLayout(self)
        layout.setSpacing(10)
        heading = qtw.QLabel("CUSTOM BLUEPRINT CREATOR")
        heading.setObjectName("heading")
        layout.addWidget(heading)
        intro = qtw.QLabel(
            "Design from observed recipes, research availability and compatible machines. "
            "Exports editable Factorio blueprint DRAFTS. Full belt/fluid/power routing "
            "and actual LLM-generated layouts are not implemented.")
        intro.setObjectName("muted")
        intro.setWordWrap(True)
        layout.addWidget(intro)

        form = qtw.QFormLayout()
        self.search = qtw.QLineEdit()
        self.search.setObjectName("designerRecipeSearch")
        self.search.setPlaceholderText("What should the factory produce? Search any observed mod recipe")
        self.search.textChanged.connect(self.filter_recipes)
        form.addRow("Goal / search", self.search)

        self.recipe = qtw.QComboBox()
        self.recipe.setObjectName("designerRecipe")
        self.recipe.currentIndexChanged.connect(self._update_machines)
        form.addRow("Recipe", self.recipe)
        self.machine = qtw.QComboBox()
        self.machine.setObjectName("designerMachine")
        form.addRow("Machine", self.machine)
        self.target = qtw.QComboBox()
        form.addRow("Product", self.target)
        self.rate = qtw.QDoubleSpinBox()
        self.rate.setRange(0.01, 1e8)
        self.rate.setValue(120)
        self.rate.setSuffix(" / min")
        form.addRow("Target rate", self.rate)
        self.spacing = qtw.QSpinBox()
        self.spacing.setRange(4, 32)
        self.spacing.setValue(8)
        self.spacing.setToolTip("Machine clearances for observed layouts: "
                                "8 is the compact default; higher values "
                                "reserve more room for routing.")
        form.addRow("Layout clearance", self.spacing)
        self.columns = qtw.QSpinBox()
        self.columns.setRange(1, 12)
        self.columns.setValue(8)
        form.addRow("Machines / row", self.columns)
        self.inserter_choice = qtw.QComboBox()
        self.inserter_choice.addItem("Automatic — observed prototype positions", None)
        self.inserter_choice.currentIndexChanged.connect(self._update_custom_inserter)
        form.addRow("Inserter routing (single recipe)", self.inserter_choice)
        self.inserter_vector_inputs = {}
        for key, label_text, initial in (
                ("pickup_x", "Pickup X", 0), ("pickup_y", "Pickup Y", -1),
                ("drop_x", "Drop X", 0), ("drop_y", "Drop Y", 1.2)):
            field = qtw.QDoubleSpinBox()
            field.setRange(-16.3, 16.3)
            field.setDecimals(2)
            field.setSingleStep(0.25)
            field.setValue(initial)
            field.setEnabled(False)
            self.inserter_vector_inputs[key] = field
            form.addRow("Custom " + label_text, field)
        layout.addLayout(form)

        self.generate_button = qtw.QPushButton("Generate blueprint from observed plan")
        self.generate_button.setObjectName("tool")
        self.generate_button.clicked.connect(self.generate)
        layout.addWidget(self.generate_button)
        self.compare_button = qtw.QPushButton("Compare layout alternatives (draft only)")
        self.compare_button.setObjectName("tool")
        self.compare_button.clicked.connect(self.compare_layout_alternatives)
        self.compare_button.setEnabled(False)
        layout.addWidget(self.compare_button)
        self._last_planning_inputs = None
        self.inspect_button = qtw.QPushButton("Inspect ingredients and byproducts")
        self.inspect_button.clicked.connect(self.inspect_selected_recipe)
        layout.addWidget(self.inspect_button)
        self.add_stage_button = qtw.QPushButton("Add selected recipe to stage queue")
        self.add_stage_button.clicked.connect(self.add_selected_stage)
        layout.addWidget(self.add_stage_button)
        self.clear_stages_button = qtw.QPushButton("Clear stage queue")
        self.clear_stages_button.clicked.connect(self.clear_stage_queue)
        layout.addWidget(self.clear_stages_button)
        self.inspect_stages_button = qtw.QPushButton("Inspect stage dependencies")
        self.inspect_stages_button.clicked.connect(self.inspect_stage_queue_safe)
        layout.addWidget(self.inspect_stages_button)
        self.build_stages_button = qtw.QPushButton("Generate queued two-stage blueprint")
        self.build_stages_button.clicked.connect(self.generate_stage_queue_safe)
        layout.addWidget(self.build_stages_button)
        self.factory_button = qtw.QPushButton("Generate integrated multi-stage factory")
        self.factory_button.setObjectName("tool")
        self.factory_button.clicked.connect(self.generate_factory_safe)
        layout.addWidget(self.factory_button)
        self.cancel_button = qtw.QPushButton("Cancel factory generation")
        self.cancel_button.clicked.connect(self.cancel_factory_generation)
        self.cancel_button.setEnabled(False)
        layout.addWidget(self.cancel_button)
        self.save_project_button = qtw.QPushButton("Save factory project")
        self.save_project_button.clicked.connect(self.save_project_safe)
        layout.addWidget(self.save_project_button)
        self.load_project_button = qtw.QPushButton("Load factory project")
        self.load_project_button.clicked.connect(self.load_project_safe)
        layout.addWidget(self.load_project_button)
        self.status = qtw.QLabel("No observed recipe catalog loaded.")
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.preview = qtw.QPlainTextEdit()
        self.preview.setReadOnly(True)
        self.preview.setPlaceholderText("Calculated machine count, factory draft and limitations appear here")
        layout.addWidget(self.preview, 1)
        self.factory_view = qtw.QTreeWidget()
        self.factory_view.setColumnCount(5)
        self.factory_view.setHeaderLabels(
            ("Category", "Name", "Rate / capacity", "Destination", "Status"))
        self.factory_view.setObjectName("designerFactoryDetails")
        layout.addWidget(self.factory_view, 1)
        layout.addStretch(0)
        self.generate_button.setEnabled(False)
        self.factory_button.setEnabled(False)

    def set_snapshot(self, snapshot: CatalogSnapshot) -> None:
        self.snapshot = snapshot
        self._last_planning_inputs = None
        self.compare_button.setEnabled(False)
        self._index_cache = None
        self._index_cache_key = None
        self.filter_recipes()
        self._refresh_inserter_choices()

    def _refresh_inserter_choices(self) -> None:
        """Only expose custom-capable inserters whose placing item is unlocked."""
        snapshot = self.snapshot
        self.inserter_choice.blockSignals(True)
        self.inserter_choice.clear()
        self.inserter_choice.addItem("Automatic — observed prototype positions", None)
        if snapshot is not None:
            researched = set(snapshot.research)
            available = {part.get("name") for recipe in snapshot.recipes
                         if recipe.get("enabled") is True
                         and recipe.get("hidden") is not True
                         and (not recipe.get("unlock_technologies")
                              or any(isinstance(t, dict)
                                     and t.get("name") in researched
                                     for t in recipe["unlock_technologies"]))
                         for part in recipe.get("products", ())
                         if part.get("type", "item") == "item"}
            for row in sorted(snapshot.infrastructure,
                              key=lambda item: str(item.get("name", ""))):
                if (row.get("type") == "inserter"
                        and row.get("allow_custom_vectors") is True
                        and row.get("placed_by") in available
                        and isinstance(row.get("name"), str)):
                    self.inserter_choice.addItem(row["name"] + " — configurable",
                                                 dict(row))
        self.inserter_choice.blockSignals(False)
        self._update_custom_inserter()

    def _update_custom_inserter(self, *_args) -> None:
        data = self.inserter_choice.currentData()
        selected = isinstance(data, dict)
        for axis, field in self.inserter_vector_inputs.items():
            if selected:
                key = "inserter_pickup_position" if axis.startswith("pickup") else "inserter_drop_position"
                point = data.get(key) or {}
                if isinstance(point, dict):
                    value = point.get(axis[-1])
                    if (isinstance(value, (int, float)) and not isinstance(value, bool)
                            and math.isfinite(value)):
                        field.setValue(value)
            field.setEnabled(selected)

    def _observed_index(self) -> CatalogIndex:
        """Reuse the observed catalog index until its fingerprint changes."""
        snapshot = self.snapshot
        if snapshot is None:
            raise ValueError("No observed catalog loaded")
        key = (snapshot.source_fingerprint, snapshot.game_version)
        if self._index_cache is None or self._index_cache_key != key:
            self._index_cache = build_index(snapshot)
            self._index_cache_key = key
        return self._index_cache

    def filter_recipes(self) -> None:
        source = self.snapshot.recipes if self.snapshot else ()
        query = self.search.text().strip().casefold().replace(" ", "-")
        result = [dict(recipe) for recipe in source
                  if isinstance(recipe.get("name"), str)
                  and recipe.get("enabled") is True
                  and recipe.get("hidden") is not True
                  and query in recipe["name"].casefold()][:500]
        self._recipes = result
        self.recipe.blockSignals(True)
        self.recipe.clear()
        for recipe in result:
            label = recipe["name"]
            if recipe.get("enabled") is False:
                label += " [locked]"
            self.recipe.addItem(label)
        self.recipe.blockSignals(False)
        self._update_machines()
        self.status.setText(
            f"{len(result)} matching observed recipes shown "
            f"of {len(source)} loaded • "
            f"catalog: {self.snapshot.status if self.snapshot else 'unavailable'}.")

    def _update_machines(self, *_args) -> None:
        row = self.recipe.currentIndex()
        self.machine.clear()
        self.target.clear()
        self._machines = []
        if not 0 <= row < len(self._recipes):
            self.generate_button.setEnabled(False)
            return
        recipe = self._recipes[row]
        self._machines = [dict(m) for m in compatible_machines(
            recipe, unlocked_machines(self.snapshot) if self.snapshot else ())]
        for item in self._machines:
            self.machine.addItem(
                f"{item['name']} • speed {item.get('crafting_speed', 'unknown')}")
        for kind, name in product_targets(recipe):
            self.target.addItem(f"{kind}:{name}", (kind, name))
        if not self._machines:
            self.machine.addItem("No verified unlocked compatible machine")
        self.generate_button.setEnabled(
            bool(self._machines and self.target.count())
            and recipe.get("enabled") is True
            and recipe.get("hidden") is not True
            and self.snapshot is not None
            and bool(self.snapshot.source_fingerprint)
            and self.snapshot.planning_ready)
        # Multi-stage optimization remains stricter than a cached one-recipe draft.
        self.factory_button.setEnabled(self.generate_button.isEnabled()
                                       and self.snapshot is not None
                                       and self.snapshot.complete)

    def load_plan(self, plan: dict[str, Any]) -> bool:
        """Accept a complete, matching Recipes-page plan; report rejection."""
        if not isinstance(plan, dict):
            self.status.setText("Plan rejected: invalid production plan.")
            return False
        snapshot = self.snapshot
        if (snapshot is None or not snapshot.planning_ready
                or plan.get("source_fingerprint") != snapshot.source_fingerprint
                or plan.get("game_version") != snapshot.game_version
                or plan.get("status") != "estimated"
                or (plan.get("partial_catalog") is True) != (not snapshot.complete)):
            self.status.setText(
                "Plan rejected: catalog/version mismatch or incomplete calculation.")
            self.generate_button.setEnabled(False)
            return False
        name = str((plan.get("recipe") or {}).get("name") or "")
        known = next((row for row in snapshot.recipes if row.get("name") == name), None)
        if known is None or known.get("enabled") is not True:
            self.status.setText("Plan rejected: recipe not enabled in selected catalog.")
            self.generate_button.setEnabled(False)
            return False
        planned_machine = (plan.get("machine") or {}).get("name")
        if not any(row.get("name") == planned_machine
                   for row in unlocked_machines(snapshot)):
            self.status.setText("Plan rejected: machine is not verified unlocked.")
            self.generate_button.setEnabled(False)
            return False
        self.search.setText(name)
        for i, recipe in enumerate(self._recipes):
            if recipe["name"] == name:
                self.recipe.setCurrentIndex(i)
                break
        machine_name = (plan.get("machine") or {}).get("name")
        selected_machine = next((i for i, machine in enumerate(self._machines)
                                 if machine.get("name") == machine_name), None)
        if selected_machine is None:
            self.status.setText("Plan rejected: machine is incompatible with this recipe.")
            self.generate_button.setEnabled(False)
            return False
        self.machine.setCurrentIndex(selected_machine)
        target = plan.get("target") or {}
        selected_target = (target.get("type"), target.get("name"))
        matching = next((i for i in range(self.target.count())
                         if self.target.itemData(i) == selected_target), None)
        if matching is None:
            self.status.setText("Plan rejected: selected output not in observed recipe.")
            self.generate_button.setEnabled(False)
            return False
        self.target.setCurrentIndex(matching)
        per_minute = target.get("per_minute")
        if (not isinstance(per_minute, (int, float)) or isinstance(per_minute, bool)
                or not math.isfinite(per_minute)
                or not self.rate.minimum() <= per_minute <= self.rate.maximum()):
            self.status.setText("Plan rejected: invalid target production rate.")
            self.generate_button.setEnabled(False)
            return False
        self.rate.setValue(float(per_minute))
        if not self.generate_button.isEnabled():
            self.status.setText("Plan rejected: selected recipe or machine unavailable.")
            return False
        self.status.setText(
            f"Plan received for {name}. Ready to generate "
            + ("cached blueprint draft (live data not confirmed)."
               if not snapshot.complete else "blueprint."))
        return True

    def add_selected_stage(self) -> None:
        """Queue observed recipes for a multi-stage inspection."""
        index = self.recipe.currentIndex()
        if self.snapshot is None or not 0 <= index < len(self._recipes):
            self.status.setText("Select an observed recipe first.")
            return
        if len(self.stage_queue) >= 256:
            self.status.setText("Stage queue limit reached.")
            return
        self.stage_queue.append(dict(self._recipes[index]))
        self.status.setText(f"Stage queue: {len(self.stage_queue)} recipes")
        self.preview.setPlainText("\n".join(
            f"{i + 1}. {r['name']}" for i, r in enumerate(self.stage_queue)))

    def clear_stage_queue(self) -> None:
        self.stage_queue.clear()
        self.status.setText("Stage queue cleared.")
        self.preview.clear()

    def generate_stage_queue_safe(self) -> None:
        try:
            self.generate_stage_queue()
        except (ValueError, TypeError, OverflowError) as exc:
            self.status.setText("Cannot generate stage queue: " + str(exc)[:180])

    def generate_stage_queue(self) -> dict[str, Any]:
        """Build exactly two queued observed item stages through the connector."""
        snapshot = self.snapshot
        if snapshot is None or len(self.stage_queue) != 2:
            raise ValueError("Exactly two queued stages and a catalog are required")
        plans: list[dict[str, Any]] = []
        machines = tuple(unlocked_machines(snapshot))
        for recipe in self.stage_queue:
            compatible = compatible_machines(recipe, machines)
            if not compatible:
                raise ValueError("No unlocked machine for " + recipe["name"])
            machine = dict(compatible[0])
            speed = machine.get("crafting_speed")
            if not isinstance(speed, (int, float)) or isinstance(speed, bool) or not math.isfinite(speed) or speed <= 0:
                raise ValueError("Observed machine speed unavailable")
            targets = product_targets(recipe)
            if len(targets) != 1 or targets[0][0] != "item":
                raise ValueError("Two-stage item generator requires one output item per stage")
            kind, product = targets[0]
            estimate = compute_target_production(
                [recipe], kind, product, per_minute=self.rate.value(),
                machine_speed=float(speed), machine_name=machine["name"])
            if (estimate.status != "estimated" or estimate.machine_count is None
                    or estimate.machine_count <= 0):
                raise ValueError("Stage production rate was not estimable")
            plans.append({"recipe": recipe, "machine": machine,
                          "target": {"type": kind, "name": product,
                                     "per_minute": self.rate.value()},
                          "machine_count": math.ceil(estimate.machine_count),
                          "status": estimate.status,
                          "source_fingerprint": snapshot.source_fingerprint,
                          "game_version": snapshot.game_version})
        return self.generate_connected_stages(plans[0], plans[1])

    def inspect_stage_queue_safe(self) -> None:
        try:
            self.inspect_stage_queue()
        except ValueError as exc:
            self.status.setText(str(exc)[:180])

    def inspect_stage_queue(self) -> dict[str, Any]:
        """Inspect all selected stages without making buildability claims."""
        if not self.stage_queue:
            raise ValueError("Queue at least one observed stage")
        report = audit_recipe_chain(self.stage_queue)
        self.preview.setPlainText("\n".join(
            f"{e['producer'] + 1} -> {e['consumer'] + 1}: {e['material']}"
            for e in report["edges"]) or "No inter-stage material connections")
        self.status.setText("Stage dependencies inspected; routing NOT verified.")
        return report

    def inspect_selected_recipe(self) -> dict[str, Any] | None:
        """Show observed ingredients, products and byproduct candidates."""
        index = self.recipe.currentIndex()
        if not 0 <= index < len(self._recipes):
            self.status.setText("Choose an observed recipe first.")
            return None
        try:
            report = audit_recipe_chain([self._recipes[index]])
        except ValueError as exc:
            self.status.setText("Recipe inspection unavailable: " + str(exc)[:180])
            return None
        row = report["recipes"][0]
        lines = ["Recipe: " + row["name"], "Ingredients:"]
        lines.extend(f"  {name}: {amount:g} / craft"
                     for name, amount in sorted(row["inputs"].items()))
        lines.append("Products (including potential byproducts):")
        lines.extend(f"  {name}: {amount:g} / craft"
                     for name, amount in sorted(row["outputs"].items()))
        lines.append("Single-recipe inspection only; no routing or rate verified.")
        self.preview.setPlainText("\n".join(lines))
        self.status.setText("Observed recipe inspected; physical routing not verified.")
        return report

    def _populate_factory_view(self, payload: Mapping[str, Any]) -> None:
        """Show every physical planning category and its truthful status."""
        self.factory_view.clear()
        stages = payload.get("stages", ())
        connections = payload.get("connections", ())
        for stage in stages:
            self.factory_view.addTopLevelItem(qtw.QTreeWidgetItem([
                "Production stage", str(stage.get("recipe", "")),
                f"{stage.get('crafts_per_minute', 0):g} crafts/min",
                f"{stage.get('machine_count', 0)} × {stage.get('machine', '')}",
                str(stage.get("status", "planned")),
            ]))
        for connection in connections:
            rate = connection.get("per_minute", 0)
            self.factory_view.addTopLevelItem(qtw.QTreeWidgetItem([
                "Item transport", str(connection.get("material", "")),
                f"{rate:g}/min", str(connection.get("role", "")),
                "geometry planned; live flow not verified",
            ]))
        fluid = payload.get("fluid_preflight", {})
        self.factory_view.addTopLevelItem(qtw.QTreeWidgetItem([
            "Fluid network", "all fluids", str(fluid.get("ports", 0)),
            "isolated by fluid", str(fluid.get("status", "not_applicable")),
        ]))
        storage = payload.get("storage_preflight", {})
        self.factory_view.addTopLevelItem(qtw.QTreeWidgetItem([
            "Byproduct destination", "surplus outputs",
            str(len(storage.get("stores", ()))),
            "item storage" if storage.get("stores") else "missing",
            str(storage.get("status", "not_applicable")),
        ]))
        power = payload.get("power_preflight", {})
        self.factory_view.addTopLevelItem(qtw.QTreeWidgetItem([
            "Electrical network", "poles and generators",
            f"demand {power.get('estimated_demand_watts', 'unknown')}",
            f"capacity {power.get('generation_capacity_watts', 'unknown')}",
            str(power.get("status", "not_applicable")),
        ]))
        transport = payload.get("throughput_preflight", {})
        physical = transport.get("physical_parallel_transport", ())
        self.factory_view.addTopLevelItem(qtw.QTreeWidgetItem([
            "Physical transport", "parallel lanes",
            str(sum(len(route.get("lanes", ())) for route in physical)),
            str(len(physical)),
            str(transport.get("status", "unknown")),
        ]))
        throughput = payload.get("throughput_preflight", {})
        self.factory_view.addTopLevelItem(qtw.QTreeWidgetItem([
            "Production capacity", "item lanes",
            str(throughput.get("status", "unknown")),
            str(throughput.get("belt_prototype", "unknown")),
            "feasible" if throughput.get("capacity_feasible") else "unknown",
        ]))
        for warning in payload.get("warnings", ()):
            self.factory_view.addTopLevelItem(qtw.QTreeWidgetItem([
                "Warning", str(warning), "", "", "unverified",
            ]))
        for requirement in payload.get("plan", {}).get("startup_required", ()):
            self.factory_view.addTopLevelItem(qtw.QTreeWidgetItem([
                "Startup requirement", str(requirement), "", "initial stock",
                "required",
            ]))
        storage_report = payload.get("storage_preflight", {})
        self.factory_view.addTopLevelItem(qtw.QTreeWidgetItem([
            "Predicted blockage", "surplus outputs",
            str(storage_report.get("full_output_blockage", "unknown")),
            "finite storage", str(storage_report.get("overflow", "unknown")),
        ]))

    def update_project_rate(self, per_minute: float) -> None:
        """Edit the supported target rate and invalidate the stale blueprint."""
        if not isinstance(per_minute, (int, float)) or isinstance(per_minute, bool):
            raise ValueError("Target rate must be numeric")
        if not math.isfinite(float(per_minute)) or float(per_minute) <= 0:
            raise ValueError("Target rate must be positive")
        target = self.project.get("target")
        if not isinstance(target, dict):
            raise ValueError("No editable factory target")
        target["per_minute"] = float(per_minute)
        self.rate.setValue(float(per_minute))
        if isinstance(self.last_generated, dict):
            self.last_generated["status"] = "stale_after_rate_edit"
            self.last_generated["warnings"] = list(
                self.last_generated.get("warnings", ())) + [
                    "Target rate changed; regenerate before export."]
        self.status.setText("Target rate changed; regenerate the factory.")

    def save_project(self, path: str | Path) -> Path:
        """Atomically save the versioned Designer project to disk."""
        target = Path(path)
        if target.suffix.lower() != ".json":
            raise ValueError("Factory project files must use the .json suffix")
        payload = self.export_project()
        target.parent.mkdir(parents=True, exist_ok=True)
        handle, temporary_name = tempfile.mkstemp(
            prefix=target.name + ".", suffix=".tmp", dir=target.parent)
        temporary = Path(temporary_name)
        try:
            with os.fdopen(handle, "w", encoding="utf-8", newline="\n") as stream:
                json.dump(payload, stream, ensure_ascii=False, indent=2, sort_keys=True)
                stream.write("\n")
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, target)
        finally:
            temporary.unlink(missing_ok=True)
        return target

    def load_project(self, path: str | Path) -> dict[str, Any]:
        """Load and validate a saved Designer project."""
        source = Path(path)
        if source.suffix.lower() != ".json":
            raise ValueError("Factory project files must use the .json suffix")
        try:
            payload = json.loads(source.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as error:
            raise ValueError(f"Cannot load factory project: {error}") from error
        self.restore_project(payload)
        return payload

    def save_project_safe(self) -> None:
        try:
            path, _ = qtw.QFileDialog.getSaveFileName(
                self, "Save factory project", "", "Factorio Factory Project (*.json)")
            if path:
                saved = self.save_project(path)
                self.status.setText(f"Factory project saved to {saved}.")
        except (OSError, ValueError, TypeError) as error:
            self.status.setText(f"Cannot save factory project: {str(error)[:180]}")

    def load_project_safe(self) -> None:
        try:
            path, _ = qtw.QFileDialog.getOpenFileName(
                self, "Load factory project", "", "Factorio Factory Project (*.json)")
            if path:
                self.load_project(path)
                self.status.setText(f"Factory project loaded from {path}.")
        except (OSError, ValueError, TypeError) as error:
            self.status.setText(f"Cannot load factory project: {str(error)[:180]}")

    def export_project(self) -> dict[str, Any]:
        """Return the current Designer project without writing to disk."""
        if not isinstance(self.project, dict):
            raise ValueError("Designer project is unavailable")
        return {
            "schema": 1,
            "source_fingerprint": self.project.get("source_fingerprint"),
            "game_version": self.project.get("game_version"),
            "target": self.project.get("target"),
            "factory": self.project.get("factory"),
        }

    def restore_project(self, project: dict[str, Any]) -> None:
        """Restore a saved project only when it matches the observed catalog."""
        if not isinstance(project, dict) or project.get("schema") != 1:
            raise ValueError("Unsupported Designer project")
        snapshot = self.snapshot
        factory = project.get("factory")
        if (snapshot is None or not snapshot.complete
                or project.get("source_fingerprint") != snapshot.source_fingerprint
                or project.get("game_version") != snapshot.game_version
                or not isinstance(factory, dict)):
            raise ValueError("Project catalog fingerprint/version is stale")
        self.project = {
            "schema": 1,
            "source_fingerprint": snapshot.source_fingerprint,
            "game_version": snapshot.game_version,
            "target": project.get("target"),
            "factory": factory,
        }
        self.last_generated = factory
        self._populate_factory_view(factory)
        self.preview.setPlainText(
            f"Restored factory project: {len(factory.get('stages', []))} stages\n"
            "Restored project is NOT live buildability verified.")
        self.status.setText("Designer project restored from a matching catalog.")

    def generate_factory_safe(self) -> None:
        """Start integrated factory generation off the Qt UI thread."""
        if self._factory_thread is not None and self._factory_thread.is_alive():
            self.status.setText("Factory generation is already running.")
            return
        try:
            snapshot = self.snapshot
            if snapshot is None:
                raise ValueError("No observed catalog loaded")
            index = self._observed_index()
            machine = dict(self._machines[self.machine.currentIndex()])
            kind, product = self.target.currentData()
            rate = float(self.rate.value())
        except (ValueError, TypeError, OverflowError) as exc:
            self.status.setText("Cannot generate factory: " + str(exc)[:180])
            return
        self._factory_cancel.clear()
        self._factory_result = None
        self._factory_error = None
        self.factory_button.setEnabled(False)
        self.cancel_button.setEnabled(True)
        self.status.setText("Factory generation started in the background.")

        def work() -> None:
            try:
                if self._factory_cancel.is_set():
                    raise RuntimeError("Factory generation cancelled")
                request = PlanRequest(
                    target=product, target_type=kind, per_minute=rate,
                    manual_machine=(machine.get("name")
                                   if isinstance(machine.get("name"), str) else None))
                result = plan_production(index, request)
                if self._factory_cancel.is_set():
                    raise RuntimeError("Factory generation cancelled")
                payload = self.generate_factory_from_solver(result)
                self._factory_result = payload
            except Exception as error:
                self._factory_error = str(error)

        def finish() -> None:
            self.factory_button.setEnabled(True)
            self.cancel_button.setEnabled(False)
            if self._factory_error is not None:
                self.status.setText("Cannot generate factory: " + self._factory_error[:180])
            elif self._factory_result is not None:
                self.status.setText("Integrated multi-stage factory generated off the UI thread.")

        self._factory_thread = threading.Thread(target=work, daemon=True)
        self._factory_thread.start()
        qtc.QTimer.singleShot(0, finish)

    def cancel_factory_generation(self) -> None:
        """Request cancellation of the running factory generation."""
        self._factory_cancel.set()
        self.status.setText("Factory generation cancellation requested.")

    def generate_factory(self) -> dict[str, Any]:
        """Plan and build the complete observed production chain."""
        snapshot = self.snapshot
        if snapshot is None:
            raise ValueError("No observed catalog loaded")
        index = self._observed_index()
        machine = self._machines[self.machine.currentIndex()]
        kind, product = self.target.currentData()
        request = PlanRequest(
            target=product,
            target_type=kind,
            per_minute=self.rate.value(),
            manual_machine=(machine.get("name")
                           if isinstance(machine.get("name"), str) else None),
        )
        result = plan_production(index, request)
        return self.generate_factory_from_solver(result)

    def generate_factory_from_solver(
        self, result: PlanResult,
    ) -> dict[str, Any]:
        """Generate one integrated factory from a Phase C solver result."""
        if self.snapshot is None or not self.snapshot.complete:
            raise ValueError("A complete observed catalog is required")
        if not isinstance(result, PlanResult) or result.status != "estimated":
            raise ValueError("An estimated Phase C solver result is required")
        index = self._observed_index()
        fingerprint = self.snapshot.source_fingerprint
        version = self.snapshot.game_version
        if not isinstance(fingerprint, str) or not fingerprint:
            raise ValueError("The observed catalog has no source fingerprint")
        if not isinstance(version, str) or not version:
            raise ValueError("The observed catalog has no game version")
        plan = plan_from_solver_result(
            result,
            recipes=index.raw_recipes,
            machines=index.raw_machines,
            source_fingerprint=fingerprint,
            game_version=version,
        )
        researched = set(self.snapshot.research)
        available_items = frozenset(
            product.get("name") for building in self.snapshot.recipes
            if building.get("enabled") is True
            and building.get("hidden") is not True
            and (not building.get("unlock_technologies")
                 or any(isinstance(t, dict) and t.get("name") in researched
                        for t in building["unlock_technologies"]))
            for product in building.get("products", ())
            if product.get("type", "item") == "item"
            and isinstance(product.get("name"), str)
        )
        built = build_factory_blueprint(
            plan,
            infrastructure=self.snapshot.infrastructure,
            available_items=set(available_items),
        )
        payload = {
            "status": built.status,
            "exchange": built.exchange,
            "document": built.document,
            "plan": plan.summary(),
            "stages": list(built.stages),
            "connections": list(built.connections),
            "geometry_preflight": dict(built.geometry),
            "throughput_preflight": dict(built.throughput),
            "power_preflight": dict(built.power),
            "fluid_preflight": dict(built.fluid),
            "storage_preflight": dict(built.storage),
            "warnings": list(built.warnings),
        }
        self.last_generated = payload
        self._populate_factory_view(payload)
        self.project = {
            "schema": 1,
            "source_fingerprint": self.snapshot.source_fingerprint,
            "game_version": self.snapshot.game_version,
            "target": {"type": result.target_type, "name": result.target,
                       "per_minute": result.requested_per_minute},
            "factory": payload,
        }
        self.status.setText(
            "Integrated multi-stage factory generated: geometry validated; "
            "fluids, power and in-game buildability NOT verified.")
        self.preview.setPlainText(
            f"Stages: {len(built.stages)}\n"
            f"Connections: {len(built.connections)}\n"
            f"Geometry: {built.geometry.get('status', 'unverified')}\n"
            f"Items: {built.throughput.get('status', 'unverified')}\n"
            f"Fluid: {built.fluid.get('status', 'unverified')}\n"
            f"Power: {built.power.get('status', 'unverified')}\n"
            f"Storage: {built.storage.get('status', 'unverified')}\n"
            "Physical placement and production NOT verified.")
        self.generated.emit(payload)
        return payload

    def generate_connected_stages(
        self, upstream: dict[str, Any], downstream: dict[str, Any],
    ) -> dict[str, Any]:
        """Export a verified-catalog two-stage item connection from the Designer.

        This is a geometry-only draft and never asserts live buildability.
        """
        if self.snapshot is None:
            raise ValueError("No observed catalog loaded")
        snapshot = self.snapshot
        known_recipes = {r["name"] for r in snapshot.recipes
                         if r.get("enabled") is True
                         and r.get("hidden") is not True}
        known_machines = {m["name"] for m in unlocked_machines(snapshot)}
        for stage in (upstream, downstream):
            if (stage.get("source_fingerprint") != snapshot.source_fingerprint
                    or stage.get("game_version") != snapshot.game_version):
                raise ValueError("Stage catalog fingerprint/version is stale")
            recipe, machine = stage.get("recipe"), stage.get("machine")
            if (not isinstance(recipe, dict) or recipe.get("name") not in known_recipes
                    or not isinstance(machine, dict)
                    or machine.get("name") not in known_machines):
                raise ValueError("Stage recipe or machine not verified unlocked")
        researched = set(snapshot.research)
        available_items = frozenset(
            product.get("name") for building in snapshot.recipes
            if building.get("enabled") is True and building.get("hidden") is not True
            and (not building.get("unlock_technologies")
                 or any(isinstance(t, dict) and t.get("name") in researched
                        for t in building["unlock_technologies"]))
            for product in building.get("products", ())
            if product.get("type", "item") == "item"
            and isinstance(product.get("name"), str)
        )
        result = connect_two_stages(
            upstream, downstream, snapshot.infrastructure, available_items)
        self.last_generated = result
        self.status.setText(
            "Connected two-stage item draft: geometry validated; "
            "production, fluids, power and in-game buildability NOT verified.")
        self.preview.setPlainText(
            "Connected material: " + result["connected_item"] + "\n"
            + "Belt bridge tiles: " + str(result["belt_bridge_tiles"]) + "\n"
            + "Physical placement and production NOT verified.")
        self.generated.emit(result)
        return result


    def compare_layout_alternatives(self) -> dict[str, Any] | None:
        """Show safe alternative geometries without replacing the user's design."""
        if self._last_planning_inputs is None:
            self.status.setText("Generate an observed plan before comparing layouts.")
            return None
        from blueprint_layout_search import explore_layouts

        plan, infrastructure, available = self._last_planning_inputs
        try:
            comparison = explore_layouts(
                plan, infrastructure, available,
                preferred_columns=self.columns.value(),
                spacing=self.spacing.value(),
            )
        except (ValueError, TypeError) as exc:
            self.status.setText(f"Layout comparison unavailable: {str(exc)[:150]}")
            return None
        lines = ["", "LAYOUT ALTERNATIVES — STRUCTURAL METRICS ONLY"]
        for row in comparison["candidates"]:
            metrics = row["metrics"]
            lines.append(
                f"#{row['rank']}: {row['columns']} machine(s)/row — "
                f"{metrics['entity_count']} entities, "
                f"{metrics['transport_belt_count']} belts, "
                f"{metrics['external_lane_ports']} external ports, "
                f"bbox {metrics['center_bbox_area']:g} tile²; "
                f"{row['geometry_status']}"
                + (" [Pareto candidate]" if row['pareto_candidate'] else "")
                + (" [current selection]" if row["user_selected"] else "")
            )
        for failure in comparison["failures"][:4]:
            lines.append(
                f"Rejected {failure['columns']} columns: {failure['reason']}")
        lines.append("No alternative was applied. Physical transfer, power, "
                     "sustained rate and human benchmark remain unverified.")
        self.preview.appendPlainText("\n".join(lines))
        self.status.setText(
            "Compared structural candidates only; original blueprint preserved. "
            "No layout is certified to outperform a human without live evidence.")
        return comparison

    def generate(self) -> dict[str, Any] | None:
        if not self.generate_button.isEnabled() or self.snapshot is None:
            self.status.setText("Cannot generate: an observed unlocked recipe and machine are required.")
            return None
        recipe = self._recipes[self.recipe.currentIndex()]
        machine = self._machines[self.machine.currentIndex()]
        kind, product = self.target.currentData()
        speed = machine.get("crafting_speed")
        if (not isinstance(speed, (float, int)) or isinstance(speed, bool)
                or not math.isfinite(float(speed)) or speed <= 0):
            self.status.setText("Cannot calculate: observed machine speed unavailable.")
            return None
        power = machine.get("energy_usage")
        power_kw = (float(power) / 1000 if isinstance(power, (float, int))
                    and not isinstance(power, bool) and math.isfinite(float(power))
                    else None)
        try:
            estimate = compute_target_production(
                [recipe], kind, product, per_minute=self.rate.value(),
                machine_speed=float(speed), machine_name=machine["name"],
                machine_energy_kw=power_kw)
            machine_count = (
                math.ceil(estimate.machine_count)
                if isinstance(estimate.machine_count, (int, float))
                and estimate.machine_count > 0 else None)
            plan = {
                "recipe": recipe, "machine": machine,
                "target": {"type": kind, "name": product, "per_minute": self.rate.value()},
                "machine_count": machine_count,
                "status": estimate.status,
                "source_fingerprint": self.snapshot.source_fingerprint,
                "game_version": self.snapshot.game_version,
            }
            chosen_inserter = self.inserter_choice.currentData()
            if isinstance(chosen_inserter, dict):
                vec = self.inserter_vector_inputs
                plan["inserter_configuration"] = {
                    "name": chosen_inserter["name"],
                    "pickup_position": {"x": vec["pickup_x"].value(),
                                        "y": vec["pickup_y"].value()},
                    "drop_position": {"x": vec["drop_x"].value(),
                                      "y": vec["drop_y"].value()},
                }
            # A placing item is available only when its observed building
            # recipe is currently enabled and its unlock is researched.
            researched = set(self.snapshot.research)
            available_items = frozenset(
                product.get("name") for building in self.snapshot.recipes
                if building.get("enabled") is True
                and building.get("hidden") is not True
                and (not building.get("unlock_technologies")
                     or any(t.get("name") in researched
                            for t in building["unlock_technologies"]
                            if isinstance(t, dict)))
                for product in building.get("products", ())
                if product.get("type", "item") == "item"
                and isinstance(product.get("name"), str)
            )
            result = generate_draft(
                plan, spacing=self.spacing.value(), columns=self.columns.value(),
                infrastructure=self.snapshot.infrastructure,
                available_items=available_items)
        except (ValueError, TypeError, OverflowError) as exc:
            self.status.setText(f"Cannot generate a qualified draft: {str(exc)[:180]}")
            return None
        self.last_generated = result
        self._last_planning_inputs = (plan, self.snapshot.infrastructure,
                                      available_items)
        self.compare_button.setEnabled(True)
        geometry = result.get("geometry_preflight", {})
        geometry_state = geometry.get("status", "unverified_geometry")
        routing = result.get("routing_preflight", {})
        route_state = routing.get("status", "not_verified")
        routing_text = (
            "item-belt/inserter layout geometry passed"
            if route_state == "item_lanes_geometry_validated"
            else f"item routing {route_state}")
        route_reason = routing.get("reason")
        if isinstance(route_reason, str) and route_reason:
            routing_text += f" ({route_reason[:100]})"
        self.status.setText(
            f"Draft generated: {result['machine_count']} observed machines. "
            f"Geometry: {geometry_state}; {routing_text}. "
            "Blueprint exchange checked; physical construction and "
            "throughput not tested for this draft.")
        self.preview.setPlainText(
            "\n".join([f"Recipe: {recipe['name']}",
                       f"Machines: {machine_count} × {machine['name']}",
                       f"Target: {self.rate.value():g} {product}/min",
                       f"Source fingerprint: {self.snapshot.source_fingerprint}",
                       f"Geometry preflight: {geometry_state}",
                       f"Item routing: {routing_text}",
                       "Tap belt demand (single unstacked lane; "
                       "inserter throughput NOT verified):",
                       *(f"  {entry['kind']} {entry['item']}: "
                         f"{entry['rate_per_minute_estimate']:.1f}/min "
                         f"via {entry['belt_name']} "
                         f"(lane <= {entry['belt_single_lane_capacity_per_minute']:.1f}/min)"
                         for entry in routing.get("endpoints", [])[:8]
                         if isinstance(entry, dict)
                         and isinstance(entry.get("rate_per_minute_estimate"), (int, float))
                         and "belt_name" in entry),
                       f"Power preflight: {result.get('power_preflight', {}).get('status')}",
                       f"Fluid preflight: {result.get('fluid_preflight', {}).get('status')}",
                       f"Observed footprint tiles: {geometry.get('occupied_tiles', 0)}",
                       "Physical buildability: not tested for this draft in Factorio",
                       f"Structure metrics: {result.get('design_quality', {}).get('metrics', {})}",
                       "Design patterns to compare (research hints; NOT verified):",
                       *(f"• {row['name']} — check: "
                         + ", ".join(row['checks'][:3])
                         for row in result.get('design_guidance', [])[:3]),
                       "",
                       *geometry.get("errors", [])[:5],
                       *geometry.get("unverified", [])[:5],
                       *result["warnings"]]))
        self.generated.emit(result)
        return result

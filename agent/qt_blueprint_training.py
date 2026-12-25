"""Training tab of Blueprint Studio: look at each generated layout and judge it."""
from __future__ import annotations

import threading
from importlib import import_module
from pathlib import Path
from typing import Any, Callable, Mapping

from blueprint_assistant import AssistantError, ask
from blueprint_codec import BlueprintError
from blueprint_rows import load_catalog
from blueprint_training import (
    REASONS,
    SETS,
    TrainingStore,
    build,
    catalog_for,
    catalog_from_snapshot,
    check_own_blueprint,
    items_in,
    training_catalog,
)
from local_ai_health import healthy_local_ai
from qt_dataset_controls import ArenaControls, DatasetControls
from qt_factorio_icons import icon_pixmap

qtw = import_module("PySide6.QtWidgets")
qtc = import_module("PySide6.QtCore")
qtg = import_module("PySide6.QtGui")
Qt = qtc.Qt

TILE = 20
STEP = {0: (0, -1), 4: (1, 0), 8: (0, 1), 12: (-1, 0)}
MARKS = {"accepted": "✓", "needs_fixing": "!", "rejected": "✗"}
FILTERS = ("All", "Not rated", "Accepted", "Needs fixing", "Rejected", "Not buildable")
COLORS = {"transport-belt": "#c9a227", "underground-belt": "#8a6d1a", "splitter": "#e0862b",
          "inserter": "#4f9dd9", "pipe": "#5f7f8f", "pipe-to-ground": "#3f5663",
          "electric-pole": "#b0724a", "machine": "#4a5560"}


class _Canvas(qtw.QGraphicsView):
    """Pan by dragging, zoom with the wheel."""

    def wheelEvent(self, event):
        factor = 1.2 if event.angleDelta().y() > 0 else 1 / 1.2
        self.scale(factor, factor)


def draw_blueprint(scene: Any, result: Mapping[str, Any], prototypes: Mapping[str, Any],
                   profile: str = "") -> None:
    """Draw tiles with their flow direction, so a layout can be judged."""
    scene.clear()
    thin = qtg.QPen(qtg.QColor("#10151a"), 1)
    light = qtg.QBrush(qtg.QColor("#f2f5f8"))

    def arrow(cx: float, cy: float, direction: int, size: float) -> None:
        dx, dy = STEP.get(direction % 16, (0, -1))
        tip = qtc.QPointF(cx + dx * size, cy + dy * size)
        left = qtc.QPointF(cx - dx * size / 2 - dy * size / 1.5, cy - dy * size / 2 + dx * size / 1.5)
        right = qtc.QPointF(cx - dx * size / 2 + dy * size / 1.5, cy - dy * size / 2 - dx * size / 1.5)
        scene.addPolygon(qtg.QPolygonF([tip, left, right]), thin, light).setZValue(2)

    for entity in result["document"]["blueprint"]["entities"]:
        name = entity["name"]
        row = prototypes.get(name) or {}
        size = row.get("size") or {"width": 1, "height": 1}
        width, height = size["width"], size["height"]
        kind = "machine" if entity.get("recipe") else row.get("type")
        direction = entity.get("direction", 0)
        if kind == "splitter" and direction % 8 == 4:
            width, height = height, width
        cx, cy = entity["position"]["x"] * TILE, entity["position"]["y"] * TILE
        left, top = cx - width * TILE / 2, cy - height * TILE / 2
        brush = qtg.QBrush(qtg.QColor(COLORS.get(str(kind), "#777777")))
        box = (left + 1, top + 1, width * TILE - 2, height * TILE - 2)
        shape = (scene.addEllipse(left + 5, top + 5, TILE - 10, TILE - 10, thin, brush)
                 if kind == "electric-pole" else scene.addRect(*box, thin, brush))
        note = f"{name}  ({entity.get('recipe', kind)})"
        if kind == "underground-belt":
            note = f"{name} {entity.get('type', '')}"
        shape.setToolTip(note)
        if kind == "machine":
            picture = (icon_pixmap(profile, name) or icon_pixmap(profile, entity["recipe"])
                       if profile else None)
            if picture is not None:
                icon = scene.addPixmap(picture.scaled(
                    32, 32, Qt.KeepAspectRatio, Qt.SmoothTransformation))
                icon.setPos(cx - 16, cy - 16)
                icon.setToolTip(note)
            else:
                label = scene.addSimpleText("")
                label.setText(qtg.QFontMetrics(label.font()).elidedText(
                    name, Qt.ElideRight, width * TILE - 8))
                label.setToolTip(note)
                label.setBrush(light)
                label.setPos(left + 3, top + 3)
        elif kind == "inserter":
            arrow(cx, cy, direction + 8, TILE * 0.38)      # points at the drop side
        elif kind in ("transport-belt", "underground-belt", "splitter", "pipe-to-ground"):
            arrow(cx, cy, direction, TILE * 0.3)

    for key, title in (("inputs", "IN"), ("outputs", "OUT")):
        for entry in result.get(key) or ():
            names = entry.get("items") or [entry.get("item")]
            label = scene.addSimpleText(f"{title} {' + '.join(names)}")
            label.setBrush(qtg.QBrush(qtg.QColor("#7ee787" if key == "inputs" else "#ffb3ae")))
            label.setRotation(-90)
            label.setPos(entry["x"] * TILE, entry["y"] * TILE - 2)
    scene.setSceneRect(scene.itemsBoundingRect().adjusted(-20, -20, 20, 20))


def _outdated(catalog: Mapping[str, Any]) -> bool:
    """Whether the exporting mod predates underground belt distances."""
    tunnels = [row for row in catalog.get("infrastructure") or ()
               if row.get("type") == "underground-belt"]
    return bool(tunnels) and not any(row.get("max_distance") for row in tunnels)


class TrainingPanel(qtw.QWidget):
    """Go through a set of items, rate each layout and keep the answers."""

    answered = qtc.Signal(object)        # the local AI's answer, from its thread
    checked = qtc.Signal(int, str, object)   # one item checked off the window's thread

    def __init__(self, parent=None, *, home: Path | None = None):
        super().__init__(parent)
        self.catalog: dict[str, Any] | None = None
        self.prototypes: dict[str, Any] = {}
        self.results: dict[str, dict[str, Any]] = {}
        self.items: list[str] = []
        self.item: str | None = None
        self.from_file = False
        self.store: TrainingStore | None = None
        self.store_error = ""
        self.outdated = False
        self.assets_profile: Callable[[], str] = lambda: ""
        try:
            self.store = TrainingStore(home)
        except (OSError, ValueError) as exc:
            self.store_error = f"Ratings are read-only until this is fixed: {exc}"
        self.timer = qtc.QTimer(self)
        self.timer.setInterval(20)
        self.timer.timeout.connect(self.check_later)
        self.checked.connect(self.apply_checked)
        self.checking = False
        self.generation = 0                  # changes when earlier checks go stale
        self.asker: Callable[..., dict] = ask
        self.answered.connect(self.apply_answer)
        self._init_ui()
        self.refresh()

    # --- layout ------------------------------------------------------------
    def _init_ui(self):
        root = qtw.QVBoxLayout(self)
        self.dataset = DatasetControls(self)
        root.addWidget(self.dataset)
        self.arena = ArenaControls(self)
        root.addWidget(self.arena)
        asking = qtw.QHBoxLayout()
        self.prompt = qtw.QLineEdit()
        self.prompt.setPlaceholderText("Ask the AI, for example: 90 iron gear wheels per minute")
        self.prompt.returnPressed.connect(self.ask_ai)
        self.ask_button = qtw.QPushButton("Ask AI")
        self.ask_button.clicked.connect(self.ask_ai)
        self.ai_status = qtw.QLabel("AI: not checked")
        asking.addWidget(self.prompt, 1)
        asking.addWidget(self.ask_button)
        asking.addWidget(self.ai_status)
        root.addLayout(asking)
        top = qtw.QHBoxLayout()
        self.set_choice = qtw.QComboBox()
        self.set_choice.addItems(SETS)
        self.filter_choice = qtw.QComboBox()
        self.filter_choice.addItems(FILTERS)
        self.rate_box = qtw.QDoubleSpinBox()
        self.rate_box.setRange(0.1, 100000)
        self.rate_box.setValue(30)
        self.rate_box.setSuffix(" / min")
        self.rate_box.setKeyboardTracking(False)
        self.belt_choice = qtw.QComboBox()
        for widget in (qtw.QLabel("Set"), self.set_choice, qtw.QLabel("Show"), self.filter_choice,
                       qtw.QLabel("Rate"), self.rate_box, qtw.QLabel("Belt"), self.belt_choice):
            top.addWidget(widget)
        self.open_button = qtw.QPushButton("Open exported catalog…")
        self.open_button.setToolTip(
            "Folder script-output/autoengineer/catalog/<save>/g<number>: works with the game closed")
        self.open_button.clicked.connect(self.choose_folder)
        top.addWidget(self.open_button)
        top.addStretch()
        root.addLayout(top)
        self.progress = qtw.QLabel()
        self.progress.setWordWrap(True)
        root.addWidget(self.progress)

        panes = qtw.QSplitter(Qt.Horizontal)
        panes.setChildrenCollapsible(False)
        root.addWidget(panes, 1)
        self.list = qtw.QListWidget()
        self.list.setMinimumWidth(180)
        self.list.currentItemChanged.connect(
            lambda row, _old: row and self.select(row.data(Qt.UserRole)))
        panes.addWidget(self.list)

        middle = qtw.QWidget()
        column = qtw.QVBoxLayout(middle)
        column.setContentsMargins(0, 0, 0, 0)
        self.scene = qtw.QGraphicsScene(self)
        self.canvas = _Canvas(self.scene)
        self.canvas.setDragMode(qtw.QGraphicsView.ScrollHandDrag)
        self.canvas.setBackgroundBrush(qtg.QBrush(qtg.QColor("#161c22")))
        self.canvas.setMinimumWidth(320)
        column.addWidget(self.canvas, 1)
        self.info = qtw.QLabel()
        self.info.setWordWrap(True)
        self.info.setTextInteractionFlags(Qt.TextSelectableByMouse)
        column.addWidget(self.info)
        panes.addWidget(middle)

        side = qtw.QWidget()
        form = qtw.QVBoxLayout(side)
        self.title = qtw.QLabel("No item selected")
        self.title.setStyleSheet("font-weight:800;font-size:13pt")
        self.title.setWordWrap(True)
        form.addWidget(self.title)
        buttons = qtw.QHBoxLayout()
        self.verdict_buttons = []
        for text, verdict in (("Accept", "accepted"), ("Needs fixing", "needs_fixing"),
                              ("Reject", "rejected")):
            button = qtw.QPushButton(text)
            button.clicked.connect(lambda _checked=False, v=verdict: self.rate(v))
            buttons.addWidget(button)
            self.verdict_buttons.append(button)
        form.addLayout(buttons)
        form.addWidget(qtw.QLabel("What is wrong"))
        self.reason = qtw.QComboBox()
        self.reason.addItems(REASONS)
        form.addWidget(self.reason)
        self.notes = qtw.QPlainTextEdit()
        self.notes.setPlaceholderText("Notes: what you would change")
        form.addWidget(self.notes, 1)
        form.addWidget(qtw.QLabel("Your better blueprint (optional)"))
        self.better = qtw.QPlainTextEdit()
        self.better.setPlaceholderText("Paste a blueprint string from the game")
        self.better.setLineWrapMode(qtw.QPlainTextEdit.WidgetWidth)
        form.addWidget(self.better, 1)
        self.save_better_button = qtw.QPushButton("Save my blueprint")
        self.save_better_button.clicked.connect(self.save_better)
        form.addWidget(self.save_better_button)
        self.copy_button = qtw.QPushButton("Copy generated blueprint")
        self.copy_button.clicked.connect(self.copy_generated)
        form.addWidget(self.copy_button)
        self.message = qtw.QLabel(self.store_error)
        self.message.setWordWrap(True)
        form.addWidget(self.message)
        side.setMinimumWidth(280)
        panes.addWidget(side)
        panes.setStretchFactor(1, 1)
        panes.setSizes([220, 760, 320])

        self.set_choice.currentTextChanged.connect(lambda _text: self.rebuild())
        self.filter_choice.currentTextChanged.connect(lambda _text: self.refresh())
        self.rate_box.valueChanged.connect(lambda _value: self.rebuild())
        self.belt_choice.currentIndexChanged.connect(lambda _index: self.rebuild())

    # --- the local AI --------------------------------------------------------
    def ask_ai(self) -> None:
        """Send the sentence to the local model without freezing the window."""
        if not self.catalog:
            self.message.setText("Load a save or open a catalog first, so the AI knows the items.")
            return
        text = self.prompt.text().strip()
        if not text or not self.ask_button.isEnabled():
            return
        items = items_in(self.catalog, "Everything")
        belts = [name for name in (self.belt_choice.itemData(i)
                                   for i in range(self.belt_choice.count())) if name]
        self.ask_button.setEnabled(False)
        self.ai_status.setText("AI: thinking…")
        asker, answered = self.asker, self.answered

        def work() -> None:
            try:
                answered.emit(asker(text, items, belts))
            except AssistantError as exc:
                answered.emit(exc)

        threading.Thread(target=work, daemon=True).start()

    def apply_answer(self, answer: Any) -> None:
        """Show the blueprint for what the model understood."""
        self.ask_button.setEnabled(True)
        if isinstance(answer, Exception):
            self.ai_status.setText("AI: no answer")
            self.message.setText(str(answer))
            return
        self.ai_status.setText("AI: connected")
        item, rate, belt = answer["item"], answer["per_minute"], answer["belt"]
        if item not in items_in(self.catalog or {}, self.set_choice.currentText()):
            self.set_choice.setCurrentText("Everything")
        self.filter_choice.setCurrentText("All")
        if rate:
            self.rate_box.setValue(rate)
        if belt:
            self.belt_choice.setCurrentIndex(self.belt_choice.findData(belt))
        for index in range(self.list.count()):
            if self.list.item(index).data(Qt.UserRole) == item:
                self.list.setCurrentRow(index)
        self.select(item)
        self.message.setText(f"The AI understood: {item} at {self.rate_box.value():g}/min")

    # --- catalog ------------------------------------------------------------
    def set_snapshot(self, snapshot: Any) -> None:
        """Use the game's observed catalog, unless you opened one yourself."""
        if self.from_file or snapshot is None or not snapshot.recipes or not snapshot.infrastructure:
            return
        self.set_catalog(catalog_from_snapshot(snapshot))

    def choose_folder(self) -> None:
        folder = qtw.QFileDialog.getExistingDirectory(self, "Exported catalog folder (g<number>)")
        if folder:
            self.open_folder(Path(folder))

    def open_folder(self, folder: Path) -> bool:
        try:
            catalog = training_catalog(load_catalog(folder))
        except (OSError, ValueError, KeyError, TypeError) as exc:
            self.message.setText(f"Could not open that catalog: {exc}")
            return False
        self.from_file = True
        self.set_catalog(catalog)
        return True

    def set_catalog(self, catalog: Mapping[str, Any]) -> None:
        if catalog == self.catalog:
            return
        self.catalog = dict(catalog)
        self.prototypes = {row["name"]: row for row in
                           list(catalog.get("infrastructure") or ()) + list(catalog.get("machines") or ())}
        belts = sorted((row for row in self.prototypes.values() if row.get("type") == "transport-belt"),
                       key=lambda row: (row.get("belt_speed") or 0, row["name"]))
        self.belt_choice.blockSignals(True)
        self.belt_choice.clear()
        self.belt_choice.addItem("Slowest", None)
        for row in belts:
            self.belt_choice.addItem(row["name"], row["name"])
        self.belt_choice.blockSignals(False)
        self.rebuild()

    # --- the list -----------------------------------------------------------
    def rebuild(self) -> None:
        """Forget generated layouts after the catalog, rate or belt changed."""
        self.results.clear()
        self.generation += 1
        self.outdated = bool(self.catalog) and _outdated(self.catalog or {})
        self.refresh()
        if self.isVisible():
            self.timer.start()

    def result_for(self, item: str) -> dict[str, Any]:
        if item not in self.results:
            self.results[item] = build(
                catalog_for(self.catalog or {}, self.set_choice.currentText()), item,
                self.rate_box.value(), self.belt_choice.currentData())
        return self.results[item]

    def _record(self, item: str) -> dict[str, Any]:
        return self.store.get(item) if self.store else {}

    def _row_text(self, item: str) -> str:
        mark = MARKS.get(str(self._record(item).get("verdict")), "·")
        result = self.results.get(item)
        if result and result["status"] != "ok":
            return f"{mark} {item}  (not buildable)"
        return f"{mark} {item}"

    def _shown(self, item: str) -> bool:
        wanted = self.filter_choice.currentText()
        verdict = self._record(item).get("verdict")
        if wanted == "All":
            return True
        if wanted == "Not rated":
            return verdict is None
        if wanted == "Not buildable":
            result = self.results.get(item)
            return bool(result) and result["status"] != "ok"
        return verdict == {"Accepted": "accepted", "Needs fixing": "needs_fixing",
                           "Rejected": "rejected"}[wanted]

    def refresh(self) -> None:
        """Rebuild the item list and keep the current item when possible."""
        self.items = items_in(self.catalog, self.set_choice.currentText()) if self.catalog else []
        self.list.blockSignals(True)
        self.list.clear()
        for item in self.items:
            if self._shown(item):
                row = qtw.QListWidgetItem(self._row_text(item))
                row.setData(Qt.UserRole, item)
                self.list.addItem(row)
        self.list.blockSignals(False)
        self._update_progress()
        rows = [self.list.item(i).data(Qt.UserRole) for i in range(self.list.count())]
        if rows:
            index = rows.index(self.item) if self.item in rows else 0
            self.list.setCurrentRow(index)
            self.select(rows[index])
        else:
            self.select(None)

    def _update_progress(self) -> None:
        if not self.catalog:
            self.progress.setText(
                "No catalog yet. Load a single-player save with the AutoEngineer mod, "
                "or open an exported catalog folder.")
            return
        if self.outdated:
            self.progress.setText(
                "This catalog came from an older AutoEngineer mod, so nothing can be built "
                "from it. Start the game with Launch game and load a save to export a new one.")
            return
        verdicts = [self._record(item).get("verdict") for item in self.items]
        checked = [self.results[item] for item in self.items if item in self.results]
        self.progress.setText(
            f"{self.set_choice.currentText()}: {sum(v is not None for v in verdicts)} of "
            f"{len(self.items)} rated — {verdicts.count('accepted')} accepted, "
            f"{verdicts.count('needs_fixing')} need fixing, {verdicts.count('rejected')} rejected. "
            f"Checked {len(checked)}: {sum(r['status'] != 'ok' for r in checked)} not buildable.")

    def check_next(self) -> None:
        """Generate one more item in the background, to mark what cannot be built."""
        item = next((i for i in self.items if i not in self.results), None)
        if item is None or not self.catalog:
            self.timer.stop()
            if self.filter_choice.currentText() == "Not buildable":
                self.refresh()
            return
        self.result_for(item)
        self._mark_checked(item)

    def check_later(self) -> None:
        """Check the next item on another thread, so the window never freezes."""
        if self.checking or self.dataset.running():
            return                           # training is checking everything anyway
        item = next((i for i in self.items if i not in self.results), None)
        if item is None or not self.catalog:
            self.check_next()                # nothing left: finish up
            return
        self.checking = True
        catalog, chosen = self.catalog, self.set_choice.currentText()
        rate, belt = self.rate_box.value(), self.belt_choice.currentData()
        generation, checked = self.generation, self.checked

        def work() -> None:
            checked.emit(generation, item, build(catalog_for(catalog, chosen), item, rate, belt))

        threading.Thread(target=work, daemon=True).start()

    def apply_checked(self, generation: int, item: str, result: Any) -> None:
        self.checking = False
        if generation == self.generation:
            self.results.setdefault(item, result)
            self._mark_checked(item)

    def _mark_checked(self, item: str) -> None:
        for index in range(self.list.count()):
            if self.list.item(index).data(Qt.UserRole) == item:
                self.list.item(index).setText(self._row_text(item))
        self._update_progress()

    def showEvent(self, event):
        super().showEvent(event)
        if self.ai_status.text() != "AI: connected":
            self.ai_status.setText("AI: connected" if healthy_local_ai()
                                   else "AI: not running (Launch game starts it)")
        if self.catalog:
            self.timer.start()

    def hideEvent(self, event):
        self.timer.stop()
        super().hideEvent(event)

    # --- one item -----------------------------------------------------------
    def select(self, item: str | None) -> None:
        self.item = item
        record = self._record(item) if item else {}
        self.reason.setCurrentText(record.get("reason", ""))
        self.notes.setPlainText(record.get("notes", ""))
        self.better.setPlainText(record.get("better", ""))
        if not self.store_error:
            self.message.clear()
        result = self.result_for(item) if item else None
        built = bool(result) and result["status"] == "ok"
        for button in self.verdict_buttons:
            button.setEnabled(bool(item) and self.store is not None)
        self.verdict_buttons[0].setEnabled(built and self.store is not None)
        self.save_better_button.setEnabled(bool(item) and self.store is not None)
        self.copy_button.setEnabled(built)
        if not item:
            self.scene.clear()
            self.title.setText("No item selected")
            self.info.clear()
            return
        self.title.setText(item)
        if result is None or not built:
            self.scene.clear()
            self.info.setText("Cannot be built: " + (result["reason"] if result else ""))
            return
        draw_blueprint(self.scene, result, self.prototypes, self.assets_profile())
        self.canvas.resetTransform()
        self.canvas.fitInView(self.scene.sceneRect(), Qt.KeepAspectRatio)
        lines = [", ".join(f"{s['count']}× {s['machine']} ({s['recipe']})" for s in result["stages"])]
        lines.append("In: " + ", ".join(
            f"{name} {rate:g}/min" for entry in result["inputs"]
            for name, rate in entry["per_minute"].items()) + f"  ·  copies: {result['modules']}")
        lines += result["warnings"]
        if (record.get("generated") and record.get("per_minute") == self.rate_box.value()
                and record.get("belt") == self.belt_choice.currentData()
                and record["generated"] != result["blueprint"]):
            lines.append("This layout has changed since you rated it.")
        self.info.setText("\n".join(lines))

    def _judged(self) -> dict[str, Any]:
        result = self.result_for(self.item or "")
        built = result["status"] == "ok"
        return {"reason": self.reason.currentText(), "notes": self.notes.toPlainText().strip(),
                "per_minute": self.rate_box.value(), "belt": self.belt_choice.currentData(),
                "generated": result["blueprint"] if built else "",
                "not_built": "" if built else result["reason"],
                "game_version": (self.catalog or {}).get("game_version")}

    def rate(self, verdict: str) -> None:
        """Store the verdict and move to the next item."""
        if not self.item or self.store is None:
            return
        item = self.item
        try:
            self.store.update(item, verdict=verdict, **self._judged())
        except (OSError, ValueError) as exc:
            self.message.setText(f"Not saved: {exc}")
            return
        rows = [self.list.item(i).data(Qt.UserRole) for i in range(self.list.count())]
        following = rows[rows.index(item) + 1:] if item in rows else []
        self.item = following[0] if following else item
        self.refresh()
        self.message.setText(f"{item}: saved as {verdict.replace('_', ' ')}.")

    def save_better(self) -> None:
        if not self.item or self.store is None:
            return
        text = self.better.toPlainText().strip()
        try:
            remark = check_own_blueprint(text, self.item) if text else "Removed."
            self.store.update(self.item, better=text, **self._judged())
        except (BlueprintError, OSError, ValueError, TypeError) as exc:
            self.message.setText(f"Not saved: {exc}")
            return
        self.message.setText(remark)

    def copy_generated(self) -> None:
        result = self.results.get(self.item or "")
        if result and result["status"] == "ok":
            qtw.QApplication.clipboard().setText(result["blueprint"])
            self.message.setText("Copied. Paste it in the game to try it.")

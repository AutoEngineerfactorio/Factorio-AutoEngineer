"""R07-backed, offline-only Blueprint Studio for the universal Qt dashboard.

Imports verified Factorio exchange strings and books, previews a bounded
layout and entity table, and exports the same validated document. No RCON,
gameplay action, network request, research change or guessed blueprint.
"""
from __future__ import annotations

from collections import Counter
from importlib import import_module
from pathlib import Path

from blueprint_codec import MAX_ENCODED_CHARS, BlueprintError
from blueprint_document import decode, describe
from blueprint_editor import BlueprintEditError, BlueprintHistory
from blueprint_encoder import encode_document
from blueprint_library import EXPORTS_HOME
from qt_blueprint_designer import BlueprintDesigner
from qt_blueprint_library_panel import BlueprintLibraryPanel
from qt_factorio_icons import icon_pixmap
from qt_theme import Palette

qtw = import_module("PySide6.QtWidgets")
qtc = import_module("PySide6.QtCore")
qtg = import_module("PySide6.QtGui")

QWidget = qtw.QWidget
Qt = qtc.Qt
MAX_PREVIEW_ENTITIES = 750
MAX_TABLE_ROWS = 500
MAX_IMPORT_FILE_BYTES = MAX_ENCODED_CHARS + 8


def _entities(document: dict):
    """Iterate verified blueprint/book entities in stored order."""
    stack = [("", document)]
    while stack:
        location, doc = stack.pop()
        if "blueprint" in doc:
            for entity in doc["blueprint"].get("entities", []):
                if isinstance(entity, dict):
                    yield location, entity
        else:
            entries = doc["blueprint_book"].get("blueprints", [])
            for entry in reversed(entries):
                key = "blueprint" if "blueprint" in entry else "blueprint_book"
                stack.append((f"{location}/{entry['index']}", {key: entry[key]}))


def _coordinates(entity: dict):
    position = entity.get("position")
    if not isinstance(position, dict):
        return None
    x, y = position.get("x"), position.get("y")
    if isinstance(x, (int, float)) and not isinstance(x, bool) and isinstance(y, (int, float)) and not isinstance(y, bool):
        if -1e7 <= x <= 1e7 and -1e7 <= y <= 1e7:
            return float(x), float(y)
    return None


class BlueprintStudio(QWidget):
    """Import, inspect, draw and faithfully export a *local* blueprint."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.document: dict | None = None
        self.export_text = ""
        self.last_error = ""
        self.history: BlueprintHistory | None = None
        self._row_entity_ids: list[int] = []
        root = qtw.QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(8)
        self.tabs = qtw.QTabWidget()
        self.tabs.setObjectName("blueprintStudioTabs")
        root.addWidget(self.tabs, 1)
        self.inspector = qtw.QWidget()
        layout = qtw.QVBoxLayout(self.inspector)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(8)

        self.notice = qtw.QLabel(
            "Offline Blueprint Studio • import, inspect and export only. "
            "Nothing is placed in the game.")
        self.notice.setObjectName("muted")
        self.notice.setWordWrap(True)
        layout.addWidget(self.notice)

        self.input = qtw.QPlainTextEdit()
        self.input.setObjectName("blueprintExchangeInput")
        self.input.setPlaceholderText("Paste a Factorio 0... blueprint or blueprint-book exchange string here")
        self.input.setMaximumHeight(100)
        self.input.setLineWrapMode(qtw.QPlainTextEdit.NoWrap)
        layout.addWidget(self.input)

        actions = qtw.QHBoxLayout()
        self.paste_button = qtw.QPushButton("Paste")
        self.open_button = qtw.QPushButton("Open .txt")
        self.inspect_button = qtw.QPushButton("Inspect blueprint")
        self.copy_button = qtw.QPushButton("Copy exchange")
        self.save_button = qtw.QPushButton("Save .txt")
        self.clear_button = qtw.QPushButton("Clear")
        self.library_save_button = qtw.QPushButton("Save to Library")
        for button in (self.paste_button, self.open_button, self.inspect_button,
                       self.copy_button, self.save_button, self.library_save_button,
                       self.clear_button):
            actions.addWidget(button)
        actions.addStretch()
        layout.addLayout(actions)

        self.status = qtw.QLabel("No blueprint imported")
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.summary = qtw.QLabel("Entity, tile and book counts appear after validation.")
        self.summary.setWordWrap(True)
        layout.addWidget(self.summary)

        splitter = qtw.QSplitter(Qt.Horizontal)
        self.scene = qtw.QGraphicsScene(self)
        self.preview = qtw.QGraphicsView(self.scene)
        self.preview.setObjectName("blueprintLayoutPreview")
        self.preview.setRenderHint(qtg.QPainter.Antialiasing, False)
        self.preview.setDragMode(qtw.QGraphicsView.ScrollHandDrag)
        self.preview.setBackgroundBrush(qtg.QBrush(qtg.QColor(Palette.CARD)))
        self.entities = qtw.QTableWidget(0, 5)
        self.entities.setObjectName("blueprintEntityTable")
        self.entities.setHorizontalHeaderLabels(
            ["Prototype", "X", "Y", "Direction", "Book path"])
        self.entities.setEditTriggers(qtw.QAbstractItemView.NoEditTriggers)
        self.entities.setSelectionBehavior(qtw.QAbstractItemView.SelectRows)
        self.entities.horizontalHeader().setStretchLastSection(True)
        splitter.addWidget(self.preview)
        splitter.addWidget(self.entities)
        splitter.setSizes([620, 520])
        layout.addWidget(splitter, 1)

        # Bounded blueprint editing operates on selected table entities.
        # Books remain read-only until an individual blueprint is opened.
        edit_actions = qtw.QHBoxLayout()
        self.move_x = qtw.QSpinBox()
        self.move_y = qtw.QSpinBox()
        for spin in (self.move_x, self.move_y):
            spin.setRange(-32, 32)
            spin.setValue(0)
        self.move_button = qtw.QPushButton("Move selected")
        self.rotate_button = qtw.QPushButton("Rotate 90?")
        self.delete_button = qtw.QPushButton("Delete selected")
        self.undo_button = qtw.QPushButton("Undo")
        self.redo_button = qtw.QPushButton("Redo")
        for control in (qtw.QLabel("?X"), self.move_x, qtw.QLabel("?Y"),
                        self.move_y, self.move_button, self.rotate_button,
                        self.delete_button, self.undo_button, self.redo_button):
            edit_actions.addWidget(control)
        edit_actions.addStretch()
        layout.addLayout(edit_actions)
        self.move_button.clicked.connect(lambda: self._apply_edit("move"))
        self.rotate_button.clicked.connect(lambda: self._apply_edit("rotate"))
        self.delete_button.clicked.connect(lambda: self._apply_edit("delete"))
        self.undo_button.clicked.connect(lambda: self._apply_edit("undo"))
        self.redo_button.clicked.connect(lambda: self._apply_edit("redo"))
        self.entities.itemSelectionChanged.connect(self._sync_edit_controls)
        self._sync_edit_controls()

        self.details = qtw.QLabel("Zoom with the mouse wheel; drag to pan the blueprint.")
        self.details.setObjectName("muted")
        layout.addWidget(self.details)

        self.copy_button.setEnabled(False)
        self.save_button.setEnabled(False)
        self.library_save_button.setEnabled(False)
        self.paste_button.clicked.connect(self.paste_from_clipboard)
        self.open_button.clicked.connect(self.open_file)
        self.inspect_button.clicked.connect(self.inspect_input)
        self.copy_button.clicked.connect(self.copy_exchange)
        self.save_button.clicked.connect(self.save_file)
        self.clear_button.clicked.connect(self.clear)
        self.library_save_button.clicked.connect(self.save_to_library)

        self.library_panel = BlueprintLibraryPanel()
        self.designer = BlueprintDesigner()
        self.tabs.addTab(self.library_panel, "My Library & Books")
        self.tabs.addTab(self.designer, "Create Blueprint")
        self.tabs.addTab(self.inspector, "Preview & Export")
        self.library_panel.openDocument.connect(self.open_document)
        self.designer.generated.connect(self.show_generated)

    def set_catalog_snapshot(self, snapshot):
        """Pass the authoritative observed catalog into the creator."""
        self.designer.set_snapshot(snapshot)

    def open_document(self, document: dict):
        """Open one stored book entry in the verified local inspector."""
        self.load_exchange(encode_document(document))
        self.tabs.setCurrentWidget(self.inspector)

    def show_generated(self, result: dict):
        """Inspect the real generated exchange without claiming in-game construction."""
        self.load_exchange(result["exchange"])
        self.tabs.setCurrentWidget(self.inspector)
        routes = result.get("routing_preflight", {}).get("status", "not_verified")
        fluids = result.get("fluid_preflight", {}).get("status", "not_verified")
        power = result.get("power_preflight", {}).get("status", "not_verified")
        geometry = result.get("geometry_preflight", {}).get("status", "unverified")
        self.status.setText(
            f"Generated {result['machine_count']} observed machines. "
            f"Geometry: {geometry}; item lanes: {routes}; pipes: {fluids}; "
            f"power: {power}. DRAFT only; live construction NOT verified.")

    def save_to_library(self):
        if self.document is None:
            return
        try:
            self.library_panel.store_document(self.document)
            self.status.setText("Saved to My Library (local). No game changes made.")
        except (OSError, ValueError) as exc:
            self.status.setText(f"Library save failed: {exc}")

    def clear(self):
        self.history = None
        self._row_entity_ids.clear()
        self.document = None
        self.export_text = ""
        self.last_error = ""
        self.input.clear()
        self.scene.clear()
        self.entities.setRowCount(0)
        self.copy_button.setEnabled(False)
        self.save_button.setEnabled(False)
        self.library_save_button.setEnabled(False)
        self.status.setText("No blueprint imported")
        self.summary.setText("Entity, tile and book counts appear after validation.")
        self.details.setText("Zoom with the mouse wheel; drag to pan the blueprint.")
        self._sync_edit_controls()

    def _selected_entity_number(self) -> int:
        row = self.entities.currentRow()
        if row < 0 or row >= len(self._row_entity_ids):
            raise BlueprintEditError("Select an entity row to edit")
        return self._row_entity_ids[row]

    def _sync_edit_controls(self) -> None:
        history = self.history
        editable = history is not None
        selected = editable and 0 <= self.entities.currentRow() < len(self._row_entity_ids)
        for control in (self.move_button, self.rotate_button, self.delete_button):
            control.setEnabled(bool(selected))
        self.undo_button.setEnabled(bool(history is not None and history.can_undo))
        self.redo_button.setEnabled(bool(history is not None and history.can_redo))

    def _apply_edit(self, operation: str) -> None:
        history = self.history
        if history is None:
            self.status.setText("Select a single blueprint to edit; books remain read-only.")
            return
        try:
            if operation == "move":
                updated = history.move(
                    self._selected_entity_number(), self.move_x.value(), self.move_y.value())
            elif operation == "rotate":
                updated = history.rotate(self._selected_entity_number())
            elif operation == "delete":
                updated = history.delete(self._selected_entity_number())
            elif operation == "undo":
                updated = history.undo()
            elif operation == "redo":
                updated = history.redo()
            else:
                raise BlueprintEditError("Unsupported editor operation")
            if not self.load_exchange(encode_document(updated)):
                raise BlueprintEditError("Edited blueprint was rejected by validator")
        except (BlueprintEditError, ValueError) as error:
            self.status.setText(f"Edit refused: {error}")
            self._sync_edit_controls()
            return
        self.history = history
        self.input.setPlainText(self.export_text)
        self._sync_edit_controls()
        self.status.setText(
            f"Edit applied: {operation}. Exchange round-trip validated. "
            "Geometry, routing and game buildability must be revalidated.")

    def paste_from_clipboard(self):
        self.input.setPlainText(qtw.QApplication.clipboard().text())
        self.inspect_input()

    def inspect_input(self):
        self.load_exchange(self.input.toPlainText().strip())

    def load_exchange(self, value: str) -> bool:
        """Accept only an R07-validated, round-trip-equivalent document."""
        self.history = None
        self._row_entity_ids.clear()
        self.document = None
        self.export_text = ""
        self.scene.clear()
        self.entities.setRowCount(0)
        self.copy_button.setEnabled(False)
        self.save_button.setEnabled(False)
        self.library_save_button.setEnabled(False)
        try:
            if len(value) > MAX_ENCODED_CHARS:
                raise BlueprintError("Blueprint exceeds the encoded length limit")
            document = decode(value)
            encoded = encode_document(document)
            if decode(encoded) != document:
                raise BlueprintError("Export round trip changed the blueprint")
            metadata = describe(document)
        except (BlueprintError, ValueError, TypeError, RecursionError) as exc:
            self.last_error = str(exc)[:250]
            self.status.setText("Import refused: " + self.last_error)
            self.summary.setText("No blueprint loaded. Previous preview cleared.")
            return False

        self.last_error = ""
        self.document = document
        self.export_text = encoded
        if "blueprint" in document:
            try:
                self.history = BlueprintHistory(document)
            except BlueprintEditError:
                self.history = None
        self.copy_button.setEnabled(True)
        self.save_button.setEnabled(True)
        self.library_save_button.setEnabled(True)
        rows = list(_entities(document))
        counts = Counter(str(e.get("name", "unknown")) for _, e in rows)
        examples = ", ".join(f"{name} ×{count}" for name, count in counts.most_common(7))
        metadata_counts = (
            f"{metadata['entity_count']} entities • {metadata['tile_count']} tiles"
            if metadata["kind"] == "blueprint"
            else f"{metadata['blueprint_count']} direct book entries • {len(rows)} entities across entries"
        )
        self.status.setText(
            f"VALIDATED • {metadata['kind']} • game version code {metadata['version']} "
            "• document-equivalent exchange export confirmed")
        self.summary.setText(f"{metadata_counts} • {examples}")
        self._populate(rows)
        self._sync_edit_controls()
        return True

    def _populate(self, rows: list):
        self._row_entity_ids.clear()
        scene = self.scene
        table = self.entities
        colors = {}
        # Use actual installed Factorio icons when available.
        # Avoid claiming a generic colored square is an in-game texture.
        assets = (getattr(self, "factorio_profile", None)
                  or "pyanodons-2-1-23")
        icons_found = 0
        shown = 0
        for book_path, entity in rows:
            if shown >= max(MAX_PREVIEW_ENTITIES, MAX_TABLE_ROWS):
                break
            xy = _coordinates(entity)
            if xy is None:
                continue
            name = str(entity.get("name", "unknown"))[:100]
            if name not in colors:
                hue = (len(colors) * 47 + 32) % 360
                colors[name] = qtg.QColor.fromHsv(hue, 135, 215)
            x, y = xy
            if shown < MAX_PREVIEW_ENTITIES:
                pixmap = icon_pixmap(assets, name)
                if pixmap is not None:
                    item = scene.addPixmap(pixmap.scaled(
                        32, 32, Qt.KeepAspectRatio, Qt.SmoothTransformation))
                    item.setPos(x * 36 - 16, y * 36 - 16)
                    # Blueprints use 16 cardinal subdivisions per full turn.
                    # Rotating the icon is only an orientation cue; the full
                    # entity animation/sprite atlas is still not rendered.
                    direction = entity.get("direction", 0)
                    if type(direction) is int and 0 <= direction <= 15:
                        item.setTransformOriginPoint(16, 16)
                        item.setRotation(direction * 22.5)
                    item.setToolTip(name)
                    icons_found += 1
                else:
                    scene.addRect(x * 36 - 16, y * 36 - 16, 32, 32,
                                  qtg.QPen(qtg.QColor(Palette.BORDER), 0.1),
                                  qtg.QBrush(colors[name]))
            if shown < MAX_TABLE_ROWS:
                index = table.rowCount()
                table.insertRow(index)
                self._row_entity_ids.append(int(entity.get("entity_number", -1)))
                for column, value in enumerate(
                        (name, f"{x:g}", f"{y:g}",
                         str(entity.get("direction", 0)), book_path or "root")):
                    table.setItem(index, column, qtw.QTableWidgetItem(value))
            shown += 1
        if shown:
            bounds = scene.itemsBoundingRect()
            scene.setSceneRect(bounds.adjusted(-12, -12, 12, 12))
            self.preview.fitInView(scene.sceneRect(), Qt.KeepAspectRatio)
        self.details.setText(
            f"Preview drawn: {min(shown, MAX_PREVIEW_ENTITIES)} / {len(rows)} entities "
            f"(hard cap {MAX_PREVIEW_ENTITIES}); table rows: {table.rowCount()} "
            f"(hard cap {MAX_TABLE_ROWS}). {icons_found} installed game icons; "
            "unknown entities use placeholders. Icons are not full entity sprites.")

    def load_path(self, path: Path) -> bool:
        """Open a bounded local exchange-text file (no network/game access)."""
        try:
            path = Path(path)
            if path.stat().st_size > MAX_IMPORT_FILE_BYTES:
                raise BlueprintError("Blueprint text file is too large")
            content = path.read_text(encoding="utf-8-sig").strip()
        except (OSError, UnicodeError, BlueprintError) as exc:
            self.status.setText(f"File could not be opened: {type(exc).__name__}: {exc}")
            return False
        self.input.setPlainText(content)
        return self.load_exchange(content)

    def open_file(self):
        name, _ = qtw.QFileDialog.getOpenFileName(
            self, "Open Factorio blueprint exchange string", str(EXPORTS_HOME), "Text files (*.txt);;All files (*)")
        if name:
            self.load_path(Path(name))

    def copy_exchange(self):
        if self.document is not None and self.export_text:
            qtw.QApplication.clipboard().setText(self.export_text)
            self.status.setText("Validated exchange copied to clipboard (game unchanged).")

    def save_file(self):
        if self.document is None or not self.export_text:
            return
        EXPORTS_HOME.mkdir(parents=True, exist_ok=True)
        name, _ = qtw.QFileDialog.getSaveFileName(
            self, "Export Factorio blueprint string", str(EXPORTS_HOME / "blueprint.txt"), "Text files (*.txt)")
        if name:
            try:
                Path(name).write_text(self.export_text + "\n", encoding="utf-8")
                self.status.setText("Validated exchange saved locally (game unchanged).")
            except OSError as exc:
                self.status.setText(f"Export failed: {type(exc).__name__}: {exc}")

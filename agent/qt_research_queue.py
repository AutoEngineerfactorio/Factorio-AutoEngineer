"""Research workspace: observed technology browser, details, tree and queue.

The workspace shows **real** research state. Two sources feed it:

* the observed research document that the ``autoengineer-input_2.1.23`` mod
  writes to ``script-output/autoengineer/research/current.json`` — read
  through :mod:`research_observation`, which validates the save identifier,
  the mod signature and the observation age before the data is shown;
* the observed recipe catalog, used for the technology-to-recipe unlock map
  and as a fallback list of technology names when the full research document
  is not available yet.

The offline **research plan** is kept as an explicitly separate local
ordering. It is a plan, not an in-game command: nothing in this module sends
a gameplay action, and a queued plan entry is never reported as a change to
the game's own research queue.
"""
from __future__ import annotations

from importlib import import_module
from pathlib import Path
from typing import Any

from qt_catalog import CatalogSnapshot
from research_model import (
    ALL_STATES,
    MAX_PLAN_ENTRIES,
    ResearchModel,
    ResearchPlan,
    TechnologyState,
    model_from_snapshot,
    observed_technologies,
    unlocks_from_snapshot,
)

#: The pure helpers are re-exported so that existing callers keep one import
#: path for the research workspace.
__all__ = [
    "ALL_STATES",
    "DEFAULT_QUEUE",
    "MAX_QUEUE",
    "MAX_VISIBLE_ROWS",
    "ResearchPlan",
    "ResearchQueueWidget",
    "model_from_snapshot",
    "observed_technologies",
    "unlocks_from_snapshot",
]

qtw = import_module("PySide6.QtWidgets")
qt = import_module("PySide6.QtCore").Qt

DEFAULT_QUEUE = Path(__file__).resolve().parents[1] / ".local" / "research-plans" / "queue.json"
MAX_QUEUE = MAX_PLAN_ENTRIES

#: The maximum number of rows rendered in the technology table at once. A
#: Pyanodons profile observes more than a thousand technologies; rendering all
#: of them into Qt widgets would stall the UI thread.
MAX_VISIBLE_ROWS = 600


class ResearchQueueWidget(qtw.QWidget):
    """The research workspace: browser, details, dependency tree and queues.

    The widget never issues a gameplay action. It shows the observed
    technology graph, the observed in-game research queue, and a clearly
    labelled **local plan** ordering that the user can rearrange.
    """

    def __init__(self, parent=None, *, queue_file: Path = DEFAULT_QUEUE):
        super().__init__(parent)
        self.plan = ResearchPlan(queue_file)
        self.snapshot: CatalogSnapshot | None = None
        self.model: ResearchModel | None = None
        self.observation = None
        self._rows: list[TechnologyState] = []
        self._filter_states: set[str] = set()
        self._sort = "name"
        layout = qtw.QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.banner = qtw.QLabel(
            "RESEARCH  •  Observed technology graph. The local plan below is a "
            "plan only — it never changes the in-game research queue.")
        self.banner.setObjectName("muted")
        self.banner.setWordWrap(True)
        layout.addWidget(self.banner)
        self.status = qtw.QLabel("Waiting for an observed research document.")
        layout.addWidget(self.status)

        splitter = qtw.QSplitter(qt.Horizontal)
        browser = qtw.QWidget()
        left = qtw.QVBoxLayout(browser)
        left.setContentsMargins(0, 0, 0, 0)
        left.addWidget(qtw.QLabel("TECHNOLOGIES"))
        controls = qtw.QHBoxLayout()
        self.search = qtw.QLineEdit()
        self.search.setPlaceholderText("Filter observed technologies")
        self.search.textChanged.connect(self.refresh)
        controls.addWidget(self.search, 1)
        self.sort_box = qtw.QComboBox()
        self.sort_box.addItem("Name", "name")
        self.sort_box.addItem("State", "state")
        self.sort_box.addItem("Cost", "cost")
        self.sort_box.addItem("Level", "level")
        self.sort_box.currentIndexChanged.connect(self._sort_changed)
        controls.addWidget(self.sort_box)
        left.addLayout(controls)

        filters = qtw.QHBoxLayout()
        self.state_buttons: dict[str, Any] = {}
        for state in ALL_STATES:
            button = qtw.QPushButton(state)
            button.setCheckable(True)
            button.setToolTip(f"Show only {state} technologies")
            button.clicked.connect(
                lambda _checked, name=state: self._toggle_state(name))
            filters.addWidget(button)
            self.state_buttons[state] = button
        left.addLayout(filters)

        self.available = qtw.QTableWidget(0, 4)
        self.available.setHorizontalHeaderLabels(
            ["Technology", "State", "Level", "Cost"])
        self.available.setEditTriggers(qtw.QAbstractItemView.NoEditTriggers)
        self.available.setSelectionBehavior(qtw.QAbstractItemView.SelectRows)
        self.available.setSortingEnabled(False)
        self.available.horizontalHeader().setStretchLastSection(True)
        self.available.itemSelectionChanged.connect(self._selection_changed)
        left.addWidget(self.available, 1)
        self.add_button = qtw.QPushButton("Add selected to local plan")
        self.add_button.clicked.connect(self.add_selected)
        left.addWidget(self.add_button)
        splitter.addWidget(browser)

        detail = qtw.QWidget()
        right = qtw.QVBoxLayout(detail)
        right.setContentsMargins(0, 0, 0, 0)
        right.addWidget(qtw.QLabel("DETAILS"))
        self.details = qtw.QPlainTextEdit()
        self.details.setReadOnly(True)
        self.details.setObjectName("muted")
        right.addWidget(self.details, 1)

        right.addWidget(qtw.QLabel("DEPENDENCY CHAIN"))
        self.tree = qtw.QTreeWidget()
        self.tree.setColumnCount(3)
        self.tree.setHeaderLabels(["Technology", "State", "Level"])
        self.tree.setObjectName("researchDependencyTree")
        right.addWidget(self.tree, 1)

        right.addWidget(qtw.QLabel("OBSERVED IN-GAME RESEARCH QUEUE"))
        self.game_queue = qtw.QListWidget()
        self.game_queue.setObjectName("observedResearchQueue")
        right.addWidget(self.game_queue)
        self.game_queue_note = qtw.QLabel(
            "Read-only observation of the game's own research queue.")
        self.game_queue_note.setObjectName("muted")
        self.game_queue_note.setWordWrap(True)
        right.addWidget(self.game_queue_note)

        right.addWidget(qtw.QLabel("LOCAL RESEARCH PLAN (not the game queue)"))
        self.queue_list = qtw.QListWidget()
        self.queue_list.setObjectName("plannedResearchQueue")
        right.addWidget(self.queue_list)
        buttons = qtw.QHBoxLayout()
        self.up_button = qtw.QPushButton("Move up")
        self.down_button = qtw.QPushButton("Move down")
        self.remove_button = qtw.QPushButton("Remove")
        for button in (self.up_button, self.down_button, self.remove_button):
            buttons.addWidget(button)
        right.addLayout(buttons)
        self.up_button.clicked.connect(lambda: self.move_selected(-1))
        self.down_button.clicked.connect(lambda: self.move_selected(1))
        self.remove_button.clicked.connect(self.remove_selected)
        splitter.addWidget(detail)
        splitter.setSizes([660, 560])
        layout.addWidget(splitter, 1)
        self.refresh()

    # -- data sources ---------------------------------------------------

    def set_snapshot(self, snapshot: CatalogSnapshot) -> None:
        """Show the observed recipe catalog's technology information."""
        self.snapshot = snapshot
        if self.model is None:
            self.model = model_from_snapshot(snapshot)
        else:
            # The observed research document stays authoritative for the
            # graph; the catalog only contributes the unlock map.
            self.model.unlocks = unlocks_from_snapshot(snapshot)
        self.refresh()

    def set_observation(self, observation) -> None:
        """Show a validated research observation.

        The observation carries the real technology graph, the real costs and
        the game's own research queue. It replaces the catalog-derived
        model entirely.
        """
        self.observation = observation
        model = observation.model
        if self.snapshot is not None:
            unlocks = unlocks_from_snapshot(self.snapshot)
            if unlocks:
                model.unlocks = {**unlocks, **model.unlocks}
        self.model = model
        self.refresh()

    def clear_observation(self, reason: str) -> None:
        """Drop a stale observation and say why."""
        self.observation = None
        self.status.setText(reason)

    # -- rendering -------------------------------------------------------

    def refresh(self) -> None:
        """Rebuild the technology table, the tree and both queues."""
        self._rows = self._visible_states()
        self.available.setRowCount(len(self._rows))
        for row, state in enumerate(self._rows):
            technology = state.technology
            self.available.setItem(row, 0, qtw.QTableWidgetItem(technology.name))
            self.available.setItem(row, 1, qtw.QTableWidgetItem(state.state))
            self.available.setItem(row, 2, qtw.QTableWidgetItem(
                str(technology.level)))
            self.available.setItem(row, 3, qtw.QTableWidgetItem(
                self._cost_text(technology)))
        self._render_queue()
        self._render_tree()
        self._render_status()

    def _visible_states(self) -> list[TechnologyState]:
        if self.model is None:
            return []
        return self.model.search(
            self.search.text(), self._filter_states or None, self._sort)[:MAX_VISIBLE_ROWS]

    def _cost_text(self, technology) -> str:
        if technology.time is None and technology.count is None:
            return "unknown"
        parts = []
        if technology.time is not None:
            parts.append(f"{technology.time:g}s")
        if technology.count is not None:
            parts.append(f"{technology.count} units")
        return " / ".join(parts)

    def _render_queue(self) -> None:
        self.game_queue.clear()
        if self.model is not None:
            if self.model.active:
                self.game_queue.addItem(f"● {self.model.active} (active)")
                if self.model.progress is not None:
                    self.game_queue.addItem(
                        f"    progress {self.model.progress:.1%}")
            for index, name in enumerate(self.model.queue, 1):
                self.game_queue.addItem(f"{index:02d}  {name}")
            if not self.model.queue and not self.model.active:
                self.game_queue.addItem("No research queued in the game.")
        else:
            self.game_queue.addItem("No observed research document.")

        self.queue_list.clear()
        done = {name for name, technology in
                (self.model.technologies.items() if self.model else ())
                if technology.researched}
        for index, name in enumerate(self.plan.queue, 1):
            marker = "done" if name in done else "pending"
            self.queue_list.addItem(f"{index:02d}  {name}  [{marker}]")

    def _render_tree(self) -> None:
        self.tree.clear()
        current = self.selected_state()
        if current is None:
            return
        if self.model is None:
            return
        chain = self.model.dependency_chain(current.name)
        if not chain:
            self.tree.addTopLevelItem(qtw.QTreeWidgetItem(
                ["No observed prerequisites", "", ""]))
            return
        items: dict[str, Any] = {}
        for name in chain:
            state = self.model.state_of(name)
            item = qtw.QTreeWidgetItem(
                [name, state.state, str(state.technology.level)])
            items[name] = item
            self.tree.addTopLevelItem(item)
        # Attach each technology under the prerequisite it directly needs,
        # so the chain reads as a dependency tree.
        for name, item in items.items():
            technology = self.model.technologies.get(name)
            if technology is None:
                continue
            for prerequisite in technology.prerequisites:
                parent = items.get(prerequisite)
                if parent is not None:
                    parent.addChild(item)
                    break

    def _render_status(self) -> None:
        if self.model is None:
            self.status.setText(
                "No observed research document. Load the observed catalog to "
                "discover technologies.")
            self.add_button.setEnabled(False)
            return
        counts = self.model.counts()
        summary = " • ".join(
            f"{state}: {counts.get(state, 0)}" for state in ALL_STATES)
        source = "catalog only"
        if self.observation is not None:
            source = (f"observed document save {self.observation.save_id} "
                      f"tick {self.observation.tick}")
        self.status.setText(
            f"{len(self.model.technologies)} observed technologies • {summary} "
            f"• source: {source} • showing {len(self._rows)}")
        self.add_button.setEnabled(bool(self._rows))

    # -- selection -------------------------------------------------------

    def selected_state(self) -> TechnologyState | None:
        """The currently selected technology, or ``None``."""
        row = self.available.currentRow()
        if row < 0 or row >= len(self._rows):
            return None
        return self._rows[row]

    def _selection_changed(self) -> None:
        state = self.selected_state()
        if state is None:
            self.details.setPlainText("")
            return
        self.details.setPlainText(self._detail_text(state))
        self._render_tree()

    def _detail_text(self, state: TechnologyState) -> str:
        technology = state.technology
        lines = [f"Technology: {technology.name}",
                 f"State: {state.state}"]
        if technology.level:
            lines.append(f"Level: {technology.level}")
        if technology.max_level is not None:
            lines.append(f"Maximum level: {technology.max_level}")
        if technology.repeatable is True:
            lines.append("Repeatable research: yes (no level limit observed)")
        if technology.upgrade is True:
            lines.append("Upgrade research: yes")
        if technology.visible:
            lines.append("Visible when disabled: yes")
        if state.missing_prerequisites:
            lines.append("Missing prerequisites: "
                         + ", ".join(state.missing_prerequisites))
        if state.unresolved_prerequisites:
            lines.append("Unresolved prerequisites (not in the observation): "
                         + ", ".join(state.unresolved_prerequisites))
        if technology.prerequisites:
            lines.append("Prerequisites: "
                         + ", ".join(technology.prerequisites))
        if technology.ingredients:
            lines.append("Research cost:")
            for ingredient in technology.ingredients:
                lines.append(f"  {ingredient.amount} x {ingredient.name}")
            lines.append(f"  total {technology.total_ingredients} science packs")
        else:
            lines.append("Research cost: not observed")
        if technology.time is not None:
            lines.append(f"Research time: {technology.time:g}s")
        if technology.count is not None:
            lines.append(f"Research units: {technology.count}")
        unlocks = self.model.unlock_names(technology.name) if self.model else ()
        if unlocks:
            lines.append("Unlocks recipes:")
            for recipe in unlocks[:40]:
                lines.append(f"  {recipe}")
            if len(unlocks) > 40:
                lines.append(f"  ... and {len(unlocks) - 40} more")
        dependents = self.model.dependents(technology.name) if self.model else []
        if dependents:
            lines.append("Required by: " + ", ".join(dependents[:40]))
        if self.model and self.model.active:
            lines.append("")
            lines.append(f"Active research: {self.model.active}")
            if self.model.progress is not None:
                lines.append(f"Progress: {self.model.progress:.1%}")
        return "\n".join(lines)

    # -- filters ---------------------------------------------------------

    def _toggle_state(self, state: str) -> None:
        button = self.state_buttons[state]
        if button.isChecked():
            self._filter_states.add(state)
        else:
            self._filter_states.discard(state)
        self.refresh()

    def _sort_changed(self) -> None:
        self._sort = self.sort_box.currentData() or "name"
        self.refresh()

    # -- local plan ------------------------------------------------------

    def add_selected(self) -> None:
        state = self.selected_state()
        if state is None:
            self.details.setPlainText("Select an observed technology first.")
            return
        name = state.name
        if state.is_researched:
            self.details.setPlainText(f"{name} is already researched.")
            return
        if self.plan.add(name):
            self.refresh()
            self._selection_changed()
            self.details.setPlainText(
                f"Added {name} to the LOCAL plan. No gameplay action was sent; "
                f"the in-game research queue is unchanged.")
        else:
            self.details.setPlainText(
                f"{name} is already in the local plan, or the plan limit "
                f"({MAX_QUEUE}) is reached.")

    def move_selected(self, offset: int) -> None:
        row = self.queue_list.currentRow()
        self.plan.move(row, offset)
        self.refresh()
        self.queue_list.setCurrentRow(row + offset)

    def remove_selected(self) -> None:
        self.plan.remove(self.queue_list.currentRow())
        self.refresh()

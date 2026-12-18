"""Technology graph model derived from an observed Factorio research export.

The model is built from the **observed** research document that the
``autoengineer-input_2.1.25`` mod writes to
``script-output/autoengineer/research/current.json``. Every field used here is
a field the mod reads from a real Factorio 2.1.23 runtime object:

``name``, ``researched``, ``enabled``, ``visible``, ``level``,
``prerequisites``, ``ingredients`` (``{name, amount}``), ``count`` and ``time``.

Nothing in this module invents a technology, a prerequisite, a science pack or
a cost. A technology that was not observed is simply unknown to the model, and
a prerequisite that was not observed is reported as an *unresolved*
prerequisite rather than being silently satisfied.

The derived per-technology state follows Factorio's own rules:

``researched``
    The force has finished this technology (level > 0).
``queued``
    The technology is present in the force's research queue.
``available``
    The technology is enabled and every prerequisite is researched, so it can
    be queued right now.
``blocked``
    The technology is enabled but at least one prerequisite is not researched.
``disabled``
    The technology cannot be researched at all (``enabled`` is false).

An *unknown* prerequisite (observed technology references a prerequisite the
observation does not contain) makes the technology **blocked**, never
available, because availability cannot be proven without the missing data.
"""
from __future__ import annotations

import json
import os
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Mapping, Sequence

#: Observed maximum number of technologies in one research document.
MAX_TECHNOLOGIES = 16384
#: Observed maximum number of prerequisites for one technology.
MAX_PREREQUISITES = 256
#: Observed maximum number of research ingredients for one technology.
MAX_INGREDIENTS = 64
#: Maximum length of a technology or item name accepted from an observation.
MAX_NAME_LENGTH = 256

RESEARCHED = "Researched"
QUEUED = "Queued"
AVAILABLE = "Available"
BLOCKED = "Blocked"
DISABLED = "Disabled"

#: States a user can filter the browser by.
ALL_STATES = (RESEARCHED, QUEUED, AVAILABLE, BLOCKED, DISABLED)

#: The single state used when the observation itself is unusable.
UNKNOWN = "Unknown"


class ResearchDataError(ValueError):
    """Raised when an observation cannot be trusted enough to model."""


#: The maximum number of entries in the local research plan.
MAX_PLAN_ENTRIES = 256


class ResearchPlan:
    """A persistent LOCAL research ordering.

    This is a plan, not a game command. It is never sent to Factorio and it
    is never presented as a change to the in-game research queue. The class
    lives here, away from the Qt layer, so the plan can be used and tested
    without the optional UI dependency.
    """

    def __init__(self, path: Path):
        self.path = Path(path)
        self.queue: list[str] = []
        self.load()

    def load(self) -> None:
        """Read the plan from disk, ignoring an unusable file."""
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            names = data.get("queue") if isinstance(data, dict) else None
            if isinstance(names, list):
                self.queue = [x for x in names[:MAX_PLAN_ENTRIES]
                              if isinstance(x, str) and 0 < len(x) <= 256]
                self.queue = list(dict.fromkeys(self.queue))
        except (OSError, ValueError, TypeError):
            self.queue = []

    def save(self) -> None:
        """Write the plan to disk atomically."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps({"version": 1, "queue": self.queue}, indent=2)
        fd, temporary = tempfile.mkstemp(prefix=".research-",
                                        dir=str(self.path.parent))
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                stream.write(payload + "\n")
            os.replace(temporary, self.path)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)

    def add(self, name: str) -> bool:
        """Append one technology to the plan."""
        if (not isinstance(name, str) or not name or len(name) > 256
                or name in self.queue or len(self.queue) >= MAX_PLAN_ENTRIES):
            return False
        self.queue.append(name)
        self.save()
        return True

    def remove(self, index: int) -> None:
        """Drop one entry of the plan."""
        if 0 <= index < len(self.queue):
            self.queue.pop(index)
            self.save()

    def move(self, index: int, offset: int) -> None:
        """Move one entry of the plan by ``offset`` positions."""
        other = index + offset
        if 0 <= index < len(self.queue) and 0 <= other < len(self.queue):
            self.queue[index], self.queue[other] = self.queue[other], self.queue[index]
            self.save()


def observed_technologies(snapshot) -> list[tuple[str, str]]:
    """Find known technology names in an observed recipe catalog.

    The catalog rows carry the technologies that unlock each recipe, so the
    names are real, observed identifiers. A name that the catalog does not
    carry is never invented.
    """
    if snapshot is None or not getattr(snapshot, "known", False):
        return []
    researched = set(snapshot.research)
    names = set(researched)
    for recipe in snapshot.recipes:
        unlocks = recipe.get("unlock_technologies")
        if isinstance(unlocks, (list, tuple)):
            for unlock in unlocks:
                if isinstance(unlock, dict):
                    name = unlock.get("name")
                    if isinstance(name, str) and name:
                        names.add(name)
    return [(name, "Researched" if name in researched else "Not confirmed researched")
            for name in sorted(names)]


def unlocks_from_snapshot(snapshot) -> dict[str, tuple[str, ...]]:
    """Build the technology-to-recipe unlock map from the observed catalog.

    The catalog rows carry the technologies that unlock each recipe, so the
    reverse map lists the recipes each technology unlocks. Only observed
    technologies are listed; nothing is inferred.
    """
    if snapshot is None or not getattr(snapshot, "known", False):
        return {}
    unlocks: dict[str, list[str]] = {}
    for recipe in snapshot.recipes:
        name = recipe.get("name")
        if not isinstance(name, str) or not name:
            continue
        for unlock in recipe.get("unlock_technologies") or ():
            if not isinstance(unlock, dict):
                continue
            technology = unlock.get("name")
            if isinstance(technology, str) and technology:
                unlocks.setdefault(technology, []).append(name)
    return {key: tuple(sorted(value)) for key, value in unlocks.items()}


def model_from_snapshot(snapshot) -> "ResearchModel | None":
    """Build a research model from the observed recipe catalog alone.

    The catalog only knows which technologies exist and which are researched.
    It does not know the prerequisites, the costs or the game queue, so the
    model built here reports every unresearched technology as **blocked**
    rather than pretending it is available.
    """
    if snapshot is None or not getattr(snapshot, "known", False):
        return None
    researched = set(snapshot.research)
    technologies = {
        name: Technology(
            name=name, researched=name in researched, enabled=name in researched,
            visible_when_disabled=False,
            level=1 if name in researched else 0,
            prerequisites=(), ingredients=(), count=None, time=None)
        for name, _state in observed_technologies(snapshot)
    }
    return ResearchModel(
        technologies=technologies,
        queue=(),
        active=None,
        progress=None,
        save_id=None,
        mod_signature=None,
        tick=None,
        unlocks=unlocks_from_snapshot(snapshot),
    )


@dataclass(frozen=True)
class ResearchIngredient:
    """One science-pack line of a technology's research cost."""

    name: str
    amount: int

    @property
    def is_fluid(self) -> bool:
        """Whether the ingredient is a fluid.

        The observation records the ingredient *name* only. Factorio's
        research ingredients are items in 2.1.23 (``ResearchIngredient`` is
        ``(ItemID, uint16)``), so a fluid cannot be observed here and this
        property stays false rather than guessing.
        """
        return False


@dataclass(frozen=True)
class Technology:
    """One observed technology and its observed cost."""

    name: str
    researched: bool
    enabled: bool
    visible_when_disabled: bool
    level: int
    prerequisites: tuple[str, ...]
    ingredients: tuple[ResearchIngredient, ...]
    count: int | None
    time: float | None
    max_level: int | None = None
    upgrade: bool | None = None
    repeatable: bool | None = None

    @property
    def visible(self) -> bool:
        """Whether the technology is shown even while it is disabled.

        Factorio 2.1.23 names this ``LuaTechnology.visible_when_disabled``. An
        observation written before the exporter used the shorter name still
        carries the same meaning, so both are read.
        """
        return self.visible_when_disabled

    @property
    def is_repeatable(self) -> bool:
        """Whether the technology can be researched more than once.

        The exporter reports this directly from the technology prototype's
        ``max_level``. A technology observed at a level above one has also
        been researched more than once.
        """
        if self.repeatable is not None:
            return bool(self.repeatable)
        return self.level > 1

    @property
    def total_ingredients(self) -> int:
        """Total number of science packs of every kind for one research."""
        return sum(ingredient.amount for ingredient in self.ingredients)


@dataclass(frozen=True)
class TechnologyState:
    """A technology together with its derived research state."""

    technology: Technology
    state: str
    missing_prerequisites: tuple[str, ...] = ()
    unresolved_prerequisites: tuple[str, ...] = ()

    @property
    def name(self) -> str:
        """The technology name."""
        return self.technology.name

    @property
    def is_researched(self) -> bool:
        """Whether the technology is already researched."""
        return self.state == RESEARCHED

    @property
    def is_queueable(self) -> bool:
        """Whether the technology can be added to the research queue now."""
        return self.state == AVAILABLE


@dataclass
class ResearchModel:
    """The observed technology graph with derived states.

    The model is a plain data structure: it holds no widgets, performs no I/O
    and never reaches into Factorio. It is built from one observed research
    document and is safe to hand to the Qt thread.
    """

    technologies: dict[str, Technology] = field(default_factory=dict)
    queue: tuple[str, ...] = ()
    active: str | None = None
    progress: float | None = None
    save_id: str | None = None
    mod_signature: str | None = None
    tick: int | None = None
    #: Technology names that unlock a recipe, mapped to the recipe names.
    unlocks: dict[str, tuple[str, ...]] = field(default_factory=dict)

    # -- construction ---------------------------------------------------

    @classmethod
    def from_observation(cls, document: Mapping[str, object]) -> "ResearchModel":
        """Build a model from one observed research document.

        Raises :class:`ResearchDataError` when the document is not a usable
        observation. The caller decides whether that is a hard failure or a
        degraded, empty model.
        """
        if not isinstance(document, Mapping):
            raise ResearchDataError("research observation is not an object")
        raw = document.get("technologies")
        if not isinstance(raw, Sequence) or isinstance(raw, (str, bytes)):
            raise ResearchDataError("research observation has no technology list")
        if len(raw) > MAX_TECHNOLOGIES:
            raise ResearchDataError(
                f"research observation carries {len(raw)} technologies, "
                f"above the {MAX_TECHNOLOGIES} bound")
        technologies: dict[str, Technology] = {}
        for entry in raw:
            technology = _technology(entry)
            if technology is None:
                continue
            if technology.name in technologies:
                raise ResearchDataError(
                    f"research observation repeats technology {technology.name!r}")
            technologies[technology.name] = technology
        queue = _queue(document.get("queue"))
        unlocks = _unlocks(document.get("unlocks"))
        return cls(
            technologies=technologies,
            queue=queue,
            active=_name(document.get("active")),
            progress=_progress(document.get("progress")),
            save_id=_name(document.get("save_id")),
            mod_signature=_name(document.get("mod_signature")),
            tick=_tick(document.get("tick")),
            unlocks=unlocks,
        )

    # -- derived state -------------------------------------------------

    def state_of(self, name: str) -> TechnologyState:
        """Return the derived research state of one technology.

        An unobserved technology is reported as :data:`UNKNOWN` with no
        prerequisites, so the caller can never present it as available.
        """
        technology = self.technologies.get(name)
        if technology is None:
            return TechnologyState(
                technology=Technology(
                    name=name, researched=False, enabled=False,
                    visible_when_disabled=False,
                    level=0, prerequisites=(), ingredients=(), count=None,
                    time=None),
                state=UNKNOWN)
        return self._derive(technology)

    def _derive(self, technology: Technology) -> TechnologyState:
        if technology.researched:
            return TechnologyState(technology=technology, state=RESEARCHED)
        if technology.name in self.queue:
            return TechnologyState(technology=technology, state=QUEUED)
        if not technology.enabled:
            return TechnologyState(technology=technology, state=DISABLED)
        missing: list[str] = []
        unresolved: list[str] = []
        for prerequisite in technology.prerequisites:
            other = self.technologies.get(prerequisite)
            if other is None:
                unresolved.append(prerequisite)
            elif not other.researched:
                missing.append(prerequisite)
        if missing or unresolved:
            return TechnologyState(
                technology=technology, state=BLOCKED,
                missing_prerequisites=tuple(missing),
                unresolved_prerequisites=tuple(unresolved))
        return TechnologyState(technology=technology, state=AVAILABLE)

    def states(self) -> dict[str, TechnologyState]:
        """Return every technology's derived state, keyed by technology name."""
        return {name: self._derive(technology)
                for name, technology in self.technologies.items()}

    def by_state(self) -> dict[str, list[str]]:
        """Return the technology names grouped by derived state."""
        grouped: dict[str, list[str]] = {state: [] for state in ALL_STATES}
        grouped[UNKNOWN] = []
        for name, state in self.states().items():
            grouped.setdefault(state.state, []).append(name)
        for names in grouped.values():
            names.sort()
        return grouped

    def search(self, text: str = "", states: Iterable[str] | None = None,
               sort: str = "name") -> list[TechnologyState]:
        """Return the technologies matching a filter.

        ``text`` matches the technology name case-insensitively. ``states``
        restricts the result to the named derived states. ``sort`` is one of
        ``name``, ``state``, ``cost`` or ``level``.
        """
        wanted = None
        if states is not None:
            wanted = {state for state in states if state in ALL_STATES}
            if not wanted:
                return []
        needle = (text or "").strip().casefold()
        matches = []
        for name, state in self.states().items():
            if wanted is not None and state.state not in wanted:
                continue
            if needle and needle not in name.casefold():
                continue
            matches.append(state)
        return _sort_states(matches, sort)

    # -- dependency traversal -------------------------------------------

    def dependency_chain(self, name: str, limit: int = 512) -> list[str]:
        """Return the transitive prerequisites of a technology.

        The result is in dependency order: a technology is listed **before**
        the technologies that require it. The traversal is a depth-first
        post-order walk, so a technology is emitted only after everything it
        depends on. The walk is bounded by ``limit`` so a pathological or
        cyclic graph cannot hang the UI thread, and a prerequisite cycle is
        broken by refusing to revisit a name.
        """
        if limit <= 0:
            return []
        ordered: list[str] = []
        seen: set[str] = set()
        stack: list[tuple[str, bool]] = [(name, False)]
        while stack and len(ordered) < limit:
            current, expanded = stack.pop()
            if expanded:
                if current != name and current not in ordered:
                    ordered.append(current)
                continue
            if current in seen:
                continue
            seen.add(current)
            technology = self.technologies.get(current)
            if technology is None:
                continue
            stack.append((current, True))
            for prerequisite in reversed(technology.prerequisites):
                if prerequisite not in seen:
                    stack.append((prerequisite, False))
        return ordered[:limit]

    def dependents(self, name: str) -> list[str]:
        """Return the observed technologies that list ``name`` as prerequisite."""
        return sorted(
            other.name for other in self.technologies.values()
            if name in other.prerequisites)

    def unlock_names(self, name: str) -> tuple[str, ...]:
        """Return the recipe names unlocked by a technology."""
        return self.unlocks.get(name, ())

    # -- totals ----------------------------------------------------------

    def counts(self) -> dict[str, int]:
        """Return the number of technologies in each derived state."""
        grouped = self.by_state()
        return {state: len(names) for state, names in grouped.items()}

    def is_empty(self) -> bool:
        """Whether the model observed no technology at all."""
        return not self.technologies


def _sort_states(matches: list[TechnologyState], sort: str) -> list[TechnologyState]:
    if sort == "state":
        order = {state: index for index, state in enumerate(ALL_STATES)}
        return sorted(
            matches,
            key=lambda item: (order.get(item.state, len(ALL_STATES)), item.name))
    if sort == "cost":
        return sorted(
            matches,
            key=lambda item: (
                item.technology.time if item.technology.time is not None else -1.0,
                item.name))
    if sort == "level":
        return sorted(
            matches, key=lambda item: (-item.technology.level, item.name))
    return sorted(matches, key=lambda item: item.name)


def _technology(entry: object) -> Technology | None:
    """Parse one observed technology record, or return ``None`` if unusable.

    The exporter names the visibility flag ``visible_when_disabled``, after
    the Factorio 2.1.23 attribute it reads. An observation written before
    that rename carries ``visible`` instead, and both are accepted.
    """
    if not isinstance(entry, Mapping):
        return None
    name = _name(entry.get("name"))
    if not name:
        return None
    visible = entry.get("visible_when_disabled")
    if visible is None:
        visible = entry.get("visible")
    return Technology(
        name=name,
        researched=bool(entry.get("researched")),
        enabled=bool(entry.get("enabled")),
        visible_when_disabled=bool(visible),
        level=_level(entry.get("level")),
        prerequisites=_prerequisites(entry.get("prerequisites")),
        ingredients=_ingredients(entry.get("ingredients")),
        count=_count(entry.get("count")),
        time=_time(entry.get("time")),
        max_level=_count(entry.get("max_level")),
        upgrade=_flag(entry.get("upgrade")),
        repeatable=_flag(entry.get("repeatable")),
    )


def _flag(raw: object) -> bool | None:
    """Read an observed boolean, or ``None`` when it was not observed."""
    if isinstance(raw, bool):
        return raw
    return None


def _prerequisites(raw: object) -> tuple[str, ...]:
    if not isinstance(raw, Sequence) or isinstance(raw, (str, bytes)):
        return ()
    names: list[str] = []
    for item in list(raw)[:MAX_PREREQUISITES]:
        name = _name(item)
        if name and name not in names:
            names.append(name)
    return tuple(names)


def _ingredients(raw: object) -> tuple[ResearchIngredient, ...]:
    if not isinstance(raw, Sequence) or isinstance(raw, (str, bytes)):
        return ()
    ingredients: list[ResearchIngredient] = []
    for item in list(raw)[:MAX_INGREDIENTS]:
        if not isinstance(item, Mapping):
            continue
        name = _name(item.get("name"))
        if not name:
            continue
        amount = item.get("amount")
        if not isinstance(amount, (int, float)) or isinstance(amount, bool):
            continue
        ingredients.append(ResearchIngredient(name=name, amount=int(amount)))
    return tuple(ingredients)


def _queue(raw: object) -> tuple[str, ...]:
    if not isinstance(raw, Sequence) or isinstance(raw, (str, bytes)):
        return ()
    names: list[str] = []
    for item in list(raw)[:MAX_TECHNOLOGIES]:
        name = _name(item)
        if name and name not in names:
            names.append(name)
    return tuple(names)


def _unlocks(raw: object) -> dict[str, tuple[str, ...]]:
    """Parse the technology-to-recipe unlock map of the research document.

    The exporter writes one entry per technology that unlocks something::

        {"automation": {"recipes": [...], "qualities": [...],
                        "locations": [...]}}

    An observation that only carries a plain list of recipe names is also
    accepted, because that was the earlier shape.
    """
    if not isinstance(raw, Mapping):
        return {}
    unlocks: dict[str, tuple[str, ...]] = {}
    for technology, entry in raw.items():
        name = _name(technology)
        if not name:
            continue
        recipes: list[str] = []
        if isinstance(entry, Mapping):
            source = entry.get("recipes")
        else:
            source = entry
        if isinstance(source, Sequence) and not isinstance(source, (str, bytes)):
            for recipe in list(source)[:MAX_PREREQUISITES]:
                recipe_name = _name(recipe)
                if recipe_name and recipe_name not in recipes:
                    recipes.append(recipe_name)
        if recipes:
            unlocks[name] = tuple(recipes)
    return unlocks


def _name(raw: object) -> str | None:
    if not isinstance(raw, str):
        return None
    name = raw.strip()
    if not name or len(name) > MAX_NAME_LENGTH:
        return None
    return name


def _progress(raw: object) -> float | None:
    if isinstance(raw, bool) or not isinstance(raw, (int, float)):
        return None
    value = float(raw)
    if value != value or value in (float("inf"), float("-inf")):
        return None
    if value < 0.0:
        return None
    return value


def _level(raw: object) -> int:
    if isinstance(raw, bool) or not isinstance(raw, (int, float)):
        return 0
    level = int(raw)
    return level if level > 0 else 0


def _tick(raw: object) -> int | None:
    if isinstance(raw, bool) or not isinstance(raw, (int, float)):
        return None
    tick = int(raw)
    return tick if tick >= 0 else None


def _count(raw: object) -> int | None:
    if isinstance(raw, bool) or not isinstance(raw, (int, float)):
        return None
    count = int(raw)
    return count if count >= 0 else None


def _time(raw: object) -> float | None:
    if isinstance(raw, bool) or not isinstance(raw, (int, float)):
        return None
    value = float(raw)
    if value != value or value in (float("inf"), float("-inf")):
        return None
    return value if value >= 0.0 else None

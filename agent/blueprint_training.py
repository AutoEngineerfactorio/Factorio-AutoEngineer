"""Your judgments on generated blueprints, kept privately as training data.

The generator reads items and recipes from the game, so what it cannot know is
whether a layout is any good.  Each rating stores the verdict, the reason, the
blueprint that was judged and, if you have one, your better blueprint.  The
file lives in the private, gitignored blueprint folder.  No Qt, no game access.
"""
from __future__ import annotations

import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping

from blueprint_document import decode
from blueprint_library import BLUEPRINTS_HOME
from blueprint_rows import generate

TRAINING_HOME = BLUEPRINTS_HOME / "training"
ITEM_SETS = Path(__file__).resolve().parent / "data" / "blueprint_item_sets.json"
SETS = ("Vanilla", "Space Age", "Mods", "Everything")
VERDICTS = ("accepted", "needs_fixing", "rejected")
REASONS = ("", "Too big", "Wrong belts or inserters", "Bad pipe run", "Bad power",
           "Wrong recipe or machine", "Wrong rates", "Other")
MAX_FILE_BYTES = 64_000_000


def catalog_from_snapshot(snapshot: Any) -> dict[str, Any]:
    """Turn the app's observed catalog into what the generator reads.

    Every recipe is treated as researched: you are judging layouts, not the
    progress of one save.
    """
    return training_catalog({
        "recipes": list(snapshot.recipes), "machines": list(snapshot.machines),
        "infrastructure": list(snapshot.infrastructure),
        "game_version": snapshot.game_version})


def training_catalog(catalog: Mapping[str, Any]) -> dict[str, Any]:
    """Copy a catalog with all recipes enabled."""
    return {**catalog, "recipes": [{**row, "enabled": True}
                                   for row in catalog.get("recipes") or ()]}


def _categories(recipe: Mapping[str, Any]) -> list:
    return list(recipe.get("categories") or [recipe.get("category")])


def items_in(catalog: Mapping[str, Any], chosen: str = "Everything") -> list[str]:
    """Return the items and fluids of one set that the catalog can talk about."""
    made = {part["name"]
            for recipe in catalog.get("recipes") or ()
            if not recipe.get("hidden") and "recycling" not in _categories(recipe)
            for part in recipe.get("products") or ()}
    if chosen == "Everything":
        return sorted(made)
    sets = json.loads(ITEM_SETS.read_text("utf-8"))
    vanilla, space_age = set(sets["vanilla"]), set(sets["space_age"])
    if chosen == "Vanilla":
        return sorted(made & vanilla)
    if chosen == "Space Age":
        return sorted(made & space_age)
    return sorted(made - vanilla - space_age)


def catalog_for(catalog: Mapping[str, Any], chosen: str) -> Mapping[str, Any]:
    """Keep Space Age and mod parts out of the layouts for the Vanilla set.

    The game being observed may have them loaded; a vanilla player does not.
    """
    if chosen != "Vanilla":
        return catalog
    sets = json.loads(ITEM_SETS.read_text("utf-8"))
    vanilla = set(sets["vanilla"])
    # Vanilla also has ores and water, which only Space Age has recipes for.
    foreign = set(sets["space_age"]) - set(sets["vanilla_names"])

    def plain(recipe: Mapping[str, Any]) -> bool:
        parts = list(recipe.get("ingredients") or ()) + list(recipe.get("products") or ())
        return not any(part.get("name") in foreign for part in parts)

    return {**catalog,
            "recipes": [row for row in catalog.get("recipes") or () if plain(row)],
            "machines": [row for row in catalog.get("machines") or () if row.get("name") in vanilla],
            "infrastructure": [row for row in catalog.get("infrastructure") or ()
                               if row.get("name") in vanilla]}


def build(catalog: Mapping[str, Any], item: str, per_minute: float,
          belt: str | None = None, **options: Any) -> dict[str, Any]:
    """Generate one blueprint; odd game data is reported, never raised."""
    try:
        return generate(catalog, {"item": item, "per_minute": per_minute, "belt": belt, **options})
    except (KeyError, TypeError, ValueError, ZeroDivisionError) as exc:
        return {"status": "unsupported", "warnings": [],
                "reason": f"generator error: {type(exc).__name__}: {exc}"}


def check_own_blueprint(text: str, item: str) -> str:
    """Validate a blueprint you pasted; return a remark about it, or ''."""
    document = decode(text.strip())            # raises on an invalid string
    if "blueprint" not in document:
        return "Saved. It is a book; only single blueprints are compared."
    recipes = {entity.get("recipe") for entity in document["blueprint"].get("entities", [])}
    if item not in recipes:
        return f"Saved. Note: no machine in it is set to the {item} recipe."
    return "Saved."


class TrainingStore:
    """Ratings keyed by item, written to one private JSON file."""

    def __init__(self, home: Path | None = None):
        self.path = Path(home or TRAINING_HOME) / "ratings.json"
        self.records: dict[str, dict[str, Any]] = {}
        if self.path.is_file():
            # A damaged file must stop here rather than be overwritten.
            if self.path.stat().st_size > MAX_FILE_BYTES:
                raise ValueError(f"{self.path} is too large")
            data = json.loads(self.path.read_text("utf-8"))
            if not isinstance(data, dict) or not isinstance(data.get("items"), dict):
                raise ValueError(f"{self.path} is not a ratings file")
            self.records = data["items"]

    def get(self, item: str) -> dict[str, Any]:
        return dict(self.records.get(item) or {})

    def update(self, item: str, **fields: Any) -> dict[str, Any]:
        """Merge fields into one item's record and save."""
        verdict = fields.get("verdict")
        if verdict is not None and verdict not in VERDICTS:
            raise ValueError(f"unknown verdict {verdict!r}")
        record = {**self.get(item), **fields,
                  "rated_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
        records = {**self.records, item: record}
        self._write(records)
        self.records = records
        return dict(record)

    def _write(self, records: Mapping[str, Any]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=self.path.parent,
                                         suffix=".tmp", delete=False) as file:
            json.dump({"version": 1, "items": records}, file, indent=1)
        os.replace(file.name, self.path)

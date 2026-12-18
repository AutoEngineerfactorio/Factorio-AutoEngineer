"""Validated single-blueprint edits with bounded undo/redo history."""
from __future__ import annotations

import copy
import math
from typing import Any, cast

from blueprint_document import decode
from blueprint_encoder import encode_document

MAX_EDIT_HISTORY = 32
MAX_EDIT_ENTITIES = 5000


class BlueprintEditError(ValueError):
    """An edit is unsupported or would invalidate the exchange document."""


class BlueprintHistory:
    def __init__(self, document: dict[str, Any]):
        self.current = self._validated(document)
        self.undo_stack: list[dict[str, Any]] = []
        self.redo_stack: list[dict[str, Any]] = []

    @staticmethod
    def _validated(document: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(document, dict) or "blueprint" not in document:
            raise BlueprintEditError("Editing books is not supported; open an individual blueprint")
        entities = document["blueprint"].get("entities")
        if not isinstance(entities, list) or len(entities) > MAX_EDIT_ENTITIES:
            raise BlueprintEditError("Invalid/oversized blueprint entity list")
        candidate = copy.deepcopy(document)
        try:
            value = encode_document(candidate)
            if decode(value) != candidate:
                raise BlueprintEditError("Blueprint edit failed to round trip")
        except (TypeError, ValueError, RecursionError) as error:
            raise BlueprintEditError(str(error)) from error
        return candidate

    @property
    def can_undo(self) -> bool:
        return bool(self.undo_stack)

    @property
    def can_redo(self) -> bool:
        return bool(self.redo_stack)

    def _commit(self, updated: dict[str, Any]) -> dict[str, Any]:
        checked = self._validated(updated)
        self.undo_stack.append(self.current)
        self.undo_stack[:] = self.undo_stack[-MAX_EDIT_HISTORY:]
        self.redo_stack.clear()
        self.current = checked
        return copy.deepcopy(self.current)

    def _entity(self, document: dict[str, Any], entity_number: int) -> dict[str, Any]:
        if type(entity_number) is not int:
            raise BlueprintEditError("Entity number must be an integer")
        rows = [e for e in document["blueprint"]["entities"]
                if e.get("entity_number") == entity_number]
        if len(rows) != 1:
            raise BlueprintEditError("Expected one selected entity")
        return rows[0]

    def move(self, entity_number: int, dx: int, dy: int) -> dict[str, Any]:
        if (type(dx) is not int or type(dy) is not int
                or abs(dx) > 32 or abs(dy) > 32 or (dx == 0 and dy == 0)):
            raise BlueprintEditError("Move must be nonzero and within 32 tiles")
        updated = copy.deepcopy(self.current)
        entity = self._entity(updated, entity_number)
        position = entity.get("position")
        if not isinstance(position, dict):
            raise BlueprintEditError("Entity has no position")
        x, y = position.get("x"), position.get("y")
        if type(x) not in (int, float) or type(y) not in (int, float):
            raise BlueprintEditError("Moved position is invalid")
        xx, yy = float(cast(float, x)), float(cast(float, y))
        if (not math.isfinite(xx) or not math.isfinite(yy)
                or abs(xx + dx) > 100000 or abs(yy + dy) > 100000):
            raise BlueprintEditError("Moved position is invalid/outside bounds")
        entity["position"] = {"x": xx + dx, "y": yy + dy}
        return self._commit(updated)

    def rotate(self, entity_number: int) -> dict[str, Any]:
        updated = copy.deepcopy(self.current)
        entity = self._entity(updated, entity_number)
        facing = entity.get("direction", 0)
        if type(facing) is not int or not 0 <= facing <= 15:
            raise BlueprintEditError("Invalid observed direction")
        entity["direction"] = (facing + 4) % 16
        return self._commit(updated)

    def delete(self, entity_number: int) -> dict[str, Any]:
        updated = copy.deepcopy(self.current)
        self._entity(updated, entity_number)
        updated["blueprint"]["entities"] = [
            e for e in updated["blueprint"]["entities"]
            if e.get("entity_number") != entity_number]
        # Entity wires, neighbours and schedules may reference it. Refuse
        # deletion until those dependencies are explicitly reconciled.
        for entity in updated["blueprint"]["entities"]:
            if entity.get("connections") or entity.get("neighbours"):
                raise BlueprintEditError(
                    "Cannot delete while wire/circuit dependencies exist")
        if updated["blueprint"].get("wires"):
            raise BlueprintEditError("Cannot delete with blueprint wire references")
        return self._commit(updated)

    def undo(self) -> dict[str, Any]:
        if not self.undo_stack:
            raise BlueprintEditError("Nothing to undo")
        self.redo_stack.append(self.current)
        self.current = self.undo_stack.pop()
        return copy.deepcopy(self.current)

    def redo(self) -> dict[str, Any]:
        if not self.redo_stack:
            raise BlueprintEditError("Nothing to redo")
        self.undo_stack.append(self.current)
        self.current = self.redo_stack.pop()
        return copy.deepcopy(self.current)

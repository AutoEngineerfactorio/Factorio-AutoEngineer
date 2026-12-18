"""Fail-closed Phase D spatial preflight; never claims live buildability."""
from __future__ import annotations

import math
from typing import Any, Mapping, cast

from blueprint_spatial_layout import LayoutError, observed_footprint


def validate_blueprint_geometry(
    document: Mapping[str, Any],
    prototypes: Mapping[str, Mapping[str, Any]],
    *, max_entities: int = 4096,
) -> dict[str, Any]:
    """Check observed footprint occupancy and all entity references.

    This deliberately cannot certify fluidbox ports, inserter pickup/drop,
    belt throughput, electric reach, surface restrictions or in-game placement.
    """
    failures: list[str] = []
    unavailable: list[str] = []
    blueprint = document.get("blueprint")
    if not isinstance(blueprint, Mapping):
        return {"status": "invalid", "errors": ["Expected one blueprint document"],
                "occupied_tiles": 0, "entities_checked": 0}
    entities = blueprint.get("entities")
    if not isinstance(entities, list) or len(entities) > max_entities:
        return {"status": "invalid", "errors": ["Invalid or oversized entities list"],
                "occupied_tiles": 0, "entities_checked": 0}
    occupied: dict[tuple[int, int], int] = {}
    seen: set[int] = set()
    for row in entities:
        if not isinstance(row, Mapping):
            failures.append("Entity record is not a mapping")
            continue
        number, name, pos = row.get("entity_number"), row.get("name"), row.get("position")
        if type(number) is not int or number <= 0 or number in seen:
            failures.append("Entity numbers must be unique positive integers")
            continue
        seen.add(number)
        if not isinstance(name, str) or name not in prototypes:
            failures.append(f"Entity {number}: prototype not observed")
            continue
        if not isinstance(pos, Mapping):
            failures.append(f"Entity {number}: missing position")
            continue
        x, y = pos.get("x"), pos.get("y")
        if type(x) not in (int, float) or type(y) not in (int, float):
            failures.append(f"Entity {number}: invalid position")
            continue
        x_value = float(cast(float, x))
        y_value = float(cast(float, y))
        if (not math.isfinite(x_value) or not math.isfinite(y_value)
                or abs(x_value) > 100000 or abs(y_value) > 100000):
            failures.append(f"Entity {number}: invalid position")
            continue
        proto = dict(prototypes[name])
        proto["direction"] = row.get("direction", proto.get("direction", 0))
        try:
            footprint = observed_footprint(proto)
        except LayoutError as exc:
            unavailable.append(f"Entity {number}: {exc}")
            continue
        # Factorio blueprint position is the center of the entity. Convert
        # back to occupied tile coordinates before collision checks.
        left = x_value - footprint.width / 2
        top = y_value - footprint.height / 2
        if not left.is_integer() or not top.is_integer():
            failures.append(f"Entity {number}: non-grid-aligned center position")
            continue
        for dx in range(footprint.width):
            for dy in range(footprint.height):
                tile = (int(left) + dx, int(top) + dy)
                previous = occupied.get(tile)
                if previous is not None:
                    failures.append(
                        f"Entity {number} overlaps entity {previous} at {tile}")
                occupied[tile] = number
    return {
        "status": ("invalid" if failures else
                   "unverified_geometry" if unavailable else "geometry_validated"),
        "errors": failures[:64],
        "unverified": unavailable[:64],
        "entities_checked": len(seen),
        "occupied_tiles": len(occupied),
        "belt_routing": "not_verified",
        "inserter_routing": "not_verified",
        "fluid_routing": "not_verified",
        "power_coverage": "not_verified",
        "surface_placement": "not_verified",
        "live_buildability": "not_verified",
    }

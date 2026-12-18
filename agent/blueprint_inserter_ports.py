"""Pick a placeable inserter whose *observed* vectors match both endpoints.

Factorio 2.1 blueprint inserter direction rotates prototype-local pickup
and drop offsets.  This module is a conservative geometry selector; transfer
speed, filters, research modifiers and live movement require separate proof.
"""
from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from typing import Any

from blueprint_item_router import RoutingUnavailable, _rotate_vector


def choose_inserter_for_ports(
    infrastructure: Sequence[Mapping[str, Any]],
    available_items: set[str],
    pickup: tuple[int, int],
    drop: tuple[int, int],
) -> tuple[Mapping[str, Any], int]:
    """Find an observed 1x1 arm that exactly serves the two adjacent tiles.

    Non-integer drop offsets such as Factorio's (0, 1.2) are accepted within
    a quarter tile.  Prototype default ports are used, not inferred names
    or arbitrary programmable/adjusted runtime positions.
    """
    if (len(pickup) != 2 or len(drop) != 2
            or any(type(value) is not int or abs(value) > 1
                   for value in (*pickup, *drop))
            or sum(abs(v) for v in pickup) != 1
            or sum(abs(v) for v in drop) != 1):
        raise RoutingUnavailable("A measured pickup and drop tile are required")
    options: list[tuple[float, str, int, Mapping[str, Any]]] = []
    for row in infrastructure:
        if (row.get("type") != "inserter"
                or row.get("size") != {"width": 1, "height": 1}
                or row.get("placed_by") not in available_items
                or not isinstance(row.get("name"), str)):
            continue
        pick = row.get("inserter_pickup_position")
        dest = row.get("inserter_drop_position")
        if not isinstance(pick, Mapping) or not isinstance(dest, Mapping):
            continue
        if any(type(v.get(axis)) not in (int, float)
               or not math.isfinite(v[axis])
               for v in (pick, dest) for axis in ("x", "y")):
            continue
        for direction in (0, 4, 8, 12):
            px, py = _rotate_vector(pick, direction)
            dx, dy = _rotate_vector(dest, direction)
            error = max(abs(px - pickup[0]), abs(py - pickup[1]),
                        abs(dx - drop[0]), abs(dy - drop[1]))
            if error <= 0.26:
                options.append((error, row["name"], direction, row))
    if not options:
        raise RoutingUnavailable(
            f"No observed available one-tile inserter for {pickup} -> {drop}"
        )
    _, _, direction, chosen = min(options, key=lambda option: option[:3])
    return chosen, direction

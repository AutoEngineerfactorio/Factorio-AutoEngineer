"""Join separated observed electric-pole groups with bounded bridge poles.

Produces a geometrically continuous copper-wire spanning tree. It never
claims generator fuel, energy supply or electrical operation was proven.
"""
from __future__ import annotations

import math
from collections.abc import Collection, Mapping, Sequence
from typing import Any


class PoleBridgeUnavailable(ValueError):
    """No safe observed pole bridge could join the disconnected groups."""


def bridge_pole_clusters(
    poles: Sequence[Mapping[str, Any]],
    prototypes: Sequence[Mapping[str, Any]],
    available_items: set[str],
    occupied: Collection[tuple[int, int]],
    *,
    first_entity_number: int,
    max_new_poles: int = 96,
) -> dict[str, Any]:
    """Add minimum-needed 1x1 poles and explicit root copper wire tuples."""
    if not poles or len(poles) > 512:
        raise PoleBridgeUnavailable("Bounded pole network required")
    lookup = {row["name"]: row for row in prototypes
              if isinstance(row, Mapping) and isinstance(row.get("name"), str)}
    candidates = [row for row in prototypes
                  if isinstance(row, Mapping)
                  and row.get("type") == "electric-pole"
                  and row.get("size") == {"width": 1, "height": 1}
                  and row.get("placed_by") in available_items
                  and type(row.get("max_wire_distance")) in (int, float)
                  and math.isfinite(float(row["max_wire_distance"]))
                  and 1 < row["max_wire_distance"] <= 64]
    candidates.sort(key=lambda x: (-x["max_wire_distance"], str(x["name"])))
    if not candidates:
        raise PoleBridgeUnavailable("No placeable 1x1 bridging pole")
    bridge = candidates[0]
    reach_new = float(bridge["max_wire_distance"])
    points: list[tuple[int, int, int, float]] = []
    names: set[int] = set()
    reserved = set(occupied)
    for pole in poles:
        ident = pole.get("entity_number")
        proto = lookup.get(pole.get("name"))
        pos = pole.get("position")
        reach = proto.get("max_wire_distance") if isinstance(proto, Mapping) else None
        if (type(ident) is not int or ident < 1 or ident in names
                or not isinstance(pos, Mapping)
                or not isinstance(reach, (int, float)) or isinstance(reach, bool)
                or not math.isfinite(reach) or reach <= 0
                or not all(isinstance(value, (int, float))
                           and not isinstance(value, bool)
                           and math.isfinite(value)
                           and abs(value * 2 - round(value * 2)) <= 1e-8
                           for value in (pos.get("x"), pos.get("y")))):
            raise PoleBridgeUnavailable("Observed pole ID/reach/position invalid")
        names.add(ident)
        x, y = math.floor(pos["x"]), math.floor(pos["y"])
        points.append((ident, x, y, float(reach)))
        reserved.add((x, y))
    emitted: list[dict[str, Any]] = []

    def forest() -> tuple[list[set[int]], list[list[int]]]:
        components: list[set[int]] = []
        edges = [[] for _ in points]
        for i in range(len(points)):
            for j in range(i+1, len(points)):
                a, b = points[i], points[j]
                if math.hypot(a[1]-b[1], a[2]-b[2]) <= min(a[3], b[3]):
                    edges[i].append(j)
                    edges[j].append(i)
        unseen = set(range(len(points)))
        while unseen:
            stack = [min(unseen)]
            group = set()
            while stack:
                i = stack.pop()
                if i in group:
                    continue
                group.add(i)
                unseen.discard(i)
                stack.extend(edges[i])
            components.append(group)
        return components, edges

    while True:
        components, edges = forest()
        if len(components) == 1:
            break
        pairs = sorted((math.hypot(points[i][1]-points[j][1],
                                  points[i][2]-points[j][2]), i, j)
                       for k, comp in enumerate(components)
                       for other in components[k+1:]
                       for i in comp for j in other)
        _, origin, goal = pairs[0]
        first, last = points[origin], points[goal]
        previous = first
        while math.hypot(previous[1]-last[1], previous[2]-last[2]) > min(
                previous[3], last[3]):
            if len(emitted) >= max_new_poles:
                raise PoleBridgeUnavailable("Pole bridge budget exceeded")
            # Copper wire can cross belts, buildings and pipe networks.
            # Only the new pole footprint must be on an empty tile; a
            # belt-style continuous empty path would incorrectly reject
            # otherwise legal electric networks.
            radius = math.ceil(min(previous[3], reach_new))
            old_distance = math.hypot(previous[1]-last[1],
                                      previous[2]-last[2])
            choices = []
            for x in range(previous[1]-radius, previous[1]+radius+1):
                for y in range(previous[2]-radius, previous[2]+radius+1):
                    if (x, y) in reserved:
                        continue
                    reach = math.hypot(x-previous[1], y-previous[2])
                    remaining = math.hypot(x-last[1], y-last[2])
                    if (reach <= min(previous[3], reach_new)
                            and remaining < old_distance - 1e-8):
                        choices.append((remaining, x, y))
            if not choices:
                raise PoleBridgeUnavailable("No free pole inside observed wire reach")
            _, x, y = min(choices)
            ident = first_entity_number + len(emitted)
            if ident in names:
                raise PoleBridgeUnavailable("New pole entity number already used")
            names.add(ident)
            emitted.append({"entity_number": ident, "name": bridge["name"],
                            "position": {"x": x+.5, "y": y+.5}})
            points.append((ident, x, y, reach_new))
            reserved.add((x, y))
            previous = points[-1]
    # An explicit spanning tree avoids assuming that automatic copper-wire
    # placement will happen when a blueprint is imported.
    _, edges = forest()
    seen = {0}
    wires: list[list[int]] = []
    while len(seen) < len(points):
        choices = sorted((math.hypot(points[i][1]-points[j][1],
                                     points[i][2]-points[j][2]),
                          points[i][0], points[j][0], j)
                         for i in seen for j in edges[i] if j not in seen)
        if not choices:
            raise PoleBridgeUnavailable("Pole spanning tree disconnected")
        _, aid, bid, j = choices[0]
        wires.append([aid, 5, bid, 5])
        seen.add(j)
    return {
        "status": "connected_pole_wire_geometry",
        "entities": emitted,
        "wires": wires,
        "bridge_poles": len(emitted),
        "total_poles": len(points),
        "electrical_supply": "not_verified",
        "physical_construction": "not_verified",
    }

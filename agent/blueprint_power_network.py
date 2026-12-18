"""Verify observed pole reach graph; no claim of energized power."""
from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from typing import Any


def audit_pole_network(
    poles: Sequence[Mapping[str, Any]],
    prototypes: Mapping[str, Mapping[str, Any]],
) -> dict[str, Any]:
    """Return disconnected pole components based on observed wire limits."""
    if not poles or len(poles) > 4096:
        raise ValueError("Bounded nonempty pole network required")
    points = []
    for pole in poles:
        proto = prototypes.get(pole.get("name", ""))
        position = pole.get("position")
        if not isinstance(proto, Mapping) or not isinstance(position, Mapping):
            raise ValueError("Pole position and observed prototype required")
        wire = proto.get("max_wire_distance")
        if (not isinstance(wire, (int, float)) or isinstance(wire, bool) or not math.isfinite(wire)
                or wire <= 0):
            raise ValueError("Observed positive pole wire reach required")
        x, y = position.get("x"), position.get("y")
        if (not isinstance(x, (int, float)) or isinstance(x, bool) or not isinstance(y, (int, float)) or isinstance(y, bool)
                or not math.isfinite(x) or not math.isfinite(y)):
            raise ValueError("Finite pole position required")
        points.append((float(x), float(y), float(wire)))
    connections = []
    neighbors = [[] for _ in points]
    for i, (x, y, wire) in enumerate(points):
        for j in range(i + 1, len(points)):
            xx, yy, other_wire = points[j]
            if math.hypot(xx - x, yy - y) <= min(wire, other_wire):
                neighbors[i].append(j)
                neighbors[j].append(i)
                connections.append((i, j))
    visited = set()
    components = []
    for i in range(len(points)):
        if i in visited:
            continue
        stack = [i]
        component = []
        while stack:
            vertex = stack.pop()
            if vertex in visited:
                continue
            visited.add(vertex)
            component.append(vertex)
            stack.extend(neighbors[vertex])
        components.append(sorted(component))
    return {"status": "pole_wire_reach_graph_only",
            "components": components, "potential_edges": connections,
            "geometrically_connected": len(components) == 1,
            "wires_installed": "not_verified",
            "generator_connected": "not_verified",
            "live_power": "not_verified"}

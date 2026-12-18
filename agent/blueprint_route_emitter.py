"""Emit Factorio blueprint transport entities from collision-free tile paths.

Only exact observed, placeable 1x1 belts and pipes are supported.
"""
from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from typing import Any

from blueprint_grid_router import PathUnavailable, route_multiple

DIRECTIONS = {(0, -1): 0, (1, 0): 4, (0, 1): 8, (-1, 0): 12}


def emit_routes(
    connections: Sequence[tuple[str, tuple[int, int], tuple[int, int]]],
    occupied: Collection[tuple[int, int]],
    prototypes: Sequence[Mapping[str, Any]],
    available_items: Collection[str],
    *, first_entity_number: int = 1,
) -> dict[str, Any]:
    """Return disjoint belt/pipe geometry; no flow, ports or placement proof."""
    selected: dict[str, Mapping[str, Any]] = {}
    for kind in ("transport-belt", "pipe"):
        candidates = [
            p for p in prototypes if p.get("type") == kind
            and p.get("size") == {"width": 1, "height": 1}
            and p.get("placed_by") in available_items
            and isinstance(p.get("name"), str)
        ]
        if kind == "transport-belt":
            candidates = [
                p for p in candidates
                if type(p.get("belt_speed")) in (int, float)
                and 0 < p["belt_speed"] < float("inf")
            ]
        candidates.sort(key=lambda p: str(p["name"]))
        if candidates:
            selected[kind] = candidates[0]
    for material, _, _ in connections:
        if not (material.startswith("item:") or material.startswith("fluid:")):
            raise PathUnavailable("Unsupported observed material type")
        kind = "pipe" if material.startswith("fluid:") else "transport-belt"
        if kind not in selected:
            raise PathUnavailable(f"No observed placeable {kind} prototype")
    paths = route_multiple(connections, occupied)
    entities: list[dict[str, Any]] = []
    for route in paths["routes"]:
        kind = "pipe" if route["material"].startswith("fluid:") else "transport-belt"
        name = str(selected[kind]["name"])
        tiles = route["tiles"]
        for i, (x, y) in enumerate(tiles):
            entity: dict[str, Any] = {
                "entity_number": first_entity_number + len(entities),
                "name": name,
                "position": {"x": x + 0.5, "y": y + 0.5},
            }
            if kind == "transport-belt":
                if len(tiles) < 2:
                    raise PathUnavailable("Single-tile belt cannot establish direction")
                # For turns, each belt must face the next belt. At the final
                # tile continue the direction of travel into the endpoint.
                if i + 1 < len(tiles):
                    nxt = tiles[i + 1]
                    delta = (nxt[0] - x, nxt[1] - y)
                else:
                    previous = tiles[i - 1]
                    delta = (x - previous[0], y - previous[1])
                if delta not in DIRECTIONS:
                    raise PathUnavailable("Noncardinal belt direction")
                entity["direction"] = DIRECTIONS[delta]
            entities.append(entity)
    return {"status": "transport_entities_geometry_only",
            "entities": entities, "routes": paths["routes"],
            "connections_verified": False,
            "physical_buildability": "not_verified"}

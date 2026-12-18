"""Deterministic bounded orthogonal tile router for observed 1x1 infrastructure.

This validates topology and collisions, not game-specific flow semantics.
"""
from __future__ import annotations

from collections import deque
from collections.abc import Collection, Iterable
from typing import Any

MAX_VISITED = 100_000
MAX_ROUTE_LENGTH = 4096
MAX_SEARCH_MARGIN = 64


class PathUnavailable(ValueError):
    """Blocked or oversized route."""


def route_tiles(
    start: tuple[int, int], goal: tuple[int, int],
    blocked: Collection[tuple[int, int]], *,
    margin: int = 32,
) -> tuple[tuple[int, int], ...]:
    """Return a shortest route including endpoints, never crossing obstacles."""
    if not isinstance(start, tuple) or not isinstance(goal, tuple):
        raise PathUnavailable("Tile endpoints required")
    if any(type(v) is not int or abs(v) > 100_000 for v in (*start, *goal)):
        raise PathUnavailable("Invalid tile coordinates")
    if type(margin) is not int or not 0 <= margin <= MAX_SEARCH_MARGIN:
        raise PathUnavailable("Invalid search margin")
    if start in blocked or goal in blocked:
        raise PathUnavailable("Endpoints overlap occupied tiles")
    if abs(start[0] - goal[0]) + abs(start[1] - goal[1]) > MAX_ROUTE_LENGTH:
        raise PathUnavailable("Route too long")
    left = min(start[0], goal[0]) - margin
    right = max(start[0], goal[0]) + margin
    top = min(start[1], goal[1]) - margin
    bottom = max(start[1], goal[1]) + margin
    parents: dict[tuple[int, int], tuple[int, int] | None] = {start: None}
    queue = deque([start])
    while queue:
        cell = queue.popleft()
        if cell == goal:
            route = []
            while cell is not None:
                route.append(cell)
                cell = parents[cell]
            if len(route) > MAX_ROUTE_LENGTH:
                raise PathUnavailable("Path exceeds entity budget")
            return tuple(reversed(route))
        x, y = cell
        for nxt in ((x + 1, y), (x, y + 1), (x, y - 1), (x - 1, y)):
            nx, ny = nxt
            if (not left <= nx <= right or not top <= ny <= bottom
                    or nxt in blocked or nxt in parents):
                continue
            parents[nxt] = cell
            queue.append(nxt)
            if len(parents) > MAX_VISITED:
                raise PathUnavailable("Grid search budget exceeded")
    raise PathUnavailable("No collision-free tile route")


def route_multiple(
    edges: Iterable[tuple[str, tuple[int, int], tuple[int, int]]],
    occupied: Collection[tuple[int, int]],
) -> dict[str, Any]:
    """Reserve disjoint routes by material, refusing unhandled crossings."""
    reserved = set(occupied)
    output = []
    for name, start, goal in edges:
        if not isinstance(name, str) or not name:
            raise PathUnavailable("Observed material identity required")
        cells = route_tiles(start, goal, reserved)
        reserved.update(cells)
        output.append({"material": name, "tiles": list(cells)})
    return {"status": "collision_free_tile_routes_only",
            "routes": output, "fluidbox_connection": "not_verified",
            "inserter_transfer": "not_verified",
            "live_buildability": "not_verified"}

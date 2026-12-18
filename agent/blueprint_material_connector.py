"""Connect observed item-lane or fluid-stub endpoints by material.

Consumes explicit vacant endpoint tiles. The caller must independently prove
machine attachment, actual flow, throughput and available technologies.
"""
from __future__ import annotations

from collections import defaultdict
from collections.abc import Collection, Mapping, Sequence
from functools import lru_cache
from typing import Any

from blueprint_grid_router import PathUnavailable
from blueprint_route_emitter import emit_routes


def _pair_ports(
    starts: list[tuple[int, int]], ends: list[tuple[int, int]],
) -> list[tuple[tuple[int, int], tuple[int, int]]]:
    """Minimum Manhattan-cost bijection, with deterministic ties and a hard bound."""
    if len(starts) != len(ends):
        raise PathUnavailable("Material endpoints have unequal multiplicity")
    if len(starts) > 12:
        raise PathUnavailable("More than 12 identical-material ports need explicit pairing")
    starts = sorted(starts)
    ends = sorted(ends)
    count = len(starts)

    @lru_cache(maxsize=1 << count)
    def solve(index: int, used: int) -> tuple[int, tuple[int, ...]]:
        if index == count:
            return 0, ()
        choices = []
        for j, end in enumerate(ends):
            if used & (1 << j):
                continue
            tail_cost, tail = solve(index + 1, used | (1 << j))
            cost = abs(starts[index][0] - end[0]) + abs(starts[index][1] - end[1])
            choices.append((cost + tail_cost, (j,) + tail))
        return min(choices)

    _, indices = solve(0, 0)
    return [(start, ends[j]) for start, j in zip(starts, indices)]


def connect_material_endpoints(
    producers: Sequence[Mapping[str, Any]],
    consumers: Sequence[Mapping[str, Any]],
    occupied: Collection[tuple[int, int]],
    infrastructure: Sequence[Mapping[str, Any]],
    available_items: Collection[str],
    *,
    first_entity_number: int,
) -> dict[str, Any]:
    """Match typed observed endpoints without implicit supply or waste disposal."""
    if type(first_entity_number) is not int or first_entity_number < 1:
        raise PathUnavailable("Entity numbering must start at a positive integer")
    sources: dict[str, list[tuple[int, int]]] = defaultdict(list)
    sinks: dict[str, list[tuple[int, int]]] = defaultdict(list)
    all_ports: set[tuple[int, int]] = set()
    blocked = set(occupied)

    def collect(rows: Sequence[Mapping[str, Any]],
                target: dict[str, list[tuple[int, int]]]) -> None:
        for row in rows:
            material = row.get("material")
            if not isinstance(material, str) or not (
                    material.startswith("item:") or material.startswith("fluid:")):
                raise PathUnavailable("Typed observed material required")
            position = row.get("tile")
            if (not isinstance(position, (tuple, list))
                    or len(position) != 2
                    or any(type(v) is not int for v in position)):
                raise PathUnavailable("Vacant integer endpoint tile required")
            port = (position[0], position[1])
            if port in all_ports or port in blocked:
                raise PathUnavailable("Endpoint tiles must be distinct and vacant")
            all_ports.add(port)
            target[material].append(port)

    collect(producers, sources)
    collect(consumers, sinks)
    if set(sources) != set(sinks):
        raise PathUnavailable("Unmatched material requires explicit supply or destination")
    edges = []
    for material in sorted(sources):
        edges.extend((material, start, end)
                     for start, end in _pair_ports(sources[material], sinks[material]))
    if not edges:
        raise PathUnavailable("No observed material connections")
    result = emit_routes(edges, blocked, infrastructure, available_items,
                         first_entity_number=first_entity_number)
    result["matched_materials"] = sorted(sources)
    result["status"] = "typed_material_routes_geometry_only"
    result["external_supply_disposal"] = "not_verified"
    result["port_pairing"] = "minimum_manhattan_distance_not_flow_verified"
    return result

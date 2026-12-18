"""Observed per-input chest-to-belt feeders for multi-material item taps.

Provides separated external item supply with a chest, inserter, and one
upstream belt per input. No assumption that a chest is automatically filled.
"""
from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from typing import Any

from blueprint_inserter_ports import choose_inserter_for_ports
from blueprint_item_router import RoutingUnavailable, belt_for_endpoint


def route_input_supplies(
    endpoints: Sequence[Mapping[str, Any]],
    occupied: Collection[tuple[int, int]],
    infrastructure: Sequence[Mapping[str, Any]],
    available_items: set[str],
    *,
    first_entity_number: int,
) -> dict[str, Any]:
    inputs = [e for e in endpoints if e.get("kind") == "input"]
    if not inputs:
        raise RoutingUnavailable("No observed input taps")
    inserter, arm_direction = choose_inserter_for_ports(
        infrastructure, available_items, (-1, 0), (1, 0))
    containers = sorted(
        (p for p in infrastructure
         if p.get("type") in ("container", "logistic-container")
         and p.get("size") == {"width": 1, "height": 1}
         and p.get("placed_by") in available_items
         and isinstance(p.get("name"), str)),
        key=lambda p: (p["type"] != "container", p["name"]))
    if not containers:
        raise RoutingUnavailable("No observed placeable input supply container")
    chest = str(containers[0]["name"])
    reserved = set(occupied)
    entities: list[dict[str, Any]] = []
    supplies = []
    for row in inputs:
        material, pos = row.get("material"), row.get("position")
        if (not isinstance(material, str) or not material.startswith("item:")
                or not isinstance(pos, Mapping)
                or type(pos.get("x")) not in (int, float)
                or type(pos.get("y")) not in (int, float)
                or not float(pos["x"] - .5).is_integer()
                or not float(pos["y"] - .5).is_integer()):
            raise RoutingUnavailable("Observed item input lane required")
        x, y = int(pos["x"] - .5), int(pos["y"] - .5)
        # External chest -> west-to-east inserter -> belt -> existing input lane.
        belt = belt_for_endpoint(row, infrastructure, available_items)
        steps = (
            (x - 1, y, str(belt["name"]), 4),
            (x - 2, y, str(inserter["name"]), arm_direction),
            (x - 3, y, chest, 0),
        )
        for tx, ty, name, direction in steps:
            if (tx, ty) in reserved:
                raise RoutingUnavailable("Input supply overlaps occupied factory")
            reserved.add((tx, ty))
            entities.append({
                "entity_number": first_entity_number + len(entities),
                "name": name,
                "direction": direction,
                "position": {"x": tx + .5, "y": ty + .5},
            })
            if len(entities) > 1024:
                raise RoutingUnavailable("Supply routing entity budget exceeded")
        supplies.append({"material": material, "chest": chest,
                         "position": {"x": x - 2.5, "y": y + .5}})
    return {"status": "separate_input_supplies_geometry_only",
            "entities": entities, "supplies": supplies,
            "supply_contents": "not_verified",
            "inserter_transfer": "not_verified"}

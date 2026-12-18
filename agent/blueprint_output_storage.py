"""Observed per-output belt-to-chest storage taps for item byproducts.

Storage is a safe fallback, not waste disposal or a recycling planner.
Valid only for 1x1 containers, belts, and cardinal observed inserters.
"""
from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from typing import Any

from blueprint_inserter_ports import choose_inserter_for_ports
from blueprint_item_router import RoutingUnavailable, belt_for_endpoint


def route_output_storage(
    endpoints: Sequence[Mapping[str, Any]],
    occupied: Collection[tuple[int, int]],
    infrastructure: Sequence[Mapping[str, Any]],
    available_items: set[str],
    *,
    first_entity_number: int,
) -> dict[str, Any]:
    """Add eastbound belt, east-facing inserter, and chest per output."""
    outs = [e for e in endpoints if e.get("kind") == "output"]
    if not outs:
        raise RoutingUnavailable("No observed output taps")
    containers = sorted((p for p in infrastructure
                         if p.get("type") in ("container", "logistic-container")
                         and p.get("size") == {"width": 1, "height": 1}
                         and p.get("placed_by") in available_items
                         and isinstance(p.get("name"), str)),
                        key=lambda p: (p["type"] != "container", p["name"]))
    if not containers:
        raise RoutingUnavailable("No observed placeable 1x1 storage container")
    chest = str(containers[0]["name"])
    reserved = set(occupied)
    entities: list[dict[str, Any]] = []
    stores = []
    for output in outs:
        name = output.get("material")
        pos = output.get("position")
        if (not isinstance(name, str) or not name.startswith("item:")
                or not isinstance(pos, Mapping)
                or type(pos.get("x")) not in (int, float)
                or type(pos.get("y")) not in (int, float)
                or not float(pos["x"] - .5).is_integer()
                or not float(pos["y"] - .5).is_integer()):
            raise RoutingUnavailable("Output requires an observed item lane endpoint")
        x, y = int(pos["x"] - .5), int(pos["y"] - .5)
        # Extend the actual terminal belt in its observed outgoing direction.
        # Inserters carry from the belt behind them to the chest ahead.
        facing = output.get("direction", 4)
        vectors = {0: (0, -1), 4: (1, 0),
                   8: (0, 1), 12: (-1, 0)}
        if type(facing) is not int or facing not in vectors:
            raise RoutingUnavailable("Cardinal output belt direction required")
        dx, dy = vectors[facing]
        belt = belt_for_endpoint(output, infrastructure, available_items)
        inserter, arm_direction = choose_inserter_for_ports(
            infrastructure, available_items, (-dx, -dy), (dx, dy))
        steps = (
            (x + dx, y + dy, str(belt["name"]), facing),
            (x + 2*dx, y + 2*dy, str(inserter["name"]), arm_direction),
            (x + 3*dx, y + 3*dy, chest, 0),
        )
        for tx, ty, prototype, direction in steps:
            if (tx, ty) in reserved:
                raise RoutingUnavailable("Output storage collides with existing factory")
            reserved.add((tx, ty))
            entities.append({
                "entity_number": first_entity_number + len(entities),
                "name": prototype,
                "direction": direction,
                "position": {"x": tx + .5, "y": ty + .5},
            })
            if len(entities) > 1024:
                raise RoutingUnavailable("Storage tap entity budget exceeded")
        stores.append({"material": name, "chest": chest,
                       "position": {"x": x + 3*dx + .5,
                                    "y": y + 3*dy + .5}})
    return {"status": "separate_output_storage_geometry_only",
            "entities": entities, "stores": stores,
            "chest_collection": "not_verified",
            "storage_capacity": "not_observed",
            "overflow": "not_verified",
            "full_output_blockage": "not_verified",
            "recycling_or_disposal": "not_verified"}

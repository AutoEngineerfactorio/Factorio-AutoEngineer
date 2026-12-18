"""Observed multi-item edge taps with physically separated directions.

For at most two inputs and two outputs, north/west receive inputs and
south/east deliver outputs.  The observed inserter pickup/drop ports are
rotated by cardinal orientation.  No external sources, sinks, throughput,
or actual inserter transfer are asserted.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from blueprint_inserter_ports import choose_inserter_for_ports
from blueprint_item_router import RoutingUnavailable, select_single_lane_belt
from blueprint_spatial_layout import SpatialLayout

MAX_TAP_ENTITIES = 1024
_ROLE_SIDES = {
    "ingredients": ("north", "west"),
    "products": ("south", "east"),
}


def route_multi_item_taps(
    layout: SpatialLayout,
    recipe: Mapping[str, Any],
    infrastructure: Sequence[Mapping[str, Any]],
    available_items: set[str],
    *, first_entity_number: int,
    target_per_minute: float | None = None,
    target_product: str | None = None,
) -> dict[str, Any]:
    """Create separate one-tile inserter/belt taps per observed material."""
    parts: dict[str, list[str]] = {}
    for field, sides in _ROLE_SIDES.items():
        rows = recipe.get(field)
        if not isinstance(rows, (list, tuple)):
            raise RoutingUnavailable(f"Missing observed {field}")
        if len(rows) > 32:
            raise RoutingUnavailable("Unbounded item count cannot be routed")
        names: list[str] = []
        for row in rows:
            if (not isinstance(row, Mapping)
                    or row.get("type", "item") != "item"
                    or not isinstance(row.get("name"), str)
                    or not row["name"] or len(row["name"]) > 256
                    or row.get("probability", 1) != 1
                    or row.get("amount_min") is not None
                    or row.get("amount_max") is not None):
                raise RoutingUnavailable("Unsupported or probabilistic item material")
            if row["name"] in names:
                raise RoutingUnavailable("Duplicate material must be merged before routing")
            names.append(row["name"])
        parts[field] = names
    if not any(parts.values()) or not layout.placements:
        raise RoutingUnavailable("Observed machine and item materials required")

    # Each material tap feeds or drains one belt lane. Rate each material
    # independently; no one-size-fits-all or alphabetical belt selection.
    scale = 1.0
    if target_per_minute is not None:
        if not isinstance(target_product, str):
            raise RoutingUnavailable("Target product required for rated taps")
        target_flow = next((flow for flow in layout.outputs
                            if flow.item == target_product and not flow.fluid), None)
        if target_flow is None or target_flow.amount_per_minute <= 0:
            raise RoutingUnavailable("Target item output rate not observed")
        if (type(target_per_minute) not in (int, float)
                or not 0 < target_per_minute < 1e12):
            raise RoutingUnavailable("Invalid requested production rate")
        scale = min(1.0, target_per_minute / target_flow.amount_per_minute)
    rate_belts = {}
    for field, materials in parts.items():
        flows = layout.inputs if field == "ingredients" else layout.outputs
        for material in materials:
            flow = next((row for row in flows
                         if row.item == material and not row.fluid), None)
            if flow is None or flow.amount_per_minute <= 0:
                raise RoutingUnavailable("Observed material flow unavailable")
            required = flow.amount_per_minute * scale / len(layout.placements)
            belt, capacity = select_single_lane_belt(
                infrastructure, available_items, required)
            rate_belts[(field, material)] = (belt, required, capacity)
    arms = {
        "vertical": choose_inserter_for_ports(
            infrastructure, available_items, (0, -1), (0, 1)),
        "horizontal": choose_inserter_for_ports(
            infrastructure, available_items, (-1, 0), (1, 0)),
    }
    occupied = set().union(*(placement.occupied_tiles for placement in layout.placements))
    entities: list[dict[str, Any]] = []
    endpoints: list[dict[str, Any]] = []

    def place(name: str, tile: tuple[int, int], direction: int) -> None:
        if tile in occupied:
            raise RoutingUnavailable(f"Cardinal material tap overlaps {tile}")
        occupied.add(tile)
        entities.append({
            "entity_number": first_entity_number + len(entities),
            "name": name,
            "position": {"x": tile[0] + .5, "y": tile[1] + .5},
            "direction": direction,
        })
        if len(entities) > MAX_TAP_ENTITIES:
            raise RoutingUnavailable("Multi-item tap budget exceeded")

    for machine in layout.placements:
        if machine.direction != 0:
            raise RoutingUnavailable("Cardinal taps require north-facing machines")
        left, top = machine.position["x"], machine.position["y"]
        width, height = machine.footprint.width, machine.footprint.height
        cx, cy = left + width // 2, top + height // 2
        taps = {
            "north": ((cx, top - 1), (cx, top - 2), (cx, top - 3), 0),
            "west": ((left - 1, cy), (left - 2, cy), (left - 3, cy), 12),
            "south": ((cx, top + height), (cx, top + height + 1),
                      (cx, top + height + 2), 0),
            "east": ((left + width, cy), (left + width + 1, cy),
                     (left + width + 2, cy), 12),
        }
        for field, sides in _ROLE_SIDES.items():
            # Preserve the historical centered N/W and S/E taps for
            # 1-2 materials. Larger observed machine footprints can host
            # additional staggered, directionally isolated edge taps.
            if len(parts[field]) <= 2:
                assignments = [(side, taps[side]) for side in sides]
            else:
                alternate = []
                if field == "ingredients":
                    main, secondary = "north", "west"
                else:
                    main, secondary = "south", "east"
                # Along a horizontal belt line, separate tap columns by
                # at least one empty tile to prevent serial belt merging.
                xs = range(left, left+width, 2)
                ys = range(top, top+height, 2)
                for index in range(max(len(xs), len(ys))):
                    if index < len(xs):
                        x = xs[index]
                        if main == "north":
                            edge = ((x, top-1), (x, top-2), (x, top-3), 0)
                        else:
                            edge = ((x, top+height), (x, top+height+1),
                                    (x, top+height+2), 0)
                        alternate.append((main, edge))
                    if index < len(ys):
                        y = ys[index]
                        if secondary == "west":
                            edge = ((left-1, y), (left-2, y), (left-3, y), 12)
                        else:
                            edge = ((left+width, y), (left+width+1, y),
                                    (left+width+2, y), 12)
                        alternate.append((secondary, edge))
                if len(parts[field]) > len(alternate):
                    raise RoutingUnavailable(
                        "Not enough isolated inserter/belt edge taps on machine")
                assignments = alternate
            for (side, (arm, lane, external, _facing)), material in zip(
                    assignments, parts[field]):
                if external in occupied:
                    raise RoutingUnavailable("Material external approach is obstructed")
                arm_proto, arm_facing = arms[
                    "vertical" if side in ("north", "south") else "horizontal"]
                place(str(arm_proto["name"]), arm, arm_facing)
                lane_belt, rate, capacity = rate_belts[(field, material)]
                place(str(lane_belt["name"]), lane, 4)
                endpoints.append({
                    "kind": "input" if field == "ingredients" else "output",
                    "item": material, "material": "item:" + material,
                    "machine": machine.entity_number, "side": side,
                    "position": {"x": lane[0] + .5, "y": lane[1] + .5},
                    "external_tile": external,
                    "belt_name": str(lane_belt["name"]),
                    "rate_per_minute_estimate": rate,
                    "belt_single_lane_capacity_per_minute": capacity,
                })

    return {"status": "separate_item_taps_geometry_only",
            "entities": entities, "endpoints": endpoints,
            "external_connections": "not_verified",
            "inserter_transfer": "not_verified",
            "byproduct_disposal": "not_verified",
            "capacity_note": "Each input/output tap rated for one unstacked "
                             "belt lane; inserter transfer not verified"}

"""Bounded, prototype-driven item-lane blueprint geometry.

This produces aligned horizontal delivery/output lanes for a single
item-only recipe block. Physical belt throughput, actual crafting output,
electric network and in-game placement are still independently unverified.
"""
from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from blueprint_spatial_layout import SpatialLayout

MAX_ROUTED_ENTITIES = 1024


class RoutingUnavailable(ValueError):
    """Required prototype evidence or layout constraints were missing."""


@dataclass(frozen=True)
class LaneRoute:
    entities: tuple[dict[str, Any], ...]
    input_lanes: int
    output_lanes: int
    endpoints: tuple[dict[str, Any], ...]
    estimated_belt_capacity_per_minute: float = 0.0
    required_row_rate_per_minute: float = 0.0


def _prototype(rows: Sequence[Mapping[str, Any]], kind: str,
               available: set[str]) -> Mapping[str, Any]:
    choices = [r for r in rows if r.get("type") == kind
               and isinstance(r.get("placed_by"), str)
               and r["placed_by"] in available
               and r.get("size") == {"width": 1, "height": 1}]
    if kind == "transport-belt":
        choices = [r for r in choices
                   if isinstance(r.get("belt_speed"), (int, float))
                   and r["belt_speed"] > 0]
        choices.sort(key=lambda r: (r["belt_speed"], r["name"]))
    else:
        choices.sort(key=lambda r: r["name"])
    if not choices:
        raise RoutingUnavailable(f"No verified placeable {kind} prototype")
    return choices[0]


def belt_for_endpoint(
    endpoint: Mapping[str, Any],
    infrastructure: Sequence[Mapping[str, Any]],
    available_items: set[str],
) -> Mapping[str, Any]:
    """Preserve a rated tap's belt tier across its feeder or storage tail."""
    selected = endpoint.get("belt_name")
    if selected is None:
        return _prototype(infrastructure, "transport-belt", available_items)
    choices = [
        row for row in infrastructure
        if row.get("name") == selected
        and row.get("type") == "transport-belt"
        and row.get("placed_by") in available_items
        and row.get("size") == {"width": 1, "height": 1}
        and type(row.get("belt_speed")) in (int, float)
        and math.isfinite(row["belt_speed"]) and row["belt_speed"] > 0
    ]
    if len(choices) != 1:
        raise RoutingUnavailable("Rated endpoint belt is missing or ambiguous")
    rate = endpoint.get("rate_per_minute_estimate")
    if (not isinstance(rate, (int, float)) or isinstance(rate, bool)
            or not math.isfinite(rate)
            or rate <= 0 or rate > choices[0]["belt_speed"] * 3600 * 4):
        raise RoutingUnavailable("Rated endpoint exceeds single-lane belt capacity")
    return choices[0]


def select_single_lane_belt(
    infrastructure: Sequence[Mapping[str, Any]], available_items: set[str],
    required_per_minute: float, *, margin: float = 0.1,
) -> tuple[Mapping[str, Any], float]:
    """Choose the least-speed placeable belt that fits one unstacked lane."""
    if (type(required_per_minute) not in (int, float)
            or not math.isfinite(required_per_minute)
            or required_per_minute <= 0 or required_per_minute > 1e12):
        raise RoutingUnavailable("Finite positive per-lane rate required")
    if not 0 <= margin <= 0.5:
        raise RoutingUnavailable("Unsupported belt capacity margin")
    candidates = [
        row for row in infrastructure
        if row.get("type") == "transport-belt"
        and isinstance(row.get("name"), str)
        and row.get("placed_by") in available_items
        and row.get("size") == {"width": 1, "height": 1}
        and type(row.get("belt_speed")) in (int, float)
        and math.isfinite(row["belt_speed"]) and row["belt_speed"] > 0
    ]
    candidates.sort(key=lambda row: (row["belt_speed"], row["name"]))
    for row in candidates:
        capacity = float(row["belt_speed"] * 3600 * 4)
        if capacity >= required_per_minute * (1 + margin):
            return row, capacity
    raise RoutingUnavailable(
        f"No researched one-lane belt for {required_per_minute:.2f} items/min "
        f"with {margin:.0%} margin"
    )


def _inserter_direction(prototype: Mapping[str, Any]) -> int:
    pick = prototype.get("inserter_pickup_position")
    drop = prototype.get("inserter_drop_position")
    if not isinstance(pick, Mapping) or not isinstance(drop, Mapping):
        raise RoutingUnavailable("Inserter pickup/drop ports not observed")
    # Use real observed vectors. Rotated and diagonal vectors are permitted
    # only when their source and destination resolve to valid tile centers.
    coordinates = (pick.get("x"), pick.get("y"),
                   drop.get("x"), drop.get("y"))
    if not all(isinstance(v, (int, float)) and math.isfinite(v)
               for v in coordinates):
        raise RoutingUnavailable("Inserter port coordinates invalid")
    for direction in (0, 4, 8, 12):
        px, py = _rotate_vector(pick, direction)
        dx, dy = _rotate_vector(drop, direction)
        if not (-16.3 <= py <= -.7 and .7 <= dy <= 16.3):
            continue
        if all(abs(v) <= 16.3 and abs(v-round(v)) <= .31
               for v in (px, py, dx, dy)):
            return direction
    raise RoutingUnavailable("Observed inserter vectors cannot connect north and south lanes")


def _rotate_vector(vector: Mapping[str, Any], direction: int) -> tuple[float, float]:
    x, y = vector["x"], vector["y"]
    return ((x, y), (-y, x), (-x, -y), (y, -x))[direction // 4]


def route_single_item_block(
    layout: SpatialLayout, recipe: Mapping[str, Any],
    infrastructure: Sequence[Mapping[str, Any]], available_items: set[str],
    *, first_entity_number: int,
    configured_inserter: Mapping[str, Any] | None = None,
    target_per_minute: float | None = None,
) -> LaneRoute:
    """Connect each parallel row to explicit external input/output lane ends."""
    ingredients, products = recipe.get("ingredients"), recipe.get("products")
    if not isinstance(ingredients, list) or not isinstance(products, list):
        raise RoutingUnavailable("Recipe ingredients/products not observed")
    if (len(ingredients) != 1 or len(products) != 1
            or any(r.get("type", "item") != "item"
                   for r in ingredients + products)):
        raise RoutingUnavailable("Only one-input/one-output item recipes supported")
    if not layout.placements:
        raise RoutingUnavailable("Empty machine layout")
    # Select belts after calculating the actual per-row item demand; the
    # lowest-tier belt is not always capable of feeding a modded factory.
    # Inserter selection must be geometry-based, not alphabetical. A modded
    # long-reach arm must never accidentally replace a short arm when the
    # current machine/belt layout only supports the latter.
    candidates = [r for r in infrastructure if r.get("type") == "inserter"
                  and r.get("placed_by") in available_items
                  and r.get("size") == {"width": 1, "height": 1}]
    configured_vectors = None
    if configured_inserter is not None:
        if not isinstance(configured_inserter, Mapping):
            raise RoutingUnavailable("Configured inserter must be a mapping")
        target = configured_inserter.get("name")
        candidates = [r for r in candidates if r.get("name") == target
                      and r.get("allow_custom_vectors") is True]
        if not candidates:
            raise RoutingUnavailable(
                "Configured inserter is not placeable or cannot use custom vectors")
        configured_vectors = {}
        for key in ("pickup_position", "drop_position"):
            point = configured_inserter.get(key)
            if (not isinstance(point, Mapping)
                    or any(type(point.get(axis)) not in (int, float)
                           or not math.isfinite(point[axis])
                           or abs(point[axis]) > 16.3 for axis in ("x", "y"))):
                raise RoutingUnavailable("Invalid observed custom inserter vector")
            configured_vectors[key] = {axis: point[axis] for axis in ("x", "y")}
        candidates = [{**candidate,
            "inserter_pickup_position": configured_vectors["pickup_position"],
            "inserter_drop_position": configured_vectors["drop_position"]}
            for candidate in candidates]
    compatible = []
    for candidate in candidates:
        try:
            direction = _inserter_direction(candidate)
        except RoutingUnavailable:
            continue
        compatible.append((candidate, direction))
    if not compatible:
        raise RoutingUnavailable(
            "No observed placeable inserter with supported pickup/drop geometry")
    def reach(entry):
        proto, direction = entry
        pick = _rotate_vector(proto["inserter_pickup_position"], direction)
        drop = _rotate_vector(proto["inserter_drop_position"], direction)
        return tuple(round(v) for v in (*pick, *drop))

    compatible.sort(key=lambda entry: (
        abs(reach(entry)[1]) + reach(entry)[3],
        abs(reach(entry)[0]) + abs(reach(entry)[2]),
        entry[0]["name"], entry[1]))
    inserter, direction = compatible[0]
    pick_x, pick_y, drop_x, drop_y = reach((inserter, direction))
    machine_tiles = set().union(*(p.occupied_tiles for p in layout.placements))
    rows: dict[int, list[Any]] = {}
    for machine in layout.placements:
        if machine.footprint.direction != 0:
            raise RoutingUnavailable("Routed machines require north orientation")
        rows.setdefault(machine.position["y"], []).append(machine)
    flows = [float(edge.amount_per_minute) for edge in
             (*layout.inputs, *layout.outputs) if not edge.fluid]
    if not flows or any(not math.isfinite(rate) or rate <= 0 for rate in flows):
        raise RoutingUnavailable("Per-row material demand unavailable")
    # Scale the maximum crafting capacity down to the production requested by
    # the user. Picking a turbo belt for a deliberately underclocked starter
    # factory is not an efficient or research-aware human design.
    scale = 1.0
    if target_per_minute is not None:
        if (type(target_per_minute) not in (int, float)
                or not math.isfinite(target_per_minute)
                or target_per_minute <= 0):
            raise RoutingUnavailable("Invalid target production rate")
        total_output = next((edge.amount_per_minute for edge in layout.outputs
                             if edge.item == products[0]["name"]
                             and not edge.fluid), None)
        if total_output is None or total_output <= 0:
            raise RoutingUnavailable("Target product production rate unknown")
        scale = min(1.0, target_per_minute / total_output)
    required_rate = (max(flows) * scale
                     * max(len(group) for group in rows.values())
                     / len(layout.placements))
    # Conservative output estimate: each inserter fills one unstacked lane.
    # Stacking and multiple delivery lanes require actual live verification.
    belt, lane_capacity = select_single_lane_belt(
        infrastructure, available_items, required_rate)
    occupied = set(machine_tiles)
    result: list[dict[str, Any]] = []
    endpoints: list[dict[str, Any]] = []
    next_id = first_entity_number
    def append(proto: str, x: int, y: int, facing: int,
               *, configured: bool = False) -> None:
        nonlocal next_id
        if (x, y) in occupied:
            raise RoutingUnavailable(f"Transport overlaps an occupied tile {(x, y)}")
        occupied.add((x, y))
        row = {
            "entity_number": next_id,
            "name": proto,
            "position": {"x": x + 0.5, "y": y + 0.5},
            "direction": facing,
        }
        if configured and configured_vectors is not None:
            # Factorio blueprint inserter vectors are local offsets, not
            # absolute world coordinates. Preserve explicitly supplied
            # offsets so the game restores mod-adjusted pickup/drop ports.
            for key, vector in configured_vectors.items():
                row[key] = [vector["x"], vector["y"]]
        result.append(row)
        next_id += 1
        if len(result) > MAX_ROUTED_ENTITIES:
            raise RoutingUnavailable("Transport route exceeds entity budget")

    for top, group in sorted(rows.items()):
        group.sort(key=lambda p: p.position["x"])
        height = group[0].footprint.height
        if any(p.footprint.height != height for p in group):
            raise RoutingUnavailable("Mixed machine heights require dedicated routing")
        # North arm drops into the top row of the machine. South arm
        # picks up from the bottom row. The lateral offsets are different
        # for each arm and must land on the correct item lane.
        input_arm_y = top - drop_y
        output_arm_y = top + height - 1 - pick_y
        input_y = input_arm_y + pick_y
        output_y = output_arm_y + drop_y
        taps = [m.position["x"] + m.footprint.width // 2 for m in group]
        input_arms = [tap - drop_x for tap in taps]
        output_arms = [tap - pick_x for tap in taps]
        input_lands = [arm + pick_x for arm in input_arms]
        output_lands = [arm + drop_x for arm in output_arms]
        # Only connect the actual inserter landing tiles plus one exposed
        # belt on the incoming/outgoing edges. The old machine-width-wide
        # margins created dozens of useless belts on small factory drafts.
        input_left = min(input_lands) - 1
        input_right = max(input_lands)
        output_left = min(output_lands)
        output_right = max(output_lands) + 1
        for x in range(input_left, input_right + 1):
            append(str(belt["name"]), x, input_y, 4)
        for x in range(output_left, output_right + 1):
            append(str(belt["name"]), x, output_y, 4)
        for arm_x in input_arms:
            append(str(inserter["name"]), arm_x, input_arm_y, direction,
                   configured=configured_vectors is not None)
        for arm_x in output_arms:
            append(str(inserter["name"]), arm_x, output_arm_y, direction,
                   configured=configured_vectors is not None)
        endpoints.extend((
            {"kind": "input", "item": ingredients[0]["name"],
             "position": {"x": input_left + 0.5, "y": input_y + 0.5}},
            {"kind": "output", "item": products[0]["name"],
             "position": {"x": output_right + 0.5, "y": output_y + 0.5}},
        ))
    return LaneRoute(tuple(result), len(rows), len(rows), tuple(endpoints),
                     lane_capacity, required_rate)

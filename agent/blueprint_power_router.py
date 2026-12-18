"""Observed electric-pole placement with bounded geometric reach checks.

This is *not* evidence of live electrical power. It checks only geometry,
local coverage, potential reach among poles and empty installation tiles.
A connected external generator and valid wire connections remain unverified.
"""
from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from typing import Any, cast

from blueprint_spatial_layout import SpatialLayout

MAX_POLES = 256
MAX_SEARCH_RADIUS = 16


class PowerRoutingUnavailable(ValueError):
    """Observed electrical connectivity is not sufficiently constrained."""


def _candidate_poles(infrastructure: Sequence[Mapping[str, Any]],
                     available: set[str]) -> list[Mapping[str, Any]]:
    result: list[Mapping[str, Any]] = []
    for proto in infrastructure:
        if (proto.get("type") != "electric-pole"
                or proto.get("size") != {"width": 1, "height": 1}
                or proto.get("placed_by") not in available):
            continue
        supply, wire = proto.get("supply_area_distance"), proto.get("max_wire_distance")
        if (type(supply) not in (float, int) or type(wire) not in (float, int)
                or not math.isfinite(float(cast(float, supply)))
                or not math.isfinite(float(cast(float, wire)))
                or float(cast(float, supply)) <= 0
                or float(cast(float, wire)) <= 0):
            continue
        result.append(proto)
    result.sort(key=lambda p: (-float(p["supply_area_distance"]),
                               -float(p["max_wire_distance"]), str(p["name"])))
    return result


def route_power_poles(layout: SpatialLayout,
                      occupied_transport_entities: Sequence[Mapping[str, Any]],
                      infrastructure: Sequence[Mapping[str, Any]],
                      available_items: set[str], *,
                      first_entity_number: int) -> dict[str, Any]:
    """Place an internally connected set of poles covering machine footprints.

    Does not include cables or generators, so electrical functionality must
    be separately verified in-game. For safety this refuses unreachable rows
    instead of silently returning disconnected poles.
    """
    candidates = _candidate_poles(infrastructure, available_items)
    if not candidates:
        raise PowerRoutingUnavailable("No placeable pole with observed wire/supply reach")
    pole = candidates[0]
    supply, wire = float(pole["supply_area_distance"]), float(pole["max_wire_distance"])
    if supply > 32 or wire > 64:
        raise PowerRoutingUnavailable("Pole reach outside bounded planner limits")
    blocked = set().union(*(machine.occupied_tiles for machine in layout.placements))
    for entity in occupied_transport_entities:
        position = entity.get("position")
        if not isinstance(position, Mapping):
            raise PowerRoutingUnavailable("Transport position missing")
        x, y = position.get("x"), position.get("y")
        if type(x) not in (int, float) or type(y) not in (int, float):
            raise PowerRoutingUnavailable("Transport position invalid")
        blocked.add((math.floor(float(cast(float, x))),
                     math.floor(float(cast(float, y)))))
    placed: list[tuple[int, int]] = []
    entities: list[dict[str, Any]] = []

    def covers(machine: Any, x: int, y: int) -> bool:
        # Fail closed for large modded footprints: the entire machine must
        # fall within observed supply reach, not merely its nearest tile.
        return all(max(abs(x - tx), abs(y - ty)) <= supply
                   for tx, ty in machine.occupied_tiles)

    for machine in layout.placements:
        if any(covers(machine, x, y) for x, y in placed):
            continue
        left, top = machine.position["x"], machine.position["y"]
        width, height = machine.footprint.width, machine.footprint.height
        radius = min(MAX_SEARCH_RADIUS, math.ceil(supply) + 2)
        choices: list[tuple[float, int, int]] = []
        for x in range(left - radius, left + width + radius):
            for y in range(top - radius, top + height + radius):
                if (x, y) in blocked or not covers(machine, x, y):
                    continue
                if placed and not any(
                        math.hypot(x - px, y - py) <= wire
                        for px, py in placed):
                    continue
                # Choose the nearest candidate to its machine, minimizing
                # reach stress; connect to an existing pole when possible.
                dist = min(math.hypot(x - tx, y - ty)
                           for tx, ty in machine.occupied_tiles)
                choices.append((dist, x, y))
        if not choices:
            raise PowerRoutingUnavailable(
                f"Machine {machine.entity_number} cannot join the observed pole network")
        _, x, y = min(choices)
        blocked.add((x, y))
        placed.append((x, y))
        entities.append({
            "entity_number": first_entity_number + len(entities),
            "name": str(pole["name"]), "position": {"x": x + 0.5, "y": y + 0.5},
        })
        if len(entities) > MAX_POLES:
            raise PowerRoutingUnavailable("Pole network exceeds bounded limit")

    return {
        "status": "internal_pole_reach_geometry_validated",
        "entities": entities, "pole_prototype": pole["name"],
        "poles": len(entities), "machine_coverage": len(layout.placements),
        "supply_reach": supply, "max_wire_distance": wire,
        "external_power": "not_connected_or_verified",
        "live_electricity": "not_verified",
    }


def build_generator_network(
    layout: SpatialLayout,
    poles: Sequence[Mapping[str, Any]],
    infrastructure: Sequence[Mapping[str, Any]],
    available_items: set[str],
    *,
    demand_watts: float,
    first_entity_number: int,
    occupied_entities: Sequence[Mapping[str, Any]] = (),
) -> dict[str, Any]:
    """Emit real blueprint copper-wire edges and observed generator footprints.

    Copper wires are blueprint-root connection tuples, never placeable cable
    entities. Generator fuel/fluid/heat input and live output remain unverified.
    """
    if not math.isfinite(demand_watts) or demand_watts < 0:
        raise PowerRoutingUnavailable("Finite nonnegative power demand required")
    observed = {str(r["name"]): r for r in infrastructure
                if isinstance(r.get("name"), str)}
    generators = [
        r for r in infrastructure
        if r.get("type") in ("generator", "burner-generator", "solar-panel")
        and r.get("placed_by") in available_items
        and isinstance(r.get("name"), str)
        and type(r.get("max_energy_production_watts")) in (int, float)
        and math.isfinite(float(r["max_energy_production_watts"]))
        and float(r["max_energy_production_watts"]) > 0
        and isinstance(r.get("size"), Mapping)
        and type(r["size"].get("width")) is int
        and type(r["size"].get("height")) is int
        and 0 < r["size"]["width"] <= 32
        and 0 < r["size"]["height"] <= 32
    ]
    generators.sort(key=lambda r: (-float(r["max_energy_production_watts"]),
                                   str(r["name"])))
    if not poles:
        raise PowerRoutingUnavailable("Generator network requires poles")
    # The pole graph must actually form one power network.
    # A pole's wire-to-pole reach is NOT its electrical supply reach.
    # Record both so generators are placed inside the actual supply area.
    pole_points: list[tuple[int, float, float, float, float]] = []
    for row in poles:
        proto = observed.get(str(row.get("name")))
        position = row.get("position")
        if proto is None or not isinstance(position, Mapping):
            raise PowerRoutingUnavailable("Pole prototype/position missing")
        wire = proto.get("max_wire_distance")
        supply = proto.get("supply_area_distance")
        if (not isinstance(wire, (int, float)) or isinstance(wire, bool)
                or not math.isfinite(wire) or wire <= 0):
            raise PowerRoutingUnavailable("Observed pole wire distance missing")
        if (not isinstance(supply, (int, float)) or isinstance(supply, bool)
                or not math.isfinite(supply) or supply <= 0):
            raise PowerRoutingUnavailable("Observed pole supply area missing")
        x = position.get("x")
        y = position.get("y")
        if (not isinstance(x, (int, float)) or isinstance(x, bool)
                or not isinstance(y, (int, float)) or isinstance(y, bool)): 
            raise PowerRoutingUnavailable("Observed pole position missing")
        pole_points.append((int(row["entity_number"]),
                            float(x), float(y), float(wire), float(supply)))
    seen = {0}
    wires: list[list[int]] = []
    while len(seen) != len(pole_points):
        options = []
        for i in seen:
            a_id, ax, ay, ar, _ = pole_points[i]
            for j, (b_id, bx, by, br, _) in enumerate(pole_points):
                if j in seen:
                    continue
                distance = math.hypot(ax - bx, ay - by)
                if distance <= min(ar, br):
                    options.append((distance, min(a_id, b_id), max(a_id, b_id), j))
        if not options:
            raise PowerRoutingUnavailable(
                "Observed poles cannot form one connected copper-wire network")
        _, a_id, b_id, j = min(options)
        wires.append([a_id, 5, b_id, 5])
        seen.add(j)

    # Respect *all* existing entity footprints, not just stage-one machines.
    blocked = set().union(*(m.occupied_tiles for m in layout.placements))
    for row in list(occupied_entities) + list(poles):
        pos = row.get("position")
        if not isinstance(pos, Mapping):
            continue
        proto = observed.get(str(row.get("name")), {})
        size = proto.get("size")
        raw_w = size.get("width", 1) if isinstance(size, Mapping) else 1
        raw_h = size.get("height", 1) if isinstance(size, Mapping) else 1
        if (not isinstance(raw_w, (int, float)) or isinstance(raw_w, bool)
                or not math.isfinite(raw_w)
                or not isinstance(raw_h, (int, float)) or isinstance(raw_h, bool)
                or not math.isfinite(raw_h)):
            raise PowerRoutingUnavailable("Invalid occupied footprint dimensions")
        w, h = int(raw_w), int(raw_h)
        if not 1 <= w <= 32 or not 1 <= h <= 32:
            raise PowerRoutingUnavailable("Unbounded occupied footprint")
        x = math.floor(float(pos["x"]) - w / 2 + 1e-6)
        y = math.floor(float(pos["y"]) - h / 2 + 1e-6)
        blocked.update((x + dx, y + dy)
                       for dx in range(w) for dy in range(h))

    entities: list[dict[str, Any]] = []
    generator_inputs: list[dict[str, Any]] = []
    capacity = 0.0
    if demand_watts > 0 and not generators:
        raise PowerRoutingUnavailable("No observed placeable generator capacity")
    for index in range(128):
        if capacity >= demand_watts:
            break
        gen = generators[0]
        w, h = int(gen["size"]["width"]), int(gen["size"]["height"])
        selected = None
        for _, px, py, _wire, supply in pole_points:
            for radius in range(1, 17):
                for x in range(math.floor(px)-radius, math.floor(px)+radius+1):
                    for y in range(math.floor(py)-radius, math.floor(py)+radius+1):
                        cells = {(x+dx, y+dy) for dx in range(w) for dy in range(h)}
                        if cells & blocked:
                            continue
                        # Electric supply is a square area, independent of
                        # the longer copper-wire reach between two poles.
                        if max(abs(x + w/2-px), abs(y + h/2-py)) > supply:
                            continue
                        selected = (x, y, cells)
                        break
                    if selected is not None:
                        break
                if selected is not None:
                    break
            if selected is not None:
                break
        if selected is None:
            raise PowerRoutingUnavailable("No collision-free connected generator position")
        x, y, cells = selected
        blocked.update(cells)
        entities.append({
            "entity_number": first_entity_number + len(entities),
            "name": str(gen["name"]),
            "position": {"x": x + w/2, "y": y + h/2},
            "direction": 0,
        })
        capacity += float(gen["max_energy_production_watts"])
        generator_inputs.append({
            "generator": str(gen["name"]),
            "fuel_categories": list(gen.get("fuel_categories") or []),
            "input_requirement": "not_physically_routed_or_verified",
        })
    if capacity + 1e-9 < demand_watts:
        raise PowerRoutingUnavailable("Generator placement budget insufficient")
    return {
        "status": "generator_geometry_and_pole_wires_emitted",
        "entities": entities,
        "wires": wires,
        "generators": len(entities),
        "generation_capacity_watts": capacity,
        "estimated_demand_watts": float(demand_watts),
        "insufficient_power": capacity + 1e-9 < demand_watts,
        "copper_cables": 0,
        "copper_wire_connections": len(wires),
        "generator_inputs": generator_inputs,
        "external_fuel_requirements": "not_physically_routed",
        "live_electricity": "not_verified",
    }

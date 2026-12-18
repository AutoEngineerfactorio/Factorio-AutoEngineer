"""Observed fluidbox-to-pipe geometry; no fictional connection points."""
from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from typing import Any, cast

from blueprint_spatial_layout import SpatialLayout

MAX_FLUID_STUBS = 512


class FluidRoutingUnavailable(ValueError):
    """Port selection or fluid geometry cannot be proven from observations."""


def _pipe(infrastructure: Sequence[Mapping[str, Any]],
          available: set[str]) -> str:
    pipes = sorted(row["name"] for row in infrastructure
                   if row.get("type") == "pipe"
                   and row.get("size") == {"width": 1, "height": 1}
                   and isinstance(row.get("name"), str)
                   and row.get("placed_by") in available)
    if not pipes:
        raise FluidRoutingUnavailable("No verified placeable pipe prototype")
    return pipes[0]


def route_fluid_ports(
    layout: SpatialLayout, recipe: Mapping[str, Any],
    machine: Mapping[str, Any],
    infrastructure: Sequence[Mapping[str, Any]],
    available_items: set[str], *,
    first_entity_number: int,
    occupied_entities: Sequence[Mapping[str, Any]] = (),
) -> dict[str, Any]:
    """Create a two-pipe stub at each uniquely assigned observed fluid port.

    All stubs terminate externally, deliberately NOT a complete manifold.
    The port's first orientation is used only for north-facing machines.
    """
    fluid_rows: list[tuple[str, str]] = []
    for direction, field in (("input", "ingredients"), ("output", "products")):
        rows = recipe.get(field)
        if not isinstance(rows, list):
            raise FluidRoutingUnavailable(f"Missing observed {field}")
        for row in rows:
            if not isinstance(row, Mapping):
                raise FluidRoutingUnavailable("Invalid recipe fluid row")
            if row.get("type") == "fluid":
                name = row.get("name")
                if not isinstance(name, str) or not name:
                    raise FluidRoutingUnavailable("Unnamed fluid")
                fluid_rows.append((direction, name))
    if not fluid_rows:
        raise FluidRoutingUnavailable("Recipe has no fluid inputs or outputs")
    if len(fluid_rows) > 2 or len({side for side, _ in fluid_rows}) != len(fluid_rows):
        raise FluidRoutingUnavailable("Multiple same-side fluids require explicit port mapping")
    ports = machine.get("fluid_ports")
    if not isinstance(ports, list):
        raise FluidRoutingUnavailable("Machine fluidbox ports not observed")
    chosen: list[tuple[str, str, Mapping[str, Any]]] = []
    for direction, fluid in fluid_rows:
        matches = [port for port in ports
                   if isinstance(port, Mapping)
                   and port.get("production_type") == direction
                   and port.get("flow_direction") in (direction, "input-output")
                   and port.get("filter") in (None, fluid)]
        if len(matches) != 1:
            raise FluidRoutingUnavailable(
                f"Fluid {fluid}: {len(matches)} eligible {direction} ports; need exactly one")
        chosen.append((direction, fluid, matches[0]))
    pipe = _pipe(infrastructure, available_items)
    blocked = set().union(*(p.occupied_tiles for p in layout.placements))
    for entity in occupied_entities:
        pos = entity.get("position")
        if isinstance(pos, Mapping):
            x, y = pos.get("x"), pos.get("y")
            if type(x) in (int, float) and type(y) in (int, float):
                blocked.add((math.floor(float(cast(float, x))),
                             math.floor(float(cast(float, y)))))
    result: list[dict[str, Any]] = []
    endpoints: list[dict[str, Any]] = []
    for placement in layout.placements:
        if placement.direction != 0:
            raise FluidRoutingUnavailable("Only observed north-orientation ports are routed")
        center_x = placement.position["x"] + placement.footprint.width / 2
        center_y = placement.position["y"] + placement.footprint.height / 2
        for direction, name, port in chosen:
            positions = port.get("positions")
            if not isinstance(positions, list) or not positions:
                raise FluidRoutingUnavailable("Fluidbox has no cardinal port positions")
            first = positions[0]
            if not isinstance(first, Mapping):
                raise FluidRoutingUnavailable("Invalid port offset")
            px, py = first.get("x"), first.get("y")
            if type(px) not in (int, float) or type(py) not in (int, float):
                raise FluidRoutingUnavailable("Port offsets not numeric")
            ox, oy = float(cast(float, px)), float(cast(float, py))
            if (ox == 0) == (oy == 0):
                raise FluidRoutingUnavailable("Only cardinal fluidbox ports supported")
            world_x, world_y = center_x + ox, center_y + oy
            if (not (world_x - .5).is_integer()
                    or not (world_y - .5).is_integer()):
                raise FluidRoutingUnavailable("Fluidbox port not tile-aligned")
            sx, sy = int(world_x - .5), int(world_y - .5)
            dx, dy = (0 if ox == 0 else (1 if ox > 0 else -1),
                      0 if oy == 0 else (1 if oy > 0 else -1))
            # Port must touch exactly the observed machine boundary.
            if not any(abs(sx - x) + abs(sy - y) == 1
                       for x, y in placement.occupied_tiles):
                raise FluidRoutingUnavailable("Observed port is not machine-adjacent")
            for depth in range(2):
                x, y = sx + depth * dx, sy + depth * dy
                if (x, y) in blocked:
                    raise FluidRoutingUnavailable("Fluid pipe collides with another entity")
                blocked.add((x, y))
                result.append({
                    "entity_number": first_entity_number + len(result),
                    "name": pipe, "position": {"x": x + .5, "y": y + .5},
                })
                if len(result) > MAX_FLUID_STUBS:
                    raise FluidRoutingUnavailable("Fluid routing exceeds bounded limit")
            endpoints.append({
                "kind": direction, "fluid": name, "machine": placement.entity_number,
                "position": {"x": sx + dx + .5, "y": sy + dy + .5},
            })
    return {
        "status": "fluid_port_stubs_geometry_validated",
        "entities": result, "external_endpoints": endpoints,
        "fluid_connection": "unconnected", "throughput": "not_verified",
    }

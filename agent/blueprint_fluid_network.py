"""Connect existing, observed fluid-pipe stubs into separate fluid networks.

Requires port stubs from blueprint_fluid_router, immutable existing pipe tile
occupancy, and explicit fluid identities. Does not validate in-game throughput.
"""
from __future__ import annotations

from collections import defaultdict
from collections.abc import Collection, Mapping, Sequence
from typing import Any

from blueprint_grid_router import PathUnavailable, route_tiles


def join_fluid_stubs(
    endpoints: Sequence[Mapping[str, Any]],
    blocked: Collection[tuple[int, int]],
    *,
    pipe_name: str,
    first_entity_number: int,
    max_pipes: int = 2048,
    underground_pipe_name: str | None = None,
    pump_name: str | None = None,
    pump_prototype: Mapping[str, Any] | None = None,
    storage_name: str | None = None,
    storage_prototype: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Create tree-shaped pipe networks from existing endpoint tiles.

    Endpoints must be existing terminal pipes; reserve the other occupied
    entity tiles, excluding the terminal itself. Networks never intersect.
    """
    if not isinstance(pipe_name, str) or not pipe_name:
        raise PathUnavailable("Observed pipe prototype required")
    groups: dict[str, list[tuple[int, int]]] = defaultdict(list)
    for end in endpoints:
        fluid, pos = end.get("fluid"), end.get("position")
        if (not isinstance(fluid, str) or not fluid
                or not isinstance(pos, Mapping)
                or type(pos.get("x")) not in (int, float)
                or type(pos.get("y")) not in (int, float)
                or not float(pos["x"] - .5).is_integer()
                or not float(pos["y"] - .5).is_integer()):
            raise PathUnavailable("Observed tile-centered fluid stub required")
        groups[fluid].append((int(pos["x"] - .5), int(pos["y"] - .5)))
    if not groups:
        raise PathUnavailable("No fluid endpoints")
    if len({p for positions in groups.values() for p in positions}) != sum(
            len(positions) for positions in groups.values()):
        raise PathUnavailable("Shared fluid endpoint would mix networks")
    reserved = set(blocked)
    result = []
    networks = []
    distinct_fluid_tiles: dict[str, set[tuple[int, int]]] = {
        fluid: set(positions) for fluid, positions in groups.items()}
    def neighbors(tiles: set[tuple[int, int]]) -> set[tuple[int, int]]:
        return {(x + dx, y + dy) for x, y in tiles
                for dx, dy in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1))}
    for fluid in sorted(groups):
        terminals = groups[fluid]
        other_tiles = set().union(
            *(cells for other, cells in distinct_fluid_tiles.items()
              if other != fluid))
        exclusion = neighbors(other_tiles)
        if any(tile in exclusion for tile in terminals):
            raise PathUnavailable("Different fluid pipe networks touch or share tiles")
        if len(terminals) < 2:
            terminal = terminals[0]
            kinds = [row.get("kind") for row in endpoints if row.get("fluid") == fluid]
            size = storage_prototype.get("size") if storage_prototype else None
            ports = storage_prototype.get("fluid_ports") if storage_prototype else None
            selected = None
            # Only observed surplus OUTPUTS may use an empty storage tank as a
            # destination. An input port still needs an actual fluid source.
            if (storage_name and "output" in kinds and isinstance(size, Mapping)
                    and type(size.get("width")) is int
                    and type(size.get("height")) is int
                    and 1 <= size["width"] <= 16 and 1 <= size["height"] <= 16
                    and isinstance(ports, list)):
                width, height = int(size["width"]), int(size["height"])
                options = []
                tx, ty = terminal
                for left in range(tx-8, tx+9):
                    for top in range(ty-8, ty+9):
                        footprint = {(left+dx, top+dy)
                                     for dx in range(width) for dy in range(height)}
                        if footprint & (reserved | exclusion | set(terminals)):
                            continue
                        center_x, center_y = left+width/2, top+height/2
                        for port in ports:
                            if (not isinstance(port, Mapping)
                                    or port.get("filter") not in (None, fluid)
                                    or port.get("production_type") not in
                                    ("input", "input-output")
                                    or port.get("flow_direction") not in
                                    ("input", "input-output")
                                    or not isinstance(port.get("positions"), list)):
                                continue
                            for offset in port["positions"]:
                                if not isinstance(offset, Mapping):
                                    continue
                                px, py = offset.get("x"), offset.get("y")
                                if (type(px) is not int and type(px) is not float
                                        or type(py) is not int and type(py) is not float):
                                    continue
                                wx, wy = center_x+float(px), center_y+float(py)
                                if not (float(wx-.5).is_integer()
                                        and float(wy-.5).is_integer()):
                                    continue
                                port_tile = (int(wx-.5), int(wy-.5))
                                if (port_tile in footprint
                                        or min(abs(port_tile[0]-cx)+abs(port_tile[1]-cy)
                                               for cx, cy in footprint) != 1):
                                    continue
                                try:
                                    path = route_tiles(
                                        terminal, port_tile,
                                        ((reserved | exclusion | footprint)
                                         - {terminal, port_tile}), margin=16)
                                except PathUnavailable:
                                    continue
                                if any(cell in reserved | exclusion | footprint
                                       for cell in path[1:]):
                                    continue
                                options.append((len(path), left, top, tuple(path), footprint))
                if options:
                    _, left, top, path, footprint = min(options,
                        key=lambda row: (row[0], row[1], row[2], row[3]))
                    selected = (left, top, path, footprint)
            if selected is not None:
                left, top, path, footprint = selected
                if len(result)+len(path) > max_pipes:
                    raise PathUnavailable("Fluid storage route exceeds pipe budget")
                reserved.update(footprint)
                result.append({
                    "entity_number": first_entity_number+len(result),
                    "name": storage_name,
                    "position": {"x": left+width/2, "y": top+height/2},
                })
                for x, y in path[1:]:
                    reserved.add((x, y))
                    result.append({
                        "entity_number": first_entity_number+len(result),
                        "name": pipe_name,
                        "position": {"x": x+.5, "y": y+.5},
                    })
                networks.append({"fluid": fluid,
                                 "status": "fluid_storage_destination",
                                 "storage": storage_name,
                                 "storage_port_observed": True,
                                 "storage_pipe_tiles": len(path)-1})
            else:
                networks.append({"fluid": fluid,
                                 "status": "external_supply_or_sink_required",
                                 "destination": "no_verified_port_connected_sink_or_supply"})
            continue
        connected = {terminals[0]}
        used = set()
        pump_count = 0
        underground_pipe_count = 0
        for terminal in terminals[1:]:
            # Existing stub terminals are traversable but not constructed twice.
            candidates = []
            for anchor in sorted(connected):
                try:
                    cells = route_tiles(anchor, terminal,
                        (reserved | exclusion) - {anchor, terminal}, margin=24)
                except PathUnavailable:
                    continue
                candidates.append(cells)
            if not candidates:
                raise PathUnavailable(f"Cannot connect isolated {fluid} pipe stubs")
            path = min(candidates, key=lambda row: (len(row), row))
            pump_segment = None
            if pump_name and pump_prototype and len(path) > 8:
                size = pump_prototype.get("size")
                ports = pump_prototype.get("fluid_ports")
                if (isinstance(size, Mapping)
                        and isinstance(ports, list)
                        and (size.get("width"), size.get("height"))
                        in ((1, 2), (2, 1))):
                    width = int(size["width"])
                    height = int(size["height"])
                    for index in range(1, len(path)-3):
                        first, second = path[index], path[index+1]
                        left = min(first[0], second[0])
                        top = min(first[1], second[1])
                        footprint = {(left+dx, top+dy)
                                     for dx in range(width) for dy in range(height)}
                        if footprint != {first, second}:
                            continue
                        center_x, center_y = left+width/2, top+height/2
                        def observed_port(kind: str, target: tuple[int, int]) -> bool:
                            for port in ports if isinstance(ports, list) else []:
                                if (not isinstance(port, Mapping)
                                        or port.get("filter") not in (None, fluid)
                                        or port.get("production_type") != kind
                                        or port.get("flow_direction") not in
                                        (kind, "input-output")
                                        or not isinstance(port.get("positions"), list)):
                                    continue
                                for offset in port["positions"]:
                                    if not isinstance(offset, Mapping):
                                        continue
                                    px, py = offset.get("x"), offset.get("y")
                                    if (type(px) is not int and type(px) is not float
                                            or type(py) is not int and type(py) is not float):
                                        continue
                                    if (center_x+float(px), center_y+float(py)) == (
                                            target[0]+.5, target[1]+.5):
                                        return True
                            return False
                        if (observed_port("input", path[index-1])
                                and observed_port("output", path[index+2])):
                            pump_segment = (index, left, top, width, height)
                            break
            for index, (x, y) in enumerate(path[1:-1], start=1):
                if pump_segment is not None and index == pump_segment[0] + 1:
                    continue
                if (x, y) in reserved:
                    raise PathUnavailable("Fluid network crosses another entity")
                if pump_segment is not None and index == pump_segment[0]:
                    _, left, top, width, height = pump_segment
                    reserved.update({path[index], path[index+1]})
                    used.update({path[index], path[index+1]})
                    result.append({
                        "entity_number": first_entity_number+len(result),
                        "name": pump_name,
                        "position": {"x": left+width/2, "y": top+height/2},
                        "direction": 0,
                    })
                    pump_count += 1
                else:
                    reserved.add((x, y))
                    used.add((x, y))
                    result.append({
                        "entity_number": first_entity_number+len(result),
                        "name": pipe_name,
                        "position": {"x": x+.5, "y": y+.5},
                    })
                if len(result) > max_pipes:
                    raise PathUnavailable("Fluid network entity budget exceeded")
            connected.update(path)
            if pump_name and len(path) > 8 and pump_segment is None:
                networks.append({
                    "fluid": fluid,
                    "status": "pump_placement_requires_observed_geometry",
                    "reason": "no observed port-compatible, two-tile pump span",
                })
        distinct_fluid_tiles[fluid].update(connected)
        networks.append({"fluid": fluid, "status": "pipe_geometry_connected",
                         "new_pipe_tiles": len(used), "ports": len(terminals),
                         "pumps": pump_count,
                         "underground_pipes": underground_pipe_count})
    missing_supplies = [fluid for fluid in sorted(groups)
                         if len(groups[fluid]) < 2
                         and not any(row.get("fluid") == fluid
                                     and row.get("status") == "fluid_storage_destination"
                                     for row in networks)]
    isolated = [row["fluid"] for row in networks
                if row["status"] == "external_supply_or_sink_required"]
    return {"status": "observed_fluid_pipe_network_geometry",
            "entities": result, "networks": networks,
            "fluidbox_flow": "not_verified",
            "external_fluid_supply": "not_verified",
            "missing_supply_or_sink": missing_supplies,
            "isolated_fluids": isolated,
            "network_capacity": "not_observed",
            "pump_count": sum(int(row.get("pumps", 0)) for row in networks),
            "underground_pipe_count": sum(int(row.get("underground_pipes", 0)) for row in networks),
            "underground_pipe_available": underground_pipe_name,
            "pump_available": pump_name,
            "fluid_storage": storage_name,
            "game_buildability": "not_verified"}

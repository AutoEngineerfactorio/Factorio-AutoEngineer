"""Assemble a connected multi-stage factory blueprint from observed data.

This module is the Phase D builder. It takes a :class:`FactoryPlan` - the
multi-stage recipe decision the Phase C solver proved - and produces **one**
Factorio blueprint document that contains:

* every stage's machines, placed from the observed footprint,
* an inserter for every observed ingredient and product flow, positioned so
  that its observed pickup and drop vectors actually reach the source and the
  target,
* belts that carry a material from the stage that produces it to the stage
  that consumes it,
* the poles and the pipes where the observed catalog describes them.

Everything it places is an **observed** prototype from the active catalog.
Nothing is hardcoded per recipe, per machine or per mod.

## The item-port problem, and how this module solves it

Factorio 2.1.23 does **not** expose the coordinates of a machine's item
input and output slots. The verbatim ``prototype-api.json`` shows
``CraftingMachinePrototype`` and ``FurnacePrototype`` declare no item-port
positions, and ``LuaEntityPrototype`` exposes no such field either. The
slots are internal GUI state.

The game does, however, bind an inserter to a machine by **proximity**: an
inserter whose pickup or drop position resolves onto a tile that touches the
machine's footprint will interact with that machine, and the game then
chooses the concrete slot. This is a rule of the inserter, not of any
individual machine, so it generalises to arbitrary modded machines without
a per-machine table.

This module therefore binds inserters to machines through that adjacency
rule, and reports the binding explicitly. The binding is **not** claimed to
be live-verified here: :func:`build_factory_blueprint` reports
``item_port_binding`` as ``adjacency_rule_not_live_verified`` until the game
has proven it.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace
from typing import Any, Mapping, Sequence

from blueprint_buildability import validate_blueprint_geometry
from blueprint_capacity_check import (
    check_item_lane_capacity,
    select_belt_lane_count,
    transport_configuration,
)
from blueprint_circuit_network import CircuitRoutingUnavailable, emit_circuit_links
from blueprint_document import decode
from blueprint_encoder import encode_document
from blueprint_fluid_network import join_fluid_stubs
from blueprint_fluid_router import FluidRoutingUnavailable, route_fluid_ports
from blueprint_grid_router import PathUnavailable, route_tiles
from blueprint_output_storage import route_output_storage
from blueprint_parallel_transport import build_parallel_transport
from blueprint_pole_bridge import PoleBridgeUnavailable, bridge_pole_clusters
from blueprint_power_router import (
    PowerRoutingUnavailable,
    build_generator_network,
    route_power_poles,
)
from blueprint_space_logistics import SpaceLogisticsUnavailable, plan_mixed_rocket_cargo
from blueprint_spatial_layout import LayoutError, SpatialLayout, plan_layout
from factory_stage_planner import FactoryPlan, FactoryStage

#: The maximum number of entities one factory blueprint may contain.
MAX_FACTORY_ENTITIES = 4096

#: The maximum number of tiles a single belt route may span.
MAX_ROUTE_TILES = 512

#: The maximum number of belts one material may carry, per second, before
#: the route is considered over-capacity and refused.
MAX_BELT_ITEMS_PER_SECOND = 480.0

#: Factorio's belt lane rule: a belt tile holds eight items.
BELT_LANE_ITEMS = 8

#: The directions Factorio rotates an entity in.
DIRECTION_VECTORS = {
    0: (0, -1),
    2: (1, -1),
    4: (1, 0),
    6: (1, 1),
    8: (0, 1),
    10: (-1, 1),
    12: (-1, 0),
    14: (-1, -1),
}


class FactoryBuildError(ValueError):
    """The observed catalog cannot justify a physical factory."""


@dataclass(frozen=True)
class MachinePlacement:
    """One placed machine of one stage."""

    stage_id: str
    entity_number: int
    name: str
    recipe: str
    direction: int
    position: Mapping[str, int]
    footprint: Mapping[str, int]

    @property
    def occupied_tiles(self) -> tuple[tuple[int, int], ...]:
        """The absolute tiles this machine occupies."""
        left = self.position["x"]
        top = self.position["y"]
        return tuple(
            (left + column, top + row)
            for column in range(self.footprint["width"])
            for row in range(self.footprint["height"])
        )

    @property
    def center(self) -> tuple[float, float]:
        """The center of the machine, in blueprint coordinates."""
        return (self.position["x"] + self.footprint["width"] / 2,
                self.position["y"] + self.footprint["height"] / 2)


@dataclass
class FactoryBuild:
    """The result of building one factory blueprint."""

    document: dict[str, Any]
    exchange: str
    plan: FactoryPlan
    stages: tuple[Mapping[str, Any], ...] = ()
    connections: tuple[Mapping[str, Any], ...] = ()
    warnings: tuple[str, ...] = field(default_factory=tuple)
    geometry: Mapping[str, Any] = field(default_factory=dict)
    throughput: Mapping[str, Any] = field(default_factory=dict)
    power: Mapping[str, Any] = field(default_factory=dict)
    fluid: Mapping[str, Any] = field(default_factory=dict)
    storage: Mapping[str, Any] = field(default_factory=dict)
    circuit: Mapping[str, Any] = field(default_factory=dict)
    space_logistics: Mapping[str, Any] = field(default_factory=dict)
    status: str = "draft_geometry_validated"

    def summary(self) -> dict[str, Any]:
        """Return a JSON-safe description of the built factory."""
        return {
            "status": self.status,
            "exchange_length": len(self.exchange),
            "stage_count": len(self.stages),
            "connection_count": len(self.connections),
            "geometry_preflight": dict(self.geometry),
            "throughput_preflight": dict(self.throughput),
            "power_preflight": dict(self.power),
            "fluid_preflight": dict(self.fluid),
            "storage_preflight": dict(self.storage),
            "circuit_preflight": dict(self.circuit),
            "space_logistics_preflight": dict(self.space_logistics),
            "warnings": list(self.warnings),
        }


def _observed_prototype(
    rows: Sequence[Mapping[str, Any]], kind: str, available: set[str],
    *, predicate=None,
) -> Mapping[str, Any]:
    """Return the best observed placeable prototype of ``kind``.

    The choice is deterministic and comes from the observed catalog only.
    """
    choices = [
        row for row in rows
        if isinstance(row, Mapping)
        and row.get("type") == kind
        and isinstance(row.get("name"), str)
        and row.get("placed_by") in available
    ]
    if predicate is not None:
        choices = [row for row in choices if predicate(row)]
    if not choices:
        raise FactoryBuildError(
            f"No observed placeable {kind} prototype is available")
    choices.sort(key=lambda row: str(row["name"]))
    return choices[0]


def _inserter_vectors(
    prototype: Mapping[str, Any],
) -> tuple[tuple[float, float], tuple[float, float]]:
    """Return the observed pickup and drop vectors of an inserter.

    The vectors are relative to the inserter's own position and already
    include its orientation, so the prototype is read in its default
    orientation only. An inserter whose observed vectors are not cardinal
    is refused: the builder cannot rotate them without guessing.
    """
    pickup = prototype.get("inserter_pickup_position")
    drop = prototype.get("inserter_drop_position")
    if not isinstance(pickup, Mapping) or not isinstance(drop, Mapping):
        raise FactoryBuildError(
            "The observed inserter has no pickup/drop positions; the item "
            "transport cannot be proven")
    values: list[tuple[float, float]] = []
    for label, row in (("pickup", pickup), ("drop", drop)):
        x = row.get("x")
        y = row.get("y")
        if not isinstance(x, (int, float)) or isinstance(x, bool) or not isinstance(y, (int, float)) or isinstance(y, bool):
            raise FactoryBuildError(
                f"The observed inserter {label} position is not numeric")
        px = float(x)
        py = float(y)
        if (px == 0) == (py == 0):
            raise FactoryBuildError(
                f"The observed inserter {label} position is not cardinal")
        values.append((px, py))
    return values[0], values[1]


def _tile_of(offset: tuple[float, float],
             center: tuple[float, float]) -> tuple[int, int] | None:
    """Return the tile a relative offset resolves to, or ``None``."""
    x = center[0] + offset[0]
    y = center[1] + offset[1]
    if not (x - .5).is_integer() or not (y - .5).is_integer():
        return None
    return (int(x - .5), int(y - .5))


def _touching_tiles(
    placement: MachinePlacement,
) -> dict[str, tuple[int, int]]:
    """Return the free tiles orthogonally adjacent to a machine.

    Each returned tile is a legal inserter target for that machine: the game
    resolves the concrete slot once the inserter reaches the footprint.
    """
    tiles: dict[str, tuple[int, int]] = {}
    occupied = set(placement.occupied_tiles)
    for x, y in placement.occupied_tiles:
        for dx, dy in ((0, -1), (1, 0), (0, 1), (-1, 0)):
            neighbour = (x + dx, y + dy)
            if neighbour in occupied:
                continue
            tiles.setdefault(f"{dx},{dy}", neighbour)
    return tiles


def _free_edge_tile(
    anchor: tuple[int, int], vector: tuple[float, float],
    occupied: set[tuple[int, int]],
) -> tuple[int, int] | None:
    """Return a free tile the given vector reaches from ``anchor``.

    This is the tile a belt must occupy so that it hands items to, or takes
    items from, an inserter standing on ``anchor``.
    """
    target = _tile_of(vector, (anchor[0] + .5, anchor[1] + .5))
    if target is None:
        return None
    if target in occupied:
        return None
    return target


def _free_output_tile(
    anchor: tuple[int, int], occupied: set[tuple[int, int]],
    *, radius: int = 24,
) -> tuple[int, int] | None:
    """Return a free tile a finished product belt can end on.

    The output tile is a free tile in front of the belt that carries the
    product away from the factory, so the product visibly leaves the
    blueprint instead of disappearing into it. The nearest free tile wins,
    so the output belt stays as short as the layout allows.
    """
    for distance in range(1, radius + 1):
        candidates: list[tuple[int, int]] = []
        for dx in range(-distance, distance + 1):
            for dy in range(-distance, distance + 1):
                if max(abs(dx), abs(dy)) != distance:
                    continue
                candidates.append((anchor[0] + dx, anchor[1] + dy))
        # Prefer the cardinal directions so the belt leaves cleanly.
        candidates.sort(key=lambda tile: (
            0 if tile[0] == anchor[0] or tile[1] == anchor[1] else 1,
            abs(tile[0] - anchor[0]) + abs(tile[1] - anchor[1]),
            tile[1], tile[0]))
        for candidate in candidates:
            if candidate in occupied:
                continue
            return candidate
    return None


def _belt_capacity_rows(
    infrastructure: Sequence[Mapping[str, Any]],
) -> list[Mapping[str, Any]]:
    """Return the observed belts that carry a known lane speed."""
    rows = [
        row for row in infrastructure
        if isinstance(row, Mapping)
        and row.get("type") == "transport-belt"
        and type(row.get("belt_speed")) in (int, float)
        and 0 < float(row["belt_speed"]) < float("inf")
    ]
    rows.sort(key=lambda row: (-float(row["belt_speed"]), str(row["name"])))
    return rows


def _belt_items_per_second(row: Mapping[str, Any]) -> float:
    """Return the theoretical lane throughput of an observed belt."""
    speed = float(row["belt_speed"])
    return speed * 60.0 * BELT_LANE_ITEMS


def _place_stage(
    stage: FactoryStage, origin_x: int, origin_y: int,
    columns: int, gap: int, first_entity_number: int,
) -> tuple[list[MachinePlacement], SpatialLayout]:
    """Lay out one stage and return its placements and its layout."""
    try:
        layout = plan_layout(
            stage.recipe, stage.machine,
            machine_count=stage.machine_count,
            crafting_speed=stage.machine.get("crafting_speed"),
            crafting_time=stage.recipe.get("crafting_time"),
            energy_usage=stage.machine.get("energy_usage"),
            columns=columns, gap=gap)
    except LayoutError as error:
        raise FactoryBuildError(
            f"Stage {stage.stage_id!r} cannot be laid out: {error}") from error
    placements: list[MachinePlacement] = []
    for index, placement in enumerate(layout.placements):
        placements.append(MachinePlacement(
            stage_id=stage.stage_id,
            entity_number=first_entity_number + index,
            name=placement.name, recipe=placement.recipe,
            direction=placement.direction,
            position={"x": placement.position["x"] + origin_x,
                      "y": placement.position["y"] + origin_y},
            footprint={"width": placement.footprint.width,
                       "height": placement.footprint.height}))
    # The individual planning layouts start at (0, 0); downstream fluid
    # ports and poles MUST see the same global coordinates as the entities.
    shifted = replace(layout, placements=tuple(
        replace(placement,
                entity_number=first_entity_number + index,
                position={
                    "x": placement.position["x"] + origin_x,
                    "y": placement.position["y"] + origin_y,
                })
        for index, placement in enumerate(layout.placements)
    ))
    return placements, shifted


def build_factory_blueprint(
    plan: FactoryPlan,
    *,
    infrastructure: Sequence[Mapping[str, Any]],
    available_items: set[str],
    columns: int = 4,
    stage_gap: int = 12,
    first_entity_number: int = 1,
    circuit_links: Sequence[Mapping[str, Any]] = (),
    space_delivery: Mapping[str, Any] | None = None,
) -> FactoryBuild:
    """Build one connected factory blueprint from a multi-stage plan.

    The builder places every stage, binds an inserter to every observed
    ingredient and product flow, and routes a belt from the stage that
    produces a material to the stage that consumes it.

    A flow whose producer or consumer cannot be determined is **refused**:
    an unconnected material is a dead factory, and a blueprint that hides
    that fact is worse than no blueprint.
    """
    if not isinstance(plan, FactoryPlan):
        raise FactoryBuildError("A factory plan is required")
    if not infrastructure:
        raise FactoryBuildError("The observed catalog has no infrastructure")
    if not available_items:
        raise FactoryBuildError("No observed placing item is available")
    if type(columns) is not int or not 1 <= columns <= 16:
        raise FactoryBuildError("Column count is outside the bounded limits")
    if type(stage_gap) is not int or not 1 <= stage_gap <= 256:
        raise FactoryBuildError("Stage gap is outside the bounded limits")

    belt_rows = _belt_capacity_rows(infrastructure)
    belt = belt_rows[0] if belt_rows else None
    inserter = _observed_prototype(infrastructure, "inserter", available_items)
    pickup_vector, drop_vector = _inserter_vectors(inserter)

    entities: list[dict[str, Any]] = []
    counter = [first_entity_number]
    occupied: set[tuple[int, int]] = set()
    # Tiles that already carry a placed entity. ``occupied`` also holds the
    # tiles that were *reserved* for an inserter before it was placed.
    placed_tiles: set[tuple[int, int]] = set()
    stage_records: list[dict[str, Any]] = []
    placements_by_stage: dict[str, list[MachinePlacement]] = {}
    layouts_by_stage: dict[str, SpatialLayout] = {}

    # --- Place the stages -------------------------------------------------
    origin_y = 0
    for stage in plan.stages:
        placements, layout = _place_stage(
            stage, 0, origin_y, columns, 1, counter[0])
        counter[0] += len(placements)
        for placement in placements:
            tiles = placement.occupied_tiles
            if occupied.intersection(tiles):
                raise FactoryBuildError(
                    f"Stage {stage.stage_id!r} overlaps another stage")
            occupied.update(tiles)
            placed_tiles.update(tiles)
            entities.append({
                "entity_number": placement.entity_number,
                "name": placement.name,
                "position": {
                    "x": placement.position["x"] + placement.footprint["width"] / 2,
                    "y": placement.position["y"] + placement.footprint["height"] / 2,
                },
                "recipe": placement.recipe,
                "direction": placement.direction,
            })
        placements_by_stage[stage.stage_id] = placements
        layouts_by_stage[stage.stage_id] = layout
        stage_records.append({
            "stage_id": stage.stage_id,
            "recipe": stage.recipe_name,
            "machine": stage.machine_name,
            "machine_count": stage.machine_count,
            "crafts_per_minute": round(stage.crafts_per_minute, 6),
            "first_entity_number": placements[0].entity_number,
            "inputs": [
                {"material": flow.material,
                 "per_minute": round(flow.per_minute, 6)}
                for flow in stage.ingredients],
            "outputs": [
                {"material": flow.material,
                 "per_minute": round(flow.per_minute, 6)}
                for flow in stage.products],
        })
        # The next stage starts below this one, clear of its footprint.
        extent = max((p.position["y"] + p.footprint["height"])
                      for p in placements)
        origin_y = extent + stage_gap

    # --- Work out which stage produces and consumes which material -------
    producers: dict[str, list[tuple[str, FactoryStage, float]]] = {}
    consumers: dict[str, list[tuple[str, FactoryStage, float]]] = {}
    for stage in plan.stages:
        for flow in stage.products:
            producers.setdefault(flow.material, []).append(
                (stage.stage_id, stage, flow.per_minute))
        for flow in stage.ingredients:
            consumers.setdefault(flow.material, []).append(
                (stage.stage_id, stage, flow.per_minute))

    connections: list[dict[str, Any]] = []
    unresolved: list[dict[str, Any]] = []

    def _machine_edge(
        stage: FactoryStage, wanted: tuple[float, float],
    ) -> tuple[tuple[int, int], MachinePlacement] | None:
        """Return a machine edge tile an inserter vector can reach.

        The inserter's own position plus ``wanted`` must resolve onto a tile
        that orthogonally touches the machine's footprint. That is the rule
        the game uses to bind an inserter to a machine.

        The inserter tile is **reserved** so that two different flows never
        try to use the same tile.
        """
        for placement in placements_by_stage[stage.stage_id]:
            for _, edge in sorted(_touching_tiles(placement).items()):
                # The inserter sits one step back from the edge tile.
                inserter_x = edge[0] - int(wanted[0])
                inserter_y = edge[1] - int(wanted[1])
                if _tile_of(wanted, (inserter_x + .5, inserter_y + .5)) != edge:
                    continue
                if (inserter_x, inserter_y) in occupied:
                    continue
                occupied.add((inserter_x, inserter_y))
                return edge, placement
        return None

    def _machine_port(
        stage: FactoryStage, role: str,
    ) -> tuple[tuple[tuple[int, int], tuple[int, int]], MachinePlacement] | None:
        """Return the edge tile and the inserter tile for one flow role.

        For an ingredient the inserter **drops** into the machine, so the
        belt hands the item to the inserter's pickup side. For a product the
        inserter **picks up** from the machine.
        """
        wanted = drop_vector if role == "ingredient" else pickup_vector
        edge = _machine_edge(stage, wanted)
        if edge is None:
            return None
        edge_tile, placement = edge
        inserter_tile = (edge_tile[0] - int(wanted[0]),
                         edge_tile[1] - int(wanted[1]))
        return (edge_tile, inserter_tile), placement

    def _machine_ports(
        stage: FactoryStage, role: str, count: int,
    ) -> list[tuple[tuple[tuple[int, int], tuple[int, int]], MachinePlacement]]:
        """Reserve independent valid machine attachments for parallel lanes."""
        ports: list[tuple[tuple[tuple[int, int], tuple[int, int]], MachinePlacement]] = []
        for _ in range(max(1, count)):
            port = _machine_port(stage, role)
            if port is None:
                break
            ports.append(port)
        return ports

    # --- Bind every material rate to independent machine attachment lanes ----
    # Split high-rate flows *before* routing. Each lane receives its own
    # observed machine-port inserters and belt. A splitter alone cannot
    # multiply supply from one inserter or one input belt.
    if belt is None:
        raise FactoryBuildError("No observed transport belt is available")
    belt_rate = _belt_items_per_second(belt)
    def flow_lanes(per_minute: float) -> tuple[int, float]:
        rate = float(per_minute)
        if not math.isfinite(rate) or rate <= 0:
            raise FactoryBuildError("Material throughput must be finite and positive")
        count = max(1, math.ceil(rate / (belt_rate*60.0) - 1e-10))
        if count > 16:
            raise FactoryBuildError("Physical flow needs more than 16 machine lanes")
        return count, rate / count

    for stage in plan.stages:
        for flow in stage.ingredients:
            count, lane_rate = flow_lanes(flow.per_minute)
            targets = _machine_ports(stage, "ingredient", count)
            if len(targets) != count:
                unresolved.append({
                    "stage": stage.stage_id, "material": flow.material,
                    "role": "ingredient",
                    "reason": f"need {count} independent target inserter ports; "
                              f"only {len(targets)} unobstructed",
                })
                continue
            source = producers.get(flow.material)
            if not source:
                for (target_edge, inserter_tile), target_machine in targets:
                    connections.append({
                        "material": flow.material,
                        "role": "external_supply",
                        "from_stage": "external",
                        "to_stage": stage.stage_id,
                        "per_minute": round(lane_rate, 6),
                        "inserter_tile": inserter_tile,
                        "target_edge": target_edge,
                        "target_machine": target_machine.entity_number,
                        "external": True,
                    })
                continue
            producer_id, producer_stage, _ = source[0]
            sources = _machine_ports(producer_stage, "product", count)
            if len(sources) != count:
                unresolved.append({
                    "stage": producer_id, "material": flow.material,
                    "role": "product",
                    "reason": f"need {count} independent source inserter ports; "
                              f"only {len(sources)} unobstructed",
                })
                continue
            for source_port, target_port in zip(sources, targets):
                (source_edge, source_inserter), source_machine = source_port
                (target_edge, target_inserter), target_machine = target_port
                connections.append({
                    "material": flow.material,
                    "role": "ingredient",
                    "from_stage": producer_id,
                    "to_stage": stage.stage_id,
                    "per_minute": round(lane_rate, 6),
                    "source_edge": source_edge,
                    "source_inserter": source_inserter,
                    "target_edge": target_edge,
                    "target_inserter": target_inserter,
                    "source_machine": source_machine.entity_number,
                    "target_machine": target_machine.entity_number,
                    "external": False,
                })

    # All products consumed downstream already have their own routed lanes.
    # External products still need independent outgoing machine attachments.
    for stage in plan.stages:
        for flow in stage.products:
            if consumers.get(flow.material):
                continue
            count, lane_rate = flow_lanes(flow.per_minute)
            sources = _machine_ports(stage, "product", count)
            if len(sources) != count:
                unresolved.append({
                    "stage": stage.stage_id, "material": flow.material,
                    "role": "product",
                    "reason": f"need {count} independent output inserter ports; "
                              f"only {len(sources)} unobstructed",
                })
                continue
            for (source_edge, source_inserter), source_machine in sources:
                connections.append({
                    "material": flow.material,
                    "role": "external_output",
                    "from_stage": stage.stage_id,
                    "to_stage": "external",
                    "per_minute": round(lane_rate, 6),
                    "source_edge": source_edge,
                    "source_inserter": source_inserter,
                    "target_machine": None,
                    "source_machine": source_machine.entity_number,
                    "external": True,
                })

    if unresolved:
        details = "; ".join(
            f"{row['stage']} {row['material']} ({row['role']}): "
            f"{row['reason']}" for row in unresolved[:12])
        raise FactoryBuildError(
            f"{len(unresolved)} observed flow(s) have no physical "
            f"destination: {details}")

    # --- Place the belts that carry each material -------------------------
    belt_entities: list[dict[str, Any]] = []
    belt_routes: list[dict[str, Any]] = []
    inserter_entities: list[dict[str, Any]] = []
    if belt is None:
        raise FactoryBuildError("No observed transport belt is available")

    def _place_inserter(tile: tuple[int, int]) -> None:
        """Place one observed inserter.

        The tile was already reserved when the machine port was chosen, so
        it only has to be checked against the tiles that are still free.
        """
        if tile in placed_tiles:
            raise FactoryBuildError(
                f"Two inserters would share the tile {tile}")
        placed_tiles.add(tile)
        inserter_entities.append({
            "entity_number": counter[0],
            "name": str(inserter["name"]),
            "position": {"x": tile[0] + .5, "y": tile[1] + .5},
            "direction": 0,
        })
        counter[0] += 1

    def _place_belt(tiles: Sequence[tuple[int, int]], material: str) -> None:
        """Place one observed belt run along a tile path."""
        for offset, (x, y) in enumerate(tiles):
            if (x, y) in placed_tiles:
                raise FactoryBuildError(
                    f"Material {material} route overlaps another entity at "
                    f"{(x, y)}")
            placed_tiles.add((x, y))
            occupied.add((x, y))
            entity: dict[str, Any] = {
                "entity_number": counter[0],
                "name": str(belt["name"]),
                "position": {"x": x + .5, "y": y + .5},
            }
            counter[0] += 1
            if offset + 1 < len(tiles):
                delta = (tiles[offset + 1][0] - x, tiles[offset + 1][1] - y)
            else:
                previous = tiles[offset - 1]
                delta = (x - previous[0], y - previous[1])
            direction = {(0, -1): 0, (1, 0): 4, (0, 1): 8, (-1, 0): 12}.get(delta)
            if direction is None:
                raise FactoryBuildError(
                    f"Material {material} needs a non-cardinal belt direction")
            entity["direction"] = direction
            belt_entities.append(entity)

    # Each connection now owns an independent source/target machine port.
    for connection in connections:
        material = str(connection["material"])
        role = str(connection["role"])
        if role == "external_supply":
            # A raw material enters the factory. The inserter stands on the
            # machine's edge side and picks the item up from the belt tile
            # in front of it; the belt runs from a free tile outside the
            # factory into that pickup tile.
            inserter_tile = tuple(connection["inserter_tile"])
            pickup_tile = _tile_of(
                pickup_vector,
                (inserter_tile[0] + .5, inserter_tile[1] + .5))
            if pickup_tile is None:
                raise FactoryBuildError(
                    f"External supply of {material} has no tile-aligned belt "
                    f"attachment")
            # Enter along the observed inserter pickup axis. A fixed
            # eastbound entrance collides when several adjacent machines
            # require independent incoming belt lanes.
            edge = _free_edge_tile(pickup_tile, pickup_vector, occupied)
            if edge is None:
                raise FactoryBuildError(
                    f"External supply of {material} has no free belt entry")
            _place_inserter(inserter_tile)
            try:
                tiles = route_tiles(edge, pickup_tile, occupied)
            except PathUnavailable as error:
                raise FactoryBuildError(
                    f"External supply of {material} has no collision-free "
                    f"belt route: {error}") from error
            if len(tiles) > MAX_ROUTE_TILES:
                raise FactoryBuildError(
                    f"External supply of {material} needs a belt route longer "
                    f"than the bounded limit")
            _place_belt(tiles, material)
            belt_routes.append({
                "material": material,
                "role": role,
                "from_stage": "external",
                "to_stage": connection["to_stage"],
                "per_minute": connection["per_minute"],
                "tiles": len(tiles),
                "external": True,
            })
            continue
        if role == "external_output":
            # The finished product leaves the factory. The inserter takes it
            # out of the machine and drops it on a belt that runs to a free
            # output tile. The belt therefore attaches on the inserter's
            # **drop** side, opposite the machine.
            source_inserter = tuple(connection["source_inserter"])
            source_belt = _tile_of(
                drop_vector,
                (source_inserter[0] + .5, source_inserter[1] + .5))
            if source_belt is None:
                raise FactoryBuildError(
                    f"External output of {material} has no tile-aligned belt "
                    f"attachment")
            _place_inserter(source_inserter)
            edge = _free_output_tile(source_belt, occupied)
            if edge is None:
                raise FactoryBuildError(
                    f"External output of {material} has no free belt exit")
            try:
                tiles = route_tiles(source_belt, edge, occupied)
            except PathUnavailable as error:
                raise FactoryBuildError(
                    f"External output of {material} has no collision-free "
                    f"belt route: {error}") from error
            if len(tiles) > MAX_ROUTE_TILES:
                raise FactoryBuildError(
                    f"External output of {material} needs a belt route longer "
                    f"than the bounded limit")
            _place_belt(tiles, material)
            belt_routes.append({
                "material": material,
                "role": role,
                "from_stage": connection["from_stage"],
                "to_stage": "external",
                "per_minute": connection["per_minute"],
                "tiles": len(tiles),
                "external": True,
                "storage_endpoint": {
                    "x": tiles[-1][0] + .5, "y": tiles[-1][1] + .5,
                },
                "storage_direction": {
                    (0, -1): 0, (1, 0): 4,
                    (0, 1): 8, (-1, 0): 12,
                }[(tiles[-1][0]-tiles[-2][0],
                   tiles[-1][1]-tiles[-2][1])],
            })
            continue
        source_inserter = tuple(connection["source_inserter"])
        target_inserter = tuple(connection["target_inserter"])
        source_belt = _tile_of(
            drop_vector, (source_inserter[0] + .5, source_inserter[1] + .5))
        target_belt = _tile_of(
            pickup_vector, (target_inserter[0] + .5, target_inserter[1] + .5))
        if source_belt is None or target_belt is None:
            raise FactoryBuildError(
                f"Material {material} has no tile-aligned belt attachment")
        required_rate = float(connection["per_minute"]) / 60.0
        lane_count = max(1, math.ceil(
            required_rate / (_belt_items_per_second(belt) + 1e-12) - 1e-12))
        if lane_count > 1:
            continue
        _place_inserter(source_inserter)
        _place_inserter(target_inserter)
        try:
            tiles = route_tiles(source_belt, target_belt, occupied)
        except PathUnavailable as error:
            raise FactoryBuildError(
                f"Material {material} has no collision-free belt route: "
                f"{error}") from error
        if len(tiles) > MAX_ROUTE_TILES:
            raise FactoryBuildError(
                f"Material {material} needs a belt route longer than the "
                f"bounded limit")
        _place_belt(tiles, material)
        belt_routes.append({
            "material": material,
            "role": role,
            "from_stage": connection["from_stage"],
            "to_stage": connection["to_stage"],
            "per_minute": connection["per_minute"],
            "tiles": len(tiles),
            "external": False,
        })
    physical_transport: list[dict[str, Any]] = []
    connections_by_material: dict[str, list[dict[str, Any]]] = {}
    for connection in connections:
        if str(connection["material"]).startswith("item:"):
            connections_by_material.setdefault(
                str(connection["material"]), []).append(connection)
    for material, material_connections in sorted(connections_by_material.items()):
        rate = max(float(connection["per_minute"]) for connection in material_connections) / 60.0
        lane_count = max(1, math.ceil(
            rate / (_belt_items_per_second(belt) + 1e-12) - 1e-12))
        if lane_count == 1:
            continue
        source_stage = next(
            (stage for stage in plan.stages
             if stage.stage_id == material_connections[0]["from_stage"]),
            None)
        target_stages = [
            stage for stage in plan.stages
            if stage.stage_id == material_connections[0]["to_stage"]
        ]
        if source_stage is None or not target_stages:
            raise FactoryBuildError(
                f"Material {material} has no source or destination stage")
        source_ports = _machine_ports(source_stage, "product", lane_count)
        target_ports = _machine_ports(target_stages[0], "ingredient", lane_count)
        if len(source_ports) < lane_count or len(target_ports) < lane_count:
            raise FactoryBuildError(
                f"Material {material} needs {lane_count} independent source "
                f"and destination inserter attachments, but only "
                f"{len(source_ports)}/{len(target_ports)} are available")
        try:
            parallel = build_parallel_transport(
                source=(int(source_ports[0][0][1][0]),
                        int(source_ports[0][0][1][1])),
                targets=[(int(port[0][1][0]), int(port[0][1][1]))
                         for port in target_ports],
                lane_count=lane_count,
                infrastructure=infrastructure,
                available_items=available_items,
                occupied=placed_tiles,
                first_entity_number=counter[0])
        except ValueError as error:
            raise FactoryBuildError(
                f"Material {material} cannot satisfy the requested physical "
                f"transport rate: {error}") from error
        entities.extend(parallel["entities"])
        counter[0] += len(parallel["entities"])
        for source_port in source_ports:
            _place_inserter(source_port[0][1])
        for target_port in target_ports:
            _place_inserter(target_port[0][1])
        physical_transport.append(parallel)
    entities.extend(belt_entities)
    entities.extend(inserter_entities)

    # --- Give every surplus item output a physical storage destination ----
    storage_report: dict[str, Any] = {"status": "not_applicable"}
    surplus_endpoints = [
        {"kind": "output", "material": route["material"],
         "position": route["storage_endpoint"],
         "direction": route["storage_direction"]}
        for route in belt_routes
        if route["role"] == "external_output"
        and str(route["material"]).startswith("item:")
    ]
    if surplus_endpoints:
        try:
            stored = route_output_storage(
                surplus_endpoints, placed_tiles, infrastructure,
                available_items, first_entity_number=counter[0])
            entities.extend(stored["entities"])
            counter[0] += len(stored["entities"])
            storage_report = {
                "status": stored["status"],
                "stores": list(stored["stores"]),
                "collection": stored["chest_collection"],
                "storage_capacity": stored["storage_capacity"],
                "overflow": stored["overflow"],
                "full_output_blockage": stored["full_output_blockage"],
                "recycling_or_disposal": stored["recycling_or_disposal"],
            }
        except ValueError as error:
            storage_report = {
                "status": "unavailable",
                "reason": str(error),
                "overflow": "unknown",
                "full_output_blockage": "unknown",
            }

    # --- Add observed fluid stubs and connect compatible fluid networks ----
    fluid_report: dict[str, Any] = {"status": "not_applicable"}
    fluid_entities: list[dict[str, Any]] = []
    fluid_endpoints: list[dict[str, Any]] = []
    for stage in plan.stages:
        try:
            routed = route_fluid_ports(
                layouts_by_stage[stage.stage_id], stage.recipe, stage.machine,
                infrastructure, available_items,
                first_entity_number=counter[0] + len(fluid_entities),
                occupied_entities=entities[sum(len(p.placements) for p in layouts_by_stage.values()):])
        except FluidRoutingUnavailable as error:
            fluid_report = {"status": "unavailable", "reason": str(error)}
            continue
        fluid_entities.extend(routed["entities"])
        fluid_endpoints.extend(routed["external_endpoints"])
        fluid_report = {
            "status": routed["status"],
            "stubs": len(routed["entities"]),
            "ports": len(routed["external_endpoints"]),
            "fluid_flow": "not_verified",
            "network_capacity": "not_observed",
        }
    if fluid_endpoints:
        pipe_name = str(fluid_entities[0]["name"])
        infrastructure_names = {
            str(row["name"]): row for row in infrastructure
            if isinstance(row, Mapping) and isinstance(row.get("name"), str)
        }
        underground_pipe_name = next(
            (name for name, row in infrastructure_names.items()
             if row.get("type") == "pipe-to-ground"
             and row.get("placed_by") in available_items), None)
        pump_name = next(
            (name for name, row in infrastructure_names.items()
             if row.get("type") == "pump"
             and row.get("placed_by") in available_items), None)
        storage_name = next(
            (name for name, row in infrastructure_names.items()
             if row.get("type") in ("storage-tank", "fluid-storage")
             and row.get("placed_by") in available_items), None)
        try:
            joined = join_fluid_stubs(
                fluid_endpoints, placed_tiles, pipe_name=pipe_name,
                underground_pipe_name=underground_pipe_name,
                pump_name=pump_name,
                pump_prototype=infrastructure_names.get(pump_name)
                if pump_name else None,
                storage_name=storage_name,
                storage_prototype=infrastructure_names.get(storage_name)
                if storage_name else None,
                first_entity_number=counter[0] + len(fluid_entities))
            fluid_entities.extend(joined["entities"])
            fluid_report["network_preflight"] = {
                key: value for key, value in joined.items() if key != "entities"
            }
        except PathUnavailable as error:
            fluid_report["network_preflight"] = {
                "status": "unverified", "reason": str(error)}
    entities.extend(fluid_entities)
    counter[0] += len(fluid_entities)

    # --- Add observed electric-pole coverage -------------------------------
    power_report: dict[str, Any] = {"status": "not_applicable"}
    power_entities: list[dict[str, Any]] = []
    generator_rows = [
        row for row in infrastructure
        if isinstance(row, Mapping)
        and row.get("type") in ("generator", "burner-generator")
        and isinstance(row.get("name"), str)
        and row.get("placed_by") in available_items
        and type(row.get("max_energy_production_watts")) in (int, float)
        and not isinstance(row.get("max_energy_production_watts"), bool)
    ]
    generation_capacity = sum(
        float(row["max_energy_production_watts"]) for row in generator_rows)
    for stage in plan.stages:
        try:
            poles = route_power_poles(
                layouts_by_stage[stage.stage_id], entities,
                infrastructure, available_items,
                first_entity_number=counter[0] + len(power_entities))
        except PowerRoutingUnavailable as error:
            power_report = {"status": "unavailable", "reason": str(error)}
            continue
        power_entities.extend(poles["entities"])
        power_report = {
            "status": poles["status"],
            "poles": poles["poles"],
            "machine_coverage": poles["machine_coverage"],
            "supply_reach": poles["supply_reach"],
            "max_wire_distance": poles["max_wire_distance"],
            "estimated_demand_watts": plan.power_watts,
            "generation_capacity_watts": (
                generation_capacity if generator_rows else "unknown"),
            "generator_candidates": [
                {"name": row["name"],
                 "max_energy_production_watts":
                     row["max_energy_production_watts"]}
                for row in generator_rows
            ],
            "insufficient_power": (
                "unknown" if not generator_rows
                else generation_capacity + 1e-9 < float(plan.power_watts)),
            "energized": "not_verified",
        }
    entities.extend(power_entities)
    counter[0] += len(power_entities)
    if power_entities:
        try:
            obstacles = set(placed_tiles)
            observed_sizes = _prototype_map(plan, infrastructure)
            for item in entities:
                proto = observed_sizes.get(str(item.get("name")), {})
                size = proto.get("size") if isinstance(proto, Mapping) else None
                w = int(size.get("width", 1)) if isinstance(size, Mapping) else 1
                h = int(size.get("height", 1)) if isinstance(size, Mapping) else 1
                pos = item["position"]
                left = math.floor(float(pos["x"]) - w/2 + 1e-6)
                top = math.floor(float(pos["y"]) - h/2 + 1e-6)
                obstacles.update((left+x, top+y)
                                 for x in range(w) for y in range(h))
            bridged = bridge_pole_clusters(
                power_entities, infrastructure, available_items,
                obstacles, first_entity_number=counter[0])
            power_entities.extend(bridged["entities"])
            entities.extend(bridged["entities"])
            counter[0] += len(bridged["entities"])
            power_report["bridge_preflight"] = {
                k: v for k, v in bridged.items() if k != "entities"}
            power_report["wires"] = bridged["wires"]
        except PoleBridgeUnavailable as error:
            power_report["bridge_preflight"] = {
                "status": "unverified", "reason": str(error)}
        try:
            generated = build_generator_network(
                layouts_by_stage[plan.stages[0].stage_id], power_entities,
                infrastructure, available_items,
                demand_watts=plan.power_watts,
                first_entity_number=counter[0],
                occupied_entities=entities)
            entities.extend(generated["entities"])
            counter[0] += len(generated["entities"])
            power_report.update(generated)
        except PowerRoutingUnavailable as error:
            power_report["generator_status"] = "unavailable"
            power_report["generator_reason"] = str(error)
            power_report["insufficient_power"] = "unknown"

    if len(entities) > MAX_FACTORY_ENTITIES:
        raise FactoryBuildError("The factory exceeds the entity budget")

    document = {"blueprint": {
        "version": _version_code(plan.game_version),
        "label": f"{plan.target} factory"[:100],
        "description": (
            "AutoEngineer multi-stage factory. Machines, inserters and belts "
            "derived from the observed catalog and the Phase C solver. "
            "Item port binding uses the game's inserter adjacency rule, "
            "which is NOT live verified."),
        "entities": entities,
    }}

    # Factorio 2.x copper connections are blueprint-root wire tuples.
    if power_entities and power_report.get("wires"):
        document["blueprint"]["wires"] = power_report["wires"]

    prototype_map = _prototype_map(plan, infrastructure)
    try:
        circuit_report = emit_circuit_links(
            entities, prototype_map, circuit_links)
    except CircuitRoutingUnavailable as error:
        raise FactoryBuildError(
            "Circuit connectivity cannot be proven: " + str(error)) from error
    if circuit_report["wires"]:
        document["blueprint"].setdefault("wires", []).extend(
            circuit_report["wires"])
    geometry = validate_blueprint_geometry(document, prototype_map)
    if geometry["status"] != "geometry_validated":
        raise FactoryBuildError(
            "The factory blueprint failed the geometry preflight: "
            + "; ".join(geometry["errors"] + geometry.get("unverified", [])))

    encoded = encode_document(document)
    if decode(encoded) != document:
        raise FactoryBuildError("The factory document did not round trip")

    throughput = _throughput_preflight(belt_routes, belt_rows, available_items)
    lane_selection = select_belt_lane_count(
        [{"material": lane["material"],
          "items_per_second": lane["required_per_second"]}
         for lane in throughput.get("lanes", ())], belt_rows)
    throughput["lane_selection"] = lane_selection
    transport = transport_configuration(
        [{"material": lane["material"],
          "items_per_second": lane["required_per_second"]}
         for lane in throughput.get("lanes", ())], belt_rows)
    throughput["transport_configuration"] = transport
    throughput["physical_parallel_transport"] = physical_transport
    emitted_lane_counts = {
        str(route["source"]): len(route["lanes"])
        for route in physical_transport
    }
    throughput["physical_lane_counts"] = emitted_lane_counts
    if transport["blocked"] and not physical_transport:
        details = "; ".join(
            f"{row['material']} needs {row['required_belts']} belts"
            for row in transport["blocked"][:12])
        raise FactoryBuildError(
            "The requested material rate exceeds the implemented single-lane "
            f"transport configuration: {details}")
    warnings = [
        "Every machine, inserter and belt comes from the observed catalog.",
        "Item ports are bound by the game's inserter adjacency rule.",
        "The adjacency rule is NOT live verified in Factorio yet.",
        "Fluid flow, pipe throughput and energized power are NOT verified.",
        "Splitter and underground-belt topology is emitted when observed "
        "prototypes permit it, but physical throughput is NOT live verified.",
        "Grid routing avoids occupied tiles; crossings requiring verified "
        "underground/subsurface substitution may still be refused.",
    ]
    space_report: dict[str, Any] = {"status": "not_requested"}
    if space_delivery is not None:
        if not isinstance(space_delivery, Mapping):
            raise FactoryBuildError("Structured Space Age cargo request required")
        cargo = space_delivery.get("cargo")
        capabilities = space_delivery.get("capabilities")
        observed_outputs = {flow.name for stage in plan.stages
                            for flow in stage.products if flow.kind == "item"}
        if (not isinstance(cargo, (list, tuple))
                or any(not isinstance(row, Mapping)
                       or row.get("name") not in observed_outputs for row in cargo)):
            raise FactoryBuildError(
                "Space cargo must come from observed factory item products")
        if not isinstance(capabilities, Mapping):
            raise FactoryBuildError("Observed Space Age capabilities required")
        try:
            space_report = plan_mixed_rocket_cargo(cargo, capabilities)
        except SpaceLogisticsUnavailable as error:
            raise FactoryBuildError("Space cargo unsupported: " + str(error)) from error
        warnings.append(
            "Space cargo weight is calculated; silo, platform requests, "
            "launch and actual delivery are NOT generated or verified.")
    warnings.extend(plan.warnings)
    return FactoryBuild(
        document=document, exchange=encoded, plan=plan,
        stages=tuple(stage_records), connections=tuple(connections),
        warnings=tuple(warnings), geometry=geometry,
        throughput=throughput, power=power_report, fluid=fluid_report,
        storage=storage_report, circuit=circuit_report,
        space_logistics=space_report,
        status="draft_multi_stage_geometry_validated")


def _throughput_preflight(
    belt_routes: Sequence[Mapping[str, Any]],
    belt_rows: Sequence[Mapping[str, Any]],
    available_items: set[str],
) -> dict[str, Any]:
    """Check every routed material against the observed belt capacity."""
    if not belt_routes:
        return {"status": "no_item_routes", "lanes": []}
    fastest = belt_rows[0]
    lanes = [
        {
            "material": route["material"],
            "items_per_second": float(route["per_minute"]) / 60.0,
            "belts": 1,
            "role": route["role"],
        }
        for route in belt_routes
        if str(route["material"]).startswith("item:")
    ]
    if not lanes:
        return {"status": "no_item_routes", "lanes": []}
    report = check_item_lane_capacity(lanes, fastest)
    report["belt_prototype"] = str(fastest["name"])
    report["inserter_throughput"] = "not_verified"
    report["actual_belt_flow"] = "not_verified"
    report["capacity_feasible"] = bool(report.get("capacity_feasible"))
    return report


def _prototype_map(
    plan: FactoryPlan, infrastructure: Sequence[Mapping[str, Any]],
) -> dict[str, Mapping[str, Any]]:
    """Return the observed prototype rows the geometry preflight needs."""
    mapping: dict[str, Mapping[str, Any]] = {}
    for stage in plan.stages:
        mapping[stage.machine_name] = stage.machine
    for row in infrastructure:
        name = row.get("name")
        if isinstance(name, str):
            mapping.setdefault(name, row)
    return mapping


def _version_code(value: str) -> int:
    """Return the Factorio blueprint version code of a game version."""
    import re
    match = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)(?:\.(\d+))?", value)
    if match is None:
        raise FactoryBuildError("A verified game version is required")
    parts = [int(item) if item is not None else 0 for item in match.groups()]
    if any(not 0 <= item < 65536 for item in parts):
        raise FactoryBuildError("Game version component out of bounds")
    return sum(part << shift for part, shift in
               zip(parts, (48, 32, 16, 0)))

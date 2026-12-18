"""Physical parallel-belt transport topology for observed infrastructure.

The generator consumes a source tile and one or more destination tiles. It
emits an input belt, a correctly oriented observed splitter, separate output
belts and optional destination splitters. Underground belts are emitted as a
matched input/output pair when observed prototype metadata provides the
required type and maximum distance.
"""
from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from typing import Any

from blueprint_grid_router import PathUnavailable, route_tiles

_DIRECTIONS = {(0, -1): 0, (1, 0): 4, (0, 1): 8, (-1, 0): 12}
_MAX_ENTITIES = 4096
_MAX_ROUTE_TILES = 512


class ParallelTransportUnavailable(ValueError):
    """No valid observed parallel-belt topology exists."""


def _size(row: Mapping[str, Any]) -> tuple[int, int]:
    size = row.get("size")
    if (not isinstance(size, Mapping)
            or type(size.get("width")) is not int
            or type(size.get("height")) is not int
            or size["width"] < 1 or size["height"] < 1):
        raise ParallelTransportUnavailable("Observed prototype footprint required")
    return int(size["width"]), int(size["height"])


def _prototype(
    infrastructure: Sequence[Mapping[str, Any]], kind: str,
    available: Collection[str],
) -> Mapping[str, Any]:
    choices = [
        row for row in infrastructure
        if row.get("type") == kind
        and isinstance(row.get("name"), str)
        and row.get("placed_by") in available
    ]
    if kind == "transport-belt":
        choices = [
            row for row in choices
            if type(row.get("belt_speed")) in (int, float)
            and not isinstance(row.get("belt_speed"), bool)
            and 0 < float(row["belt_speed"]) < float("inf")
        ]
        choices.sort(key=lambda row: (-float(row["belt_speed"]), str(row["name"])))
    else:
        choices.sort(key=lambda row: str(row["name"]))
    if not choices:
        raise ParallelTransportUnavailable(
            f"No observed placeable {kind} prototype")
    return choices[0]


def _underground_pair(
    infrastructure: Sequence[Mapping[str, Any]], available: Collection[str],
) -> tuple[Mapping[str, Any], Mapping[str, Any]] | None:
    """Return observed underground input/output prototypes when available."""
    rows = [row for row in infrastructure
            if row.get("type") == "underground-belt"
            and row.get("placed_by") in available
            and isinstance(row.get("name"), str)]
    inputs = [row for row in rows
              if row.get("type_detail") == "input"
              or row.get("underground_type") == "input"]
    outputs = [row for row in rows
               if row.get("type_detail") == "output"
               or row.get("underground_type") == "output"]
    if not inputs or not outputs:
        return None
    # In Factorio both end modes reference the *same* underground prototype;
    # blueprint entities carry "type": "input" or "output".
    pairs = [(a, b) for a in inputs for b in outputs
             if a["name"] == b["name"]
             and type(a.get("max_distance")) is int
             and type(b.get("max_distance")) is int
             and 2 <= a["max_distance"] <= 256
             and a["max_distance"] == b["max_distance"]
             and a.get("size") == {"width": 1, "height": 1}
             and b.get("size") == {"width": 1, "height": 1}]
    pairs.sort(key=lambda pair: (str(pair[0]["name"])))
    return pairs[0] if pairs else None


def _direction(from_tile: tuple[int, int], to_tile: tuple[int, int]) -> int:
    delta = (to_tile[0] - from_tile[0], to_tile[1] - from_tile[1])
    if delta not in _DIRECTIONS:
        raise ParallelTransportUnavailable("Belt route requires a cardinal turn")
    return _DIRECTIONS[delta]


def _entity(
    number: int, name: str, tile: tuple[int, int], direction: int,
    *, width: int = 1, height: int = 1,
) -> dict[str, Any]:
    return {
        "entity_number": number,
        "name": name,
        "position": {"x": tile[0] + width / 2, "y": tile[1] + height / 2},
        "direction": direction,
    }


def _route(
    start: tuple[int, int], goal: tuple[int, int], occupied: set[tuple[int, int]],
) -> tuple[tuple[int, int], ...]:
    try:
        tiles = route_tiles(start, goal, occupied, margin=48)
    except PathUnavailable as error:
        raise ParallelTransportUnavailable(
            f"No collision-free belt route from {start} to {goal}: {error}"
        ) from error
    if len(tiles) > _MAX_ROUTE_TILES:
        raise ParallelTransportUnavailable("Belt route exceeds the bounded limit")
    return tiles


def _footprint(tile: tuple[int, int], width: int, height: int) -> set[tuple[int, int]]:
    return {(tile[0] + x, tile[1] + y)
            for x in range(width) for y in range(height)}


def build_parallel_transport(
    *,
    source: tuple[int, int],
    targets: Sequence[tuple[int, int]],
    lane_count: int,
    infrastructure: Sequence[Mapping[str, Any]],
    available_items: set[str],
    occupied: Collection[tuple[int, int]],
    first_entity_number: int,
) -> dict[str, Any]:
    """Build physical parallel lanes between one source and multiple targets."""
    if type(lane_count) is not int or not 1 <= lane_count <= 16:
        raise ParallelTransportUnavailable("Parallel lane count is outside bounds")
    unique_targets = list(dict.fromkeys(
        (int(target[0]), int(target[1])) for target in targets))
    if not unique_targets:
        raise ParallelTransportUnavailable("At least one transport target is required")
    if len(unique_targets) > 8:
        raise ParallelTransportUnavailable("Too many transport targets")
    belt = _prototype(infrastructure, "transport-belt", available_items)
    splitter = _prototype(infrastructure, "splitter", available_items)
    splitter_width, splitter_height = _size(splitter)
    if (splitter_width, splitter_height) not in ((2, 1), (1, 2)):
        raise ParallelTransportUnavailable("Two-tile observed splitter required")
    if lane_count != len(unique_targets) or lane_count > 2:
        raise ParallelTransportUnavailable(
            "Each parallel belt requires a distinct destination; "
            "a single belt cannot accept multiple full-capacity lanes")
    if type(first_entity_number) is not int or first_entity_number < 1:
        raise ParallelTransportUnavailable("Positive first entity number required")
    source = (int(source[0]), int(source[1]))
    used = set(occupied)
    entities: list[dict[str, Any]] = []
    lanes: list[dict[str, Any]] = []

    def add(name: str, tile: tuple[int, int], direction: int,
            width: int = 1, height: int = 1) -> None:
        footprint = _footprint(tile, width, height)
        if footprint & used:
            raise ParallelTransportUnavailable(
                f"Parallel transport overlaps occupied tile {tile}")
        used.update(footprint)
        entities.append(_entity(
            first_entity_number + len(entities), name, tile, direction,
            width=width, height=height))
        if len(entities) > _MAX_ENTITIES:
            raise ParallelTransportUnavailable("Parallel transport entity budget exceeded")

    # Factorio's east-facing splitter spans two rows. Its two outputs are
    # adjacent tiles east of the splitter footprint, not the same endpoint.
    input_tile = (source[0] - 1, source[1])
    add(str(belt["name"]), input_tile, 4)
    add(str(splitter["name"]), source, 4, width=1, height=2)

    underground_pair = _underground_pair(infrastructure, available_items)
    underground_count = 0
    for index, target in enumerate(unique_targets):
        output_tile = (source[0] + 1, source[1] + index)
        tiles = _route(output_tile, target, used)
        if len(tiles) < 2:
            raise ParallelTransportUnavailable("Belt lane is too short")
        substitution: tuple[int, int] | None = None
        if underground_pair is not None and len(tiles) >= 6:
            distance = int(underground_pair[0]["max_distance"])
            # The first/last surface belts remain machine/splitter attachments.
            # Replace a straight internal span, never overlay surface belts.
            for left in range(1, len(tiles) - 3):
                for right in range(min(len(tiles) - 2, left + distance),
                                   left + 1, -1):
                    if right - left < 3:
                        continue
                    step = (tiles[left+1][0]-tiles[left][0],
                            tiles[left+1][1]-tiles[left][1])
                    if step not in _DIRECTIONS:
                        continue
                    if all((tiles[j+1][0]-tiles[j][0],
                            tiles[j+1][1]-tiles[j][1]) == step
                           for j in range(left, right)):
                        substitution = (left, right)
                        break
                if substitution is not None:
                    break
        for offset, tile in enumerate(tiles):
            if substitution is not None and substitution[0] < offset < substitution[1]:
                continue
            next_tile = tiles[offset + 1] if offset + 1 < len(tiles) else tile
            previous = tiles[offset - 1] if offset > 0 else tile
            direction = (_direction(tile, next_tile)
                         if offset + 1 < len(tiles)
                         else _direction(previous, tile))
            if substitution is not None and offset in substitution:
                if underground_pair is None:
                    raise ParallelTransportUnavailable(
                        "Underground substitution lacks observed prototypes")
                add(str(underground_pair[0]["name"]), tile, direction)
                entities[-1]["type"] = (
                    "input" if offset == substitution[0] else "output")
                underground_count += 1
            else:
                add(str(belt["name"]), tile, direction)
        lanes.append({"target": list(target), "tiles": len(tiles),
                      "underground_pair": substitution is not None})
    lane_count = len(unique_targets)

    return {
        "status": "physical_parallel_belt_lanes",
        "entities": entities,
        "lanes": lanes,
        "source": list(source),
        "targets": [list(target) for target in unique_targets],
        "splitter_count": 1,
        "underground_belt_count": underground_count,
        "underground_belt_available": (
            str(underground_pair[0]["name"]) if underground_pair else None),
        "belt_prototype": str(belt["name"]),
        "belt_speed": float(belt["belt_speed"]),
        "capacity_claim": "distribution_only_requires_independent_source_capacity",
        "actual_game_throughput": "not_verified",
    }

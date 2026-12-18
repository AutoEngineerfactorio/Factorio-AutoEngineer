"""Factorio 2.1 blueprint circuit wiring from explicitly observed connectors.

No circuit port, wire reach, recipe control behavior, or combinator ID is
inferred. This constructs root-blueprint links; it does not prove actual
signal behavior or clock/feedback stability in a running game.
"""
from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from typing import Any


class CircuitRoutingUnavailable(ValueError):
    """The requested circuit connection is not supported by observations."""


def emit_circuit_links(
    entities: Sequence[Mapping[str, Any]],
    prototypes: Mapping[str, Mapping[str, Any]],
    links: Sequence[Mapping[str, Any]],
) -> dict[str, Any]:
    """Build [entity, connector, entity, connector] from observed port roles.

    Each link names source_entity, target_entity, wire (red/green),
    source_connector and target_connector. Each entity prototype must have
    circuit_connectors mapping roles to per-color integer connector IDs,
    plus circuit_wire_max_distance. Missing observations fail closed.
    """
    if not isinstance(links, (list, tuple)) or len(links) > 2048:
        raise CircuitRoutingUnavailable("Bounded circuit link list required")
    by_id: dict[int, Mapping[str, Any]] = {}
    for entity in entities:
        number = entity.get("entity_number")
        if type(number) is not int or number <= 0 or number in by_id:
            raise CircuitRoutingUnavailable("Unique positive entity numbers required")
        by_id[number] = entity
    wires: list[list[int]] = []
    seen: set[tuple[int, int, int, int]] = set()
    for link in links:
        if not isinstance(link, Mapping):
            raise CircuitRoutingUnavailable("Circuit link must be structured")
        a, b = link.get("source_entity"), link.get("target_entity")
        color = link.get("wire")
        if (type(a) is not int or type(b) is not int or a == b
                or a not in by_id or b not in by_id
                or color not in ("red", "green")):
            raise CircuitRoutingUnavailable("Unknown entity or invalid circuit color")
        ids = []
        for number, role in ((a, link.get("source_connector")),
                             (b, link.get("target_connector"))):
            entity = by_id[number]
            prototype = prototypes.get(entity.get("name", ""))
            if not isinstance(prototype, Mapping):
                raise CircuitRoutingUnavailable("Observed circuit prototype required")
            connectors = prototype.get("circuit_connectors")
            if not isinstance(connectors, Mapping) or not isinstance(role, str):
                raise CircuitRoutingUnavailable("Observed connector role required")
            available = connectors.get(role)
            pin = available.get(color) if isinstance(available, Mapping) else None
            reach = prototype.get("circuit_wire_max_distance")
            if (not isinstance(pin, int) or isinstance(pin, bool)
                    or not 1 <= pin <= 64
                    or not isinstance(reach, (int, float)) or isinstance(reach, bool)
                    or not math.isfinite(reach) or reach <= 0):
                raise CircuitRoutingUnavailable("Observed circuit pin/reach unavailable")
            pos = entity.get("position")
            if (not isinstance(pos, Mapping)
                    or not all(isinstance(value, (int, float))
                               and not isinstance(value, bool)
                               and math.isfinite(value)
                               for value in (pos.get("x"), pos.get("y")))):
                raise CircuitRoutingUnavailable("Finite entity position required")
            ids.append((pin, float(reach), float(pos["x"]), float(pos["y"])))
        if math.hypot(ids[0][2]-ids[1][2], ids[0][3]-ids[1][3]) > min(
                ids[0][1], ids[1][1]) + 1e-9:
            raise CircuitRoutingUnavailable("Circuit wire beyond observed reach")
        row = (a, ids[0][0], b, ids[1][0])
        reversed_row = (b, ids[1][0], a, ids[0][0])
        if row in seen or reversed_row in seen:
            raise CircuitRoutingUnavailable("Duplicate circuit wire")
        seen.add(row)
        wires.append(list(row))
    return {
        "status": "observed_connector_wire_geometry" if links else "not_requested",
        "wires": wires,
        "wire_count": len(wires),
        "signals": "not_verified",
        "circuit_program": "not_verified",
        "game_buildability": "not_verified",
    }

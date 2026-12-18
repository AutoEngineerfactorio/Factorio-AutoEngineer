"""Compose two observed, item-only blueprint drafts with a continuous belt seam.

Does not infer inventory throughput, inserter rates or live buildability.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from blueprint_buildability import validate_blueprint_geometry
from blueprint_design_engine import generate_draft
from blueprint_document import decode
from blueprint_encoder import encode_document
from blueprint_route_emitter import emit_routes


def connect_two_stages(
    upstream: Mapping[str, Any],
    downstream: Mapping[str, Any],
    infrastructure: Sequence[Mapping[str, Any]],
    available_items: frozenset[str],
) -> dict[str, Any]:
    """Connect a single output to a matching input with eastbound belts.

    Fail closed on multiple lanes, unknown infrastructure or geometry.
    """
    if (not isinstance(upstream.get("source_fingerprint"), str)
            or upstream["source_fingerprint"] != downstream.get("source_fingerprint")):
        raise ValueError("Stages must share the same observed catalog fingerprint")
    if not infrastructure or not available_items:
        raise ValueError("Observed, placeable transport infrastructure required")
    stages = [
        generate_draft(plan, infrastructure=tuple(infrastructure),
                       available_items=available_items, columns=1)
        for plan in (upstream, downstream)
    ]
    ends = []
    for stage, kind in zip(stages, ("output", "input")):
        route = stage["routing_preflight"]
        if route.get("status") != "item_lanes_geometry_validated":
            raise ValueError("Both stages require observed item lanes")
        selected = [e for e in route["endpoints"] if e["kind"] == kind]
        if len(selected) != 1:
            raise ValueError("Exactly one matching stage lane required")
        ends.append(selected[0])
    if ends[0]["item"] != ends[1]["item"]:
        raise ValueError("Upstream product does not match downstream ingredient")
    belts = [p for p in infrastructure if p.get("type") == "transport-belt"
             and p.get("placed_by") in available_items
             and p.get("size") == {"width": 1, "height": 1}
             and isinstance(p.get("belt_speed"), (int, float))
             and p["belt_speed"] > 0 and isinstance(p.get("name"), str)]
    if not belts:
        raise ValueError("No observed placeable transport belt")
    belts.sort(key=lambda p: (p["belt_speed"], p["name"]))
    first = stages[0]["document"]["blueprint"]["entities"]
    second = stages[1]["document"]["blueprint"]["entities"]
    left_edge = max(float(e["position"]["x"]) for e in first)
    right_edge = min(float(e["position"]["x"]) for e in second)
    dx = int(left_edge - right_edge + 12)
    dy = int(float(ends[0]["position"]["y"]) -
             float(ends[1]["position"]["y"]))
    output_x = float(ends[0]["position"]["x"])
    input_x = float(ends[1]["position"]["x"]) + dx
    if abs(output_x % 1 - 0.5) > 1e-9 or abs(input_x % 1 - 0.5) > 1e-9:
        raise ValueError("Belt endpoints must be tile centered")
    if input_x <= output_x:
        raise ValueError("Insufficient separation for belt connection")
    # Router endpoints identify occupied terminal belt tiles, not gaps.
    # Only the intervening vacant tiles should receive new belts.
    rows: list[dict[str, Any]] = []
    for entity in first:
        rows.append(dict(entity))
    for entity in second:
        moved = dict(entity)
        moved["position"] = {"x": float(entity["position"]["x"]) + dx,
                             "y": float(entity["position"]["y"]) + dy}
        rows.append(moved)
    distance = round(input_x - output_x) - 1
    if distance < 1 or distance > 4096 or len(rows) + distance > 4096:
        raise ValueError("Connection exceeds bounded entity budget")
    occupied_tiles = {
        (int(e["position"]["x"] - .5), int(e["position"]["y"] - .5))
        for e in rows if e.get("name") != upstream["machine"]["name"]
        and e.get("name") != downstream["machine"]["name"]
    }
    for e in rows:
        machine_name = e.get("name")
        if machine_name in (upstream["machine"]["name"], downstream["machine"]["name"]):
            proto = (upstream if machine_name == upstream["machine"]["name"]
                     else downstream)["machine"]
            width, height = proto["size"]["width"], proto["size"]["height"]
            x, y = e["position"]["x"], e["position"]["y"]
            occupied_tiles.update((int(x - width / 2) + a, int(y - height / 2) + b)
                                  for a in range(width) for b in range(height))
    bridge = emit_routes(
        [("item:" + ends[0]["item"],
          (int(output_x + .5), int(float(ends[0]["position"]["y"]) - .5)),
          (int(input_x - 1.5), int(float(ends[1]["position"]["y"]) + dy - .5)))],
        occupied_tiles, infrastructure, available_items,
        first_entity_number=len(rows) + 1)
    rows.extend(bridge["entities"])
    distance = len(bridge["entities"])
    for index, entity in enumerate(rows, 1):
        entity["entity_number"] = index
    document = {"blueprint": {
        "version": stages[0]["document"]["blueprint"]["version"],
        "label": "AutoEngineer connected two-stage item draft",
        "description": "Geometric connection only; live production and power unverified.",
        "entities": rows,
    }}
    if stages[0]["document"]["blueprint"]["version"] != stages[1]["document"]["blueprint"]["version"]:
        raise ValueError("Stage game versions differ")
    prototype_map = {p["name"]: p for p in infrastructure
                     if isinstance(p.get("name"), str)}
    for plan in (upstream, downstream):
        machine = plan.get("machine")
        if isinstance(machine, Mapping) and isinstance(machine.get("name"), str):
            prototype_map[machine["name"]] = machine
    geometry = validate_blueprint_geometry(document, prototype_map)
    if geometry["status"] != "geometry_validated":
        raise ValueError("Connected geometry rejected: " +
                         repr(geometry["errors"] + geometry.get("unverified", [])))
    exchange = encode_document(document)
    if decode(exchange) != document:
        raise ValueError("Connected blueprint failed exchange roundtrip")
    return {"status": "connected_item_stages_geometry_validated",
            "document": document, "exchange": exchange,
            "geometry_preflight": geometry, "connected_item": ends[0]["item"],
            "belt_bridge_tiles": distance,
            "live_buildability": "not_verified",
            "throughput": "not_verified"}

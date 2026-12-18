"""Bounded observation-driven Factorio blueprint *draft* generator.

Only verified catalog recipe names and compatible machine prototypes become
entities; no guessed belts, pipe ports, inserters, power or logistics. The
result is an R07-validated exchange-ready machine layout, explicitly NOT a
fully routed or tested factory.
"""
from __future__ import annotations

import re
from typing import Any, Mapping

from blueprint_buildability import validate_blueprint_geometry
from blueprint_design_knowledge import recommend_patterns
from blueprint_document import decode
from blueprint_encoder import encode_document
from blueprint_fluid_network import join_fluid_stubs
from blueprint_fluid_router import FluidRoutingUnavailable, route_fluid_ports
from blueprint_grid_router import PathUnavailable
from blueprint_input_supply import route_input_supplies
from blueprint_item_router import RoutingUnavailable, route_single_item_block
from blueprint_multi_item_router import route_multi_item_taps
from blueprint_output_storage import route_output_storage
from blueprint_power_network import audit_pole_network
from blueprint_power_router import PowerRoutingUnavailable, route_power_poles
from blueprint_quality_benchmark import audit_design
from blueprint_spatial_layout import LayoutError, plan_layout

MAX_DRAFT_MACHINES = 256
MAX_COLUMNS = 12
MAX_SPACING = 32


def game_version_code(value: str) -> int:
    match = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)(?:\.(\d+))?", value)
    if match is None:
        raise ValueError("A verified game version is required")
    parts = [int(x) if x is not None else 0 for x in match.groups()]
    if any(not 0 <= x < 65536 for x in parts):
        raise ValueError("Game version component out of bounds")
    return sum(part << shift for part, shift in
               zip(parts, (48, 32, 16, 0)))


def generate_draft(plan: Mapping[str, Any], *, spacing: int = 8,
                   columns: int = MAX_COLUMNS,
                   infrastructure: tuple[Mapping[str, Any], ...] = (),
                   available_items: frozenset[str] = frozenset()) -> dict[str, Any]:
    if (type(spacing) is not int or not 4 <= spacing <= MAX_SPACING
            or type(columns) is not int or not 1 <= columns <= MAX_COLUMNS):
        raise ValueError("Spacing/columns must be within bounded layout limits")
    recipe = plan.get("recipe")
    machine = plan.get("machine")
    if not isinstance(recipe, Mapping) or not isinstance(machine, Mapping):
        raise ValueError("Observed recipe and compatible machine are required")
    name, prototype = recipe.get("name"), machine.get("name")
    if (not isinstance(name, str) or not name
            or not isinstance(prototype, str) or not prototype):
        raise ValueError("Blueprint requires observed names")
    categories = recipe.get("categories") or [recipe.get("category")]
    allowed = machine.get("crafting_categories")
    if (not isinstance(categories, (list, tuple))
            or not isinstance(allowed, (list, tuple))
            or not set(categories).intersection(allowed)):
        raise ValueError("Machine has no observed matching crafting category")
    count = plan.get("machine_count")
    if type(count) is not int or not 1 <= count <= MAX_DRAFT_MACHINES:
        raise ValueError("Machine quantity unavailable or exceeds draft limit")
    if plan.get("status") != "estimated":
        raise ValueError("A qualified estimated R06 production plan is required")
    fingerprint = plan.get("source_fingerprint")
    if not isinstance(fingerprint, str) or not fingerprint:
        raise ValueError("A fingerprinted observed catalog is required")
    version = game_version_code(str(plan.get("game_version") or ""))
    layout = None
    layout_error = None
    if isinstance(machine.get("size"), Mapping):
        # The observation describes the machine footprint, so the layout can
        # be derived from it instead of from a uniform grid. A footprint
        # that the observation cannot justify is refused here instead of
        # falling back to a guess.
        try:
            layout = plan_layout(
                recipe, machine,
                machine_count=count,
                crafting_speed=machine.get("crafting_speed"),
                crafting_time=recipe.get("crafting_time"),
                energy_usage=machine.get("energy_usage"),
                columns=min(columns, MAX_COLUMNS),
                # Preserve the historic compact default (spacing=8), but
                # make the user's Layout Clearance actually change observed
                # machine placement. Extra space supports belts, fluid ports
                # and expansion; collision/routing are still validated.
                gap=1,
                column_gap=max(1, min(16, 1 + max(0, spacing - 8) // 2)),
                row_gap=max(1, min(16,
                    (5 if infrastructure else 1) + spacing - 8)),
            )
        except LayoutError as error:
            layout_error = str(error)
            layout = None
    if layout is not None:
        entities = [
            {
                "entity_number": placement.entity_number,
                "name": placement.name,
                # SpatialLayout stores top-left occupied tile coordinates;
                # Factorio blueprint entities use the center of their tile
                # footprint (half tile for odd tile widths).
                "position": {
                    "x": placement.position["x"] + placement.footprint.width / 2,
                    "y": placement.position["y"] + placement.footprint.height / 2,
                },
                "recipe": placement.recipe,
                "direction": placement.direction,
            }
            for placement in layout.placements
        ]
    else:
        entities = [{
            "entity_number": index + 1,
            "name": prototype,
            "position": {
                "x": (index % columns) * spacing,
                "y": (index // columns) * spacing,
            },
            "recipe": name,
        } for index in range(count)]
    target = plan.get("target")
    product = target.get("name") if isinstance(target, Mapping) else name
    label = f"{product} - {count}x {prototype}"[:100]
    doc = {"blueprint": {
        "version": version,
        "label": label,
        "description": (
            "AutoEngineer observed-plan machine-layout DRAFT. "
            "No input/output routing, electric poles, logistics, fluid pipes, "
            "collision, modules, beacons, quality or buildability verified."),
        "entities": entities,
    }}
    route_info: dict[str, Any] = {"status": "not_verified"}
    prototype_map = {prototype: machine}
    if layout is not None and infrastructure and available_items:
        try:
            route = route_single_item_block(
                layout, recipe, infrastructure, set(available_items),
                first_entity_number=count + 1,
                configured_inserter=plan.get("inserter_configuration"),
                target_per_minute=(target.get("per_minute")
                                   if isinstance(target, Mapping) else None))
            routed_doc = {"blueprint": dict(doc["blueprint"])}
            routed_doc["blueprint"]["entities"] = entities + list(route.entities)
            prototype_map.update({
                str(row["name"]): row for row in infrastructure
                if isinstance(row.get("name"), str)
            })
            routing_geometry = validate_blueprint_geometry(
                routed_doc, prototype_map)
            if routing_geometry["status"] != "geometry_validated":
                raise RoutingUnavailable(
                    "; ".join(routing_geometry["errors"] +
                              routing_geometry.get("unverified", [])))
            doc = routed_doc
            route_info = {
                "status": "item_lanes_geometry_validated",
                "input_lanes": route.input_lanes,
                "output_lanes": route.output_lanes,
                "endpoints": list(route.endpoints),
                "route_entity_count": len(route.entities),
                "belt_capacity_per_minute_estimate": (
                    route.estimated_belt_capacity_per_minute),
                "busiest_row_rate_per_minute": route.required_row_rate_per_minute,
                "belt_capacity_note": "Conservative unstacked one-lane estimate; "
                    "real inserter pickup/drop rates still need native testing",
            }
        except RoutingUnavailable as error:
            route_info = {"status": "unverified", "reason": str(error)}
            # Multiple deterministic items require physically separate taps.
            # Never treat these taps as a complete belt or disposal network.
            try:
                taps = route_multi_item_taps(
                    layout, recipe, infrastructure, set(available_items),
                    first_entity_number=count + 1,
                    target_per_minute=(target.get("per_minute")
                                       if isinstance(target, Mapping) else None),
                    target_product=(target.get("name")
                                    if isinstance(target, Mapping) else None))
                tapped_doc = {"blueprint": dict(doc["blueprint"])}
                tapped_doc["blueprint"]["entities"] = entities + taps["entities"]
                prototype_map.update({
                    str(row["name"]): row for row in infrastructure
                    if isinstance(row.get("name"), str)
                })
                tap_geometry = validate_blueprint_geometry(tapped_doc, prototype_map)
                if tap_geometry["status"] != "geometry_validated":
                    raise RoutingUnavailable("Multi-item tap geometry failed")
                doc = tapped_doc
                route_info = {key: value for key, value in taps.items()
                              if key != "entities"}
                try:
                    used = set().union(
                        *(place.occupied_tiles for place in layout.placements))
                    used.update(
                        (int(entity["position"]["x"] - .5),
                         int(entity["position"]["y"] - .5))
                        for entity in doc["blueprint"]["entities"][count:])
                    storage = route_output_storage(
                        taps["endpoints"], used, infrastructure,
                        set(available_items),
                        first_entity_number=len(doc["blueprint"]["entities"]) + 1)
                    storage_doc = {"blueprint": dict(doc["blueprint"])}
                    storage_doc["blueprint"]["entities"] = (
                        list(doc["blueprint"]["entities"]) + storage["entities"])
                    store_geometry = validate_blueprint_geometry(
                        storage_doc, prototype_map)
                    if store_geometry["status"] != "geometry_validated":
                        raise RoutingUnavailable("Output storage geometry failed")
                    doc = storage_doc
                    route_info["output_storage"] = {
                        k: v for k, v in storage.items() if k != "entities"}
                except RoutingUnavailable as error:
                    route_info["output_storage"] = {
                        "status": "unavailable", "reason": str(error)}
                try:
                    occupied_for_inputs = set().union(
                        *(place.occupied_tiles for place in layout.placements))
                    occupied_for_inputs.update(
                        (int(entity["position"]["x"] - .5),
                         int(entity["position"]["y"] - .5))
                        for entity in doc["blueprint"]["entities"][count:])
                    supplies = route_input_supplies(
                        taps["endpoints"], occupied_for_inputs, infrastructure,
                        set(available_items),
                        first_entity_number=len(doc["blueprint"]["entities"]) + 1)
                    supply_doc = {"blueprint": dict(doc["blueprint"])}
                    supply_doc["blueprint"]["entities"] = (
                        list(doc["blueprint"]["entities"]) + supplies["entities"])
                    supply_geometry = validate_blueprint_geometry(
                        supply_doc, prototype_map)
                    if supply_geometry["status"] != "geometry_validated":
                        raise RoutingUnavailable("Input supply geometry failed")
                    doc = supply_doc
                    route_info["input_supply"] = {
                        k: v for k, v in supplies.items() if k != "entities"}
                except RoutingUnavailable as error:
                    route_info["input_supply"] = {
                        "status": "unavailable", "reason": str(error)}
            except RoutingUnavailable:
                pass
    fluid_info: dict[str, Any] = {"status": "not_verified"}
    if layout is not None and infrastructure and available_items:
        try:
            pipes = route_fluid_ports(
                layout, recipe, machine, infrastructure, set(available_items),
                first_entity_number=len(doc["blueprint"]["entities"]) + 1,
                occupied_entities=doc["blueprint"]["entities"][count:])
            pipe_doc = {"blueprint": dict(doc["blueprint"])}
            pipe_doc["blueprint"]["entities"] = (
                list(doc["blueprint"]["entities"]) + pipes["entities"])
            prototype_map.update({
                str(row["name"]): row for row in infrastructure
                if isinstance(row.get("name"), str)
            })
            pipe_geometry = validate_blueprint_geometry(
                pipe_doc, prototype_map)
            if pipe_geometry["status"] != "geometry_validated":
                raise FluidRoutingUnavailable(
                    "; ".join(pipe_geometry["errors"] +
                              pipe_geometry.get("unverified", [])))
            doc = pipe_doc
            fluid_info = {key: value for key, value in pipes.items()
                          if key != "entities"}
            if len(pipes["external_endpoints"]) > 1:
                try:
                    blocked = set().union(
                        *(placement.occupied_tiles for placement in layout.placements))
                    blocked.update(
                        (int(entity["position"]["x"] - .5),
                         int(entity["position"]["y"] - .5))
                        for entity in doc["blueprint"]["entities"][count:])
                    joined = join_fluid_stubs(
                        pipes["external_endpoints"], blocked,
                        pipe_name=pipes["entities"][0]["name"],
                        first_entity_number=len(doc["blueprint"]["entities"]) + 1)
                    if joined["entities"]:
                        network_doc = {"blueprint": dict(doc["blueprint"])}
                        network_doc["blueprint"]["entities"] = (
                            list(doc["blueprint"]["entities"]) + joined["entities"])
                        network_geometry = validate_blueprint_geometry(
                            network_doc, prototype_map)
                        if network_geometry["status"] != "geometry_validated":
                            raise PathUnavailable("Connected fluid network overlaps entities")
                        doc = network_doc
                    fluid_info["network_preflight"] = {
                        key: value for key, value in joined.items()
                        if key != "entities"}
                except PathUnavailable as error:
                    fluid_info["network_preflight"] = {
                        "status": "unverified", "reason": str(error)}
        except FluidRoutingUnavailable as error:
            fluid_info = {"status": "unverified", "reason": str(error)}
    power_info: dict[str, Any] = {"status": "not_verified"}
    if machine.get("energy_source") != "electric":
        power_info = {"status": "unknown_or_nonelectric_energy_source"}
    if (layout is not None and infrastructure and available_items
            and machine.get("energy_source") == "electric"):
        try:
            transport = doc["blueprint"]["entities"][count:]
            poles = route_power_poles(
                layout, transport, infrastructure, set(available_items),
                first_entity_number=len(doc["blueprint"]["entities"]) + 1)
            pole_doc = {"blueprint": dict(doc["blueprint"])}
            pole_doc["blueprint"]["entities"] = (
                list(doc["blueprint"]["entities"]) + poles["entities"])
            prototype_map.update({
                str(row["name"]): row for row in infrastructure
                if isinstance(row.get("name"), str)
            })
            pole_geometry = validate_blueprint_geometry(
                pole_doc, prototype_map)
            if pole_geometry["status"] != "geometry_validated":
                raise PowerRoutingUnavailable(
                    "; ".join(pole_geometry["errors"] +
                              pole_geometry.get("unverified", [])))
            doc = pole_doc
            power_info = {key: value for key, value in poles.items()
                          if key != "entities"}
            if poles["entities"]:
                try:
                    power_info["network_preflight"] = audit_pole_network(
                        poles["entities"], prototype_map)
                except ValueError as error:
                    power_info["network_preflight"] = {
                        "status": "unverified", "reason": str(error)}
        except PowerRoutingUnavailable as error:
            power_info = {"status": "unverified", "reason": str(error)}
    # Phase D: independent footprint collision check. The validated spatial
    # planner must agree with the exported document's exact machine geometry.
    geometry = validate_blueprint_geometry(doc, prototype_map)
    if layout is not None and geometry["status"] != "geometry_validated":
        raise ValueError("Spatial blueprint preflight failed: "
                         + "; ".join(geometry["errors"]))
    encoded = encode_document(doc)
    if decode(encoded) != doc:
        raise ValueError("Generated document did not round trip")
    warnings = [
        "Machine prototypes and recipes came from the observed game catalog.",
        "Recipe assignment must be verified on imported entity types.",
        "Physical size, collisions, fluids, inputs/outputs and power not planned.",
        "This is not a working factory blueprint or an LLM-authored layout.",
    ]
    result: dict[str, Any] = {
        "document": doc,
        "exchange": encoded,
        "machine_count": count,
        "status": "draft_not_buildability_verified",
        "source_fingerprint": fingerprint,
        "warnings": warnings,
        "geometry_preflight": geometry,
        "routing_preflight": route_info,
        "power_preflight": power_info,
        "fluid_preflight": fluid_info,
    }
    if layout is not None:
        # The layout was derived from the observed footprint and the
        # observed recipe. It is still a draft: the belts, inserters, pipes
        # and the power grid are not placed and the game never saw it.
        result["status"] = ("draft_item_lane_geometry_validated"
                            if route_info["status"] == "item_lanes_geometry_validated"
                            else "draft_spatial_plan_validated")
        result["warnings"] = [
            "Machine prototypes and recipes came from the observed game catalog.",
            "Entity positions were derived from the observed machine size.",
            "Ingredient and product flows were derived from the observed recipe.",
            "External connections and full buildability in the game "
            "remain NOT verified.",
        ]
        result["layout"] = {
            "inputs": [
                {"item": c.item, "per_minute": c.amount_per_minute,
                 "fluid": c.fluid}
                for c in layout.inputs
            ],
            "outputs": [
                {"item": c.item, "per_minute": c.amount_per_minute,
                 "fluid": c.fluid}
                for c in layout.outputs
            ],
            "power_watts": layout.power_watts,
        }
    elif layout_error is not None:
        result["warnings"] = warnings + [
            f"The observed footprint was unusable, so the uniform grid was "
            f"kept: {layout_error}",
        ]
    if route_info["status"] == "item_lanes_geometry_validated":
        result["warnings"] += [
            "Observed belt/inserter lanes passed geometry checks only.",
            "Belt throughput, inserter transfer and actual power are NOT verified.",
            "External lane endpoints require connection to real supply/disposal.",
        ]
    if fluid_info["status"] == "fluid_port_stubs_geometry_validated":
        result["warnings"] += [
            "Observed fluid ports and pipe stubs passed geometry checks.",
            "External pipe endpoints, fluid throughput and actual flow "
            "remain NOT verified.",
        ]
    if power_info["status"] == "internal_pole_reach_geometry_validated":
        result["warnings"] += [
            "Pole supply/wire reach checked geometrically, not electrically.",
            "No generator, actual copper wire connections or power source "
            "have been validated.",
        ]
    # These are research-derived candidate styles, not claims of validated
    # throughput. Expose them to AI Helper/Blueprint Studio without altering
    # the user's chosen machine layout or overriding actual game mechanics.
    result["design_guidance"] = recommend_patterns(plan, infrastructure)
    result["design_quality"] = audit_design(result, infrastructure)
    return result

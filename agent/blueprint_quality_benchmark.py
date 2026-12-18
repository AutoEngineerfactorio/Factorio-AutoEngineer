"""Human-benchmark-oriented audit of AutoEngineer blueprint drafts.

These are *structural* metrics for comparing equal-provenance blueprints.
Neither low entity counts nor geometric connectivity prove target throughput.
"""
from __future__ import annotations

import json
import math
from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any


def audit_design(
    draft: Mapping[str, Any],
    infrastructure: Sequence[Mapping[str, Any]] = (),
) -> dict[str, Any]:
    """Describe the layout, hard gates, and missing real-world evidence."""
    document = draft.get("document")
    blueprint = document.get("blueprint") if isinstance(document, Mapping) else None
    entities = blueprint.get("entities") if isinstance(blueprint, Mapping) else None
    if not isinstance(entities, list) or len(entities) > 4096:
        return {"status": "invalid", "reasons": ["Missing bounded blueprint entities"]}
    kinds = {p.get("name"): p.get("type") for p in infrastructure
             if isinstance(p, Mapping) and isinstance(p.get("name"), str)}
    counts: Counter[str] = Counter()
    centers = []
    seen_numbers: set[int] = set()
    for entity in entities:
        if not isinstance(entity, Mapping):
            return {"status": "invalid", "reasons": ["Invalid entity record"]}
        pos = entity.get("position")
        name = entity.get("name")
        number = entity.get("entity_number")
        if type(number) is not int or number <= 0 or number in seen_numbers:
            return {"status": "invalid", "reasons": ["Invalid or duplicate entity number"]}
        seen_numbers.add(number)
        if (not isinstance(name, str) or not isinstance(pos, Mapping)
                or type(pos.get("x")) not in (int, float)
                or type(pos.get("y")) not in (int, float)
                or not math.isfinite(pos["x"])
                or not math.isfinite(pos["y"])
                or not -100000 < pos["x"] < 100000
                or not -100000 < pos["y"] < 100000):
            return {"status": "invalid", "reasons": ["Invalid entity position"]}
        centers.append((float(pos["x"]), float(pos["y"])))
        counts[str(kinds.get(name) or "machine")] += 1
    if not centers:
        return {"status": "invalid", "reasons": ["Empty layout"]}
    geometry = draft.get("geometry_preflight") or {}
    routing = draft.get("routing_preflight") or {}
    fluid = draft.get("fluid_preflight") or {}
    power = draft.get("power_preflight") or {}
    geometry_pass = geometry.get("status") == "geometry_validated"
    routes = routing.get("status") == "item_lanes_geometry_validated"
    physical_missing = [
        "per-machine item throughput",
        "external material sources and output sinks",
        "actual in-game placement and sustained production rate",
    ]
    if fluid.get("status") not in ("not_verified", "not_required"):
        physical_missing.append("live fluid connection, identity and flow rate")
    if power.get("status") not in ("not_verified", "not_required"):
        physical_missing.append("actual energized power or fuel delivery")
    status = (
        "invalid" if not geometry_pass
        else "routed_geometry_only" if routes
        else "geometry_only"
    )
    width = max(x for x, _ in centers) - min(x for x, _ in centers) + 1
    height = max(y for _, y in centers) - min(y for _, y in centers) + 1
    lanes = counts.get("transport-belt", 0)
    return {
        "status": status,
        "source_fingerprint": draft.get("source_fingerprint"),
        "metrics": {
            "entity_count": len(entities),
            "machine_count": draft.get("machine_count"),
            "transport_belt_count": lanes,
            "external_lane_ports": (len(routing.get("endpoints", ()))
                                    if routes and isinstance(
                                        routing.get("endpoints"), list) else None),
            "inserter_count": counts.get("inserter", 0),
            "pipe_count": counts.get("pipe", 0),
            "power_pole_count": counts.get("electric-pole", 0),
            "center_bbox_width": width,
            "center_bbox_height": height,
            "center_bbox_area": width * height,
        },
        "gates": {
            "collision_geometry": geometry_pass,
            "simple_item_lane_geometry": routes,
            "actual_item_delivery_rate": False,
            "in_game_buildability": False,
            "sustained_target_rate": False,
        },
        "unverified": physical_missing,
        "claims": "structural metrics only; no human-performance claim",
    }


def compare_structural_variants(
    variants: Sequence[Mapping[str, Any]],
    infrastructure: Sequence[Mapping[str, Any]] = (),
) -> list[dict[str, Any]]:
    """Rank bounded same-source drafts by gates, then entity cost/footprint.

    This only informs selection for *physical testing*: it never certifies
    the layout as superior to a player-built factory.
    """
    if len(variants) > 12:
        raise ValueError("At most 12 candidate layouts can be compared")
    assessed = []
    expected = None
    for index, result in enumerate(variants):
        audit = audit_design(result, infrastructure)
        if audit["status"] == "invalid":
            continue
        fingerprint = audit["source_fingerprint"]
        count = audit["metrics"]["machine_count"]
        if not fingerprint or type(count) is not int or count < 1:
            raise ValueError("Observed source and machine count required")
        identity = (fingerprint, count)
        if expected is None:
            expected = identity
        if identity != expected:
            raise ValueError("Cannot compare unequal source or machine count")
        assessed.append({"candidate": index, **audit})
    # A row with four separate feeders is not automatically better than
    # one shared feed just because it happens to use a few fewer belts.
    # Compare connector burden and approximate area before counting entities.
    def objectives(row):
        metrics = row["metrics"]
        return (metrics["external_lane_ports"] if
                metrics["external_lane_ports"] is not None else 1000000,
                metrics["center_bbox_area"], metrics["entity_count"])
    for row in assessed:
        score = objectives(row)
        row["pareto_candidate"] = not any(
            other is not row
            and other["status"] == row["status"]
            and all(a <= b for a, b in zip(objectives(other), score))
            and any(a < b for a, b in zip(objectives(other), score))
            for other in assessed)
    assessed.sort(key=lambda row: (
        0 if row["status"] == "routed_geometry_only" else 1,
        *objectives(row), row["candidate"],
    ))
    for rank, entry in enumerate(assessed, 1):
        entry["structural_rank"] = rank
        entry["verdict"] = "candidate_for_live_acceptance_only"
    return assessed


def compare_human_performance(
    generated: Mapping[str, Any],
    human: Mapping[str, Any],
) -> dict[str, Any]:
    """Compare two independently measured, *like-for-like* test runs.

    Both records must have simulation evidence, matching game/mod fingerprint,
    identical product+target and sufficiently long test windows. Draft-only
    results can never be called better than a human baseline.
    """
    required = ("source_fingerprint", "game_version", "product",
                "target_per_minute", "simulated_seconds", "measured_per_minute",
                "entity_count", "footprint_area", "evidence_path")
    for record in (generated, human):
        if any(key not in record for key in required):
            return {"verdict": "not_comparable", "reason": "Missing measured evidence"}
        if (not isinstance(record["evidence_path"], str)
                or not record["evidence_path"].strip()):
            return {"verdict": "not_comparable", "reason": "Missing evidence reference"}
        try:
            path = Path(record["evidence_path"])
            if not path.is_file() or path.stat().st_size > 131072:
                raise ValueError("Missing or oversized evidence")
            proof = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError, UnicodeError):
            return {"verdict": "not_comparable",
                    "reason": "No readable physical acceptance evidence"}
        if (not isinstance(proof, Mapping)
                or proof.get("protocol") != "factorio_2_1_physical_acceptance_v1"
                or proof.get("native_build_passed") is not True
                or proof.get("external_supply_and_sink") is not True
                or any(proof.get(key) != record[key] for key in required
                       if key != "evidence_path")):
            return {"verdict": "not_comparable",
                    "reason": "Physical test evidence does not match measurement"}
        for key in ("target_per_minute", "simulated_seconds", "measured_per_minute",
                    "entity_count", "footprint_area"):
            value = record[key]
            if (type(value) not in (int, float) or not 0 < value < 1e10):
                return {"verdict": "not_comparable", "reason": "Invalid measurement"}
        if record["simulated_seconds"] < 240:
            return {"verdict": "not_comparable", "reason": "Test duration under 240 simulation seconds"}
    if any(generated[k] != human[k] for k in
           ("source_fingerprint", "game_version", "product", "target_per_minute")):
        return {"verdict": "not_comparable", "reason": "Different game, product or target"}
    if generated["measured_per_minute"] < generated["target_per_minute"]:
        return {"verdict": "below_target", "reason": "Generated factory missed target"}
    if generated["measured_per_minute"] < human["measured_per_minute"] * 0.99:
        return {"verdict": "human_faster", "reason": "Player layout has higher measured rate"}
    if (generated["entity_count"] > human["entity_count"]
            or generated["footprint_area"] > human["footprint_area"]):
        return {"verdict": "tradeoff", "reason": "Generated design has larger entity/area cost"}
    return {
        "verdict": "meets_selected_human_baseline",
        "reason": "Measured throughput within 1% of human rate; no greater entity count or area",
        "note": "Specific comparable layout only; no universal superiority claim",
    }

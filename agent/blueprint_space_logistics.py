"""Versioned 2.1 Space Age mixed-rocket cargo capacity planning.

Constructs an observed-weight manifest only. It does not create a silo,
control a platform hub, issue delivery requests or prove rocket launches.
"""
from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from typing import Any


class SpaceLogisticsUnavailable(ValueError):
    """Insufficient observed cargo/progression information."""


def plan_mixed_rocket_cargo(
    cargo: Sequence[Mapping[str, Any]],
    capabilities: Mapping[str, Any],
    *,
    max_rockets: int = 256,
) -> dict[str, Any]:
    """Pack item quantities into bounded rockets with explicit weight limits.

    Cargo entries require name/count/observed unit weight and max_per_rocket.
    Capabilities require version, source, platform destination, silo
    availability, mixed-payload support and the rocket's weight limit.
    """
    if not isinstance(capabilities, Mapping):
        raise SpaceLogisticsUnavailable("Observed Space Age capabilities required")
    if (capabilities.get("space_age_enabled") is not True
            or capabilities.get("mixed_payload_enabled") is not True
            or capabilities.get("rocket_silo_unlocked") is not True
            or capabilities.get("source_is_planet") is not True
            or capabilities.get("destination_is_platform") is not True):
        raise SpaceLogisticsUnavailable("Mixed rocket route not enabled or unlocked")
    version = capabilities.get("game_version")
    if not isinstance(version, str) or not version.startswith("2.1."):
        raise SpaceLogisticsUnavailable("Pinned Factorio 2.1 version required")
    source, destination = (capabilities.get("source_surface"),
                           capabilities.get("destination_platform"))
    if (not isinstance(source, str) or not source
            or not isinstance(destination, str) or not destination
            or source == destination):
        raise SpaceLogisticsUnavailable("Observed distinct source and platform required")
    capacity = capabilities.get("rocket_payload_weight_limit")
    if (not isinstance(capacity, (int, float)) or isinstance(capacity, bool)
            or not math.isfinite(capacity) or capacity <= 0):
        raise SpaceLogisticsUnavailable("Observed positive rocket payload weight required")
    if (type(max_rockets) is not int or not 1 <= max_rockets <= 256
            or not isinstance(cargo, (list, tuple))
            or not 1 <= len(cargo) <= 128):
        raise SpaceLogisticsUnavailable("Bounded cargo/rocket count required")
    items = []
    known: set[str] = set()
    for row in cargo:
        if not isinstance(row, Mapping):
            raise SpaceLogisticsUnavailable("Cargo entry must be structured")
        name, count, weight, limit = (
            row.get("name"), row.get("count"),
            row.get("unit_weight"), row.get("max_per_rocket"))
        if (not isinstance(name, str) or not name or name in known
                or not isinstance(count, int) or isinstance(count, bool)
                or not 1 <= count <= 1000000
                or not isinstance(limit, int) or isinstance(limit, bool)
                or not 1 <= limit <= 1000000
                or not isinstance(weight, (int, float)) or isinstance(weight, bool)
                or not math.isfinite(weight)
                or not 0 < weight <= capacity):
            raise SpaceLogisticsUnavailable("Observed cargo weight/count/limit invalid")
        known.add(name)
        items.append((name, count, float(weight), limit))
    items.sort(key=lambda row: (-row[2], row[0]))
    rockets: list[dict[str, Any]] = []
    for name, count, weight, per_rocket in items:
        remaining = count
        while remaining:
            placed = False
            for rocket in rockets:
                room = max(0, math.floor(
                    (float(capacity)-rocket["weight"]+1e-9)/weight))
                available = per_rocket-rocket["items"].get(name, 0)
                units = min(remaining, room, available)
                if units <= 0:
                    continue
                rocket["items"][name] = rocket["items"].get(name, 0)+units
                rocket["weight"] += units*weight
                remaining -= units
                placed = True
                if remaining == 0:
                    break
            if remaining and not placed:
                if len(rockets) >= max_rockets:
                    raise SpaceLogisticsUnavailable("Rocket budget exceeded")
                rockets.append({"items": {}, "weight": 0.0})
    manifests = [
        {"index": index+1, "items": dict(sorted(row["items"].items())),
         "total_weight": round(row["weight"], 6),
         "unused_weight": round(float(capacity)-row["weight"], 6)}
        for index, row in enumerate(rockets)
    ]
    return {
        "status": "observed_mixed_rocket_capacity_only",
        "game_version": version,
        "source": source,
        "platform": destination,
        "rocket_payload_weight_limit": float(capacity),
        "rocket_count": len(rockets),
        "total_payload_weight": round(
            sum(count*weight for _, count, weight, _ in items), 6),
        "manifests": manifests,
        "silo_fueled": "not_verified",
        "platform_request_configured": "not_verified",
        "launches_and_delivery": "not_verified",
    }

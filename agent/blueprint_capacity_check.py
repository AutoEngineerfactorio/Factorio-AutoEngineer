"""Observed belt capacity preflight; never guesses inserter transfer rates."""
from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from typing import Any


def check_item_lane_capacity(
    lanes: Sequence[Mapping[str, Any]],
    belt_prototype: Mapping[str, Any],
) -> dict[str, Any]:
    """Check item rates against a conservative two-lane belt estimate.

    Factorio belt_speed is tiles/tick. One lane carries 4 items/tile
    and 60 ticks/second at normal game speed. This does not prove actual
    inserter or machine transfer, item compression, or lane allocation.
    """
    speed = belt_prototype.get("belt_speed")
    if (not isinstance(speed, (int, float)) or isinstance(speed, bool)
            or not math.isfinite(speed) or speed <= 0):
        raise ValueError("Observed positive belt speed required")
    # In Factorio one transport line has four item positions per tile.
    theoretical_per_second = float(speed) * 60 * 8
    failures = []
    checked = []
    for lane in lanes:
        rate = lane.get("items_per_second")
        name = lane.get("material")
        if (not isinstance(name, str) or not name.startswith("item:")
                or not isinstance(rate, (int, float)) or isinstance(rate, bool)
                or not math.isfinite(rate) or rate < 0):
            raise ValueError("Typed item lane and finite rate required")
        lane_rate = float(rate)
        count = lane.get("belts", 1)
        if type(count) is not int or count <= 0 or count > 256:
            raise ValueError("Positive bounded lane count required")
        capacity = theoretical_per_second * count
        checked.append({"material": name, "required_per_second": lane_rate,
                        "theoretical_capacity_per_second": capacity})
        if lane_rate > capacity + 1e-9:
            failures.append(name)
    return {"status": "theoretical_belt_capacity_only",
            "lanes": checked, "over_capacity": failures,
            "capacity_feasible": not failures,
            "inserter_capacity": "not_verified",
            "actual_game_throughput": "not_verified"}


def select_belt_lane_count(
    lanes: Sequence[Mapping[str, Any]],
    belt_prototypes: Sequence[Mapping[str, Any]],
) -> dict[str, Any]:
    """Select the observed belt and lane count needed for every material lane.

    The result is a theoretical capacity choice only. It does not merge lanes
    physically and does not certify compressor, splitter, inserter, or game
    throughput behavior.
    """
    choices = [row for row in belt_prototypes
               if isinstance(row, Mapping)
               and type(row.get("belt_speed")) in (int, float)
               and not isinstance(row.get("belt_speed"), bool)
               and math.isfinite(float(row["belt_speed"]))
               and float(row["belt_speed"]) > 0]
    if not choices:
        raise ValueError("Observed positive belt speeds required")
    choices.sort(key=lambda row: (-float(row["belt_speed"]), str(row["name"])))
    selected: list[dict[str, Any]] = []
    for lane in lanes:
        rate = lane.get("items_per_second")
        name = lane.get("material")
        if (not isinstance(name, str) or not name.startswith("item:")
                or isinstance(rate, bool) or not isinstance(rate, (int, float))
                or not math.isfinite(float(rate)) or float(rate) < 0):
            raise ValueError("Typed item lane and finite rate required")
        required = float(rate)
        chosen = choices[0]
        count = max(1, math.ceil(required /
                    (float(chosen["belt_speed"]) * 60.0 * 8.0) - 1e-12))
        for prototype in choices:
            capacity = float(prototype["belt_speed"]) * 60.0 * 8.0
            lanes_needed = max(1, math.ceil(required / capacity - 1e-12))
            if lanes_needed < count or (lanes_needed == count
                                        and float(prototype["belt_speed"])
                                        < float(chosen["belt_speed"])):
                chosen = prototype
                count = lanes_needed
        selected.append({
            "material": name,
            "items_per_second": required,
            "belt_prototype": str(chosen["name"]),
            "belts": count,
            "theoretical_capacity_per_second":
                float(chosen["belt_speed"]) * 60.0 * 8.0 * count,
        })
    return {
        "status": "observed_belt_lane_selection",
        "lanes": selected,
        "physical_parallel_lanes": "not_verified",
        "splitter_or_compressor": "not_verified",
        "actual_game_throughput": "not_verified",
    }


def transport_configuration(
    lanes: Sequence[Mapping[str, Any]],
    belt_prototypes: Sequence[Mapping[str, Any]],
) -> dict[str, Any]:
    """Select an explicit transport configuration for every material lane.

    A lane requiring more than one belt cannot be represented by the current
    single-belt builder without a proven splitter/compressor topology. The
    result therefore reports the required configuration and blocks generation
    instead of claiming that one physical lane has the required capacity.
    """
    selection = select_belt_lane_count(lanes, belt_prototypes)
    blocked = [
        {
            "material": lane["material"],
            "required_belts": lane["belts"],
            "reason": "parallel_lane_split_merge_not_implemented",
        }
        for lane in selection["lanes"]
        if int(lane["belts"]) > 1
    ]
    return {
        "status": "blocked" if blocked else "single_lane_configuration",
        "lanes": selection["lanes"],
        "blocked": blocked,
        "parallel_lane_configuration": "required" if blocked else "not_required",
        "splitter_or_compressor": "required" if blocked else "not_required",
        "actual_game_throughput": "not_verified",
    }

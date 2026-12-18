"""Compute measured UPS and game-time/real-time telemetry without guessing speed."""
from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class SpeedSample:
    requested_speed: float
    actual_ups: float
    game_seconds_elapsed: float
    real_seconds_elapsed: float
    speed_achieved: float
    game_units_per_second: float
    real_units_per_second: float


def measure_speed(start_tick: int, end_tick: int, real_elapsed: float,
                  produced_units: float, requested_speed: float = 1.0
                  ) -> SpeedSample:
    """Game time always advances at 60 simulation ticks per second."""
    if (type(start_tick) is not int or type(end_tick) is not int
            or start_tick < 0 or end_tick <= start_tick):
        raise ValueError("Two increasing authoritative ticks required")
    for value in (real_elapsed, produced_units, requested_speed):
        if (type(value) not in (int, float) or not math.isfinite(value)):
            raise ValueError("Non-finite telemetry")
    if real_elapsed <= 0 or produced_units < 0 or not 0 < requested_speed <= 64:
        raise ValueError("Invalid time, production or requested speed")
    game_seconds = (end_tick - start_tick) / 60.0
    ups = (end_tick - start_tick) / real_elapsed
    return SpeedSample(
        requested_speed=float(requested_speed), actual_ups=ups,
        game_seconds_elapsed=game_seconds, real_seconds_elapsed=real_elapsed,
        speed_achieved=ups / 60.0,
        game_units_per_second=produced_units / game_seconds,
        real_units_per_second=produced_units / real_elapsed,
    )

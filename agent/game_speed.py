"""Measure the game speed the running Factorio actually achieved.

The mod cannot report the achieved speed: Factorio's deterministic runtime
does not document a wall clock in the 2.1.23 API archive, so the mod reports
only the **requested** speed (``game.speed``).

The client can measure the achieved speed without asking the game: it
already reads the observation's ``tick`` and it has a verified wall clock of
its own. The achieved speed is the tick delta divided by the real time
between two observations.

The measurement is deliberately conservative:

* the requested speed and the achieved speed stay **separate**; the requested
  speed is never presented as the achieved one;
* a measurement needs two observations, so the first one reports the
  achieved speed as unknown;
* a measurement that spans a pause, a load or a profile switch is rejected,
  because the tick delta and the wall clock then disagree wildly;
* the history is bounded, so a long session cannot grow without limit.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field

#: The number of observations the tracker keeps.
MAX_HISTORY = 32

#: A measured speed outside this range is rejected. The lowest plausible
#: value is a paused game that ticks occasionally; the highest is far above
#: any speed Factorio supports.
MIN_UPS = 0.1
MAX_UPS = 10_000.0

#: The largest ratio between the expected and the measured tick rate that
#: still counts as one continuous run. A pause, a load or a profile switch
#: breaks the run.
MAX_RATE_RATIO = 4.0


@dataclass
class SpeedSample:
    """One observed pair of a game tick and a client wall clock."""

    tick: int
    at: float


@dataclass
class SpeedTracker:
    """Track the achieved game speed from the observed ticks.

    The tracker is fed by the client with the tick of every observation and
    the wall-clock time it read the observation. It answers how fast the
    game actually ran between two observations.
    """

    requested: float | None = None
    achieved: float | None = None
    measured_at: float | None = None
    history: list[SpeedSample] = field(default_factory=list)

    def observe(self, tick: int | None, *, at: float | None = None,
                 requested: float | None = None) -> None:
        """Record one observation and update the measured speed."""
        if requested is not None:
            self.requested = requested
        if type(tick) is not int or tick < 0:
            return
        moment = time.time() if at is None else float(at)
        self.history.append(SpeedSample(tick=tick, at=moment))
        if len(self.history) > MAX_HISTORY:
            del self.history[:-MAX_HISTORY]
        self._measure()

    def _measure(self) -> None:
        """Measure the achieved speed from the two newest observations."""
        if len(self.history) < 2:
            self.achieved = None
            self.measured_at = None
            return
        first = self.history[-2]
        second = self.history[-1]
        ticks = second.tick - first.tick
        elapsed = second.at - first.at
        if ticks <= 0 or elapsed <= 0:
            # The game did not advance, or the clock did not. The achieved
            # speed is unknown rather than zero: a paused game is not the
            # same as an unobserved one.
            self.achieved = None
            self.measured_at = None
            return
        rate = ticks / elapsed
        if not MIN_UPS <= rate <= MAX_UPS:
            self.achieved = None
            self.measured_at = None
            return
        expected = 60.0 * (self.requested if self.requested else 1.0)
        if expected > 0 and not (1.0 / MAX_RATE_RATIO <= rate / expected
                                  <= MAX_RATE_RATIO):
            # The game ran at a rate that does not match the request: the
            # run was interrupted, so the measurement is not trustworthy.
            self.achieved = None
            self.measured_at = None
            return
        self.achieved = rate
        self.measured_at = second.at

    def reset(self) -> None:
        """Forget every observation."""
        self.history.clear()
        self.achieved = None
        self.measured_at = None

    @property
    def has_measurement(self) -> bool:
        """Whether an achieved speed was measured."""
        return self.achieved is not None

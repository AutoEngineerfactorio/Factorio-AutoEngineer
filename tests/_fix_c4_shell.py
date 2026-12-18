"""Wire the achieved-speed tracker into the shell and the telemetry model."""
from pathlib import Path

# --- The shell feeds the tracker with the observed tick. -------------------
shell = Path(__file__).resolve().parents[1] / "agent" / "qt_shell.py"
text = shell.read_text(encoding="utf-8")

OLD_STATE = '''        self._telemetry_busy = False
        self._telemetry_last_probe = 0.0
'''
NEW_STATE = '''        self._telemetry_busy = False
        self._telemetry_last_probe = 0.0
        from game_speed import SpeedTracker
        self._speed_tracker = SpeedTracker()
'''
if OLD_STATE not in text:
    raise SystemExit("the telemetry state was not found")
text = text.replace(OLD_STATE, NEW_STATE, 1)

OLD_APPLY = '''    def _apply_telemetry_observation(self, observation) -> None:
        """Show a validated telemetry observation in the telemetry workspaces."""
        if observation is None:
            self.set_telemetry(None)
            return
        sample = observation.sample
        tick = sample.get("tick")
        if (getattr(self, "_singleplayer_telemetry_tick", None) == tick
                and tick is not None):
            # The same sample is not shown twice.
            return
        self._singleplayer_telemetry_tick = tick
        self.set_telemetry(sample, age_seconds=observation.age_seconds)
'''
NEW_APPLY = '''    def _apply_telemetry_observation(self, observation) -> None:
        """Show a validated telemetry observation in the telemetry workspaces."""
        if observation is None:
            self.set_telemetry(None)
            return
        sample = observation.sample
        tick = sample.get("tick")
        if (getattr(self, "_singleplayer_telemetry_tick", None) == tick
                and tick is not None):
            # The same sample is not shown twice.
            return
        self._singleplayer_telemetry_tick = tick
        # The client measures the achieved speed: the game reports the
        # requested one, and the tick delta over the client's own wall clock
        # gives what the game actually achieved.
        speed = sample.get("speed")
        requested = speed.get("requested") if isinstance(speed, dict) else None
        self._speed_tracker.observe(tick, requested=requested)
        payload = dict(sample)
        payload["speed"] = {
            "requested": requested,
            "achieved_ups": self._speed_tracker.achieved,
        }
        self.set_telemetry(payload, age_seconds=observation.age_seconds)
'''
if OLD_APPLY not in text:
    raise SystemExit("the telemetry apply block was not found")
text = text.replace(OLD_APPLY, NEW_APPLY, 1)
shell.write_text(text, encoding="utf-8")

# --- The telemetry model reads the measured speed. ------------------------
model = Path(__file__).resolve().parents[1] / "agent" / "qt_telemetry.py"
text = model.read_text(encoding="utf-8")

OLD_SPEED = '''    speed = telemetry.get("speed")
    if isinstance(speed, Mapping):
        requested = _number(speed.get("requested"))
        if requested is not None and 0 <= requested <= 1e6:
            model.requested_speed = requested
        achieved = _number(speed.get("achieved_ups"))
        if achieved is not None and 0 < achieved <= 1e7:
            model.achieved_ups = achieved
'''
NEW_SPEED = '''    speed = telemetry.get("speed")
    if isinstance(speed, Mapping):
        requested = _number(speed.get("requested"))
        if requested is not None and 0 <= requested <= 1e6:
            model.requested_speed = requested
        achieved = _number(speed.get("achieved_ups"))
        if achieved is not None and 0 < achieved <= 1e7:
            model.achieved_ups = achieved
'''
if OLD_SPEED not in text:
    raise SystemExit("the speed block was not found")
model.write_text(text, encoding="utf-8")
print("the achieved-speed tracker is wired in")

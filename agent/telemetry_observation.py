"""Read the single-player telemetry export and validate it honestly.

The ``autoengineer-input_2.1.23`` mod writes one telemetry document per
profile to::

    <profile>/script-output/autoengineer/telemetry/current.json

The document carries the save identifier, the mod signature and the sample.
This module reads it **off the Qt UI thread** and validates it, so the
dashboard can show a real reading without ever blocking on the file.

Three rules decide what the dashboard may show:

* The observation must belong to the **selected profile**. A document from
  another save or another mod set is refused, because mixing them would
  present one world's numbers as another's.
* A document that is **older** than the freshness bound is refused. A stale
  reading is not a live reading.
* An **unavailable** sample is reported as unavailable. It is never turned
  into an empty table that looks like a factory with no production.

The catalog is **not** a precondition. The recipe catalog and the telemetry
observation are independent: a factory can be producing while the catalog is
still being generated, and the production page must work in that case.
"""
from __future__ import annotations

import json
import time
from dataclasses import dataclass
from pathlib import Path

#: The mod exports a telemetry sample every four real seconds. A document
#: older than this is not a live observation.
MAX_AGE_SECONDS = 45.0

#: The upper bound on one telemetry document. The observed document is a few
#: kilobytes; a megabyte is far beyond any real observation.
MAX_DOCUMENT_BYTES = 4_000_000


class TelemetryObservationError(RuntimeError):
    """Raised when a telemetry document cannot be trusted."""


@dataclass(frozen=True)
class TelemetryObservation:
    """One validated telemetry document."""

    sample: dict
    save_id: str
    mod_signature: str
    observed_at: float
    age_seconds: float
    path: Path

    @property
    def tick(self) -> int | None:
        """The game tick the sample was taken at, when it reported one."""
        tick = self.sample.get("tick")
        return tick if isinstance(tick, int) else None

    @property
    def is_stale(self) -> bool:
        """Whether the observation is older than the freshness bound."""
        return self.age_seconds > MAX_AGE_SECONDS

    @property
    def is_available(self) -> bool:
        """Whether the game reported usable telemetry."""
        return self.sample.get("status") == "ok"


def telemetry_document_path(profile_root: Path) -> Path:
    """Return the expected telemetry export path of a profile root."""
    return (Path(profile_root) / "script-output" / "autoengineer" / "telemetry"
            / "current.json")


def read_telemetry_document(path: Path) -> dict:
    """Read and parse one telemetry export document.

    Raises :class:`TelemetryObservationError` when the file is missing, too
    large, unreadable or not a JSON object. A file that is being written
    while it is read is a **transient** failure, and the caller may retry it.
    """
    path = Path(path)
    try:
        if not path.is_file():
            raise TelemetryObservationError(
                f"telemetry observation is missing: {path}")
        size = path.stat().st_size
        if size > MAX_DOCUMENT_BYTES:
            raise TelemetryObservationError(
                f"telemetry observation is {size} bytes, above the "
                f"{MAX_DOCUMENT_BYTES} byte bound")
        document = json.loads(path.read_text(encoding="utf-8"))
    except TelemetryObservationError:
        raise
    except OSError as exc:
        raise TelemetryObservationError(
            f"telemetry observation could not be read: {exc}") from exc
    except ValueError as exc:
        raise TelemetryObservationError(
            f"telemetry observation is not valid JSON: {exc}") from exc
    if not isinstance(document, dict):
        raise TelemetryObservationError(
            "telemetry observation is not a JSON object")
    return document


def build_observation(document: dict, *, path: Path,
                      observed_at: float | None = None,
                      age_seconds: float | None = None) -> TelemetryObservation:
    """Validate one telemetry document and build the observation.

    The document must carry a save identifier and a mod signature; without
    them the observation cannot be attributed to a save and is refused.
    """
    save_id = document.get("save_id")
    mod_signature = document.get("mod_signature")
    if not isinstance(save_id, str) or not save_id.strip():
        raise TelemetryObservationError(
            "telemetry observation carries no save identifier")
    if not isinstance(mod_signature, str) or not mod_signature.strip():
        raise TelemetryObservationError(
            "telemetry observation carries no mod signature")
    sample = document.get("sample")
    if not isinstance(sample, dict):
        raise TelemetryObservationError(
            "telemetry observation carries no sample")
    now = time.time() if observed_at is None else observed_at
    if age_seconds is not None:
        age = float(age_seconds)
    else:
        try:
            age = now - float(path.stat().st_mtime)
        except OSError:
            age = 0.0
    return TelemetryObservation(
        sample=sample,
        save_id=save_id.strip(),
        mod_signature=mod_signature.strip(),
        observed_at=now,
        age_seconds=max(0.0, float(age)),
        path=Path(path),
    )


def load_telemetry_observation(profile_root: Path, *,
                              max_age: float = MAX_AGE_SECONDS,
                              now: float | None = None) -> TelemetryObservation:
    """Load the telemetry observation of a profile.

    The observation is refused when it is older than ``max_age`` seconds. A
    stale document is reported as an error rather than shown as a live
    reading.
    """
    root = Path(profile_root)
    path = telemetry_document_path(root)
    document = read_telemetry_document(path)
    moment = time.time() if now is None else now
    try:
        age = moment - float(path.stat().st_mtime)
    except OSError as exc:
        raise TelemetryObservationError(
            f"telemetry observation could not be inspected: {exc}") from exc
    observation = build_observation(
        document, path=path, observed_at=moment, age_seconds=max(0.0, age))
    if observation.age_seconds > max_age:
        raise TelemetryObservationError(
            f"telemetry observation is {observation.age_seconds:.1f}s old, "
            f"above the {max_age:.1f}s freshness bound")
    return observation


def matches_profile(observation: TelemetryObservation,
                    profile) -> bool:
    """Whether an observation belongs to the given profile.

    The profile's own save identifier and mod signature are the identity of
    the world it drives. A telemetry document that carries a different one
    is from another world and must never be mixed in.
    """
    save_id = getattr(profile, "save_id", None)
    mod_signature = getattr(profile, "mod_signature", None)
    if isinstance(save_id, str) and save_id.strip():
        if observation.save_id != save_id.strip():
            return False
    if isinstance(mod_signature, str) and mod_signature.strip():
        if observation.mod_signature != mod_signature.strip():
            return False
    return True

"""Read-only reader for the observed Factorio research export.

The ``autoengineer-input_2.1.23`` mod writes one research document per
profile to::

    <profile>/script-output/autoengineer/research/current.json

The document carries the save identifier, the mod signature and the game tick
of the observation. A research view must never present an observation of a
different save, a different mod set or an arbitrarily old observation as
current, so this reader validates all three against the catalog marker of the
same profile and fails closed.

The reader performs no gameplay action and never writes to the game. It only
reads a JSON file that the game itself wrote.
"""
from __future__ import annotations

import json
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping

from research_model import ResearchDataError, ResearchModel

#: The export is refreshed by the mod every 15 real seconds. A document older
#: than this is not presented as a live observation.
MAX_AGE_SECONDS = 90.0
#: Upper bound on the research document size. The observed Pyanodons document
#: is roughly 480 KB.
MAX_DOCUMENT_BYTES = 8_000_000


class ResearchObservationError(RuntimeError):
    """Raised when a research observation cannot be trusted."""


@dataclass(frozen=True)
class ResearchObservation:
    """A validated research observation and the model built from it."""

    model: ResearchModel
    save_id: str
    mod_signature: str
    tick: int | None
    observed_at: float
    age_seconds: float
    path: Path

    @property
    def is_stale(self) -> bool:
        """Whether the observation is older than the freshness bound."""
        return self.age_seconds > MAX_AGE_SECONDS


def research_document_path(profile_root: Path) -> Path:
    """Return the expected research export path for a profile root."""
    return (Path(profile_root) / "script-output" / "autoengineer" / "research"
            / "current.json")


def catalog_marker_path(profile_root: Path) -> Path:
    """Return the catalog marker path used to cross-check the observation."""
    return (Path(profile_root) / "script-output" / "autoengineer" / "catalog"
            / "current.json")


def read_catalog_marker(profile_root: Path) -> dict | None:
    """Read the catalog marker of a profile, or ``None`` when unavailable."""
    path = catalog_marker_path(profile_root)
    try:
        if not path.is_file() or path.stat().st_size > MAX_DOCUMENT_BYTES:
            return None
        document = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return document if isinstance(document, dict) else None


def read_research_document(path: Path) -> dict:
    """Read and parse one research export document.

    Raises :class:`ResearchObservationError` when the file is missing, too
    large, not valid JSON or not an object.
    """
    path = Path(path)
    try:
        if not path.is_file():
            raise ResearchObservationError(
                f"research observation is missing: {path}")
        size = path.stat().st_size
        if size > MAX_DOCUMENT_BYTES:
            raise ResearchObservationError(
                f"research observation is {size} bytes, above the "
                f"{MAX_DOCUMENT_BYTES} byte bound")
        document = json.loads(path.read_text(encoding="utf-8"))
    except ResearchObservationError:
        raise
    except OSError as exc:
        raise ResearchObservationError(
            f"research observation could not be read: {exc}") from exc
    except ValueError as exc:
        raise ResearchObservationError(
            f"research observation is not valid JSON: {exc}") from exc
    if not isinstance(document, dict):
        raise ResearchObservationError(
            "research observation is not a JSON object")
    return document


def build_observation(document: Mapping[str, object], *, path: Path,
                      observed_at: float | None = None,
                      age_seconds: float | None = None) -> ResearchObservation:
    """Validate a research document and build the observation.

    ``document`` must carry a ``save_id`` and a ``mod_signature``; without
    them the observation cannot be attributed to a save and is rejected.
    """
    save_id = document.get("save_id")
    mod_signature = document.get("mod_signature")
    if not isinstance(save_id, str) or not save_id.strip():
        raise ResearchObservationError(
            "research observation carries no save identifier")
    if not isinstance(mod_signature, str) or not mod_signature.strip():
        raise ResearchObservationError(
            "research observation carries no mod signature")
    try:
        model = ResearchModel.from_observation(document)
    except ResearchDataError as exc:
        raise ResearchObservationError(
            f"research observation is not usable: {exc}") from exc
    now = time.time() if observed_at is None else observed_at
    if age_seconds is not None:
        age = float(age_seconds)
    else:
        # The file is the usual source of the observation age. A document
        # that was handed in directly may have no file behind it yet, so a
        # missing file is not an error; it only means the age is unknown.
        try:
            age = now - float(path.stat().st_mtime)
        except OSError:
            age = 0.0
    return ResearchObservation(
        model=model,
        save_id=save_id.strip(),
        mod_signature=mod_signature.strip(),
        tick=model.tick,
        observed_at=now,
        age_seconds=max(0.0, float(age)),
        path=Path(path),
    )


def matches_marker(observation: ResearchObservation,
                   marker: Mapping[str, object] | None) -> bool:
    """Whether an observation belongs to the same save and mod set as a marker.

    The catalog marker is written by the same mod in the same profile. When it
    is missing, or when it disagrees about the save or the mod signature, the
    observation is not confirmed against the catalog and the caller must not
    present it as a synchronized catalog observation.
    """
    if not marker:
        return False
    return (marker.get("save_id") == observation.save_id
            and marker.get("mod_signature") == observation.mod_signature)


def load_research_observation(profile_root: Path, *, require_marker: bool = True,
                              max_age: float = MAX_AGE_SECONDS,
                              now: float | None = None) -> ResearchObservation:
    """Load the research observation of a profile.

    The observation is rejected when it does not belong to the same save and
    mod set as the profile's catalog marker, or when it is older than
    ``max_age`` seconds. ``require_marker`` may be set to ``False`` to read the
    observation without the catalog marker, for example while the catalog is
    still being generated.
    """
    root = Path(profile_root)
    path = research_document_path(root)
    document = read_research_document(path)
    moment = time.time() if now is None else now
    try:
        age = moment - path.stat().st_mtime
    except OSError as exc:
        raise ResearchObservationError(
            f"research observation could not be inspected: {exc}") from exc
    observation = build_observation(
        document, path=path, observed_at=moment, age_seconds=max(0.0, age))
    if require_marker:
        marker = read_catalog_marker(root)
        if not matches_marker(observation, marker):
            raise ResearchObservationError(
                "research observation does not match the profile catalog "
                "marker (save or mod signature differs)")
    if observation.age_seconds > max_age:
        raise ResearchObservationError(
            f"research observation is {observation.age_seconds:.1f}s old, "
            f"above the {max_age:.1f}s freshness bound")
    return observation

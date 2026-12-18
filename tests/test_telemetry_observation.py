"""Tests for the single-player telemetry observation reader.

The reader is the gate between the mod's exported telemetry document and
the dashboard. These tests cover the honest-failure rules: a document from
another save, a stale document, a broken document and a missing document
must all be reported, and none of them may become a live reading.
"""
from __future__ import annotations

import json
import os
import sys
import time
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "agent"))

from telemetry_observation import (  # noqa: E402
    MAX_AGE_SECONDS,
    MAX_DOCUMENT_BYTES,
    TelemetryObservationError,
    build_observation,
    load_telemetry_observation,
    matches_profile,
    read_telemetry_document,
    telemetry_document_path,
)


def sample(**overrides) -> dict:
    """One observed telemetry sample."""
    payload = {
        "protocol": 1,
        "status": "ok",
        "tick": 1234,
        "x": 0.0,
        "y": 0.0,
        "surface": "nauvis",
        "production": {"status": "ok", "items": [], "fluids": [],
                       "partial": False},
        "power": {"status": "unavailable", "reason": "no network",
                  "unit": "joules_per_tick", "networks": [], "partial": False},
    }
    payload.update(overrides)
    return payload


def document(**overrides) -> dict:
    """One telemetry export document."""
    payload = {
        "save_id": "9464-519638285",
        "mod_signature": "base=2.1.23;autoengineer-input=2.1.23",
        "tick": 1234,
        "sample": sample(),
    }
    payload.update(overrides)
    return payload


class Profile:
    """A stand-in for a profile with a save identity."""

    def __init__(self, save_id=None, mod_signature=None):
        self.save_id = save_id
        self.mod_signature = mod_signature


class TelemetryDocumentTests(unittest.TestCase):
    """The document is read and parsed."""

    def setUp(self):
        self._tmp = TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.path = telemetry_document_path(self.root)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.addCleanup(self._tmp.cleanup)

    def _write(self, payload) -> None:
        self.path.write_text(json.dumps(payload), encoding="utf-8")

    def test_a_valid_document_is_read(self):
        self._write(document())
        loaded = read_telemetry_document(self.path)
        self.assertEqual(loaded["save_id"], "9464-519638285")

    def test_a_missing_document_is_reported(self):
        with self.assertRaises(TelemetryObservationError):
            read_telemetry_document(self.path)

    def test_broken_json_is_reported(self):
        self.path.write_text("{not json", encoding="utf-8")
        with self.assertRaises(TelemetryObservationError):
            read_telemetry_document(self.path)

    def test_a_json_array_is_reported(self):
        self.path.write_text("[1, 2, 3]", encoding="utf-8")
        with self.assertRaises(TelemetryObservationError):
            read_telemetry_document(self.path)

    def test_an_oversized_document_is_refused(self):
        self.path.write_text("x" * (MAX_DOCUMENT_BYTES + 10), encoding="utf-8")
        with self.assertRaises(TelemetryObservationError):
            read_telemetry_document(self.path)

    def test_a_document_without_a_save_id_is_refused(self):
        payload = document()
        payload.pop("save_id")
        self._write(payload)
        with self.assertRaises(TelemetryObservationError):
            load_telemetry_observation(self.root)

    def test_a_document_without_a_mod_signature_is_refused(self):
        payload = document()
        payload.pop("mod_signature")
        self._write(payload)
        with self.assertRaises(TelemetryObservationError):
            load_telemetry_observation(self.root)

    def test_a_document_without_a_sample_is_refused(self):
        payload = document()
        payload.pop("sample")
        self._write(payload)
        with self.assertRaises(TelemetryObservationError):
            load_telemetry_observation(self.root)


class FreshnessTests(unittest.TestCase):
    """A stale document is never a live reading."""

    def setUp(self):
        self._tmp = TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.path = telemetry_document_path(self.root)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.addCleanup(self._tmp.cleanup)

    def test_a_fresh_document_is_accepted(self):
        self.path.write_text(json.dumps(document()), encoding="utf-8")
        observation = load_telemetry_observation(self.root)
        self.assertFalse(observation.is_stale)
        self.assertTrue(observation.is_available)
        self.assertEqual(observation.tick, 1234)

    def test_a_stale_document_is_refused(self):
        self.path.write_text(json.dumps(document()), encoding="utf-8")
        old = time.time() - 600.0
        os.utime(self.path, (old, old))
        with self.assertRaises(TelemetryObservationError):
            load_telemetry_observation(self.root)

    def test_an_unavailable_sample_is_reported_as_unavailable(self):
        """An unavailable sample is not turned into a live reading."""
        payload = document(sample=sample(status="unavailable",
                                          reason="no_connected_player"))
        self.path.write_text(json.dumps(payload), encoding="utf-8")
        observation = load_telemetry_observation(self.root)
        self.assertFalse(observation.is_available)
        self.assertEqual(observation.sample["status"], "unavailable")

    def test_the_freshness_bound_is_the_documented_one(self):
        self.assertEqual(MAX_AGE_SECONDS, 45.0)


class ProfileIdentityTests(unittest.TestCase):
    """An observation of another save is never mixed in."""

    def setUp(self):
        self._tmp = TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)
        self.observation = build_observation(
            document(), path=Path(self.root) / "current.json")

    def test_a_matching_profile_accepts_the_observation(self):
        profile = Profile("9464-519638285",
                          "base=2.1.23;autoengineer-input=2.1.23")
        self.assertTrue(matches_profile(self.observation, profile))

    def test_another_save_is_refused(self):
        profile = Profile("other-save",
                          "base=2.1.23;autoengineer-input=2.1.23")
        self.assertFalse(matches_profile(self.observation, profile))

    def test_another_mod_set_is_refused(self):
        profile = Profile("9464-519638285", "base=2.1.23;different-mod=1.0")
        self.assertFalse(matches_profile(self.observation, profile))

    def test_a_profile_without_an_identity_accepts_the_observation(self):
        self.assertTrue(matches_profile(self.observation, Profile()))


if __name__ == "__main__":
    unittest.main()

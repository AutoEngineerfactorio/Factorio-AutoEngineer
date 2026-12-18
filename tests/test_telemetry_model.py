"""Tests for the telemetry model: flow semantics, power units and speed.

The model consumes the **live** mod document. The tests use the document
shape the ``autoengineer-input_2.1.23`` mod writes, with the corrected flow
semantics:

* ``input`` is what the factory **consumes**;
* ``output`` is what the factory **produces**;
* the rates are **per minute**, so a per-second rate is the per-minute rate
  divided by 60.
"""
from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "agent"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from production_telemetry import (  # noqa: E402
    format_accumulator,
    format_energy,
    format_power,
)
from qt_telemetry import build_model  # noqa: E402


def window(produced: float, consumed: float) -> dict:
    """One observed rate window."""
    return {
        "produced": produced,
        "consumed": consumed,
        "per_second_produced": produced / 60.0,
        "per_second_consumed": consumed / 60.0,
    }


def live_document(*, items=None, fluids=None, power=None, speed=None,
                  tick: int = 1234) -> dict:
    """One live mod telemetry document."""
    document = {
        "protocol": 1,
        "status": "ok",
        "tick": tick,
        "x": 10.0,
        "y": 20.0,
        "surface": "nauvis",
        "production": {
            "status": "ok",
            "items": items if items is not None else [],
            "item_names_sampled": len(items or []),
            "item_names_truncated": False,
            "fluids": fluids if fluids is not None else [],
            "fluid_status": "ok",
            "fluid_names_sampled": len(fluids or []),
            "fluid_names_truncated": False,
            "partial": False,
            "coverage": "the largest observed flows of this surface",
            "unit": "units_per_minute",
        },
        "power": power if power is not None else {
            "status": "unavailable",
            "reason": "no nearby readable electric network",
            "unit": "joules_per_tick",
            "networks": [],
            "partial": False,
        },
        "research": {"status": "ok", "active": False},
        "pollution": {"status": "unavailable", "coverage": "character_chunk"},
    }
    if speed is not None:
        document["speed"] = speed
    return document


def power_network(network_id: int = 1, *, maximum_production=1000.0,
                  maximum_consumption=400.0, consumption_satisfaction=1.0,
                  production_satisfaction=0.4, accumulator_energy=500.0,
                  accumulator_capacity=1000.0, tick: int = 1234) -> dict:
    """One observed electric network."""
    return {
        "network_id": network_id,
        "tick": tick,
        "maximum_production": maximum_production,
        "maximum_consumption": maximum_consumption,
        "consumption_satisfaction": consumption_satisfaction,
        "production_satisfaction": production_satisfaction,
        "accumulator_energy": accumulator_energy,
        "accumulator_capacity": accumulator_capacity,
    }


class FlowSemanticsTests(unittest.TestCase):
    """``input`` is consumption and ``output`` is production."""

    def test_the_produced_rate_is_the_output_rate(self):
        model = build_model(live_document(items=[
            {"name": "copper-ore",
             "one_minute": window(60.0, 48.0),
             "five_seconds": window(60.0, 48.0)}]))
        self.assertEqual(len(model.flows), 1)
        row = model.flows[0]
        self.assertEqual(row.produced_per_minute, 60.0)
        self.assertEqual(row.consumed_per_minute, 48.0)
        self.assertEqual(row.output_per_minute, 60.0)
        self.assertEqual(row.input_per_minute, 48.0)

    def test_the_per_second_rate_is_the_per_minute_rate_over_sixty(self):
        model = build_model(live_document(items=[
            {"name": "copper-ore",
             "one_minute": window(60.0, 48.0),
             "five_seconds": window(60.0, 48.0)}]))
        row = model.flows[0]
        self.assertAlmostEqual(row.output_per_second, 1.0)
        self.assertAlmostEqual(row.input_per_second, 0.8)

    def test_the_net_is_production_minus_consumption(self):
        model = build_model(live_document(items=[
            {"name": "copper-ore",
             "one_minute": window(60.0, 48.0),
             "five_seconds": window(60.0, 48.0)}]))
        self.assertAlmostEqual(model.flows[0].net_per_minute, 12.0)

    def test_a_consumed_more_than_produced_material_is_a_supply_gap(self):
        """The bottleneck direction is consumption above production."""
        model = build_model(live_document(items=[
            {"name": "iron-plate",
             "one_minute": window(10.0, 100.0),
             "five_seconds": window(10.0, 100.0)}]))
        self.assertTrue(model.flows[0].imbalanced)
        self.assertLess(model.flows[0].net_per_minute, 0)

    def test_an_overproduced_material_is_not_a_supply_gap(self):
        model = build_model(live_document(items=[
            {"name": "iron-plate",
             "one_minute": window(100.0, 10.0),
             "five_seconds": window(100.0, 10.0)}]))
        self.assertFalse(model.flows[0].imbalanced)
        self.assertGreater(model.flows[0].net_per_minute, 0)

    def test_a_fluid_is_kept_apart_from_the_items(self):
        model = build_model(live_document(
            items=[{"name": "iron-plate",
                    "one_minute": window(60.0, 0.0),
                    "five_seconds": window(60.0, 0.0)}],
            fluids=[{"name": "water",
                     "one_minute": window(600.0, 300.0),
                     "five_seconds": window(600.0, 300.0)}]))
        kinds = {row.name: row.kind for row in model.flows}
        self.assertEqual(kinds["iron-plate"], "item")
        self.assertEqual(kinds["water"], "fluid")

    def test_a_malformed_rate_is_unknown_not_zero(self):
        model = build_model(live_document(items=[
            {"name": "broken",
             "one_minute": {"produced": "many", "consumed": None},
             "five_seconds": window(0.0, 0.0)}]))
        self.assertEqual(model.flows, [])


class PowerModelTests(unittest.TestCase):
    """The power figures use the verified electric network fields."""

    def test_a_network_reports_its_measured_fields(self):
        model = build_model(live_document(power={
            "status": "ok", "unit": "joules_per_tick", "tick": 1234,
            "networks": [power_network()], "partial": False}))
        self.assertEqual(len(model.networks), 1)
        row = model.networks[0]
        self.assertEqual(row.network_id, 1)
        self.assertAlmostEqual(row.generation_watts, 1000.0 * 60.0)
        self.assertAlmostEqual(row.consumption_watts, 400.0 * 60.0)
        self.assertEqual(row.consumption_satisfaction, 1.0)
        self.assertEqual(row.production_satisfaction, 0.4)

    def test_an_unsatisfied_network_is_a_shortage(self):
        model = build_model(live_document(power={
            "status": "ok", "unit": "joules_per_tick", "tick": 1234,
            "networks": [power_network(consumption_satisfaction=0.8)],
            "partial": False}))
        row = model.networks[0]
        self.assertFalse(row.satisfied)
        self.assertTrue(row.is_short)

    def test_the_accumulator_charge_is_reported(self):
        model = build_model(live_document(power={
            "status": "ok", "unit": "joules_per_tick", "tick": 1234,
            "networks": [power_network(accumulator_energy=250.0,
                                       accumulator_capacity=1000.0)],
            "partial": False}))
        row = model.networks[0]
        charge = row.accumulator_charge_fraction
        self.assertIsNotNone(charge)
        self.assertAlmostEqual(charge or 0.0, 0.25)

    def test_a_network_without_an_accumulator_has_an_unknown_charge(self):
        model = build_model(live_document(power={
            "status": "ok", "unit": "joules_per_tick", "tick": 1234,
            "networks": [power_network(accumulator_energy=0.0,
                                       accumulator_capacity=0.0)],
            "partial": False}))
        self.assertIsNone(model.networks[0].accumulator_charge_fraction)

    def test_several_networks_are_kept_apart(self):
        model = build_model(live_document(power={
            "status": "ok", "unit": "joules_per_tick", "tick": 1234,
            "networks": [power_network(1), power_network(2),
                         power_network(3)],
            "partial": False}))
        self.assertEqual([row.network_id for row in model.networks], [1, 2, 3])

    def test_an_unavailable_power_is_not_a_zero_reading(self):
        model = build_model(live_document())
        self.assertEqual(model.networks, [])
        self.assertEqual(model.power_status, "unavailable")
        self.assertIn("no nearby readable electric network", model.reason)

    def test_a_corrupt_power_sample_is_rejected_not_zeroed(self):
        model = build_model(live_document(power={
            "status": "ok", "unit": "joules_per_tick", "tick": 1234,
            "networks": [{"network_id": 1, "tick": 1234}],
            "partial": False}))
        self.assertEqual(model.networks, [])
        self.assertEqual(model.power_status, "unavailable")
        self.assertTrue(model.reason)


class SpeedContextTests(unittest.TestCase):
    """The requested speed and the achieved speed stay separate."""

    def test_the_requested_speed_is_read(self):
        model = build_model(live_document(speed={
            "status": "unavailable", "requested": 4.0}))
        self.assertEqual(model.requested_speed, 4.0)
        self.assertIsNone(model.achieved_ups)

    def test_the_achieved_speed_is_read(self):
        model = build_model(live_document(speed={
            "status": "ok", "requested": 64.0, "achieved_ups": 960.0,
            "measured_over_ticks": 9600, "measured_over_seconds": 10}))
        self.assertEqual(model.requested_speed, 64.0)
        self.assertIsNotNone(model.achieved_ups)
        self.assertAlmostEqual(model.achieved_ups or 0.0, 960.0)

    def test_the_power_uses_the_achieved_tick_rate(self):
        """At an accelerated tick rate the per-tick flow is a higher power."""
        model = build_model(live_document(
            speed={"status": "ok", "requested": 16.0, "achieved_ups": 960.0},
            power={"status": "ok", "unit": "joules_per_tick", "tick": 1234,
                   "networks": [power_network()], "partial": False}))
        self.assertAlmostEqual(model.ticks_per_second, 960.0)
        self.assertAlmostEqual(model.networks[0].generation_watts,
                               1000.0 * 960.0)

    def test_an_unknown_tick_rate_falls_back_to_sixty(self):
        model = build_model(live_document(
            speed={"status": "unavailable", "requested": 16.0},
            power={"status": "ok", "unit": "joules_per_tick", "tick": 1234,
                   "networks": [power_network()], "partial": False}))
        self.assertAlmostEqual(model.ticks_per_second, 60.0)


class PowerUnitTests(unittest.TestCase):
    """The units are chosen by magnitude and never mixed."""

    def test_the_power_units(self):
        self.assertEqual(format_power(999.0), "999.0 W")
        self.assertEqual(format_power(1_500.0), "1.50 kW")
        self.assertEqual(format_power(2_500_000.0), "2.50 MW")
        self.assertEqual(format_power(3_000_000_000.0), "3.00 GW")

    def test_the_energy_units(self):
        self.assertEqual(format_energy(999.0), "999.0 J")
        self.assertEqual(format_energy(1_500.0), "1.50 kJ")
        self.assertEqual(format_energy(2_500_000.0), "2.50 MJ")
        self.assertEqual(format_energy(3_000_000_000.0), "3.00 GJ")

    def test_the_accumulator_shows_its_charge(self):
        text = format_accumulator(250_000.0, 1_000_000.0)
        self.assertIn("250.00 kJ", text)
        self.assertIn("1.00 MJ", text)
        self.assertIn("25%", text)

    def test_a_network_without_an_accumulator_says_so(self):
        self.assertIn("no accumulator", format_accumulator(0.0, 0.0))

    def test_a_negative_value_is_refused(self):
        with self.assertRaises(ValueError):
            format_power(-1.0)
        with self.assertRaises(ValueError):
            format_energy(-1.0)
        with self.assertRaises(ValueError):
            format_accumulator(-1.0, 10.0)


class MissingObservationTests(unittest.TestCase):
    """A missing observation is unknown, never zero."""

    def test_no_payload_is_unavailable(self):
        model = build_model(None)
        self.assertFalse(model.available)
        self.assertEqual(model.flows, [])
        self.assertEqual(model.networks, [])

    def test_a_stale_tick_is_rejected(self):
        document = live_document()
        model = build_model(document, tick=999)
        self.assertFalse(model.available)
        self.assertIn("tick disagrees", model.reason)

    def test_an_unavailable_document_keeps_the_reason(self):
        document = live_document()
        document["status"] = "unavailable"
        document["reason"] = "no_connected_player_with_character"
        model = build_model(document)
        self.assertFalse(model.available)
        self.assertEqual(model.reason, "no_connected_player_with_character")


if __name__ == "__main__":
    unittest.main()

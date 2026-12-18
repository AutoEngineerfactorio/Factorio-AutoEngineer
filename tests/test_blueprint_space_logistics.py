"""Observed 2.1 mixed-rocket weight and target-flow acceptance tests."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agent"))
from blueprint_space_logistics import SpaceLogisticsUnavailable, plan_mixed_rocket_cargo
from factory_blueprint_builder import FactoryBuildError, build_factory_blueprint
from test_factory_blueprint_builder import (
    AVAILABLE,
    INFRASTRUCTURE,
    make_plan,
)


def capabilities():
    return {
        "space_age_enabled": True, "mixed_payload_enabled": True,
        "rocket_silo_unlocked": True,
        "source_is_planet": True, "destination_is_platform": True,
        "game_version": "2.1.24", "source_surface": "nauvis",
        "destination_platform": "observed-platform-1",
        "rocket_payload_weight_limit": 1000,
    }


class MixedRocketTests(unittest.TestCase):
    def test_multiple_products_packed_without_overweight_rockets(self):
        cargo = [
            {"name": "iron-plate", "count": 60, "unit_weight": 10,
             "max_per_rocket": 100},
            {"name": "iron-gear-wheel", "count": 25, "unit_weight": 20,
             "max_per_rocket": 100},
        ]
        result = plan_mixed_rocket_cargo(cargo, capabilities())
        self.assertEqual(result["rocket_count"], 2)
        self.assertEqual(result["total_payload_weight"], 1100)
        self.assertTrue(all(row["total_weight"] <= 1000
                            for row in result["manifests"]))
        self.assertEqual(sum(row["items"].get("iron-plate", 0)
                             for row in result["manifests"]), 60)
        self.assertEqual(sum(row["items"].get("iron-gear-wheel", 0)
                             for row in result["manifests"]), 25)
        self.assertEqual(result["launches_and_delivery"], "not_verified")

    def test_unobserved_or_unresearched_space_cargo_refused(self):
        cargo = [{"name": "iron-plate", "count": 1,
                  "unit_weight": 10, "max_per_rocket": 100}]
        for delta in (
            {"space_age_enabled": False},
            {"rocket_silo_unlocked": False},
            {"mixed_payload_enabled": False},
            {"game_version": "2.0.77"},
            {"rocket_payload_weight_limit": None},
            {"destination_platform": None},
        ):
            with self.subTest(delta=delta), self.assertRaises(SpaceLogisticsUnavailable):
                plan_mixed_rocket_cargo(cargo, {**capabilities(), **delta})

    def test_factory_integration_requires_produced_items(self):
        cargo = [{"name": "iron-gear-wheel", "count": 50,
                  "unit_weight": 20, "max_per_rocket": 100}]
        built = build_factory_blueprint(
            make_plan(), infrastructure=INFRASTRUCTURE,
            available_items=set(AVAILABLE),
            space_delivery={"cargo": cargo, "capabilities": capabilities()})
        self.assertEqual(built.space_logistics["rocket_count"], 1)
        self.assertEqual(built.summary()["space_logistics_preflight"]["status"],
                         "observed_mixed_rocket_capacity_only")
        with self.assertRaisesRegex(FactoryBuildError, "observed factory item products"):
            build_factory_blueprint(
                make_plan(), infrastructure=INFRASTRUCTURE,
                available_items=set(AVAILABLE),
                space_delivery={
                    "cargo": [{**cargo[0], "name": "unrelated"}],
                    "capabilities": capabilities()})

    def test_missing_item_weight_cannot_be_assumed(self):
        with self.assertRaisesRegex(SpaceLogisticsUnavailable, "weight"):
            plan_mixed_rocket_cargo(
                [{"name": "iron-plate", "count": 12, "max_per_rocket": 100}],
                capabilities())


if __name__ == "__main__":
    unittest.main()

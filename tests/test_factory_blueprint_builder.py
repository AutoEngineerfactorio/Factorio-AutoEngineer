"""Regression tests for the multi-stage factory blueprint builder."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agent"))

from blueprint_document import decode
from factory_blueprint_builder import FactoryBuildError, _place_stage, build_factory_blueprint
from factory_stage_planner import plan_factory

IRON_RECIPE = {
    "name": "iron-plate", "enabled": True, "hidden": False,
    "category": "smelting", "categories": ["smelting"], "crafting_time": 1.0,
    "ingredients": [{"name": "iron-ore", "type": "item", "amount": 1}],
    "products": [{"name": "iron-plate", "type": "item", "amount": 1}],
    "unlock_technologies": {},
}
GEAR_RECIPE = {
    "name": "iron-gear-wheel", "enabled": True, "hidden": False,
    "category": "crafting", "categories": ["crafting"], "crafting_time": 0.5,
    "ingredients": [{"name": "iron-plate", "type": "item", "amount": 2}],
    "products": [{"name": "iron-gear-wheel", "type": "item", "amount": 1}],
    "unlock_technologies": {},
}
FURNACE = {
    "name": "stone-furnace", "placed_by": "stone-furnace",
    "size": {"width": 2, "height": 2}, "crafting_speed": 1.0,
    "energy_usage": 200000.0, "crafting_categories": ["smelting"],
    "module_slots": 0, "fluid_boxes": [],
}
ASM = {
    "name": "assembling-machine-1", "placed_by": "assembling-machine-1",
    "size": {"width": 3, "height": 3}, "crafting_speed": 1.0,
    "energy_usage": 75000.0,
    "crafting_categories": ["crafting", "advanced-crafting"],
    "module_slots": 0, "fluid_boxes": [],
}
BELT = {
    "name": "transport-belt", "placed_by": "transport-belt", "type": "transport-belt",
    "size": {"width": 1, "height": 1}, "belt_speed": 0.03125,
}
INSERTER = {
    "name": "inserter", "placed_by": "inserter", "type": "inserter",
    "size": {"width": 1, "height": 1},
    "inserter_pickup_position": {"x": 0, "y": -1},
    "inserter_drop_position": {"x": 0, "y": 1},
}
INFRASTRUCTURE = [BELT, INSERTER]
AVAILABLE = {"stone-furnace", "assembling-machine-1", "transport-belt",
             "inserter"}


def make_plan(**overrides):
    """Return a two-stage factory plan."""
    kwargs = {
        "recipes": [IRON_RECIPE, GEAR_RECIPE],
        "machines": [FURNACE, ASM],
        "selected": {"iron-plate": 60.0, "iron-gear-wheel": 30.0},
        "machine_of_recipe": {
            "iron-plate": "stone-furnace",
            "iron-gear-wheel": "assembling-machine-1",
        },
        "source_fingerprint": "poly31x131-v1:1-2",
        "game_version": "2.1.23",
        "target": "iron-gear-wheel",
        "target_type": "item",
        "target_per_minute": 30.0,
    }
    kwargs.update(overrides)
    return plan_factory(**kwargs)


class FactoryBuilderTests(unittest.TestCase):
    """The builder must produce a connected multi-stage blueprint."""

    def build(self, **overrides):
        """Build a factory from a two-stage plan."""
        plan = make_plan(**overrides)
        return build_factory_blueprint(
            plan, infrastructure=INFRASTRUCTURE,
            available_items=set(AVAILABLE))

    def test_explicit_observed_circuit_links_survive_factory_roundtrip(self):
        machines = [
            {**FURNACE, "circuit_wire_max_distance": 100,
             "circuit_connectors": {"output": {"red": 1, "green": 2}}},
            {**ASM, "circuit_wire_max_distance": 100,
             "circuit_connectors": {"input": {"red": 3, "green": 4}}},
        ]
        base = make_plan(machines=machines)
        initial = build_factory_blueprint(
            base, infrastructure=INFRASTRUCTURE,
            available_items=set(AVAILABLE))
        by_name = {}
        for entity in initial.document["blueprint"]["entities"]:
            by_name.setdefault(entity["name"], entity["entity_number"])
        link = {"source_entity": by_name["stone-furnace"],
                "target_entity": by_name["assembling-machine-1"],
                "source_connector": "output", "target_connector": "input",
                "wire": "red"}
        result = build_factory_blueprint(
            base, infrastructure=INFRASTRUCTURE,
            available_items=set(AVAILABLE), circuit_links=[link])
        self.assertIn([link["source_entity"], 1, link["target_entity"], 3],
                      result.document["blueprint"]["wires"])
        self.assertEqual(result.circuit["wire_count"], 1)
        self.assertEqual(result.circuit["signals"], "not_verified")
        self.assertEqual(decode(result.exchange), result.document)

    def test_missing_circuit_prototype_is_rejected_not_guessed(self):
        base = make_plan()
        initial = build_factory_blueprint(
            base, infrastructure=INFRASTRUCTURE,
            available_items=set(AVAILABLE))
        entries = initial.document["blueprint"]["entities"]
        with self.assertRaisesRegex(FactoryBuildError, "Circuit connectivity"):
            build_factory_blueprint(
                base, infrastructure=INFRASTRUCTURE,
                available_items=set(AVAILABLE),
                circuit_links=[{"source_entity": entries[0]["entity_number"],
                                "target_entity": entries[1]["entity_number"],
                                "wire": "green",
                                "source_connector": "output",
                                "target_connector": "input"}])

    def test_stage_layout_uses_absolute_world_coordinates(self):
        stage = make_plan().stages[0]
        placements, layout = _place_stage(stage, 7, 30, 2, 1, 100)
        self.assertEqual(len(layout.placements), len(placements))
        for placed, row in zip(placements, layout.placements):
            self.assertEqual(placed.entity_number, row.entity_number)
            self.assertEqual(placed.position, row.position)
            self.assertGreaterEqual(row.position["y"], 30)
            self.assertGreaterEqual(row.position["x"], 7)

    def test_builds_a_multi_stage_blueprint(self):
        build = self.build()
        entities = build.document["blueprint"]["entities"]
        self.assertGreater(len(entities), 2)
        names = {row["name"] for row in entities}
        self.assertIn("stone-furnace", names)
        self.assertIn("assembling-machine-1", names)
        self.assertIn("transport-belt", names)

    def test_slow_belt_produces_independent_high_rate_machine_lanes(self):
        slow = dict(BELT)
        slow["name"] = "slow-belt"
        slow["belt_speed"] = 0.002
        built = build_factory_blueprint(
            make_plan(), infrastructure=[slow, INSERTER],
            available_items={"stone-furnace", "assembling-machine-1",
                             "slow-belt", "inserter"},
            columns=2, stage_gap=20)
        relevant = [c for c in built.connections
                    if c["material"] == "item:iron-plate"
                    and c["role"] == "ingredient"]
        self.assertGreaterEqual(len(relevant), 2)
        self.assertEqual(len({tuple(c["source_inserter"]) for c in relevant}),
                         len(relevant))
        self.assertEqual(len({tuple(c["target_inserter"]) for c in relevant}),
                         len(relevant))
        capacity = slow["belt_speed"]*60*8
        self.assertTrue(all(c["per_minute"]/60 <= capacity+1e-9
                            for c in relevant))

    def test_document_round_trips_through_the_codec(self):
        build = self.build()
        self.assertEqual(decode(build.exchange), build.document)

    def test_geometry_preflight_passes(self):
        build = self.build()
        self.assertEqual(build.geometry["status"], "geometry_validated")
        self.assertEqual(build.geometry["errors"], [])

    def test_entity_numbers_are_unique(self):
        build = self.build()
        numbers = [row["entity_number"]
                   for row in build.document["blueprint"]["entities"]]
        self.assertEqual(len(numbers), len(set(numbers)))
        self.assertTrue(all(number > 0 for number in numbers))

    def test_no_two_entities_share_a_tile(self):
        build = self.build()
        seen: dict[tuple[int, int], str] = {}
        for row in build.document["blueprint"]["entities"]:
            x = int(row["position"]["x"] - .5)
            y = int(row["position"]["y"] - .5)
            key = (x, y)
            self.assertNotIn(key, seen,
                             f"tile {key} used by {seen.get(key)} and {row}")
            seen[key] = row["name"]

    def test_every_stage_is_reported(self):
        build = self.build()
        self.assertEqual(len(build.stages), 2)
        recipes = {stage["recipe"] for stage in build.stages}
        self.assertEqual(recipes, {"iron-plate", "iron-gear-wheel"})

    def test_intermediate_material_is_connected_between_stages(self):
        build = self.build()
        connections = [row for row in build.connections
                       if row["material"] == "item:iron-plate"]
        self.assertEqual(len(connections), 1)
        connection = connections[0]
        self.assertEqual(connection["from_stage"], "iron-plate@stone-furnace")
        self.assertEqual(connection["to_stage"],
                         "iron-gear-wheel@assembling-machine-1")

    def test_connection_carries_the_observed_rate(self):
        build = self.build()
        connection = next(row for row in build.connections
                          if row["material"] == "item:iron-plate")
        # 30 gears/min need 60 plates/min.
        self.assertAlmostEqual(connection["per_minute"], 60.0)

    def test_belts_exist_for_every_item_connection(self):
        build = self.build()
        belts = [row for row in build.document["blueprint"]["entities"]
                 if row["name"] == "transport-belt"]
        self.assertGreaterEqual(len(belts), 1)
        for belt in belts:
            self.assertIn("direction", belt)

    def test_belt_directions_are_cardinal(self):
        build = self.build()
        allowed = {0, 4, 8, 12}
        for belt in build.document["blueprint"]["entities"]:
            if belt["name"] == "transport-belt":
                self.assertIn(belt["direction"], allowed)

    def test_throughput_preflight_reports_capacity(self):
        build = self.build()
        self.assertIn(build.throughput["status"],
                      ("theoretical_belt_capacity_only", "no_item_routes"))

    def test_warnings_state_the_item_port_rule_is_not_live_verified(self):
        build = self.build()
        text = " ".join(build.warnings)
        self.assertIn("NOT live verified", text)

    def test_warnings_do_not_claim_implemented_splitters_are_missing(self):
        build = self.build()
        warnings = " ".join(build.warnings)
        self.assertIn("Splitter and underground-belt topology is emitted", warnings)
        self.assertIn("NOT live verified", warnings)
        self.assertNotIn("topologies are not implemented", warnings)

    def test_status_does_not_claim_physical_completion(self):
        build = self.build()
        self.assertNotIn("complete", build.status)
        self.assertNotIn("verified", build.status)

    def test_summary_is_json_safe(self):
        build = self.build()
        summary = build.summary()
        self.assertIn("stage_count", summary)
        self.assertIn("geometry_preflight", summary)

    def test_missing_infrastructure_is_refused(self):
        with self.assertRaises(FactoryBuildError):
            build_factory_blueprint(
                make_plan(), infrastructure=[], available_items=set(AVAILABLE))

    def test_missing_available_items_is_refused(self):
        with self.assertRaises(FactoryBuildError):
            build_factory_blueprint(
                make_plan(), infrastructure=INFRASTRUCTURE, available_items=set())

    def test_inserter_without_observed_ports_is_refused(self):
        broken = dict(INSERTER)
        broken.pop("inserter_pickup_position")
        with self.assertRaises(FactoryBuildError):
            build_factory_blueprint(
                make_plan(), infrastructure=[BELT, broken],
                available_items=set(AVAILABLE))

    def test_inserter_without_available_placing_item_is_refused(self):
        with self.assertRaises(FactoryBuildError):
            build_factory_blueprint(
                make_plan(), infrastructure=INFRASTRUCTURE,
                available_items={"stone-furnace", "assembling-machine-1",
                                 "transport-belt"})

    def test_material_without_a_producer_gets_an_external_supply(self):
        # The gear stage consumes iron-plate, but no stage produces it, so
        # the factory must show a real external supply boundary.
        build = build_factory_blueprint(
            make_plan(selected={"iron-gear-wheel": 30.0},
                      machine_of_recipe={
                          "iron-gear-wheel": "assembling-machine-1"}),
            infrastructure=INFRASTRUCTURE, available_items=set(AVAILABLE))
        supplies = [row for row in build.connections
                    if row["role"] == "external_supply"]
        self.assertEqual(len(supplies), 1)
        self.assertEqual(supplies[0]["material"], "item:iron-plate")
        self.assertEqual(supplies[0]["from_stage"], "external")

    def test_material_without_a_consumer_gets_an_external_output(self):
        # The furnace produces iron-plate, but no stage consumes it, so the
        # factory must show a real external output boundary.
        build = build_factory_blueprint(
            make_plan(selected={"iron-plate": 60.0},
                      machine_of_recipe={"iron-plate": "stone-furnace"}),
            infrastructure=INFRASTRUCTURE, available_items=set(AVAILABLE))
        outputs = [row for row in build.connections
                   if row["role"] == "external_output"]
        self.assertEqual(len(outputs), 1)
        self.assertEqual(outputs[0]["material"], "item:iron-plate")
        self.assertEqual(outputs[0]["to_stage"], "external")

    def test_every_material_has_a_physical_destination(self):
        build = self.build()
        roles = {row["role"] for row in build.connections}
        self.assertTrue(roles.issubset({
            "ingredient", "product", "external_supply", "external_output"}))
        # Every raw input and every finished product has a boundary.
        materials = {row["material"] for row in build.connections}
        self.assertIn("item:iron-ore", materials)
        self.assertIn("item:iron-gear-wheel", materials)

    def test_bad_columns_are_refused(self):
        for bad in (0, 99, "4"):
            with self.subTest(columns=bad):
                with self.assertRaises(FactoryBuildError):
                    build_factory_blueprint(
                        make_plan(), infrastructure=INFRASTRUCTURE,
                        available_items=set(AVAILABLE),
                        columns=bad)  # type: ignore[arg-type]

    def test_bad_stage_gap_is_refused(self):
        with self.assertRaises(FactoryBuildError):
            build_factory_blueprint(
                make_plan(), infrastructure=INFRASTRUCTURE,
                available_items=set(AVAILABLE), stage_gap=0)

    def test_build_is_deterministic(self):
        first = self.build()
        second = self.build()
        self.assertEqual(first.exchange, second.exchange)


if __name__ == "__main__":
    unittest.main()

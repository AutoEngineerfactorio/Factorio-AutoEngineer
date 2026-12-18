"""Observed fluid stubs can join without crossing distinct fluid networks."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agent"))
from blueprint_fluid_network import join_fluid_stubs
from blueprint_grid_router import PathUnavailable


def endpoint(fluid, x, y):
    return {"fluid": fluid, "position": {"x": x + .5, "y": y + .5}}


class FluidNetworkTests(unittest.TestCase):
    def test_two_same_fluid_stubs_connect_around_obstacle(self):
        endpoints = [endpoint("water", 0, 0), endpoint("water", 5, 0)]
        result = join_fluid_stubs(endpoints, {(2, 0), (0, 0), (5, 0)},
                                  pipe_name="mod-pipe", first_entity_number=11)
        self.assertEqual(result["networks"][0]["status"], "pipe_geometry_connected")
        self.assertGreater(len(result["entities"]), 3)
        self.assertNotIn((2, 0), {(int(e["position"]["x"] - .5),
                                    int(e["position"]["y"] - .5))
                                   for e in result["entities"]})
        self.assertEqual(result["game_buildability"], "not_verified")

    def test_long_route_does_not_place_pump_on_occupied_terminal(self):
        result = join_fluid_stubs(
            [endpoint("water", 0, 0), endpoint("water", 14, 0)],
            {(0, 0), (14, 0)}, pipe_name="pipe", pump_name="pump",
            first_entity_number=1)
        self.assertFalse(any(e["name"] == "pump" for e in result["entities"]))
        self.assertEqual(result["pump_count"], 0)

    def test_distinct_fluids_cannot_share_terminal(self):
        with self.assertRaises(PathUnavailable):
            join_fluid_stubs([endpoint("water", 0, 0), endpoint("oil", 0, 0)],
                             set(), pipe_name="pipe", first_entity_number=1)

    def test_different_fluids_adjacent_terminals_are_refused(self):
        with self.assertRaisesRegex(PathUnavailable, "touch"):
            join_fluid_stubs([endpoint("water", 0, 0), endpoint("oil", 1, 0)],
                             {(0, 0), (1, 0)}, pipe_name="pipe",
                             first_entity_number=1)

    def test_observed_directional_pump_replaces_two_pipes(self):
        pump = {
            "size": {"width": 1, "height": 2},
            "fluid_ports": [
                {"production_type": "input", "flow_direction": "input",
                 "positions": [{"x": 0, "y": -1.5}]},
                {"production_type": "output", "flow_direction": "output",
                 "positions": [{"x": 0, "y": 1.5}]},
            ],
        }
        result = join_fluid_stubs(
            [endpoint("water", 0, 0), endpoint("water", 0, 14)],
            {(0, 0), (0, 14)}, pipe_name="pipe",
            pump_name="test-pump", pump_prototype=pump,
            first_entity_number=50)
        pumps = [e for e in result["entities"] if e["name"] == "test-pump"]
        self.assertEqual(len(pumps), 1)
        self.assertEqual(result["pump_count"], 1)
        used = set()
        for entity in result["entities"]:
            x, y = entity["position"]["x"], entity["position"]["y"]
            if entity["name"] == "test-pump":
                cells = {(int(x-.5), int(y-1)), (int(x-.5), int(y))}
            else:
                cells = {(int(x-.5), int(y-.5))}
            self.assertFalse(used & cells)
            used.update(cells)

    def test_observed_tank_port_and_footprint_are_respected(self):
        tank = {
            "name": "test-tank", "size": {"width": 3, "height": 3},
            "fluid_ports": [{
                "production_type": "input-output",
                "flow_direction": "input-output",
                "positions": [{"x": 0, "y": -2}],
            }],
        }
        output = endpoint("water", 0, 0)
        output["kind"] = "output"
        result = join_fluid_stubs(
            [output], {(0, 0)}, pipe_name="pipe",
            storage_name="test-tank", storage_prototype=tank,
            first_entity_number=10)
        self.assertEqual(result["networks"][0]["status"],
                         "fluid_storage_destination")
        self.assertEqual(result["entities"][0]["name"], "test-tank")
        entities = result["entities"]
        self.assertEqual([e["entity_number"] for e in entities],
                         list(range(10, 10+len(entities))))
        tank_at = entities[0]["position"]
        left = int(tank_at["x"]-1.5)
        top = int(tank_at["y"]-1.5)
        body = {(left+x, top+y) for x in range(3) for y in range(3)}
        self.assertNotIn((0, 0), body)
        for pipe in entities[1:]:
            cell = (int(pipe["position"]["x"]-.5),
                    int(pipe["position"]["y"]-.5))
            self.assertNotIn(cell, body)

    def test_unobserved_tank_never_placed_as_one_tile(self):
        output = endpoint("water", 0, 0)
        output["kind"] = "output"
        result = join_fluid_stubs(
            [output], {(0, 0)}, pipe_name="pipe",
            storage_name="unobserved-tank", first_entity_number=1)
        self.assertEqual(result["entities"], [])
        self.assertIn("water", result["missing_supply_or_sink"])

    def test_input_fluid_is_not_satisfied_by_empty_tank(self):
        end = endpoint("water", 0, 0)
        end["kind"] = "input"
        tank = {"size": {"width": 3, "height": 3},
                "fluid_ports": [{
                    "production_type": "input-output",
                    "flow_direction": "input-output",
                    "positions": [{"x": 0, "y": -2}]}]}
        result = join_fluid_stubs(
            [end], {(0, 0)}, pipe_name="pipe",
            storage_name="tank", storage_prototype=tank,
            first_entity_number=1)
        self.assertEqual(result["entities"], [])
        self.assertIn("water", result["missing_supply_or_sink"])

    def test_unmatched_fluid_port_needs_external_source(self):
        result = join_fluid_stubs([endpoint("water", 0, 0)], {(0, 0)},
                                  pipe_name="pipe", first_entity_number=1)
        self.assertEqual(result["networks"][0]["status"],
                         "external_supply_or_sink_required")


if __name__ == "__main__":
    unittest.main()

"""The arena: a player designs a layout, the game measures it, every attempt is kept."""
from __future__ import annotations

import json
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agent"))

import blueprint_arena as arena  # noqa: E402

PARTS = {
    "game_version": "2.1.25",
    "recipes": [
        {"name": "iron-gear-wheel", "category": "crafting", "crafting_time": 0.5,
         "ingredients": [{"name": "iron-plate", "amount": 2}],
         "products": [{"name": "iron-gear-wheel", "amount": 1}]},
        {"name": "iron-plate", "category": "smelting", "crafting_time": 3.2,
         "ingredients": [{"name": "iron-ore", "amount": 1}],
         "products": [{"name": "iron-plate", "amount": 1}]}],
    "machines": [
        {"name": "assembling-machine-2", "energy_source": "electric", "size": {"width": 3, "height": 3},
         "crafting_speed": 0.75, "crafting_categories": ["crafting"]},
        {"name": "burner-machine", "energy_source": "burner", "size": {"width": 3, "height": 3},
         "crafting_speed": 1, "crafting_categories": ["crafting"]}],
    "infrastructure": [
        {"name": "transport-belt", "type": "transport-belt", "size": {"width": 1, "height": 1},
         "belt_speed": 0.03125},
        {"name": "inserter", "type": "inserter", "size": {"width": 1, "height": 1},
         "inserter_pickup_position": {"x": 0, "y": -1}},
        {"name": "medium-electric-pole", "type": "electric-pole", "size": {"width": 1, "height": 1},
         "supply_area_distance": 3.5, "max_wire_distance": 9},
        {"name": "small-electric-pole", "type": "electric-pole", "size": {"width": 1, "height": 1},
         "supply_area_distance": 2.5, "max_wire_distance": 7.5}],
}
BASELINE = {"status": "ok", "blueprint": "0eNpb", "inputs": [], "outputs": [],
            "stages": [{"recipe": "iron-gear-wheel", "machine": "assembling-machine-2", "count": 1}],
            "document": {"blueprint": {"entities": []}}}
TASK = arena.Task("iron-gear-wheel", 30.0, None, PARTS, BASELINE, ("iron-plate",))

GOOD = {
    "entities": [
        {"name": "assembling-machine-2", "x": 0, "y": 0, "recipe": "iron-gear-wheel"},
        {"name": "transport-belt", "x": -4, "y": 1, "direction": "east"},
        {"name": "transport-belt", "x": -3, "y": 1, "direction": "east"},
        {"name": "transport-belt", "x": -2, "y": 1, "direction": "east"},
        {"name": "inserter", "x": -1, "y": 1, "pickup": "west"},
        {"name": "inserter", "x": 3, "y": 1, "pickup": "west"},
        {"name": "transport-belt", "x": 4, "y": 1, "direction": "east"},
        {"name": "transport-belt", "x": 5, "y": 1, "direction": "east"},
        {"name": "medium-electric-pole", "x": 1, "y": 3}],
    "inputs": [{"x": -4, "y": 1, "items": ["iron-plate"]}],
    "outputs": [{"x": 5, "y": 1, "item": "iron-gear-wheel"}]}


def changed(**edits):
    design = json.loads(json.dumps(GOOD))
    design.update(edits)
    return json.dumps(design)


def passing(jobs, game):
    return {"results": [{"id": job["id"], "per_minute": job["per_minute"], "placed": job["expected"],
                         "recipes": {"iron-gear-wheel": {"working": 1}}} for job in jobs]}


def starved(jobs, game):
    return {"results": [{"id": job["id"], "per_minute": 5.0, "placed": job["expected"],
                         "statuses": {"waiting_for_source_items": 1},
                         "recipes": {"iron-gear-wheel": {"waiting_for_source_items": 1}}}
                        for job in jobs]}


class ReadingTests(unittest.TestCase):
    def read(self, reply):
        return arena.read_design(reply, TASK)

    def test_a_good_design_becomes_a_blueprint(self):
        design, issues = self.read(json.dumps(GOOD))
        self.assertEqual(issues, [])
        assert design is not None
        self.assertEqual(design.machines, 1)
        machine = design.entities[0]
        self.assertEqual(machine["position"], {"x": 1.5, "y": 1.5})
        inserter = design.entities[4]
        self.assertEqual(inserter["direction"], 12)          # picks from the west
        self.assertEqual(design.outputs, [{"item": "iron-gear-wheel", "kind": "belt", "x": 5, "y": 1}])
        job = arena.job_for_design(design, TASK)
        self.assertEqual(job["expected"], 9)
        self.assertEqual(job["recipes"], ["iron-gear-wheel"])

    def test_the_answer_may_be_wrapped_in_thinking_and_a_fence(self):
        reply = "<think>hmm {not json}</think>\nHere:\n```json\n" + json.dumps(GOOD) + "\n```"
        self.assertEqual(self.read(reply)[1], [])

    def test_every_mistake_is_named(self):
        cases = {
            "unknown": changed(entities=GOOD["entities"] + [{"name": "magic", "x": 9, "y": 9}]),
            "overlap": changed(entities=GOOD["entities"] + [
                {"name": "transport-belt", "x": 1, "y": 1, "direction": "east"}]),
            "recipe": changed(entities=[{**GOOD["entities"][0], "recipe": "iron-plate"}]
                              + GOOD["entities"][1:]),
            "no recipe": changed(entities=[{"name": "assembling-machine-2", "x": 0, "y": 0}]
                                 + GOOD["entities"][1:]),
            "burner": changed(entities=[{"name": "burner-machine", "x": 0, "y": 0,
                                         "recipe": "iron-gear-wheel"}] + GOOD["entities"][1:]),
            "no pole": changed(entities=GOOD["entities"][:-1]),
            "direction": changed(entities=GOOD["entities"] + [{"name": "transport-belt", "x": 9, "y": 9}]),
            "pickup": changed(entities=GOOD["entities"] + [{"name": "inserter", "x": 9, "y": 9}]),
            "far": changed(entities=GOOD["entities"] + [
                {"name": "transport-belt", "x": 500, "y": 0, "direction": "east"}]),
            "fraction": changed(entities=GOOD["entities"] + [
                {"name": "transport-belt", "x": 1.5, "y": 9, "direction": "east"}]),
        }
        words = {"unknown": "unknown entity", "overlap": "overlaps", "recipe": "cannot make",
                 "no recipe": "needs a recipe", "burner": "unknown entity", "no pole": "no electric pole",
                 "direction": "needs a direction", "pickup": "needs pickup", "far": "outside",
                 "fraction": "whole numbers"}
        for name, reply in cases.items():
            design, issues = self.read(reply)
            self.assertIsNone(design, name)
            self.assertTrue(any(words[name] in issue for issue in issues), (name, issues))

    def test_ports_must_sit_on_belts_with_room_for_the_game(self):
        cases = {
            "not a belt": ({"inputs": [{"x": 0, "y": 0, "items": ["iron-plate"]}]}, "no belt"),
            "no room behind": ({"inputs": [{"x": -3, "y": 1, "items": ["iron-plate"]}]}, "must be empty"),
            "no room ahead": ({"outputs": [{"x": 4, "y": 1, "item": "iron-gear-wheel"}]}, "must be empty"),
            "not raw": ({"inputs": [{"x": -4, "y": 1, "items": ["iron-ore"]}]}, "one or two of"),
            "wrong product": ({"outputs": [{"x": 5, "y": 1, "item": "iron-plate"}]}, "no output carries"),
            "no inputs": ({"inputs": []}, "at least one belt"),
        }
        for name, (edit, word) in cases.items():
            design, issues = self.read(changed(**edit))
            self.assertIsNone(design, name)
            self.assertTrue(any(word in issue for issue in issues), (name, issues))

    def test_garbage_is_reported(self):
        self.assertIn("not valid JSON", self.read("I would use two assemblers")[1][0])
        self.assertIn("entities", self.read("{}")[1][0])

    def test_poles_are_joined_when_they_can_reach(self):
        poles = [{"name": "medium-electric-pole", "position": {"x": x, "y": 0.5}} for x in (0.5, 6.5, 40.5)]
        wires = arena._wire(poles, PARTS["infrastructure"])
        self.assertEqual(wires, [[2, 5, 1, 5]])            # the third is out of reach

    def test_the_picture_shows_what_was_built(self):
        design, _ = self.read(json.dumps(GOOD))
        assert design is not None
        text = arena.picture(design)
        self.assertIn("A=iron-gear-wheel", text)
        self.assertIn(">>>iAAAi>>", text.replace("\n", "|").split("|")[2].replace(".", ""))

    def test_the_prompt_lists_only_what_can_be_used(self):
        text = arena.system_prompt(TASK)
        self.assertIn("assembling-machine-2", text)
        self.assertNotIn("burner-machine", text)
        self.assertIn("iron-plate", text)
        self.assertIn("30 iron-gear-wheel per minute", text)


class PlayingTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.database = Path(folder.name) / "arena.sqlite"
        self.seen: list[list[dict]] = []

    def player(self, replies):
        queue = list(replies)

        def play(messages):
            self.seen.append([dict(message) for message in messages])
            return queue.pop(0)
        return play

    def rows(self):
        connection = sqlite3.connect(self.database)
        try:
            return connection.execute(
                "SELECT player, attempt, status, reason, measured, machines FROM arena").fetchall()
        finally:
            connection.close()

    def play(self, replies, tester, **extra):
        return arena.play_task(TASK, self.player(replies), self.database, run="r", name="fake",
                               tester=tester, baseline=False, **extra)

    def test_a_mistake_is_fed_back_and_the_fix_is_measured(self):
        result = self.play(["no idea", json.dumps(GOOD)], passing)
        self.assertEqual(result, {"status": "pass", "attempts": 2})
        self.assertEqual([row[:3] for row in self.rows()],
                         [("fake", 1, "invalid"), ("fake", 2, "pass")])
        self.assertIn("Not valid yet", self.seen[1][-1]["content"])
        self.assertIn("not valid JSON", self.seen[1][-1]["content"])

    def test_a_slow_design_is_shown_to_the_player_with_its_picture(self):
        result = self.play([json.dumps(GOOD), json.dumps(GOOD)], starved, attempts=2)
        self.assertEqual(result, {"status": "fail", "attempts": 2})
        feedback = self.seen[1][-1]["content"]
        self.assertIn("made 5 of 30 per minute", feedback)
        self.assertIn("waiting_for_source_items", feedback)
        self.assertIn("A=iron-gear-wheel", feedback)
        rows = self.rows()
        self.assertEqual((rows[0][2], rows[0][4], rows[0][5]), ("fail", 5.0, 1))

    def test_the_generator_is_measured_as_the_yardstick(self):
        baseline = dict(BASELINE, blueprint="x", inputs=[{"items": ["iron-plate"], "kind": "belt", "x": 0, "y": 0}],
                        outputs=[{"item": "iron-gear-wheel", "kind": "belt", "x": 1, "y": 0}],
                        document={"blueprint": {"entities": [{"name": "a"}] * 7}})
        task = arena.Task("iron-gear-wheel", 30.0, None, PARTS, baseline, ("iron-plate",))
        job = {"id": "g1", "item": "iron-gear-wheel", "per_minute": 30.0, "expected": 7,
               "width": 9, "height": 9}
        with mock.patch.object(arena, "_baseline_job", return_value=job):
            arena.play_task(task, self.player([json.dumps(GOOD)]), self.database, run="r",
                            name="fake", tester=passing, attempts=1)
        first = self.rows()[0]
        self.assertEqual((first[0], first[1], first[2]), ("generator", 0, "pass"))

    def test_a_player_who_cannot_be_reached_stops_the_run(self):
        def gone(messages):
            raise arena.ArenaError("the local AI is not answering")
        with self.assertRaises(arena.ArenaError):
            arena.play_task(TASK, gone, self.database, run="r", name="fake", tester=passing,
                            baseline=False)

    def test_tasks_the_generator_cannot_do_with_belts_are_left_out(self):
        piped = dict(BASELINE, inputs=[{"items": ["water"], "kind": "pipe", "x": 0, "y": 0}], outputs=[])
        with mock.patch.object(arena, "build", return_value=piped):
            self.assertIsNone(arena.make_task({}, "x", 30))
        with mock.patch.object(arena, "build", return_value={"status": "unsupported"}):
            self.assertIsNone(arena.make_task({}, "x", 30))
        with mock.patch.object(arena, "catalog_for", return_value=PARTS), \
                mock.patch.object(arena, "build", return_value=dict(
                    BASELINE, copies=1, inputs=[{"items": ["iron-plate"], "kind": "belt"}],
                    outputs=[{"item": "x", "kind": "belt"}])):
            task = arena.make_task({}, "iron-gear-wheel", 30)
        assert task is not None
        self.assertEqual(task.raw, ("iron-plate",))


FLUID_PARTS = {
    **PARTS,
    "recipes": [{"name": "lubricant", "category": "chemistry", "crafting_time": 1,
                 "ingredients": [{"name": "heavy-oil", "type": "fluid", "amount": 10, "fluidbox_index": 1}],
                 "products": [{"name": "lubricant", "type": "fluid", "amount": 10}]}],
    "machines": [{"name": "chemical-plant", "energy_source": "electric", "size": {"width": 3, "height": 3},
                  "crafting_speed": 1, "crafting_categories": ["chemistry"],
                  "fluid_ports": [
                      {"production_type": "input", "direction": 0, "positions": [{"x": -1, "y": -1}]},
                      {"production_type": "output", "direction": 8, "positions": [{"x": 1, "y": 1}]}]}],
    "infrastructure": [*PARTS["infrastructure"],
                       {"name": "pipe", "type": "pipe", "size": {"width": 1, "height": 1}},
                       {"name": "pipe-to-ground", "type": "pipe-to-ground", "max_distance": 10,
                        "size": {"width": 1, "height": 1}}]}
FLUID_BASELINE = dict(BASELINE, stages=[{"recipe": "lubricant", "machine": "chemical-plant", "count": 1}],
                      inputs=[{"items": ["heavy-oil"], "kind": "pipe", "x": 0, "y": 0}],
                      outputs=[{"item": "lubricant", "kind": "pipe", "x": 0, "y": 0}])
FLUID_TASK = arena.Task("lubricant", 30.0, None, FLUID_PARTS, FLUID_BASELINE, (), ("heavy-oil",))
FLUID_GOOD = {
    "entities": [
        {"name": "chemical-plant", "x": 0, "y": 0, "recipe": "lubricant"},
        {"name": "pipe", "x": 0, "y": -1},
        {"name": "pipe", "x": 2, "y": 3},
        {"name": "small-electric-pole", "x": 3, "y": 0}],
    "inputs": [{"x": 0, "y": -1, "items": ["heavy-oil"]}],
    "outputs": [{"x": 2, "y": 3, "item": "lubricant"}]}


class FluidTests(unittest.TestCase):
    def read(self, **edits):
        design = {**json.loads(json.dumps(FLUID_GOOD)), **edits}
        return arena.read_design(json.dumps(design), FLUID_TASK)

    def test_a_piped_design_becomes_pipe_ports(self):
        design, issues = self.read()
        self.assertEqual(issues, [])
        assert design is not None
        self.assertEqual(design.inputs, [{"items": ["heavy-oil"], "kind": "pipe", "x": 0, "y": -1}])
        self.assertEqual(design.outputs, [{"item": "lubricant", "kind": "pipe", "x": 2, "y": 3}])

    def test_the_supply_and_drain_tiles_must_be_free(self):
        blocked = [*FLUID_GOOD["entities"], {"name": "pipe", "x": 0, "y": -2}]
        _, issues = self.read(entities=blocked)
        self.assertTrue(any("north of the pipe must be empty" in text for text in issues), issues)
        blocked = [*FLUID_GOOD["entities"], {"name": "pipe", "x": 2, "y": 4}]
        _, issues = self.read(entities=blocked)
        self.assertTrue(any("south of the pipe must be empty" in text for text in issues), issues)

    def test_only_the_offered_fluids_may_be_piped_in(self):
        _, issues = self.read(inputs=[{"x": 0, "y": -1, "items": ["water"]}])
        self.assertTrue(any("one of heavy-oil" in text for text in issues), issues)

    def test_the_prompt_tells_where_the_machine_connects(self):
        text = arena.system_prompt(FLUID_TASK)
        self.assertIn("fluid input 1 at 0,-1", text)
        self.assertIn("fluid output 1 at 2,3", text)
        self.assertIn("(fluid input 1)", text)
        self.assertIn("- pipe-to-ground", text)
        self.assertNotIn("FLUID PORTS", arena.system_prompt(TASK))

    def test_an_input_joined_to_another_fluid_is_refused(self):
        task = arena.Task("lubricant", 30.0, None, FLUID_PARTS, FLUID_BASELINE, (), ("heavy-oil", "water"))
        entities = [*FLUID_GOOD["entities"], {"name": "pipe", "x": 1, "y": -1},
                    {"name": "pipe", "x": 2, "y": -1}]
        answer = dict(FLUID_GOOD, entities=entities, inputs=[
            {"x": 0, "y": -1, "items": ["heavy-oil"]}, {"x": 2, "y": -1, "items": ["water"]}])
        design, issues = arena.read_design(json.dumps(answer), task)
        self.assertIsNone(design)
        self.assertTrue(any("different fluids would mix: heavy-oil at 0,-1 and water at 2,-1" in text
                            for text in issues), issues)

    def test_outputs_may_share_pipes_and_underground_pipes_join_their_partner(self):
        task = arena.Task("lubricant", 30.0, None, FLUID_PARTS, FLUID_BASELINE, (), ("heavy-oil",))
        entities = [*FLUID_GOOD["entities"], {"name": "pipe", "x": 3, "y": 3}]
        answer = dict(FLUID_GOOD, entities=entities, outputs=[
            {"x": 2, "y": 3, "item": "lubricant"}, {"x": 3, "y": 3, "item": "heavy-oil"}])
        design, issues = arena.read_design(json.dumps(answer), task)
        self.assertEqual(issues, [])
        assert design is not None
        under = [{"name": "pipe-to-ground", "x": 10, "y": 0, "direction": "west"},
                 {"name": "pipe-to-ground", "x": 14, "y": 0, "direction": "east"},
                 {"name": "pipe", "x": 9, "y": 0}, {"name": "pipe", "x": 15, "y": 0}]
        placed = [{"name": e["name"], "position": {"x": e["x"] + 0.5, "y": e["y"] + 0.5},
                   **({"direction": arena.DIRECTIONS[e["direction"]]} if "direction" in e else {})}
                  for e in under]
        ports = [{"kind": "pipe", "items": ["water"], "x": 9, "y": 0},
                 {"kind": "pipe", "item": "sulfur", "x": 15, "y": 0}]
        found = arena._mixed_fluids(placed, FLUID_PARTS["infrastructure"], ports)
        self.assertEqual(len(found), 1)

    def test_the_picture_shows_pipes(self):
        design, _ = self.read()
        assert design is not None
        self.assertIn("=", arena.picture(design))

    def test_tasks_are_sorted_into_solid_and_fluid(self):
        with mock.patch.object(arena, "catalog_for", return_value=FLUID_PARTS), \
                mock.patch.object(arena, "build", return_value=dict(FLUID_BASELINE, copies=1)):
            self.assertIsNone(arena.make_task({}, "lubricant", 30))
            task = arena.make_task({}, "lubricant", 30, fluids=True)
        assert task is not None
        self.assertEqual((task.raw, task.fluid_in, task.fluid), ((), ("heavy-oil",), True))


if __name__ == "__main__":
    unittest.main()

"""Execute the real research export against a strict Factorio 2.1.23 mock.

The contract tests in ``tests/test_time_tools_export_pacing.py`` check the
**text** of the exporter. This module runs the exporter's own
``research_snapshot`` function in a real Lua runtime against a mock that
mirrors the 2.1.23 runtime objects, and checks the document it produces.

Every mocked field is one that the 2.1.23 offline API archive declares:

``LuaTechnology``
    ``researched``, ``enabled``, ``level``, ``prerequisites``,
    ``research_unit_ingredients``, ``research_unit_count``,
    ``research_unit_energy``, ``visible_when_disabled``, ``prototype``.
``LuaTechnologyPrototype``
    ``max_level`` (uint32), ``upgrade`` (boolean), ``effects``.
``LuaForce``
    ``technologies``, ``research_queue``, ``current_research``,
    ``research_progress``.
"""
from __future__ import annotations

import re
import unittest
from pathlib import Path
from typing import Any

try:
    from lupa import LuaRuntime
except ImportError:  # pragma: no cover - depends on the environment
    raise unittest.SkipTest("Install tests/requirements-lua.txt to run the Lua tests")

SOURCE = (Path(__file__).resolve().parents[1] /
          "factorio-mod/autoengineer-input_2.1.25/observation_singleplayer_export.lua")


def extract_function(source: str, name: str) -> str:
    """Return the Lua source of one top-level local function."""
    marker = f"local function {name}("
    start = source.index(marker)
    depth = 0
    index = start
    in_string = False
    quote = ""
    while index < len(source):
        character = source[index]
        if in_string:
            if character == "\\":
                index += 2
                continue
            if character == quote:
                in_string = False
        elif character in "\"'":
            in_string = True
            quote = character
        elif character == "(":
            depth += 1
        elif character == ")":
            depth -= 1
            if depth == 0:
                # The function body ends at the first "end" that closes it.
                body_end = source.index("\nend", index)
                return source[start:body_end + len("\nend")]
        index += 1
    raise AssertionError(f"function {name} was not found")


def _lua_table(value: Any) -> str:
    """Render a Python structure as a Lua table constructor.

    The mock is small and fully controlled by the test, so the renderer only
    has to handle dictionaries, lists, strings, numbers, booleans and ``None``.
    """
    if isinstance(value, dict):
        parts = []
        for key, item in value.items():
            parts.append(f"[{_lua_value(key)}]={_lua_table(item)}")
        return "{" + ",".join(parts) + "}"
    if isinstance(value, (list, tuple)):
        return "{" + ",".join(_lua_table(item) for item in value) + "}"
    return _lua_value(value)


def _lua_value(value: Any) -> str:
    """Render one Lua scalar."""
    if value is None:
        return "nil"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, str):
        escaped = value.replace("\\", "\\\\").replace("'", "\\'")
        return f"'{escaped}'"
    if isinstance(value, (int, float)):
        return repr(value)
    raise TypeError(f"cannot render {value!r} as a Lua value")


class ResearchSnapshotExecutionTests(unittest.TestCase):
    """Run the exporter's research snapshot against a strict mock."""

    def setUp(self):
        self.source = SOURCE.read_text(encoding="utf-8")
        self.body = extract_function(self.source, "research_snapshot")
        self.constants = "\n".join(
            line for line in self.source.splitlines()
            if re.match(r"local (MAX_UNLOCKS|UNBOUNDED_LEVEL) =", line))
        self.assertIn("local MAX_UNLOCKS", self.constants)
        self.assertIn("local UNBOUNDED_LEVEL", self.constants)

    def _snapshot(self, force: dict) -> Any:
        """Run the snapshot function against the given force table."""
        lua = LuaRuntime(unpack_returned_tuples=False)
        # The constants and the function are executed in ONE chunk, because a
        # Lua local does not cross a chunk boundary. The exporter's own file
        # declares them in the same chunk for the same reason.
        # The exporter keeps the helper local, so the test declares it global
        # in its own runtime. The body itself is the exporter's own code.
        lua.execute(self.constants + "\n"
                    + self.body.replace("local function research_snapshot(",
                                        "function research_snapshot(", 1)
                    + "\nforce = " + _lua_table(force) + "\n"
                    + "snapshot = research_snapshot(force)\n")
        return lua.globals()["snapshot"]

    @staticmethod
    def _technology(name: str, **overrides) -> dict:
        """One mocked ``LuaTechnology`` with its prototype.

        ``research_unit_ingredients`` is an **array** of ingredient objects,
        exactly as the 2.1.23 runtime exposes it. ``prerequisites`` is a
        dictionary of name to ``LuaTechnology``, as the archive declares.
        """
        record: dict[str, Any] = {
            "name": name,
            "researched": False,
            "enabled": True,
            "level": 1,
            "visible_when_disabled": False,
            "research_unit_ingredients": [
                {"name": "automation-science-pack", "amount": 1}],
            "research_unit_count": 100,
            "research_unit_energy": 600.0,
            "prerequisites": {},
            "prototype": {
                "max_level": 1,
                "upgrade": False,
                "effects": [],
            },
        }
        record.update(overrides)
        return record

    @staticmethod
    def _force(technologies: dict, **overrides) -> dict:
        """One mocked ``LuaForce``."""
        force: dict[str, Any] = {
            "technologies": technologies,
            "research_queue": [],
            "current_research": None,
            "research_progress": 0,
        }
        force.update(overrides)
        return force

    def test_a_researched_technology_is_reported_with_its_cost(self):
        technology = self._technology(
            "automation", researched=True, level=2,
            research_unit_ingredients=[
                {"name": "automation-science-pack", "amount": 10}],
            research_unit_count=250, research_unit_energy=1200.0,
            prototype={"max_level": 5, "upgrade": True, "effects": []})
        snapshot = self._snapshot(
            self._force({"automation": technology}))
        row = snapshot["technologies"][1]
        self.assertEqual(row["name"], "automation")
        self.assertTrue(row["researched"])
        self.assertEqual(row["level"], 2)
        self.assertEqual(row["count"], 250)
        self.assertEqual(row["time"], 1200.0)
        self.assertEqual(row["ingredients"][1]["name"],
                         "automation-science-pack")
        self.assertEqual(row["ingredients"][1]["amount"], 10)
        self.assertEqual(row["max_level"], 5)
        self.assertTrue(row["upgrade"])
        self.assertFalse(row["repeatable"])

    def test_the_visibility_flag_uses_the_documented_attribute(self):
        technology = self._technology("t", visible_when_disabled=True)
        snapshot = self._snapshot(self._force({"t": technology}))
        self.assertTrue(snapshot["technologies"][1]["visible_when_disabled"])

    def test_the_prerequisites_are_read_as_names(self):
        technology = self._technology(
            "t", prerequisites={"automation": {"name": "automation"},
                                "logistics": {"name": "logistics"}})
        snapshot = self._snapshot(self._force({"t": technology}))
        names = list(
            snapshot["technologies"][1]["prerequisites"].values())
        self.assertEqual(names, ["automation", "logistics"])

    def test_an_unbounded_level_limit_is_reported_as_repeatable(self):
        technology = self._technology(
            "t", prototype={"max_level": 4294967295, "upgrade": True,
                            "effects": []})
        snapshot = self._snapshot(self._force({"t": technology}))
        row = snapshot["technologies"][1]
        self.assertTrue(row["repeatable"])
        self.assertIsNone(row["max_level"])

    def test_the_unlock_effects_are_exported(self):
        technology = self._technology(
            "t", prototype={"max_level": 1, "upgrade": False, "effects": [
                {"type": "unlock-recipe", "recipe": "advanced-gear"},
                {"type": "unlock-quality", "quality": "legendary"},
                {"type": "unlock-space-location",
                 "space_location": "solar-system"},
                {"type": "unlock-other-thing", "thing": "ignored"},
            ]})
        snapshot = self._snapshot(self._force({"t": technology}))
        entry = snapshot["unlocks"]["t"]
        self.assertEqual(list(entry["recipes"].values()),
                         ["advanced-gear"])
        self.assertEqual(list(entry["qualities"].values()),
                         ["legendary"])
        self.assertEqual(list(entry["locations"].values()),
                         ["solar-system"])

    def test_a_technology_without_unlocks_has_no_entry(self):
        technology = self._technology("t")
        snapshot = self._snapshot(self._force({"t": technology}))
        self.assertIsNone(snapshot["unlocks"]["t"])

    def test_the_unlock_list_is_bounded(self):
        effects = [{"type": "unlock-recipe", "recipe": f"recipe-{index}"}
                   for index in range(1, 200)]
        technology = self._technology(
            "t", prototype={"max_level": 1, "upgrade": False,
                            "effects": effects})
        snapshot = self._snapshot(self._force({"t": technology}))
        self.assertEqual(len(snapshot["unlocks"]["t"]["recipes"]), 64)

    def test_the_game_queue_and_active_research_are_reported(self):
        technology = self._technology("t")
        snapshot = self._snapshot(self._force(
            {"t": technology},
            research_queue=[{"name": "t"}, {"name": "other"}],
            current_research={"name": "t"}, research_progress=0.25))
        self.assertEqual(list(snapshot["queue"].values()),
                         ["t", "other"])
        self.assertEqual(snapshot["active"], "t")
        self.assertAlmostEqual(snapshot["progress"], 0.25)

    def test_the_technologies_are_sorted_by_name(self):
        snapshot = self._snapshot(self._force({
            "zeta": self._technology("zeta"),
            "alpha": self._technology("alpha"),
        }))
        names = [item["name"]
                 for item in snapshot["technologies"].values()]
        self.assertEqual(names, ["alpha", "zeta"])

    def test_a_technology_without_a_prototype_is_not_an_error(self):
        technology = self._technology("t")
        technology["prototype"] = None
        snapshot = self._snapshot(self._force({"t": technology}))
        self.assertIsNotNone(snapshot)
        row = snapshot["technologies"][1]
        self.assertIsNone(row["max_level"])
        self.assertIsNone(row["upgrade"])


if __name__ == "__main__":
    unittest.main()

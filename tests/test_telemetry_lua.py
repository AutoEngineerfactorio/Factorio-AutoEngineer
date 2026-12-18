"""Execute the real telemetry observation Lua against strict 2.1.23 mocks.

The mod's ``observation_telemetry.lua`` is the source of every production and
power number the dashboard shows. These tests run that **own Lua code** in a
real Lua runtime against mocks of the Factorio 2.1.23 objects, so a wrong
API call or a wrong unit fails here instead of silently producing zeroes in
the dashboard.

Every mocked field is one the 2.1.23 offline archive declares:

``LuaFlowStatistics``
    ``input_counts``, ``output_counts`` (dictionaries) and
    ``get_flow_count(name, category, precision_index, sample_index?, count?)``.
``LuaForce``
    ``get_item_production_statistics(surface)``,
    ``get_fluid_production_statistics(surface)``.
``LuaSurface``
    ``find_entities_filtered``.
``LuaElectricNetwork``
    ``flow_last_tick`` with ``maximum_production``, ``maximum_consumption``,
    ``consumption_satisfaction``, ``production_satisfaction``,
    ``accumulator_energy`` and ``accumulator_capacity``.
``LuaElectricSubNetwork``
    ``id`` and ``parent_network``.
``LuaGameScript``
    ``tick`` and ``speed``.
"""
from __future__ import annotations

import unittest
from pathlib import Path
from typing import Any

try:
    from lupa import LuaRuntime
except ImportError:  # pragma: no cover - depends on the environment
    raise unittest.SkipTest("Install tests/requirements-lua.txt to run the Lua tests")

SOURCE = (Path(__file__).resolve().parents[1] / "factorio-mod" /
          "autoengineer-input_2.1.23" / "observation_telemetry.lua")

#: The flow precision indexes the 2.1.23 archive declares.
PRECISION = {
    "five_seconds": 0,
    "one_minute": 1,
    "ten_minutes": 2,
    "one_hour": 3,
    "ten_hours": 4,
    "fifty_hours": 5,
    "two_hundred_fifty_hours": 6,
    "one_thousand_hours": 7,
}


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
                body_end = source.index("\nend", index)
                return source[start:body_end + len("\nend")]
        index += 1
    raise AssertionError(f"function {name} was not found")


def lua_value(value: Any) -> str:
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


def lua_table(value: Any) -> str:
    """Render a Python structure as a Lua table constructor."""
    if isinstance(value, dict):
        parts = []
        for key, item in value.items():
            parts.append(f"[{lua_value(key)}]={lua_table(item)}")
        return "{" + ",".join(parts) + "}"
    if isinstance(value, (list, tuple)):
        return "{" + ",".join(lua_table(item) for item in value) + "}"
    return lua_value(value)


class TelemetryLuaTests(unittest.TestCase):
    """Run the telemetry observation's own Lua functions."""

    def setUp(self):
        self.source = SOURCE.read_text(encoding="utf-8")
        self.constants = "\n".join(
            line for line in self.source.splitlines()
            if line.startswith("local MAX_") or line.startswith("local WINDOWS")
            or line.startswith("local SECONDS_PER_MINUTE"))
        self.assertIn("local MAX_TELEMETRY_ITEMS", self.constants)
        self.assertIn("local WINDOWS", self.constants)
        self.assertIn("local SECONDS_PER_MINUTE", self.constants)

    def _lua(self) -> Any:
        """Create a runtime with the mod's constants and functions available.

        The constants and every mod function are executed in **one** chunk,
        because a Lua local does not cross a chunk boundary: the mod's own
        ``WINDOWS`` table has to be visible inside ``production_windows``.
        Every mod function is loaded as a **global** so a function can call
        the other mod functions it depends on. The bodies are the mod's own
        code; only the ``local`` keyword is removed.
        """
        lua = LuaRuntime(unpack_returned_tuples=False)
        functions = []
        for name in ("flow_count", "production_windows", "rank_by_flow",
                     "electric_row", "speed_context", "observe_items",
                     "observe_fluids", "observe_power"):
            try:
                source = extract_function(self.source, name)
            except (AssertionError, ValueError):
                continue
            functions.append(source.replace(f"local function {name}(",
                                            f"function {name}(", 1))
        lua.execute(self.constants + "\n"
                    + "defines = {flow_precision_index = "
                    + lua_table(PRECISION) + "}\n"
                    + "\n".join(functions))
        return lua

    def _set(self, lua: Any, name: str, value: Any) -> None:
        """Set one global of the runtime."""
        lua.globals()[name] = lua.table_from(value) if isinstance(
            value, (dict, list)) else value

    def _call(self, lua: Any, function: str, *arguments: Any) -> Any:
        """Call one loaded mod function with the given arguments.

        The arguments are passed to the Lua function directly, so the test
        exercises the real function signature instead of a Lua wrapper.
        """
        return lua.globals()[function](*arguments)

    # -- flow counts -----------------------------------------------------

    def test_the_flow_count_uses_the_documented_positional_signature(self):
        """``get_flow_count(name, category, precision_index)``."""
        lua = self._lua()
        lua.execute("""
            calls = {}
            statistics = {get_flow_count = function(name, category, precision)
                calls[#calls + 1] = {name, category, precision}
                return 60
            end}
        """)
        value = self._call(lua, "flow_count", lua.globals()["statistics"],
                            "iron-plate", "output", 1)
        self.assertEqual(value, 60)
        call = lua.globals()["calls"][1]
        self.assertEqual(call[1], "iron-plate")
        self.assertEqual(call[2], "output")
        self.assertEqual(call[3], 1)

    def test_a_failing_flow_count_is_unknown_not_zero(self):
        lua = self._lua()
        lua.execute("statistics = {get_flow_count = function() "
                    "error('boom') end}")
        value = self._call(lua, "flow_count", lua.globals()["statistics"],
                            "iron-plate", "output", 1)
        self.assertIsNone(value)

    def test_a_non_finite_flow_count_is_unknown(self):
        lua = self._lua()
        lua.execute("statistics = {get_flow_count = function() "
                    "return 0/0 end}")
        value = self._call(lua, "flow_count", lua.globals()["statistics"],
                            "iron-plate", "output", 1)
        self.assertIsNone(value)

    def test_a_negative_flow_count_is_unknown(self):
        lua = self._lua()
        lua.execute("statistics = {get_flow_count = function() "
                    "return -5 end}")
        value = self._call(lua, "flow_count", lua.globals()["statistics"],
                            "iron-plate", "output", 1)
        self.assertIsNone(value)

    # -- the production windows ------------------------------------------

    def test_input_is_consumption_and_output_is_production(self):
        """The 2.1.23 GUI shows consumption on the left and production on the
        right, and the archive maps those to ``input_counts`` and
        ``output_counts``. A technology that is produced 60/min and consumed
        48/min must report exactly that."""
        lua = self._lua()
        lua.execute("""
            statistics = {get_flow_count = function(name, category, precision)
                if name ~= 'copper-ore' then return 0 end
                if category == 'output' then return 60 end
                if category == 'input' then return 48 end
                return 0
            end}
        """)
        row = self._call(lua, "production_windows",
                         lua.globals()["statistics"], "copper-ore")
        minute = row["one_minute"]
        self.assertEqual(minute["produced"], 60)
        self.assertEqual(minute["consumed"], 48)
        self.assertAlmostEqual(minute["per_second_produced"], 1.0)
        self.assertAlmostEqual(minute["per_second_consumed"], 0.8)

    def test_a_material_with_no_flow_has_no_window(self):
        lua = self._lua()
        lua.execute("statistics = {get_flow_count = function() "
                    "return nil end}")
        row = self._call(lua, "production_windows",
                         lua.globals()["statistics"], "nothing")
        self.assertIsNone(row["one_minute"])
        self.assertIsNone(row["five_seconds"])

    def test_the_per_second_rate_is_the_per_minute_rate_over_sixty(self):
        """The archive states the flow count is normalised to per-minute."""
        lua = self._lua()
        lua.execute("statistics = {get_flow_count = function() "
                    "return 120 end}")
        row = self._call(lua, "production_windows",
                         lua.globals()["statistics"], "x")
        self.assertAlmostEqual(row["one_minute"]["per_second_produced"], 2.0)
        self.assertAlmostEqual(row["five_seconds"]["per_second_produced"], 2.0)

    # -- the material selection ------------------------------------------

    def test_the_materials_are_ranked_by_flow_not_by_name(self):
        """The alphabetically first prototypes would hide every material that
        actually moves, so the largest observed flows must come first."""
        lua = self._lua()
        lua.execute("""
            flows = {['ash'] = 0, ['boiler'] = 0, ['copper-ore'] = 600,
                     ['iron-plate'] = 3000}
            statistics = {get_flow_count = function(name, category, precision)
                if category ~= 'output' then return 0 end
                return flows[name] or 0
            end}
        """)
        statistics = lua.globals()["statistics"]
        ordered = self._call(lua, "rank_by_flow", statistics,
                             lua.table_from(
                                 ["ash", "boiler", "copper-ore", "iron-plate"]))
        names = list(ordered[0].values())
        self.assertEqual(names[0], "iron-plate")
        self.assertEqual(names[1], "copper-ore")

    def test_the_ranking_is_stable_for_equal_flows(self):
        lua = self._lua()
        lua.execute("statistics = {get_flow_count = function() "
                    "return 10 end}")
        statistics = lua.globals()["statistics"]
        first = self._call(lua, "rank_by_flow", statistics,
                            lua.table_from(["b", "a", "c"]))
        second = self._call(lua, "rank_by_flow", statistics,
                             lua.table_from(["b", "a", "c"]))
        self.assertEqual(list(first[0].values()), list(second[0].values()))
        self.assertEqual(list(first[0].values()), ["a", "b", "c"])

    # -- the electrical network ------------------------------------------

    def test_an_electric_network_reports_every_measured_field(self):
        lua = self._lua()
        lua.execute("""
            flow = {maximum_production = 1000, maximum_consumption = 400,
                    consumption_satisfaction = 1, production_satisfaction = 0.4,
                    accumulator_energy = 500, accumulator_capacity = 1000}
            network = {flow_last_tick = flow}
        """)
        row = self._call(lua, "electric_row", lua.globals()["network"],
                         1234, 7)
        self.assertEqual(row["network_id"], 7)
        self.assertEqual(row["tick"], 1234)
        self.assertEqual(row["maximum_production"], 1000)
        self.assertEqual(row["maximum_consumption"], 400)
        self.assertEqual(row["consumption_satisfaction"], 1)
        self.assertEqual(row["production_satisfaction"], 0.4)
        self.assertEqual(row["accumulator_energy"], 500)
        self.assertEqual(row["accumulator_capacity"], 1000)

    def test_a_network_without_a_complete_flow_is_unknown(self):
        """A missing measurement is unknown, never a zero watt reading."""
        lua = self._lua()
        lua.execute("""
            flow = {maximum_production = 1000, maximum_consumption = 400,
                    consumption_satisfaction = 1, production_satisfaction = 0.4,
                    accumulator_energy = 500}
            network = {flow_last_tick = flow}
        """)
        row = self._call(lua, "electric_row", lua.globals()["network"],
                         1234, 7)
        self.assertIsNone(row)

    def test_a_network_without_a_flow_is_unknown(self):
        lua = self._lua()
        lua.execute("network = {flow_last_tick = nil}")
        row = self._call(lua, "electric_row", lua.globals()["network"],
                         1234, 7)
        self.assertIsNone(row)

    # -- the speed context -----------------------------------------------

    def test_the_requested_speed_is_reported(self):
        lua = self._lua()
        lua.execute("game = {tick = 1000, speed = 4}")
        lua.execute("storage = {}")
        # The chunks above run in the runtime's global table, so the mod
        # function sees the same tables the test just built.
        self.assertEqual(lua.globals()["game"]["speed"], 4)
        context = self._call(lua, "speed_context")
        self.assertEqual(context["requested"], 4)
        self.assertEqual(context["status"], "unavailable")
        self.assertNotIn("achieved_ups", context)

    def test_achieved_speed_is_unknown_without_a_wall_clock(self):
        """Factorio's Lua environment has no wall clock, so requested speed
        must never be presented as achieved speed."""
        lua = self._lua()
        lua.execute("game = {tick = 7000, speed = 64}")
        lua.execute("storage = {autoengineer_speed_sample = "
                    "{tick = 1000, wall = 1700000000}}")
        context = self._call(lua, "speed_context")
        self.assertEqual(context["status"], "unavailable")
        self.assertEqual(context["requested"], 64)
        self.assertNotIn("achieved_ups", context)
        self.assertNotIn("measured_over_ticks", context)
        self.assertNotIn("measured_over_seconds", context)


if __name__ == "__main__":
    unittest.main()

"""Regression contract for speed-aware Factorio export pacing."""
import unittest
from pathlib import Path

SOURCE = (Path(__file__).resolve().parents[1] /
          "factorio-mod/autoengineer-input_2.1.25/observation_singleplayer_export.lua")

class PacingTests(unittest.TestCase):
    def test_speed_paced_heavy_export(self):
        source = SOURCE.read_text(encoding="utf-8")
        self.assertIn("math.min(MAX_SPEED, game.speed or 1)", source)
        self.assertIn("MAX_SPEED = 64", source)
        self.assertIn("game.tick < job.next_export_tick", source)
        self.assertIn("job.next_export_tick = game.tick + pacing_ticks(1)", source)
        self.assertIn("job.next_marker_tick = game.tick + pacing_ticks(MARKER_SECONDS)", source)
        self.assertIn("if job.complete then", source)
        self.assertIn("if not job.research_dirty then return end", source)
        self.assertIn("if game.tick < job.next_export_tick then return end", source)
        self.assertIn("job.error_streak >= 3", source)
        self.assertIn("math.min(2 ^ (job.error_streak - 1), 8)", source)

if __name__ == "__main__":
    unittest.main()

class SnapshotLifetimeTests(unittest.TestCase):
    def test_snapshot_expiry_tracks_accelerated_simulation(self):
        script = (SOURCE.parent / "observation_capabilities.lua").read_text(encoding="utf-8")
        self.assertIn("72000 * math.max(1, math.min(64, game.speed or 1))",script)

class CatalogBuilderLifetimeTests(unittest.TestCase):
    def test_incremental_builder_has_speed_aware_build_and_cache_lifetimes(self):
        script = (SOURCE.parent / "observation_catalog_builder.lua").read_text(encoding="utf-8")
        self.assertIn("72000 * math.max(1, math.min(64, game.speed or 1))", script)
        self.assertIn("tick() - job.started > lifetime_ticks()", script)
        self.assertIn("tick() - cache.caps.tick > lifetime_ticks()", script)
        self.assertNotIn("> 18000", script)

class ProductionTelemetryLuaContract(unittest.TestCase):
    def test_actual_production_names_and_correct_flow_semantics(self):
        """The flow categories follow the 2.1.23 documentation.

        ``input_counts`` is the data Factorio shows on the **left** of the
        production statistics GUI and ``output_counts`` the data it shows on
        the **right**, so ``input`` is what the factory **consumes** and
        ``output`` is what it **produces**. The observation therefore reads
        ``output`` for the produced rate and ``input`` for the consumed rate.
        """
        source = (SOURCE.parent / "observation_telemetry.lua").read_text(encoding="utf-8")
        self.assertIn('local consumed = flow_count(statistics, name, "input", precision)',
                      source)
        self.assertIn('local produced = flow_count(statistics, name, "output", precision)',
                      source)
        self.assertIn("statistics.input_counts", source)
        self.assertIn("statistics.output_counts", source)
        self.assertNotIn('produced / 5', source)

    def test_the_flow_count_uses_the_documented_positional_signature(self):
        """The 2.1.23 signature takes four positional arguments."""
        source = (SOURCE.parent / "observation_telemetry.lua").read_text(encoding="utf-8")
        self.assertIn("statistics.get_flow_count(name, category, precision)",
                      source)
        self.assertNotIn("statistics.get_flow_count({", source)

    def test_the_per_second_rate_is_the_per_minute_rate_over_sixty(self):
        """The archive normalises every non-electric flow count to per-minute."""
        source = (SOURCE.parent / "observation_telemetry.lua").read_text(encoding="utf-8")
        self.assertIn("local SECONDS_PER_MINUTE = 60", source)
        self.assertIn("produced / SECONDS_PER_MINUTE", source)
        self.assertIn("consumed / SECONDS_PER_MINUTE", source)

    def test_the_materials_are_not_selected_alphabetically(self):
        """The alphabetically first prototypes would hide every material
        that actually moves, so the largest observed flows come first."""
        source = (SOURCE.parent / "observation_telemetry.lua").read_text(encoding="utf-8")
        self.assertIn("local function rank_by_flow(", source)
        self.assertIn("rank_by_flow(statistics, names)", source)
        # The names are no longer sorted alphabetically before the cut.
        self.assertNotIn("table.sort(names)", source)


class LiveTechnologyApiRegression(unittest.TestCase):
    def test_research_export_uses_runtime_api_not_data_stage_unit(self):
        script = SOURCE.read_text(encoding="utf-8")
        self.assertNotIn("tech.prototype.unit", script)
        self.assertNotIn("tech.visible,", script)
        self.assertIn("tech.research_unit_ingredients", script)
        self.assertIn("tech.research_unit_count", script)
        self.assertIn("tech.research_unit_energy", script)


class TelemetryExportPacingTests(unittest.TestCase):
    """The telemetry export writes at a constant **real** rate.

    The export is paced with ``pacing_ticks(TELEMETRY_SECONDS)``, which is
    ``TELEMETRY_SECONDS * 60 * speed`` game ticks. At a speed of ``S`` the
    game advances ``60 * S`` ticks per real second, so the interval is
    ``TELEMETRY_SECONDS`` **real** seconds at 1x, 4x, 16x and 64x alike.

    The pacing deliberately uses the **simulated** clock. Factorio's
    deterministic runtime does not document a wall clock in the 2.1.23 API
    archive, so an unverified wall-clock call must not be used.
    """

    def setUp(self):
        self.script = SOURCE.read_text(encoding="utf-8")

    def test_the_telemetry_export_uses_the_speed_aware_pacing(self):
        self.assertIn("local TELEMETRY_SECONDS = 4", self.script)
        self.assertIn(
            "job.next_telemetry_tick = game.tick + pacing_ticks(TELEMETRY_SECONDS)",
            self.script)

    def test_the_telemetry_interval_is_the_same_in_real_seconds(self):
        """``pacing_ticks`` divides the interval by the game speed.

        The game advances ``60 * speed`` ticks per real second, so a
        ``speed * 60 * seconds`` tick interval is ``seconds`` real seconds.
        """
        source = self.script
        self.assertIn(
            "return math.ceil(seconds * PERIOD * speed)", source)
        self.assertIn("local PERIOD = 60", source)

    def test_the_export_does_not_use_an_unverified_wall_clock(self):
        """The 2.1.23 archive documents no wall clock, so none is used."""
        self.assertNotIn("os.time(", self.script)

    def test_the_catalog_export_keeps_its_simulated_pacing(self):
        """The heavy catalog export keeps the speed-aware pacing."""
        self.assertIn("job.next_export_tick = game.tick + pacing_ticks(1)",
                      self.script)


class ResearchExportContractTests(unittest.TestCase):
    """The research export must carry what the research workspace needs."""

    def setUp(self):
        self.script = SOURCE.read_text(encoding="utf-8")

    def test_the_visibility_flag_uses_the_documented_attribute_name(self):
        """``LuaTechnology.visible`` does not exist in 2.1.23."""
        self.assertIn("visible_when_disabled=tech.visible_when_disabled", self.script)
        self.assertNotIn("visible=tech.visible_when_disabled", self.script)

    def test_the_repeatable_research_fields_are_exported(self):
        """``LuaTechnologyPrototype.max_level`` and ``.upgrade`` are verified."""
        self.assertIn("prototype.max_level", self.script)
        self.assertIn("prototype.upgrade", self.script)
        self.assertIn("max_level=max_level", self.script)
        self.assertIn("upgrade=upgrade", self.script)
        self.assertIn("repeatable=repeatable", self.script)

    def test_an_unbounded_level_limit_is_not_exported_as_a_number(self):
        """An "infinite" technology must not carry a meaningless bound."""
        self.assertIn("UNBOUNDED_LEVEL", self.script)
        self.assertIn("if repeatable then max_level = nil end", self.script)

    def test_the_unlock_effects_are_exported(self):
        """The unlock effects name the recipes, qualities and locations."""
        self.assertIn('effect.type == "unlock-recipe"', self.script)
        self.assertIn('effect.type == "unlock-quality"', self.script)
        self.assertIn('effect.type == "unlock-space-location"', self.script)
        self.assertIn("unlocks=unlocks", self.script)

    def test_the_export_stays_bounded(self):
        """The unlock list of one technology is bounded."""
        self.assertIn("MAX_UNLOCKS = 64", self.script)
        self.assertIn("#unlocks_recipes < MAX_UNLOCKS", self.script)
        self.assertIn("#unlocks_quality < MAX_UNLOCKS", self.script)
        self.assertIn("#unlocks_location < MAX_UNLOCKS", self.script)

    def test_the_research_pacing_is_unchanged(self):
        """The 15-second pacing must survive the richer export."""
        self.assertIn("job.next_research_tick = game.tick + pacing_ticks(15)",
                      self.script)

"""Run the observation mod against Factorio's own data, without the game.

Factorio's data scripts build the real prototypes; the mod then runs against a
strict stand-in for the runtime.  Skipped when no Factorio 2.1 is installed.
"""
import unittest

try:
    import factorio_offline as offline
except ImportError:
    raise unittest.SkipTest("Install tests/requirements-lua.txt to run the offline game tests")

from read_only_planning import plan_stochastic_recipe, validate_capabilities

MOD = offline.ROOT / "factorio-mod/autoengineer-input_2.1.25"
OPERATIONS = ("status", "telemetry", "map", "terrain", "overlay", "inventory",
              "recipes", "research", "machines", "machine_inventories",
              "logistics", "robots", "transport")


@unittest.skipUnless(offline.game_root(), "no Factorio 2.1 installation")
class ModWithGameData(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.game = offline.Game(offline.game_root(), MOD)
        cls.lua, cls.raw = cls.game.lua, cls.game.raw

    def observe(self, parameter):
        return self.game.observe(parameter)

    def catalog(self):
        return self.game.first_page()

    def test_every_operation_answers(self):
        answers = {name: self.observe(name) for name in OPERATIONS}
        failed = {name: (a["status"], a.get("reason")) for name, a in answers.items() if a["status"] != "ok"}
        self.assertEqual(failed, {})

    def test_the_catalog_covers_every_game_recipe(self):
        first = self.catalog()
        rows, excluded = [], []
        for page in range(1, first["catalog_status"]["total_pages"] + 1):
            answer = first if page == 1 else self.observe(f"capabilities page={page} page_size=32")
            capabilities = answer["capabilities"]
            rows += capabilities["recipes"] or []
            excluded += capabilities["excluded"] or []
        expected = set(self.raw["recipe"].keys())
        self.assertEqual({row["name"] for row in rows + excluded}, expected)
        placeholders = {f"parameter-{index}" for index in range(10)} | {"recipe-unknown"}
        self.assertEqual({row["name"]: row["reason"] for row in excluded if row["name"] not in placeholders}, {})
        self.assertIn("scrap-recycling", {row["name"] for row in rows})

    def test_the_world_is_observed(self):
        rows = {name: self.observe(name).get("rows") or [] for name in ("machine_inventories", "logistics", "transport")}
        self.assertIn("assembling-machine-2", {row["name"] for row in rows["machine_inventories"]})
        self.assertTrue(rows["logistics"], "no logistic network row")
        self.assertTrue(rows["transport"], "no train row")

    def test_prototype_limits_match_the_game_data(self):
        capabilities = self.catalog()["capabilities"]
        rows = {row["name"]: row for row in capabilities["infrastructure"]}
        for name, prototype in self.raw["underground-belt"].items():
            self.assertEqual(rows[name].get("max_distance"), prototype["max_distance"], name)
        for name, prototype in self.raw["electric-pole"].items():
            self.assertEqual(rows[name].get("supply_area_distance"), prototype["supply_area_distance"], name)
            self.assertEqual(rows[name].get("max_wire_distance"), prototype["maximum_wire_distance"], name)

    def test_the_app_accepts_the_catalog(self):
        capabilities = self.catalog()["capabilities"]
        parsed = validate_capabilities(capabilities, "nauvis", capabilities["tick"])
        self.assertTrue(parsed)

    def test_recycling_with_a_chance_only_product_can_be_planned(self):
        capabilities = self.catalog()["capabilities"]
        parsed = validate_capabilities(capabilities, "nauvis", capabilities["tick"])
        next(r for r in parsed["recipes"] if r["name"] == "accumulator-recycling")["enabled"] = True
        plan = plan_stochastic_recipe(parsed, "accumulator-recycling", target_per_second=1)
        outputs = {row["name"]: row for row in plan["machines"][0]["products"]}
        self.assertEqual(outputs["iron-plate"]["expected_per_craft"], 0.5)

    def test_the_mod_only_reads_members_the_api_declares(self):
        for name in OPERATIONS:
            self.observe(name)
        self.test_the_catalog_covers_every_game_recipe()
        self.assertEqual(sorted(self.lua.globals().violations.keys()), [])


if __name__ == "__main__":
    unittest.main()

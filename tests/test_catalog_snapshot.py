"""Immutable same-tick recipe paging with exclusions and expiry."""
import unittest
from pathlib import Path
from typing import Any, cast

from test_r06_recipe_accounting import MOCK_FORCE

try:
    from lupa import LuaRuntime
except ImportError:
    raise unittest.SkipTest("lupa unavailable")

ROOT = Path(__file__).resolve().parents[1]


class CatalogSnapshotTests(unittest.TestCase):
    def runtime(self):
        lua = LuaRuntime(unpack_returned_tuples=True)
        code = "RECIPE_COUNT=40;BAD_INDEX_1=10;BAD_INDEX_2=35;\n" + MOCK_FORCE
        code += """
        test_game=game;test_player=p;test_prototypes=prototypes
        package.loaded.observation={observed_player=function() return p,c end,
          HANDLERS={status=function() return {tick=game.tick,status='ok'} end,
            inventory=function() return {tick=game.tick,status='ok'} end}}
        """
        code += (ROOT / "factorio-mod/autoengineer-input_2.1.25/observation_capabilities.lua").read_text(encoding="utf-8")
        lua.execute(code)
        return lua

    def test_pages_preserve_one_epoch_and_account_for_exclusions(self):
        lua = self.runtime()
        first, status, player, _ = cast(Any, lua.eval("package.loaded.observation.catalog_snapshot(1,32)"))
        self.assertFalse(first["truncated"])
        self.assertEqual(len(first["recipes"])+len(first["excluded"]),32)
        self.assertEqual(player["tick"],1000)
        cast(Any,lua.globals()).test_game.tick=1200
        second, next_status, _, _ = cast(Any,lua.eval("package.loaded.observation.catalog_snapshot(2,32)"))
        self.assertEqual(second["tick"],1000)
        self.assertEqual(next_status["observation_tick"],1200)
        self.assertEqual(status["total_pages"],2)
        self.assertEqual(first["source_fingerprint"],second["source_fingerprint"])
        self.assertEqual(len(second["recipes"])+len(second["excluded"]),8)

    def test_missing_or_expired_snapshot_requires_refresh(self):
        lua=self.runtime()
        caps,status=cast(Any,lua.eval("package.loaded.observation.catalog_snapshot(2,32)"))
        self.assertIsNone(caps)
        self.assertEqual(status["status"],"snapshot_expired")
        lua.eval("package.loaded.observation.catalog_snapshot(1,32)")
        cast(Any,lua.globals()).test_game.tick=74000
        caps,status=cast(Any,lua.eval("package.loaded.observation.catalog_snapshot(2,32)"))
        self.assertIsNone(caps)
        self.assertEqual(status["status"],"snapshot_expired")


    def test_observed_electric_power_and_drain_use_watts(self):
        lua = self.runtime()
        lua.execute("""test_prototypes.entity.machine={type='assembling-machine',
            crafting_categories={crafting=true}, energy_usage=2500,
            electric_energy_source_prototype={drain=83.33333333333333},
            get_crafting_speed=function() return 0.75 end}""")
        caps, _, _, _ = cast(Any, lua.eval("package.loaded.observation.catalog_snapshot(1,32)"))
        row = caps["machines"][1]
        self.assertEqual(row["energy_usage"], 150000)
        self.assertAlmostEqual(row["energy_drain"], 5000)
        self.assertEqual(row["energy_source"], "electric")

    def test_a_machine_reports_the_item_that_places_it(self):
        """The placement mapping is read from ``place_result``.

        The crafting item and the entity it places do **not** have to share
        a name, so the mapping is read from the item prototype rather than
        guessed from the names.
        """
        lua = self.runtime()
        lua.execute("""
            test_prototypes.entity['modded-assembler-mk02']={
                type='assembling-machine', crafting_categories={crafting=true},
                energy_usage=2500, name='modded-assembler-mk02',
                get_crafting_speed=function() return 1.5 end}
            test_prototypes.item['modded-assembler-item']={
                name='modded-assembler-item',
                place_result={name='modded-assembler-mk02'}}
        """)
        caps, _, _, _ = cast(Any, lua.eval("package.loaded.observation.catalog_snapshot(1,32)"))
        rows = {caps["machines"][index]["name"]: caps["machines"][index]
                for index in range(1, len(caps["machines"]) + 1)}
        self.assertIn("modded-assembler-mk02", rows)
        # The item name differs from the entity name on purpose.
        self.assertEqual(rows["modded-assembler-mk02"]["placed_by"],
                         "modded-assembler-item")

    def test_runtime_tile_width_height_exported_as_size(self):
        lua = self.runtime()
        lua.execute("""test_prototypes.entity['modded-tile-machine']={
            type='assembling-machine',
            crafting_categories={crafting=true}, energy_usage=1000,
            tile_width=3, tile_height=5,
            get_crafting_speed=function() return 0.75 end}""")
        caps, _, _, _ = cast(
            Any, lua.eval("package.loaded.observation.catalog_snapshot(1,32)"))
        rows = {caps["machines"][i]["name"]: caps["machines"][i]
                for i in range(1, len(caps["machines"])+1)}
        self.assertEqual(rows["modded-tile-machine"]["size"]["width"], 3)
        self.assertEqual(rows["modded-tile-machine"]["size"]["height"], 5)

    def test_infrastructure_belt_inserter_and_pole_observed(self):
        lua = self.runtime()
        lua.execute("""test_prototypes.entity['modded-fast-belt']={
            name='modded-fast-belt', type='transport-belt',
            belt_speed=0.09375, tile_width=1, tile_height=1}
            test_prototypes.entity['modded-inserter']={
            name='modded-inserter', type='inserter',
            tile_width=1, tile_height=1,
            inserter_pickup_position={x=0,y=-1},
            inserter_drop_position={x=0,y=1}}
            test_prototypes.entity['modded-pole']={
            name='modded-pole', type='electric-pole',
            tile_width=1, tile_height=1,
            get_supply_area_distance=function() return 4 end,
            get_max_wire_distance=function() return 9 end}
            test_prototypes.item['belt-item']={
            name='belt-item',place_result={name='modded-fast-belt'}}""")
        caps, _, _, _ = cast(
            Any, lua.eval("package.loaded.observation.catalog_snapshot(1,32)"))
        rows = {caps["infrastructure"][i]["name"]: caps["infrastructure"][i]
                for i in range(1, len(caps["infrastructure"])+1)}
        self.assertEqual(rows["modded-fast-belt"]["placed_by"], "belt-item")
        self.assertAlmostEqual(rows["modded-fast-belt"]["belt_speed"], 0.09375)
        self.assertEqual(rows["modded-inserter"]["inserter_drop_position"]["y"], 1)
        self.assertEqual(rows["modded-pole"]["supply_area_distance"], 4)
        self.assertEqual(rows["modded-pole"]["max_wire_distance"], 9)

    def test_runtime_fluidbox_port_positions_are_observed(self):
        lua = self.runtime()
        lua.execute("""test_prototypes.entity['fluid-machine']={
            type='assembling-machine', crafting_categories={crafting=true},
            energy_usage=1000, tile_width=3, tile_height=3,
            get_crafting_speed=function() return 1 end,
            fluidbox_prototypes={
                {production_type='input',
                 pipe_connections={{flow_direction='input',
                    positions={{x=0,y=-2},{x=2,y=0},
                               {x=0,y=2},{x=-2,y=0}}}}}
            }}""")
        caps, _, _, _ = cast(
            Any, lua.eval("package.loaded.observation.catalog_snapshot(1,32)"))
        rows = {caps["machines"][i]["name"]: caps["machines"][i]
                for i in range(1, len(caps["machines"])+1)}
        self.assertEqual(rows["fluid-machine"]["fluid_ports"][1]["index"], 1)
        self.assertEqual(rows["fluid-machine"]["fluid_ports"][1]["positions"][1]["y"], -2)

    def test_a_machine_without_an_observed_item_has_no_invented_placement(self):
        """A missing placement is unknown, never a guessed name."""
        lua = self.runtime()
        lua.execute("""test_prototypes.entity.machine={type='assembling-machine',
            crafting_categories={crafting=true}, energy_usage=2500,
            get_crafting_speed=function() return 0.75 end}""")
        caps, _, _, _ = cast(Any, lua.eval("package.loaded.observation.catalog_snapshot(1,32)"))
        rows = {caps["machines"][index]["name"]: caps["machines"][index]
                for index in range(1, len(caps["machines"]) + 1)}
        self.assertIn("machine", rows)
        self.assertNotIn("placed_by", rows["machine"])


    def test_large_researched_modpack_keeps_complete_technology_coverage(self):
        lua = self.runtime()
        lua.execute("""for i=1,2000 do
            test_player.force.technologies['technology-'..i]={researched=true,enabled=true,
                level=1,prototype={effects={}}}
            end""")
        caps, status, _, _ = cast(Any, lua.eval("package.loaded.observation.catalog_snapshot(1,32)"))
        self.assertEqual(len(caps["research"]), 2000)
        self.assertFalse(caps["truncated"])
        self.assertTrue(status["coverage_complete"])


    def test_batched_capabilities_preserve_full_fingerprint_and_coverage(self):
        lua = self.runtime()
        full, _ = cast(Any, lua.eval("package.loaded.observation.capabilities(1,100000,true)"))
        lua.execute("batch_context={}")
        total = 0
        last = None
        for page in range(1, 4):
            last, _ = cast(Any, lua.eval(
                f"package.loaded.observation.capabilities({page},16,true,batch_context)"))
            total += len(last["recipes"]) + len(last["excluded"])
        self.assertEqual(total, 40)
        assert last is not None
        self.assertEqual(last["source_fingerprint"], full["source_fingerprint"])

"""The row blueprint generator on real game data and on an invented mod.

The checker here shares no code with the generator: it follows items along the
belts of the finished blueprint and verifies what actually reaches each machine.
"""
import math
import tempfile
import unittest
from pathlib import Path

try:
    import factorio_offline as offline
except ImportError:
    raise unittest.SkipTest("Install tests/requirements-lua.txt to run the offline game tests")

from blueprint_codec import decode_payload
from blueprint_rows import _port_columns, generate, max_rate

MOD = offline.ROOT / "factorio-mod/autoengineer-input_2.1.25"
STEP = {0: (0, -1), 4: (1, 0), 8: (0, 1), 12: (-1, 0)}

# A mod the generator has never heard of: new items, a 4x4 machine with its own
# crafting category, and a much faster belt tier.
INVENTED_MOD = """
local function item(name, place) return {type="item", name=name, stack_size=50, place_result=place} end
data:extend{
  {type="recipe-category", name="zz-assembly"},
  item("zz-grit"), item("zz-resin"), item("zz-wire"), item("zz-shell"), item("zz-core"),
  item("zz-alloy"), item("zz-press", "zz-press"), item("zz-belt", "zz-belt"), item("zz-tunnel", "zz-tunnel"),
  {type="assembling-machine", name="zz-press", crafting_categories={"zz-assembly"}, crafting_speed=2.5,
   energy_usage="500kW", energy_source={type="electric"},
   collision_box={{-1.9,-1.9},{1.9,1.9}},
   fluid_boxes={{production_type="input", volume=200, pipe_connections={
     {flow_direction="input", direction=defines.direction.north, position={1.5,-1.5}}}}}},
  {type="fluid", name="zz-slurry", default_temperature=15, base_color={0,0,0}, flow_color={0,0,0}},
  {type="transport-belt", name="zz-belt", speed=0.25},
  {type="underground-belt", name="zz-tunnel", speed=0.25, max_distance=20},
  {type="recipe", name="zz-wire", categories={"zz-assembly"}, energy_required=1,
   ingredients={{type="item",name="zz-grit",amount=1}}, results={{type="item",name="zz-wire",amount=4}}},
  {type="recipe", name="zz-shell", categories={"zz-assembly"}, energy_required=2,
   ingredients={{type="item",name="zz-resin",amount=3}}, results={{type="item",name="zz-shell",amount=1}}},
  {type="recipe", name="zz-core", categories={"zz-assembly"}, energy_required=4,
   ingredients={{type="item",name="zz-wire",amount=6},{type="item",name="zz-shell",amount=2},
                {type="item",name="zz-grit",amount=1},{type="item",name="zz-resin",amount=1},
                {type="fluid",name="zz-slurry",amount=20}},
   results={{type="item",name="zz-core",amount=1}}},
  {type="recipe", name="zz-alloy", categories={"zz-assembly"}, energy_required=3,
   ingredients={{type="item",name="zz-wire",amount=2}},
   results={{type="item",name="zz-alloy",amount=1},{type="item",name="zz-shell",amount=3}}},
}
"""


def catalog_of(game):
    pages = game.pages()
    catalog = dict(pages[0]["capabilities"])
    catalog["recipes"] = [row for page in pages for row in (page["capabilities"]["recipes"] or [])]
    for recipe in catalog["recipes"]:
        recipe["enabled"] = True        # as with all research done
    return catalog


class Checker:
    """Trace a finished blueprint the way the game would move items and fluids."""

    def __init__(self, case, game, catalog, result):
        self.case = case
        self.raw = game.raw
        self.recipes = {row["name"]: row for row in catalog["recipes"]}
        self.prototypes = {row["name"]: row for row in catalog["infrastructure"] + catalog["machines"]}
        self.entities = decode_payload(result["blueprint"])["blueprint"]["entities"]
        self.wires = result["document"]["blueprint"]["wires"]
        self.result = result
        self.tiles = {}
        for entity in self.entities:
            row = self.prototypes[entity["name"]]
            size = row.get("size") or {"width": 1, "height": 1}
            width, height = size["width"], size["height"]
            if row.get("type") == "splitter":
                case.assertEqual(entity["direction"], 8)
            entity["x"] = round(entity["position"]["x"] - width / 2)
            entity["y"] = round(entity["position"]["y"] - height / 2)
            entity["w"], entity["h"], entity["row"] = width, height, row
            entity["kind"] = "machine" if entity.get("recipe") else row.get("type")
            for i in range(width):
                for j in range(height):
                    spot = (entity["x"] + i, entity["y"] + j)
                    case.assertNotIn(spot, self.tiles, f"overlap at {spot}")
                    self.tiles[spot] = entity
        self.machines = [e for e in self.entities if e["kind"] == "machine"]

    # --- belts -------------------------------------------------------------
    def belt_at(self, spot):
        entity = self.tiles.get(spot)
        if entity and entity["kind"] in ("transport-belt", "underground-belt", "splitter"):
            return entity
        return None

    def next_tiles(self, spot):
        belt = self.belt_at(spot)
        assert belt is not None
        dx, dy = STEP[belt.get("direction", 0)]
        if belt["kind"] == "splitter":
            return [(belt["x"] + i, belt["y"] + 1) for i in (0, 1)]
        if belt["kind"] == "underground-belt" and belt["type"] == "input":
            for distance in range(1, belt["row"]["max_distance"] + 1):
                there = (spot[0] + dx * distance, spot[1] + dy * distance)
                other = self.belt_at(there)
                if other and other["name"] == belt["name"] and other.get("direction", 0) == belt.get("direction", 0):
                    self.case.assertEqual(other["type"], "output", f"two entrances in a row at {there}")
                    return [there]
            self.case.fail(f"underground belt at {spot} has no exit")
        return [(spot[0] + dx, spot[1] + dy)]

    # --- pipes -------------------------------------------------------------
    def openings(self, entity):
        """Return the tiles a pipe or underground pipe connects to above ground."""
        sides = list(STEP) if entity["kind"] == "pipe" else [entity.get("direction", 0)]
        return [(entity["x"] + STEP[s][0], entity["y"] + STEP[s][1]) for s in sides]

    def ports(self):
        """Yield machine ports from the game's own prototype data."""
        for machine in self.machines:
            data = next(self.raw[kind][machine["name"]]
                        for kind in ("assembling-machine", "furnace", "rocket-silo")
                        if self.raw[kind] and self.raw[kind][machine["name"]])
            turn = machine.get("direction", 0)
            counters = {}
            for box in (data["fluid_boxes"].values() if data["fluid_boxes"] else ()):
                kind = box["production_type"]
                counters[kind] = counters.get(kind, 0) + 1
                for connection in box["pipe_connections"].values():
                    if connection["direction"] is None:
                        continue
                    point = connection["position"]
                    x = point["x"] if point["x"] is not None else point[1]
                    y = point["y"] if point["y"] is not None else point[2]
                    for _ in range(turn // 4):
                        x, y = -y, x
                    inside = (math.floor(machine["position"]["x"] + x), math.floor(machine["position"]["y"] + y))
                    side = (connection["direction"] + turn) % 16
                    outside = (inside[0] + STEP[side][0], inside[1] + STEP[side][1])
                    yield machine["entity_number"], kind, counters[kind], inside, outside

    def networks(self):
        pipes = {(e["x"], e["y"]): e for e in self.entities if e["kind"] in ("pipe", "pipe-to-ground")}
        links = {spot: set() for spot in pipes}
        for spot, entity in pipes.items():
            for other in self.openings(entity):
                if other in pipes and spot in self.openings(pipes[other]):
                    links[spot].add(other)
            if entity["kind"] == "pipe-to-ground":
                # The hidden run leaves opposite the opening.
                back = (entity.get("direction", 0) + 8) % 16
                for distance in range(1, entity["row"]["max_distance"] + 1):
                    there = (spot[0] + STEP[back][0] * distance, spot[1] + STEP[back][1] * distance)
                    other = pipes.get(there)
                    if (other and other["name"] == entity["name"]
                            and other.get("direction", 0) % 8 == back % 8):
                        if other.get("direction", 0) == back:
                            links[spot].add(there)
                            links[there].add(spot)
                        break
        # A pump carries the same fluid on into the next line.
        for pump in (e for e in self.entities if e["kind"] == "pump"):
            above, below = (pump["x"], pump["y"] - 1), (pump["x"], pump["y"] + 2)
            self.case.assertIn(above, pipes, "a pump takes from nothing")
            self.case.assertIn(below, pipes, "a pump feeds nothing")
            links[above].add(below)
            links[below].add(above)
        network = {}
        for spot in pipes:
            waiting = [spot]
            while waiting:
                here = waiting.pop()
                if here not in network:
                    network[here] = spot
                    waiting += links[here]
        return pipes, network

    def check_fluids(self):
        pipes, network = self.networks()
        holds = {}
        for entry in (e for e in self.result["inputs"] if e["kind"] == "pipe"):
            net = network[(entry["x"], entry["y"])]
            self.case.assertNotIn(net, holds, "two fluids share a pipe")
            holds[net] = entry["items"][0]
        used = {}
        for number, kind, box, inside, outside in self.ports():
            if outside in pipes and inside in self.openings(pipes[outside]):
                used.setdefault((number, kind), {})[box] = network[outside]
        for machine in self.machines:
            recipe = self.recipes[machine["recipe"]]
            nets = used.get((machine["entity_number"], "output"), {})
            fluids = [part for part in recipe["products"] if part["type"] == "fluid"]
            for order, part in enumerate(fluids, 1):
                box = int(part.get("fluidbox_index") or order)
                self.case.assertIn(box, nets, f"{recipe['name']}: {part['name']} is not piped")
                self.case.assertEqual(holds.setdefault(nets[box], part["name"]), part["name"],
                                      "two fluids share a pipe")
        for machine in self.machines:
            recipe = self.recipes[machine["recipe"]]
            wanted = sorted(p["name"] for p in recipe["ingredients"] if p["type"] == "fluid")
            nets = used.get((machine["entity_number"], "input"), {})
            got = sorted(holds.get(net, "nothing") for net in nets.values())
            self.case.assertEqual(got, wanted, f"{recipe['name']} fluids")
        for output in (o for o in self.result["outputs"] if o["kind"] == "pipe"):
            self.case.assertEqual(holds.get(network[(output["x"], output["y"])]), output["item"])

    # --- everything ----------------------------------------------------------
    def check(self):
        inserters = [e for e in self.entities if e["kind"] == "inserter"]
        ends = []
        for inserter in inserters:
            turn = inserter.get("direction", 0) // 4
            points = []
            for key in ("inserter_pickup_position", "inserter_drop_position"):
                x, y = inserter["row"][key]["x"], inserter["row"][key]["y"]
                for _ in range(turn):
                    x, y = -y, x
                points.append((math.floor(inserter["x"] + .5 + x), math.floor(inserter["y"] + .5 + y)))
            ends.append(points)
        feeds = {}
        for spot, entity in self.tiles.items():
            if not self.belt_at(spot):
                continue
            for target in self.next_tiles(spot):
                if self.belt_at(target):
                    source = (entity["x"], entity["y"])
                    self.case.assertEqual(feeds.setdefault(target, source), source, f"two belts feed {target}")

        carried = {}

        def flow(start, items):
            waiting = [start]
            while waiting:
                spot = waiting.pop()
                if self.belt_at(spot) and not items <= carried.setdefault(spot, set()):
                    carried[spot] |= items
                    waiting += self.next_tiles(spot)

        for entry in (e for e in self.result["inputs"] if e["kind"] == "belt"):
            spot = (entry["x"], entry["y"])
            self.case.assertIsNotNone(self.belt_at(spot), f"no input belt at {spot}")
            self.case.assertNotIn(spot, feeds, "an input belt is fed from inside the blueprint")
            flow(spot, set(entry["items"]))
        for source, drop in ends:
            machine = self.tiles.get(source)
            if machine and machine["kind"] == "machine":
                self.case.assertIsNotNone(self.belt_at(drop), f"output inserter drops on nothing at {drop}")
                flow(drop, {p["name"] for p in self.recipes[machine["recipe"]]["products"] if p["type"] == "item"})

        received = {machine["entity_number"]: set() for machine in self.machines}
        for source, drop in ends:
            machine = self.tiles.get(drop)
            if machine and machine["kind"] == "machine":
                self.case.assertIsNotNone(self.belt_at(source), f"input inserter picks from nothing at {source}")
                wanted = {p["name"] for p in self.recipes[machine["recipe"]]["ingredients"]}
                here = carried.get(source, set())
                self.case.assertTrue(here <= wanted, f"{machine['recipe']} belt carries {here - wanted}")
                received[machine["entity_number"]] |= here
        for machine in self.machines:
            wanted = {p["name"] for p in self.recipes[machine["recipe"]]["ingredients"] if p["type"] == "item"}
            self.case.assertEqual(received[machine["entity_number"]], wanted,
                                  f"{machine['recipe']} at {(machine['x'], machine['y'])}")
        for output in (o for o in self.result["outputs"] if o["kind"] == "belt"):
            self.case.assertIn(output["item"], carried.get((output["x"], output["y"]), set()))
        self.check_fluids()
        self.check_power(inserters + self.machines + [e for e in self.entities if e["kind"] == "pump"])

    def check_power(self, consumers):
        poles = {e["entity_number"]: e for e in self.entities if e["row"].get("type") == "electric-pole"}
        for consumer in consumers:
            self.case.assertTrue(any(
                pole["x"] + .5 - pole["row"]["supply_area_distance"] < consumer["x"] + consumer["w"]
                and pole["x"] + .5 + pole["row"]["supply_area_distance"] > consumer["x"]
                and pole["y"] + .5 - pole["row"]["supply_area_distance"] < consumer["y"] + consumer["h"]
                and pole["y"] + .5 + pole["row"]["supply_area_distance"] > consumer["y"]
                for pole in poles.values()), f"{consumer['name']} has no power")
        links = {number: set() for number in poles}
        for first, _, second, _ in self.wires:
            a, b = poles[first], poles[second]
            self.case.assertLessEqual(math.dist((a["x"], a["y"]), (b["x"], b["y"])), a["row"]["max_wire_distance"])
            links[first].add(second)
            links[second].add(first)
        seen, waiting = set(), [min(poles)]
        while waiting:
            number = waiting.pop()
            if number not in seen:
                seen.add(number)
                waiting += links[number]
        self.case.assertEqual(seen, set(poles), "the power network is split")


@unittest.skipUnless(offline.game_root(), "no Factorio 2.1 installation")
class VanillaBlueprints(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.game = offline.Game(offline.game_root(), MOD)
        cls.catalog = catalog_of(cls.game)

    def test_every_generated_blueprint_moves_the_right_items(self):
        items = sorted({part["name"] for recipe in self.catalog["recipes"]
                        if not recipe["hidden"] and "recycling" not in recipe["categories"]
                        for part in recipe["products"]})
        built = 0
        for item in items:
            result = generate(self.catalog, {"item": item, "per_minute": 30})
            self.assertIn(result["status"], ("ok", "unsupported"), item)
            if result["status"] == "ok":
                built += 1
                with self.subTest(item=item):
                    Checker(self, self.game, self.catalog, result).check()
        self.assertGreaterEqual(built, 170, f"only {built} of {len(items)} items built")

    def test_splitters_and_pipes_are_used(self):
        for request, expected in (({"item": "iron-gear-wheel", "per_minute": 2000}, "splitter"),
                                  ({"item": "battery", "per_minute": 60}, "pipe-to-ground"),
                                  ({"item": "sulfur", "per_minute": 240}, "pipe"),
                                  ({"item": "plastic-bar", "per_minute": 120}, "pipe"),
                                  # ports only fit with the machine turned a quarter
                                  ({"item": "electromagnetic-science-pack", "per_minute": 30}, "pipe"),
                                  # a solid product with a fluid by-product
                                  ({"item": "stone", "per_minute": 30}, "pipe")):
            with self.subTest(**request):
                result = generate(self.catalog, request)
                self.assertEqual(result["status"], "ok", result)
                kinds = {row["name"]: row["type"] for row in self.catalog["infrastructure"]}
                used = {kinds.get(e["name"]) for e in result["document"]["blueprint"]["entities"]}
                self.assertIn(expected, used)
                Checker(self, self.game, self.catalog, result).check()

    def test_a_high_rate_is_split_into_copies(self):
        result = generate(self.catalog, {"item": "iron-gear-wheel", "per_minute": 2000})
        self.assertEqual(result["status"], "ok", result)
        self.assertGreater(result["modules"], 1)
        Checker(self, self.game, self.catalog, result).check()

    def test_slow_inserters_get_more_machines(self):
        import copy
        request = {"item": "electronic-circuit", "per_minute": 60}
        slow = copy.deepcopy(self.catalog)
        for row in slow["infrastructure"]:
            if row["type"] == "inserter":
                row["inserter_rotation_speed"] /= 8
        quick, many = generate(self.catalog, request), generate(slow, request)
        def count(result):
            return sum(stage["count"] for stage in result["stages"])
        self.assertGreater(count(many), count(quick))
        self.assertTrue(any("inserters limit" in warning for warning in many["warnings"]))

    def test_long_pipelines_get_powered_pumps(self):
        result = generate(self.catalog, {"item": "selector-combinator", "per_minute": 15})
        self.assertEqual(result["status"], "ok", result.get("reason"))
        checker = Checker(self, self.game, self.catalog, result)
        pumps = [e for e in checker.entities if e["kind"] == "pump"]
        self.assertTrue(pumps)
        self.assertGreater(max(e["y"] for e in checker.entities), 320)
        checker.check()

    def test_unnamed_fluids_take_the_machines_last_ports(self):
        machine = {"size": {"width": 5, "height": 5}, "fluid_ports": [
            {"index": index, "production_type": "input", "direction": 8,
             "positions": [{"x": x, "y": 2}]} for index, x in ((1, -2), (2, 0), (3, 2))]}

        def columns(*named):
            parts = [{"name": f"f{n}", "fluidbox_index": index} for n, index in enumerate(named)]
            return [column for _, column, _ in _port_columns(machine, parts, "input", 0) or []]

        self.assertEqual(columns(1, 2), [2, 4])          # the mod's own numbering
        self.assertEqual(columns(None, None), [2, 4])
        self.assertEqual(columns(2, 3), [2, 4])          # named by the recipe
        self.assertEqual(columns(1), [0])

    def test_a_fluid_is_never_made_from_itself_by_barrels(self):
        result = generate(self.catalog, {"item": "water", "per_minute": 60})
        if result["status"] == "ok":
            self.assertNotIn("water-barrel", [stage["recipe"] for stage in result.get("stages") or []])

    def test_a_megabase_rate_becomes_copies_of_one_block(self):
        result = generate(self.catalog, {"item": "electronic-circuit", "per_minute": 100000})
        self.assertEqual(result["status"], "ok", result.get("reason"))
        self.assertGreater(result["copies"], 1)
        self.assertLessEqual(len(result["document"]["blueprint"]["entities"]), 20000)
        self.assertIn(f"place this one {result['copies']} times", result["warnings"][0])

    def test_the_largest_rate_fits_one_blueprint(self):
        request = {"item": "electronic-circuit"}
        top = max_rate(self.catalog, request) or 0
        self.assertGreater(top, 120)
        self.assertEqual(generate(self.catalog, {**request, "per_minute": top})["copies"], 1)

    def test_modules_and_beacons_mean_fewer_machines(self):
        request = {"item": "electronic-circuit", "per_minute": 600}
        plain = generate(self.catalog, request)
        boosted = generate(self.catalog, {**request, "modules": True, "beacons": True})
        self.assertEqual(boosted["status"], "ok", boosted.get("reason"))

        def count(result):
            return sum(stage["count"] for stage in result.get("stages") or [])

        self.assertLess(count(boosted), count(plain))
        checker = Checker(self, self.game, self.catalog, boosted)
        beacons = [e for e in checker.entities if e["name"] == "beacon"]
        self.assertTrue(beacons)
        self.assertTrue(all(e.get("items") for e in beacons + checker.machines))
        checker.check()
        checker.check_power(beacons)

    def test_unbuildable_requests_say_why(self):
        for request in ({"item": "no-such-item", "per_minute": 1},
                        {"item": "iron-gear-wheel", "per_minute": -1},
                        {"item": "metallic-asteroid-chunk", "per_minute": 10}):
            result = generate(self.catalog, request)
            self.assertEqual(result["status"], "unsupported", request)
            self.assertTrue(result["reason"])

    def test_a_recipe_with_several_item_products_builds(self):
        """A machine has one output buffer, so the products share a belt."""
        result = generate(self.catalog, {"item": "jelly", "per_minute": 30})
        self.assertEqual(result["status"], "ok", result)
        outputs = {entry["item"] for entry in result["outputs"]}
        self.assertIn("jelly", outputs)
        self.assertIn("jellynut-seed", outputs)
        self.assertTrue(any("also makes jellynut-seed" in note for note in result["warnings"]),
                        result["warnings"])
        Checker(self, self.game, self.catalog, result).check()

    def test_a_fluid_with_an_item_by_product_keeps_both(self):
        """The wanted fluid leaves on a pipe, the item on a belt."""
        result = generate(self.catalog, {"item": "water", "per_minute": 30})
        self.assertEqual(result["status"], "ok", result)
        kinds = {entry["item"]: entry["kind"] for entry in result["outputs"]}
        self.assertEqual(kinds.get("water"), "pipe")
        self.assertEqual(kinds.get("barrel"), "belt")
        Checker(self, self.game, self.catalog, result).check()

    def test_a_recipe_that_consumes_its_own_output_is_never_used(self):
        """Kovarex gives back 41 of 40: counting all 41 would be wrong."""
        for item in ("uranium-235", "uranium-238", "pentapod-egg"):
            with self.subTest(item=item):
                result = generate(self.catalog, {"item": item, "per_minute": 30})
                for stage in result.get("stages") or ():
                    recipe = next(r for r in self.catalog["recipes"] if r["name"] == stage["recipe"])
                    self.assertNotIn(stage["item"], [p["name"] for p in recipe["ingredients"]])
        result = generate(self.catalog, {"item": "uranium-235", "per_minute": 30,
                                         "recipes": {"uranium-235": "kovarex-enrichment-process"}})
        self.assertEqual(result["status"], "unsupported", result)
        self.assertIn("loop is not built yet", result["reason"])

    def test_a_chance_based_product_is_still_refused(self):
        """The wanted amount cannot be promised when the yield is a chance."""
        for item in ("yumako-seed", "copper-bacteria", "metallic-asteroid-chunk"):
            with self.subTest(item=item):
                result = generate(self.catalog, {"item": item, "per_minute": 30})
                self.assertEqual(result["status"], "unsupported", result)
                self.assertIn("chance-based yield", result["reason"])

    def test_a_multi_product_recipe_is_not_used_as_an_input(self):
        """One belt cannot be split, so such an ingredient is supplied."""
        result = generate(self.catalog, {"item": "iron-plate", "per_minute": 30})
        self.assertEqual(result["status"], "ok", result)
        recipes = {stage["recipe"] for stage in result["stages"]}
        self.assertNotIn("advanced-metallic-asteroid-crushing", recipes)
        supplied = {name for entry in result["inputs"] for name in entry["items"]}
        self.assertIn("iron-ore", supplied)
        Checker(self, self.game, self.catalog, result).check()


@unittest.skipUnless(offline.game_root(), "no Factorio 2.1 installation")
class ModdedBlueprints(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "data.lua").write_text(INVENTED_MOD, encoding="utf-8")
            cls.game = offline.Game(offline.game_root(), MOD, {"zz-mod": Path(folder)})
            cls.catalog = catalog_of(cls.game)

    def test_an_unknown_mod_is_built_from_its_own_data(self):
        result = generate(self.catalog, {"item": "zz-core", "per_minute": 120, "belt": "zz-belt"})
        self.assertEqual(result["status"], "ok", result)
        self.assertEqual({stage["machine"] for stage in result["stages"]}, {"zz-press"})
        self.assertEqual({stage["item"] for stage in result["stages"]}, {"zz-core", "zz-wire", "zz-shell"})
        names = {entity["name"] for entity in result["document"]["blueprint"]["entities"]}
        self.assertIn("zz-tunnel", names)
        self.assertIn("zz-slurry", [name for entry in result["inputs"] for name in entry["items"]])
        Checker(self, self.game, self.catalog, result).check()

    def test_a_mod_recipe_with_several_item_products_builds(self):
        """A mod recipe with two item products sends both down one belt."""
        result = generate(self.catalog, {"item": "zz-alloy", "per_minute": 60})
        self.assertEqual(result["status"], "ok", result)
        outputs = {entry["item"] for entry in result["outputs"]}
        self.assertIn("zz-alloy", outputs)
        self.assertIn("zz-shell", outputs)
        self.assertTrue(any("also makes zz-shell" in note for note in result["warnings"]),
                        result["warnings"])
        Checker(self, self.game, self.catalog, result).check()


if __name__ == "__main__":
    unittest.main()

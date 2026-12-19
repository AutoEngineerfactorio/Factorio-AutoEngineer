"""Row-layout blueprint generator that works from whatever the game reports.

Every name, size, speed and reach comes from the observed catalog, so vanilla
and modded prototypes are handled the same way.  The layout is fixed rather
than searched for:

* each stage is a row of machines with input belts, an inserter row, the
  machines, another inserter row and the output belt;
* one producer row feeds exactly one consumer row, down its own column on the
  west side, and horizontal runs pass under the columns with underground belts
  or underground pipes;
* each supplied item or fluid comes down one trunk column from the top, split
  to the rows that need it (splitters for belts, plain junctions for pipes);
* fluid rows run above and below the machines and rise into their ports.

Anything this layout cannot express is reported; it is never guessed.  Items
that cannot be made here (no recipe of their own, no usable machine) become
inputs you supply from the top.  Fluids are always supplied.

A machine has one output buffer, so a recipe with several item products sends
them all down the same belt.  The wanted item and the others leave together,
and the others are reported.  A row that feeds another machine would have to
deliver that whole mix, and one belt cannot be split into two item streams,
so such a recipe is only built for the item the request names.

``generate(catalog, request)`` takes and returns plain JSON data, so a local
model can call it as a tool.  See :data:`TOOL`.
"""
from __future__ import annotations

import argparse
import json
import math
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any, Mapping

from blueprint_encoder import encode_document

NORTH, EAST, SOUTH, WEST = 0, 4, 8, 12
COPPER_WIRE = 5
#: Items per second carried by a belt moving one tile per tick.
BELT_ITEMS_PER_SPEED = 480.0
MAX_STAGES = 40
MAX_DEPTH = 12
MAX_MACHINES = 2000
# One fluid line may not be longer than 320 tiles; pump well before that.
PUMP_EVERY = 250

# A real inserter picking from a belt falls a little short of its turning speed.
INSERTER_SHARE = 0.85
MAX_ENTITIES = 20000               # the blueprint codec's own limit
MAX_COPIES = 1000
BEACONS_EACH = 2           # beacons touching each machine when beacons are asked for
MACHINE_MODULES, BEACON_MODULES = 4, 1      # the game's inventory numbers
# Fluid per second taken as "full" for a layout that only pipes limit.
PIPE_CEILING = 1200.0

TOOL = {
    "name": "generate_blueprint",
    "description": "Build a Factorio blueprint string that makes one item at a given rate, "
                   "using only the recipes and prototypes observed in the player's game.",
    "parameters": {
        "type": "object",
        "properties": {
            "item": {"type": "string", "description": "Item or fluid prototype name to produce."},
            "per_minute": {"type": "number", "description": "Wanted output per minute."},
            "external": {"type": "array", "items": {"type": "string"},
                         "description": "Items the player supplies instead of building."},
            "recipes": {"type": "object", "additionalProperties": {"type": "string"},
                        "description": "Recipe to use for an item, by item name."},
            "machines": {"type": "object", "additionalProperties": {"type": "string"},
                         "description": "Machine to use for a recipe, by recipe name."},
            "belt": {"type": "string", "description": "Transport belt prototype to use."},
        },
        "required": ["item", "per_minute"],
    },
}


class Unsupported(ValueError):
    """The request cannot be built with this layout or this catalog."""


def _size(row: Mapping[str, Any]) -> tuple[int, int] | None:
    size = row.get("size")
    if not isinstance(size, Mapping):
        return None
    return int(size["width"]), int(size["height"])


@dataclass
class Kit:
    """The transport and power prototypes chosen from the observed game."""

    belt: Mapping[str, Any]
    underground: Mapping[str, Any]
    splitter: Mapping[str, Any]          # empty when unavailable
    inserter: Mapping[str, Any]
    long_inserter: Mapping[str, Any]
    pole: Mapping[str, Any]
    pipe: Mapping[str, Any]
    pipe_tunnel: Mapping[str, Any]
    pump: Mapping[str, Any] = field(default_factory=dict)    # empty when unavailable
    beacon: Mapping[str, Any] = field(default_factory=dict)  # empty when unavailable
    warnings: list[str] = field(default_factory=list)

    @property
    def belt_rate(self) -> float:
        return float(self.belt["belt_speed"]) * BELT_ITEMS_PER_SPEED


def _reach(row: Mapping[str, Any]) -> int | None:
    """Return 1 or 2 for a straight inserter, ``None`` for any other shape."""
    pickup, drop = row.get("inserter_pickup_position"), row.get("inserter_drop_position")
    if not pickup or not drop or abs(pickup["x"]) > 0.3 or abs(drop["x"]) > 0.3:
        return None
    reach = round(-pickup["y"])
    return reach if reach in (1, 2) and round(drop["y"]) == reach else None


class TooBig(Unsupported):
    """The layout would pass a size limit; ``excess`` says by what factor."""

    def __init__(self, reason: str, excess: float) -> None:
        super().__init__(reason)
        self.excess = excess


def choose_kit(infrastructure: list[Mapping[str, Any]], belt_name: str | None = None) -> Kit:
    """Pick matching transport and power prototypes the player can place."""
    placeable = [row for row in infrastructure if row.get("placed_by")]

    def of(kind: str) -> list[Mapping[str, Any]]:
        return [row for row in placeable if row.get("type") == kind]

    pairs = []
    for belt in of("transport-belt"):
        for under in of("underground-belt"):
            if (under.get("belt_speed") == belt.get("belt_speed")
                    and (under.get("max_distance") or 0) >= 2 and belt.get("belt_speed")):
                pairs.append((belt, under))
    if belt_name:
        pairs = [pair for pair in pairs if pair[0]["name"] == belt_name]
    if not pairs:
        raise Unsupported("No transport belt with a matching underground belt is available"
                          + (f" for {belt_name!r}" if belt_name else ""))
    # The slowest tier is the cheapest; a faster one is used by naming it.
    belt, underground = min(pairs, key=lambda pair: (pair[0]["belt_speed"], pair[0]["name"]))

    def fastest(reach: int) -> Mapping[str, Any] | None:
        rows = [row for row in of("inserter") if _reach(row) == reach and _size(row) == (1, 1)]
        return max(rows, key=lambda row: (row.get("inserter_rotation_speed") or 0, row["name"]),
                   default=None)

    inserter = fastest(1)
    if inserter is None:
        raise Unsupported("No straight one-tile inserter is available")
    poles = [row for row in of("electric-pole")
             if _size(row) == (1, 1) and row.get("supply_area_distance") and row.get("max_wire_distance")]
    if not poles:
        raise Unsupported("No one-tile electric pole is available")
    pole = max(poles, key=lambda row: (row["supply_area_distance"], row["max_wire_distance"], row["name"]))
    splitter = min((row for row in of("splitter")
                    if row.get("belt_speed") == belt["belt_speed"] and _size(row) == (2, 1)),
                   key=lambda row: row["name"], default=None)
    pipe = min((row for row in of("pipe") if _size(row) == (1, 1)),
               key=lambda row: row["name"], default=None)
    tunnel = max((row for row in of("pipe-to-ground") if (row.get("max_distance") or 0) >= 2),
                 key=lambda row: (row["max_distance"], row["name"]), default=None)
    pump = min((row for row in of("pump") if _size(row) == (1, 2)),
               key=lambda row: row["name"], default=None)
    return Kit(belt, underground, splitter or {}, inserter, fastest(2) or {}, pole, pipe or {},
               tunnel or {}, pump or {},
               min((row for row in of("beacon") if _size(row) == (3, 3)),
                   key=lambda row: row["name"], default={}))


@dataclass
class Fit:
    """How one machine type holds one recipe's inserters, pipes and pole."""

    facing: int                              # machine direction
    fluids_in: list[tuple[str, int, int]]    # (fluid, port column, NORTH or SOUTH)
    fluids_out: list[tuple[str, int, int]]
    top: list[int]                           # inserter columns above
    bottom: list[int]                        # inserter columns below
    pole: int
    cell: int                                # tiles from one machine to the next
    offset: int = 0                          # free columns before the first machine


@dataclass
class Stage:
    """One recipe made by one row of one machine type."""

    item: str
    recipe: Mapping[str, Any]
    machine: Mapping[str, Any]
    children: list["Stage"]
    raw: dict[str, float]          # supplied item -> amount per craft
    made: dict[str, float]         # built intermediate -> amount per craft
    output_per_craft: float
    solid_output: bool
    fit: Fit
    crafts: float = 0.0            # per second, per unit of final output
    output_items: list[str] = field(default_factory=list)   # items on the output belt
    output_load: float = 0.0       # items per craft on the output belt
    speed: float = 1.0             # multiplier from modules and beacons
    modules: tuple[str, ...] = ()  # in each machine
    beacon: tuple[str, ...] = ()   # modules in each beacon; empty without beacons

    @property
    def machine_rate(self) -> float:
        """Crafts per second of one machine."""
        return float(self.machine["crafting_speed"]) * self.speed / float(self.recipe["crafting_time"])

    @property
    def belt_output(self) -> bool:
        """True when items leave this stage on a belt."""
        return bool(self.output_items)


def _port_columns(machine: Mapping[str, Any], parts: list, kind: str,
                  facing: int) -> list[tuple[str, int, int]] | None:
    """Return the column each fluid connects in, or ``None`` if it cannot."""
    width, height = _size(machine) or (1, 1)
    boxes: dict[int, list] = {}
    for port in machine.get("fluid_ports") or ():
        if port.get("production_type") == kind:
            boxes.setdefault(port["index"], []).append(port)
    order = sorted(boxes)
    free = list(order)
    result = []
    named = [int(part.get("fluidbox_index") or 0) for part in parts]
    # The game gives fluids that name no box the machine's last boxes, in order.
    # The mod numbers several such fluids 1, 2, ... to record that order.
    shift = 0
    if kind == "input" and len(parts) > 1 and (
            not any(named) or sorted(named) == list(range(1, len(parts) + 1))):
        shift = max(0, len(order) - len(parts))
    for position, part in enumerate(parts, 1):
        wanted = int(part.get("fluidbox_index") or 0)
        if shift:
            wanted = (wanted or position) + shift
        if wanted:
            if not 1 <= wanted <= len(order) or order[wanted - 1] not in free:
                return None
            index = order[wanted - 1]
        elif free:
            index = free[0]
        else:
            return None
        free.remove(index)
        for port in boxes[index]:
            if port.get("direction") is None:
                continue
            side = (port["direction"] + facing) % 16
            if side not in (NORTH, SOUTH):
                continue
            x, y = port["positions"][0]["x"], port["positions"][0]["y"]
            for _ in range(facing // 4):
                x, y = -y, x
            column, row = math.floor(width / 2 + x), math.floor(height / 2 + y)
            if 0 <= column < width and row == (0 if side == NORTH else height - 1):
                result.append((part["name"], column, side))
                break
        else:
            return None
    return result


def fit_machine(machine: Mapping[str, Any], fluids_in: list, fluids_out: list, belts: int,
                belt_output: bool, kit: Kit) -> Fit:
    """Arrange one machine cell, or raise when this machine cannot hold it."""
    width, height = _size(machine) or (1, 1)
    if belts > (3 if kit.long_inserter and width >= 2 and height >= 2 else 1):
        raise Unsupported("it needs more input belts than fit")
    if (fluids_in or fluids_out) and not (kit.pipe and kit.pipe_tunnel):
        raise Unsupported("no pipe with an underground pipe is available")
    supply = math.floor(kit.pole["supply_area_distance"])
    facings = (NORTH, SOUTH, EAST, WEST) if width == height else (NORTH, SOUTH)
    for facing in facings:
        ins = _port_columns(machine, fluids_in, "input", facing)
        outs = _port_columns(machine, fluids_out, "output", facing)
        if ins is None or outs is None:
            continue
        taken_top = {column for _, column, side in ins + outs if side == NORTH}
        taken_bottom = {column for _, column, side in ins + outs if side == SOUTH}
        top = [c for c in range(width) if c not in taken_top][:min(belts, 2)]
        need = int(belt_output) + int(belts == 3)
        bottom = [c for c in range(width) if c not in taken_bottom][:need]
        if len(top) < min(belts, 2) or len(bottom) < need:
            continue
        second_pole = height + 1 > supply
        candidates = [c for c in range(width + 1)
                      if c not in taken_top and c not in top
                      and (not second_pole or (c not in taken_bottom and c not in bottom))]
        columns = top + bottom
        best = min(candidates, default=None,
                   key=lambda c: (max((abs(c - o) for o in columns), default=0), c))
        if best is None or any(abs(best - o) > supply for o in columns):
            continue
        return Fit(facing, ins, outs, top, bottom, best, max(width, best + 1))
    raise Unsupported("its fluid ports and inserters do not fit this layout")


class Planner:
    """Choose one recipe and machine per item, as a tree."""

    def __init__(self, catalog: Mapping[str, Any], request: Mapping[str, Any], kit: Kit):
        self.kit = kit
        self.request = request
        self.modules = [row for row in catalog.get("infrastructure") or () if row.get("type") == "module"]
        if (request.get("modules") or request.get("beacons")) and not self.modules:
            raise Unsupported("this export has no module data; restart Factorio, load your save, "
                              "and try again")
        self.external = set(request.get("external") or ())
        self.wanted_recipes = dict(request.get("recipes") or {})
        self.wanted_machines = dict(request.get("machines") or {})
        self.recipes = {row["name"]: row for row in catalog.get("recipes") or ()}
        self.machines = [row for row in catalog.get("machines") or ()
                         if row.get("placed_by") and _size(row) and row.get("crafting_speed")]
        self.notes: list[str] = []
        self.stages = 0

    def _machines_for(self, recipe: Mapping[str, Any]) -> list[Mapping[str, Any]]:
        """Return the usable machines for a recipe, fastest first."""
        categories = set(recipe.get("categories") or [recipe.get("category")])
        able = [m for m in self.machines if categories & set(m["crafting_categories"])]
        wanted = self.wanted_machines.get(recipe["name"])
        if wanted:
            able = [m for m in able if m["name"] == wanted]
            if not able:
                raise Unsupported(f"{wanted!r} cannot craft {recipe['name']!r}")
        electric = [m for m in able if m.get("energy_source") == "electric"]
        if not electric:
            raise Unsupported(f"no placeable electric machine crafts {recipe['name']!r}")
        return sorted(electric, key=lambda m: (-m["crafting_speed"], m["name"]))

    @staticmethod
    def _consumes(recipe: Mapping[str, Any], item: str) -> bool:
        """True for a loop recipe: it needs some of ``item`` to make ``item``."""
        return any(part.get("name") == item for part in recipe.get("ingredients") or ())

    def _recipe(self, item: str, target: bool) -> Mapping[str, Any] | None:
        chosen = self.wanted_recipes.get(item)
        if chosen:
            if chosen not in self.recipes:
                raise Unsupported(f"unknown recipe {chosen!r}")
            return self.recipes[chosen]
        named = self.recipes.get(item)
        if (named and named.get("enabled") and not named.get("hidden")
                and not self._consumes(named, item)):
            return named
        if not target:
            # Without a recipe of its own an item counts as a raw material:
            # anything else would turn ores into asteroid or recycling chains.
            return None
        others = sorted(
            name for name, row in self.recipes.items()
            if row.get("enabled") and not row.get("hidden")
            and "recycling" not in (row.get("categories") or [row.get("category")])
            and any(p["name"] == item for p in row.get("products") or ()))
        loops = [name for name in others if self._consumes(self.recipes[name], item)]
        others = [name for name in others if name not in loops]
        if not others:
            if loops:
                raise Unsupported(f"recipe {loops[0]!r} uses {item!r} to make it; "
                                  "such a loop is not built yet")
            raise Unsupported(f"no enabled recipe makes {item!r}")
        if len(others) > 1:
            self.notes.append(f"{item}: used recipe {others[0]!r}; alternatives are {others[1:]}")
        return self.recipes[others[0]]

    def stage(self, item: str, ancestors: tuple[str, ...] = ()) -> Stage:
        """Return the stage making ``item``, or raise when it cannot be built."""
        recipe = self._recipe(item, not ancestors)
        if recipe is None:
            raise Unsupported(f"{item!r} has no recipe of its own")
        if self._consumes(recipe, item):
            # Counting everything it puts out would overstate the rate.
            raise Unsupported(f"recipe {recipe['name']!r} uses {item!r} to make it; "
                              "such a loop is not built yet")
        products = recipe.get("products") or []
        wanted = [part for part in products if part.get("name") == item]
        if len(wanted) != 1:
            raise Unsupported(f"recipe {recipe['name']!r} does not make {item!r} exactly once")
        product = wanted[0]
        if product.get("deterministic") is False or not product.get("amount"):
            raise Unsupported(f"recipe {recipe['name']!r} has a chance-based yield")
        solid_output = product.get("type") == "item"
        if ancestors and not solid_output:
            raise Unsupported(f"{item!r} is a fluid")
        # A machine has one output buffer, so every item product leaves it on
        # the same belt: the wanted item and the others travel together.
        item_products = [part for part in products if part.get("type") == "item"]
        others = [part for part in item_products if part["name"] != item]
        if others and ancestors:
            # This row would feed another machine, which would then receive the
            # whole mix.  One belt cannot be split into two item streams.
            raise Unsupported(f"recipe {recipe['name']!r} also makes "
                              + ", ".join(sorted(part["name"] for part in others)))
        if others:
            self.notes.append(f"{item}: recipe {recipe['name']!r} also makes "
                              + ", ".join(sorted(part["name"] for part in others))
                              + ("; they leave on the same belt" if solid_output
                                 else "; they leave on a belt of their own"))
        output_items: list[str] = []
        output_load = 0.0
        for part in item_products:
            output_load += float(part.get("amount") or 0)
            if part["name"] not in output_items:
                output_items.append(part["name"])
        able = self._machines_for(recipe)
        self.stages += 1
        if self.stages > MAX_STAGES:
            raise Unsupported(f"more than {MAX_STAGES} stages; mark some items as external")

        parts = recipe.get("ingredients") or []
        # A fluid made from itself, as by filling and emptying barrels, never flows.
        for part in parts:
            if part.get("type") == "fluid" and part["name"] in ancestors:
                raise Unsupported(f"recipe {recipe['name']!r} needs {part['name']}, "
                                  "which it is meant to help make")
        fluids_in = [part for part in parts if part.get("type") == "fluid"]
        fluids_out = [part for part in products if part.get("type") == "fluid"]
        amounts = {part["name"]: float(part["amount"]) for part in parts if part.get("type") == "item"}
        children: list[Stage] = []
        made: dict[str, float] = {}
        raw: dict[str, float] = {}
        for name, amount in sorted(amounts.items()):
            build = (name not in self.external and name != item and name not in ancestors
                     and len(ancestors) < MAX_DEPTH)
            if build:
                before = self.stages
                try:
                    children.append(self.stage(name, ancestors + (item,)))
                    made[name] = amount
                    continue
                except Unsupported as reason:
                    self.stages = before
                    if name in self.recipes:
                        self.notes.append(f"supply {name} yourself: {reason}")
            raw[name] = amount

        while True:
            shared = len(made) + math.ceil(len(raw) / 2)
            reasons = []
            for machine in able:
                # Prefer a belt per item; share lanes only when that does not fit.
                for count in sorted({len(made) + len(raw), shared}, reverse=True):
                    try:
                        fit = fit_machine(machine, fluids_in, fluids_out, count,
                                          bool(item_products), self.kit)
                    except Unsupported as reason:
                        reasons.append(f"{machine['name']}: {reason}")
                        continue
                    stage = Stage(item, recipe, machine, children, raw, made,
                                  float(product["amount"]), solid_output, fit,
                                  output_items=output_items, output_load=output_load)
                    _boost(stage, self.kit, self.modules, self.request)
                    return stage
            if not made:
                raise Unsupported(f"recipe {recipe['name']!r} fits no machine ({reasons[0]})")
            # Too much for one row: give up building the deepest input first.
            child = children.pop()
            raw[child.item] = made.pop(child.item)
            self.notes.append(f"supply {child.item} yourself: {recipe['name']} has no room for its belt")


def _best_module(modules: list[Mapping[str, Any]], effect: str, *users: Mapping[str, Any]
                 ) -> Mapping[str, Any] | None:
    """Return the highest module giving ``effect`` that every user accepts."""
    fitting = []
    for module in modules:
        effects = module.get("effects") or {}
        if (effects.get(effect) or 0) <= 0:
            continue
        for user in users:
            allowed = user.get("allowed_effects")
            categories = user.get("allowed_module_categories")
            # Only what the module improves has to be allowed; drawbacks always apply.
            if allowed is not None and effect not in allowed:
                break
            if categories is not None and module.get("category") not in categories:
                break
        else:
            fitting.append(module)
    return max(fitting, key=lambda m: ((m.get("effects") or {})[effect], m["name"]), default=None)


def _boost(stage: Stage, kit: Kit, modules: list[Mapping[str, Any]],
           request: Mapping[str, Any]) -> None:
    """Fit productivity (else speed) modules, and speed beacons, to one stage."""
    recipe, machine = stage.recipe, stage.machine
    slots = int(machine.get("module_slots") or 0)
    speed = productivity = 0.0
    if request.get("modules") and slots:
        best = (recipe.get("allow_productivity")
                and _best_module(modules, "productivity", machine)) or None
        best = best or _best_module(modules, "speed", machine)
        if best:
            stage.modules = (best["name"],) * slots
            speed += slots * (best["effects"].get("speed") or 0)
            productivity = slots * (best["effects"].get("productivity") or 0)
    beacon = kit.beacon
    if request.get("beacons") and beacon and (_size(machine) or (1, 1))[1] >= 3:
        best = _best_module(modules, "speed", machine, beacon)
        if best:
            count = int(beacon.get("module_slots") or 0)
            shares = beacon.get("profile") or [1.0]
            share = shares[min(BEACONS_EACH, len(shares)) - 1]
            speed += (BEACONS_EACH * share * float(beacon.get("distribution_effectivity") or 1)
                      * count * best["effects"]["speed"])
            stage.beacon = (best["name"],) * count
            width = (_size(beacon) or (3, 3))[0]
            stage.fit = replace(stage.fit, cell=stage.fit.cell + width, offset=width)
    stage.speed = max(0.2, 1.0 + speed)
    stage.output_per_craft *= 1 + productivity
    stage.output_load *= 1 + productivity


def _module_items(names: tuple[str, ...], inventory: int) -> list[dict[str, Any]]:
    """Describe the modules a blueprint entity asks for, one per slot."""
    return [{"id": {"name": name}, "items": {"in_inventory": [
        {"inventory": inventory, "stack": slot} for slot, other in enumerate(names) if other == name]}}
        for name in sorted(set(names))]


def _walk(stage: Stage):
    """Yield stages producers-first."""
    for child in stage.children:
        yield from _walk(child)
    yield stage


def _set_flows(stage: Stage, output_per_second: float) -> None:
    stage.crafts = output_per_second / stage.output_per_craft
    for child in stage.children:
        _set_flows(child, stage.crafts * stage.made[child.item])


def _raw_belts(stage: Stage) -> list[list[str]]:
    """Group supplied items onto belts, two lanes each when crowded."""
    names = sorted(stage.raw)
    available = len(stage.fit.top) + max(0, len(stage.fit.bottom) - int(stage.belt_output))
    if len(names) + len(stage.made) <= available:
        return [[name] for name in names]
    return [names[i:i + 2] for i in range(0, len(names), 2)]


def _belts(stage: Stage) -> list[tuple[str, list[str]]]:
    """Return the input belts, busiest first: the first gets the faster inserter."""
    belts = [("made:" + child.item, [child.item]) for child in stage.children]
    belts += [("raw:" + "+".join(group), group) for group in _raw_belts(stage)]
    return sorted(belts, key=lambda belt: -_amount(stage, belt[1]))


def _amount(stage: Stage, names: list[str]) -> float:
    """Items per craft that arrive on the belt carrying ``names``."""
    return sum((stage.made.get(n) or stage.raw.get(n) or 0) for n in names)


def _craft_rate(stage: Stage, kit: Kit) -> float:
    """Crafts per second of one machine as its inserters allow.

    A machine whose inserters cannot keep up never runs at full speed, so more
    machines are placed.  Stack bonuses are not counted on.
    """
    rate = stage.machine_rate
    flows = [(kit.inserter if slot == 0 else kit.long_inserter, _amount(stage, names))
             for slot, (_, names) in enumerate(_belts(stage))]
    if stage.belt_output:
        flows.append((kit.inserter, stage.output_load))
    for inserter, amount in flows:
        speed = inserter.get("inserter_rotation_speed")
        if speed and amount > 0:
            rate = min(rate, speed * 60 * INSERTER_SHARE / amount)
    return rate


def _module_rate(root: Stage, kit: Kit) -> float:
    """Return the largest final output per second one set of rows can carry."""
    _set_flows(root, 1.0)
    limits = []
    for stage in _walk(root):
        # An inserter fills only the far lane of the output belt.
        if stage.belt_output:
            limits.append(kit.belt_rate / 2 / (stage.crafts * stage.output_load))
        for group in _raw_belts(stage):
            capacity = kit.belt_rate / len(group)
            limits.extend(capacity / (stage.crafts * stage.raw[name]) for name in group)
    return min(limits, default=math.inf)


class Canvas:
    """Collect entities on a tile grid and refuse overlaps."""

    def __init__(self) -> None:
        self.entities: list[dict[str, Any]] = []
        self.taken: set[tuple[int, int]] = set()

    def add(self, name: str, x: int, y: int, width: int = 1, height: int = 1,
            direction: int = NORTH, **extra: Any) -> int:
        tiles = {(x + i, y + j) for i in range(width) for j in range(height)}
        if tiles & self.taken:
            raise Unsupported(f"internal layout error: {name} overlaps at {min(tiles & self.taken)}")
        self.taken |= tiles
        number = len(self.entities) + 1
        entity = {"entity_number": number, "name": name,
                  "position": {"x": x + width / 2, "y": y + height / 2}, **extra}
        if direction:
            entity["direction"] = direction
        self.entities.append(entity)
        return number


@dataclass
class Row:
    """Where one stage's row ended up."""

    stage: Stage
    machines: int
    output_y: int = 0
    belts: list = field(default_factory=list)      # (key, names, y, inserter column)
    pipes_in: list = field(default_factory=list)   # (fluid, y, port column)
    pipes_out: list = field(default_factory=list)
    out_column: int = 0

    def x(self, column: int) -> int:
        """Return the column of the last machine cell."""
        fit = self.stage.fit
        return fit.offset + (self.machines - 1) * fit.cell + column


def _pump_rows(first: int, last: int, rows_used: Mapping[int, Any]) -> list[int]:
    """Choose where a north-to-south pipeline gets pumps, clear of crossing rows."""
    pumps: list[int] = []
    start = first
    while last - start > PUMP_EVERY:
        for y in range(start + PUMP_EVERY, start + 1, -1):
            if y + 2 <= last and y not in rows_used and y + 1 not in rows_used:
                break
        else:
            raise Unsupported("there is no room for a pump in a long pipeline")
        pumps.append(y)
        start = y + 2
    return pumps


def _power_pump(canvas: Canvas, kit: Kit, wires: list[list[int]],
                rows_used: Mapping[int, list[tuple[int, int]]], x: int, y: int) -> None:
    """Put a pole beside a pump and string poles from it to the network."""
    reach = float(kit.pole["max_wire_distance"])
    poles = {e["entity_number"]: (math.floor(e["position"]["x"]), math.floor(e["position"]["y"]))
             for e in canvas.entities if e["name"] == kit.pole["name"]}

    def free(spot: tuple[int, int]) -> bool:
        return spot not in canvas.taken and not any(
            a <= spot[0] <= b for a, b in rows_used.get(spot[1], ()))

    here = (x, y)
    number = canvas.add(kit.pole["name"], x, y)
    for _ in range(100):
        target, where = min(poles.items(), key=lambda pole: math.dist(here, pole[1]))
        if math.dist(here, where) <= reach:
            wires.append([number, COPPER_WIRE, target, COPPER_WIRE])
            return
        span = int(reach)
        steps = [(here[0] + dx, here[1] + dy)
                 for dx in range(-span, span + 1) for dy in range(-span, span + 1)
                 if math.hypot(dx, dy) <= reach]
        best = min((spot for spot in steps if free(spot)),
                   key=lambda spot: (math.dist(spot, where), spot), default=None)
        if best is None or math.dist(best, where) >= math.dist(here, where):
            break
        added = canvas.add(kit.pole["name"], *best)
        wires.append([number, COPPER_WIRE, added, COPPER_WIRE])
        number, here = added, best
    raise Unsupported(f"{kit.pole['name']} cannot carry power to a pump")


def _run(canvas: Canvas, kit: Kit, y: int, start: int, end: int, pipe: bool) -> None:
    """Lay a belt or pipe on row ``y`` from start to end, under anything there."""
    step = 1 if end >= start else -1
    forward, backward = (EAST, WEST) if step > 0 else (WEST, EAST)
    tunnel = kit.pipe_tunnel if pipe else kit.underground

    def blocked(x: int) -> bool:
        return (x, y) in canvas.taken

    x = start
    while True:
        if x != end and blocked(x + step):
            exit_x = x + 2 * step
            while blocked(exit_x) or (exit_x != end and blocked(exit_x + step)):
                exit_x += step
            if abs(exit_x - x) > tunnel["max_distance"]:
                raise Unsupported(f"{tunnel['name']} cannot pass under a crossing this wide")
            if pipe:    # each end opens toward its own side
                canvas.add(tunnel["name"], x, y, direction=backward)
                canvas.add(tunnel["name"], exit_x, y, direction=forward)
            else:
                canvas.add(tunnel["name"], x, y, direction=forward, type="input")
                canvas.add(tunnel["name"], exit_x, y, direction=forward, type="output")
            x = exit_x
        elif pipe:
            canvas.add(kit.pipe["name"], x, y)
        else:
            canvas.add(kit.belt["name"], x, y, direction=forward)
        if x == end:
            return
        x += step


def _place_row(canvas: Canvas, kit: Kit, row: Row, top: int) -> tuple[int, int, int]:
    """Choose the row's heights and place machines, inserters and risers."""
    stage, fit = row.stage, row.stage.fit
    width, height = _size(stage.machine) or (1, 1)
    belts = _belts(stage)
    ports = fit.fluids_in + fit.fluids_out
    above = [port for port in ports if port[2] == NORTH]
    beneath = [port for port in ports if port[2] == SOUTH]
    pipe_rows = [top + 2 * index for index in range(len(above))]
    upper = min(len(belts), 2)
    y_in = top + 2 * len(pipe_rows) + upper      # upper inserter row
    y_machine = y_in + 1
    y_out = y_machine + height                   # lower inserter row
    if stage.belt_output:
        row.output_y, row.out_column = y_out + 1, fit.bottom[0]
    # near above, far above, far below
    places = [(y_in - 1, fit.top[0] if upper else 0),
              (y_in - 2, fit.top[1] if upper > 1 else 0),
              (y_out + 2, fit.bottom[-1] if len(belts) > 2 else 0)]
    for slot, (key, names) in enumerate(belts):
        row.belts.append((key, names, places[slot][0], places[slot][1]))
    below = y_out + (3 if len(belts) > 2 else 2 if stage.belt_output else 1)
    upper_pipes = [(port, pipe_rows[i]) for i, port in enumerate(above)]
    lower_pipes = [(port, below + 2 * i + 1) for i, port in enumerate(beneath)]
    for port, pipe_y in upper_pipes + lower_pipes:
        target = row.pipes_in if port in fit.fluids_in else row.pipes_out
        target.append((port[0], pipe_y, port[1]))

    longest = kit.pipe_tunnel["max_distance"] if kit.pipe_tunnel else 0
    for index in range(row.machines):
        x = fit.offset + index * fit.cell
        extra: dict[str, Any] = {"recipe": stage.recipe["name"]}
        if stage.modules:
            extra["items"] = _module_items(stage.modules, MACHINE_MODULES)
        canvas.add(stage.machine["name"], x, y_machine, width, height,
                   direction=fit.facing, **extra)
        for slot, (_, _, _, column) in enumerate(row.belts):
            inserter = kit.inserter if slot == 0 else kit.long_inserter
            canvas.add(inserter["name"], x + column, y_in if slot < 2 else y_out,
                       direction=SOUTH if slot == 2 else NORTH)
        if stage.belt_output:
            canvas.add(kit.inserter["name"], x + row.out_column, y_out)
        for (_, column, _), pipe_y in upper_pipes:
            if y_in - (pipe_y + 1) > longest:
                raise Unsupported("an underground pipe cannot reach the machine from here")
            canvas.add(kit.pipe_tunnel["name"], x + column, y_in, direction=SOUTH)
            canvas.add(kit.pipe_tunnel["name"], x + column, pipe_y + 1, direction=NORTH)
        for (_, column, _), pipe_y in lower_pipes:
            if (pipe_y - 1) - y_out > longest:
                raise Unsupported("an underground pipe cannot reach the machine from here")
            canvas.add(kit.pipe_tunnel["name"], x + column, y_out, direction=NORTH)
            canvas.add(kit.pipe_tunnel["name"], x + column, pipe_y - 1, direction=SOUTH)
    if stage.beacon:
        # One beacon on each side of every machine, shared with the neighbour.
        wide, tall = _size(kit.beacon) or (3, 3)
        for index in range(row.machines + 1):
            canvas.add(kit.beacon["name"], index * fit.cell, y_machine + (height - tall) // 2,
                       wide, tall, items=_module_items(stage.beacon, BEACON_MODULES))
    return y_in, y_out, below + 2 * len(beneath)


def _place_power(canvas: Canvas, kit: Kit, rows: list[tuple[Row, int, int]]) -> list[list[int]]:
    """One or two poles per machine, all joined into one network."""
    reach = float(kit.pole["max_wire_distance"])
    supply = math.floor(kit.pole["supply_area_distance"])
    wires: list[list[int]] = []
    previous_row: tuple[int, int, int] | None = None

    def pole(x: int, y: int, link: tuple[int, int, int] | None) -> tuple[int, int, int]:
        number = canvas.add(kit.pole["name"], x, y)
        if link:
            if math.hypot(x - link[1], y - link[2]) > reach:
                raise Unsupported(f"{kit.pole['name']} cannot reach between machines of this size")
            wires.append([link[0], COPPER_WIRE, number, COPPER_WIRE])
        return number, x, y

    for row, y_in, y_out in rows:
        fit = row.stage.fit
        link = previous_row
        if link:
            # Relay poles in the free strip just west of the machines.
            while math.hypot(fit.offset + fit.pole - link[1], y_in - link[2]) > reach:
                options = [y for y in range(link[2] + 1, y_in + 1)
                           if (-2, y) not in canvas.taken and math.hypot(-2 - link[1], y - link[2]) <= reach]
                if not options:
                    raise Unsupported(f"{kit.pole['name']} cannot reach the next row")
                link = pole(-2, max(options), link)
        previous = None
        for index in range(row.machines):
            x = fit.offset + index * fit.cell + fit.pole
            previous = pole(x, y_in, previous or link)
            if index == 0:
                previous_row = previous
            if y_out - y_in > supply:
                lower = pole(x, y_out, previous)
                if index == 0:
                    previous_row = lower
        if row.stage.beacon and previous:
            # Any beacon beyond the machine poles' reach gets its own.
            wide = (_size(kit.beacon) or (3, 3))[0]
            columns = [fit.offset + n * fit.cell + fit.pole for n in range(row.machines)]
            for index in range(row.machines + 1):
                left = index * fit.cell
                if any(x - supply <= left + wide - 1 and x + supply >= left for x in columns):
                    continue
                spot = left + wide - 1
                near = min(columns, key=lambda x: abs(x - spot))
                link = next((e["entity_number"] for e in canvas.entities
                             if e["name"] == kit.pole["name"]
                             and e["position"] == {"x": near + 0.5, "y": y_in + 0.5}), None)
                if link is None or abs(near - spot) > reach:
                    raise Unsupported(f"{kit.pole['name']} cannot reach a beacon")
                pole(spot, y_in, (link, near, y_in))
    return wires


def layout(root: Stage, kit: Kit, rate: float) -> tuple[list[dict[str, Any]], list[list[int]], dict[str, Any]]:
    """Place enough copies of the stage rows to make ``rate`` per second."""
    modules = max(1, math.ceil(rate / _module_rate(root, kit) - 1e-9))
    _set_flows(root, rate / modules)
    stages = list(_walk(root))
    rates = {id(s): _craft_rate(s, kit) for s in stages}
    for stage in stages:
        if rates[id(stage)] < stage.machine_rate * 0.999:
            note = (f"{stage.item}: inserters limit each machine to "
                    f"{rates[id(stage)] / stage.machine_rate:.0%} of its speed, so more are placed")
            if note not in kit.warnings:
                kit.warnings.append(note)
    counts = {id(s): max(1, math.ceil(s.crafts / rates[id(s)] - 1e-9)) for s in stages}
    total = sum(counts.values()) * modules
    if total > MAX_MACHINES:
        raise TooBig(f"{total} machines are needed; ask for a lower rate or a faster machine",
                     total / MAX_MACHINES)

    canvas = Canvas()
    placed: list[tuple[Row, int, int]] = []
    links: list[tuple[Row, Row]] = []              # producer row, consumer row
    top = 0
    for _ in range(modules):
        by_stage: dict[int, Row] = {}
        for stage in stages:
            row = by_stage[id(stage)] = Row(stage, counts[id(stage)])
            y_in, y_out, end = _place_row(canvas, kit, row, top)
            placed.append((row, y_in, y_out))
            links.extend((by_stage[id(child)], row) for child in stage.children)
            top = end + 1
    wires = _place_power(canvas, kit, placed)
    rows = [row for row, _, _ in placed]

    # --- columns, west of the machines ------------------------------------
    runs: list[tuple[int, int, int, bool]] = []    # y, start, end, is pipe
    inputs: list[dict[str, Any]] = []
    outputs: list[dict[str, Any]] = []

    def vertical(column: int, first: int, last: int, pipe: bool, skip: set[int] | frozenset[int] = frozenset()) -> None:
        for y in range(first, last + 1):
            if y in skip:
                continue
            if pipe:
                canvas.add(kit.pipe["name"], column, y)
            else:
                canvas.add(kit.belt["name"], column, y, direction=SOUTH)

    ends: list[int] = []                          # lowest tile used per column
    for producer, consumer in sorted(links, key=lambda link: link[0].output_y):
        item = producer.stage.item
        _, _, y, inserter = next(b for b in consumer.belts if b[0] == "made:" + item)
        slot = next((i for i, end in enumerate(ends) if end < producer.output_y - 1), len(ends))
        if slot == len(ends):
            ends.append(y)
        ends[slot] = y
        column = -6 - 3 * slot
        vertical(column, producer.output_y, y - 1, False)
        canvas.add(kit.belt["name"], column, y, direction=EAST)
        runs.append((producer.output_y, producer.x(producer.out_column), column + 1, False))
        runs.append((y, column + 1, consumer.x(inserter), False))

    # Supplied belts: rows share a trunk until its belt is full.
    groups: dict[tuple[str, ...], list] = {}
    for row in rows:
        for key, names, y, inserter in row.belts:
            if key.startswith("raw:"):
                need = {name: row.stage.crafts * row.stage.raw[name] for name in names}
                groups.setdefault(tuple(names), []).append((y, row.x(inserter), need))
    edge = -6 - 3 * len(ends)

    def next_column(width: int) -> int:
        """Reserve a trunk column of the given width with room to pass under."""
        nonlocal edge
        column = edge - width + 1
        edge = column - 3
        return column

    for names, takers in sorted(groups.items()):
        capacity = kit.belt_rate / len(names)
        trunks: list[list] = []
        for taker in takers:
            if (kit.splitter and trunks
                    and all(sum(t[2][n] for t in trunks[-1]) + taker[2][n] <= capacity + 1e-9 for n in names)):
                trunks[-1].append(taker)
            else:
                trunks.append([taker])
        for trunk in trunks:
            column = next_column(2)
            splits = {y - 1 for y, _, _ in trunk[:-1]}
            vertical(column, -2, trunk[-1][0] - 1, False, splits)
            for y, end, _ in trunk[:-1]:
                canvas.add(kit.splitter["name"], column, y - 1, 2, 1, direction=SOUTH)
                runs.append((y, column + 1, end, False))
            y, end, _ = trunk[-1]
            canvas.add(kit.belt["name"], column, y, direction=EAST)
            runs.append((y, column + 1, end, False))
            inputs.append({
                "items": list(names), "kind": "belt", "x": column, "y": -2,
                "lanes": "one item per lane" if len(names) > 1 else "both lanes",
                "per_minute": {n: round(sum(t[2][n] for t in trunk) * 60, 3) for n in names}})

    pipelines: list[tuple[int, int, int]] = []   # column, first, last
    fluid_in: dict[str, list] = {}
    fluid_out: dict[str, list] = {}
    for row in rows:
        for fluid, y, port in row.pipes_in:
            amount = next(p["amount"] for p in row.stage.recipe["ingredients"] if p["name"] == fluid)
            fluid_in.setdefault(fluid, []).append((y, row.x(port), row.stage.crafts * amount))
        for fluid, y, port in row.pipes_out:
            fluid_out.setdefault(fluid, []).append((y, row.x(port)))
    for fluid, takers in sorted(fluid_in.items()):
        column = next_column(1)
        pipelines.append((column, -2, max(t[0] for t in takers)))
        runs.extend((y, column + 1, end, True) for y, end, _ in takers)
        inputs.append({"items": [fluid], "kind": "pipe", "x": column, "y": -2,
                       "per_minute": {fluid: round(sum(t[2] for t in takers) * 60, 3)}})
    for fluid, makers in sorted(fluid_out.items()):
        column = next_column(1)
        first, last = min(m[0] for m in makers), max(m[0] for m in makers) + 2
        pipelines.append((column, first, last))
        runs.extend((y, end, column + 1, True) for y, end in makers)
        outputs.append({"item": fluid, "kind": "pipe", "x": column, "y": last})
    west = next_column(1)
    for row in rows:
        if row.stage is root and root.belt_output:
            runs.append((row.output_y, row.x(row.out_column), west, False))
            for name in root.output_items:
                outputs.append({"item": name, "kind": "belt", "x": west, "y": row.output_y})

    # Pumps and their poles go in before the rows, which pass under them.
    rows_used: dict[int, list[tuple[int, int]]] = {}       # row -> columns the runs need
    for y, start, end, _ in runs:
        rows_used.setdefault(y, []).append((min(start, end) - 1, max(start, end) + 1))
    for column, first, last in pipelines:
        pumps = _pump_rows(first, last, rows_used) if kit.pump else []
        vertical(column, first, last, True, {y + i for y in pumps for i in (0, 1)})
        for y in pumps:
            canvas.add(kit.pump["name"], column, y, 1, 2, direction=SOUTH)
            _power_pump(canvas, kit, wires, rows_used, column + 1, y)
        if not kit.pump and last - first > 320:
            kit.warnings.append("a pipeline is longer than 320 tiles and no pump is available")

    for y, start, end, pipe in runs:
        _run(canvas, kit, y, start, end, pipe)
    if (fluid_in or fluid_out) and -west + max(row.x(0) for row in rows) > 320:
        kit.warnings.append("a pipeline is wider than 320 tiles; add pumps where the game shows it")

    summary = {
        "modules": modules,
        "stages": [{"item": s.item, "recipe": s.recipe["name"], "machine": s.machine["name"],
                    "count": counts[id(s)] * modules} for s in stages],
        "inputs": inputs,
        "outputs": outputs,
    }
    return canvas.entities, wires, summary


def _version_number(text: str) -> int:
    parts = [int(part) for part in str(text).split(".")[:3]] + [0, 0, 0]
    return parts[0] << 48 | parts[1] << 32 | parts[2] << 16


def max_rate(catalog: Mapping[str, Any], request: Mapping[str, Any]) -> float | None:
    """Return the largest rate per minute one blueprint makes with its belts full."""
    try:
        kit = choose_kit(list(catalog.get("infrastructure") or ()), request.get("belt"))
        root = Planner(catalog, request, kit).stage(request["item"])
        rate = min(_module_rate(root, kit), PIPE_CEILING) * 60
    except Unsupported:
        return None
    for _ in range(8):
        rate = math.floor(rate * 100) / 100
        result = generate(catalog, {**request, "per_minute": rate})
        if result["status"] != "ok":
            return None
        if result["copies"] == 1:
            return rate
        rate = rate / result["copies"] * 0.97
    return None


def generate(catalog: Mapping[str, Any], request: Mapping[str, Any]) -> dict[str, Any]:
    """Return ``{"status": "ok", "blueprint": ...}`` or why it cannot be built.

    A rate too large for one blueprint, as in a megabase, is met by ``copies``
    of one block: place the blueprint that many times.
    """
    copies = 1
    while True:
        result = _generate(catalog, request, copies)
        excess = result.pop("excess", None)
        if not excess or copies >= MAX_COPIES:
            return result
        copies = min(MAX_COPIES, max(copies + 1, math.ceil(copies * excess)))


def _generate(catalog: Mapping[str, Any], request: Mapping[str, Any],
              copies: int) -> dict[str, Any]:
    item, per_minute = request.get("item"), request.get("per_minute")
    if not isinstance(item, str) or not item:
        return {"status": "unsupported", "reason": "name the item to produce"}
    if (not isinstance(per_minute, (int, float)) or isinstance(per_minute, bool)
            or not math.isfinite(per_minute) or per_minute <= 0):
        return {"status": "unsupported", "reason": "per_minute must be a positive number"}
    planner = None
    try:
        kit = choose_kit(list(catalog.get("infrastructure") or ()), request.get("belt"))
        planner = Planner(catalog, request, kit)
        root = planner.stage(item)
        entities, wires, summary = layout(root, kit, per_minute / copies / 60.0)
        if len(entities) > MAX_ENTITIES:
            raise TooBig(f"{len(entities)} entities are needed; ask for a lower rate",
                         len(entities) / MAX_ENTITIES)
        document = {"blueprint": {
            "item": "blueprint",
            "label": f"{item} {per_minute / copies:g}/min" + (f", place {copies}" if copies > 1 else ""),
            "version": _version_number(catalog.get("game_version") or "2.0.0"),
            "icons": [{"signal": {"name": item} if root.solid_output
                       else {"type": "fluid", "name": item}, "index": 1}],
            "entities": entities, "wires": wires,
        }}
        warnings = planner.notes + kit.warnings
        if copies > 1:
            warnings.insert(0, f"too large for one blueprint: place this one {copies} times; "
                               f"each makes {per_minute / copies:g}/min")
        return {"status": "ok", "item": item, "per_minute": per_minute, "copies": copies,
                "blueprint": encode_document(document), "document": document, **summary,
                "warnings": warnings,
                "not_verified": "Generated from observed data; not yet built and measured in a game."}
    except Unsupported as reason:
        return {"status": "unsupported", "reason": str(reason),
                **({"excess": reason.excess} if isinstance(reason, TooBig) else {}),
                "warnings": planner.notes if planner else []}


def load_catalog(folder: Path) -> dict[str, Any]:
    """Join the catalog pages the mod exports for a single-player save."""
    pages = sorted(Path(folder).glob("page-*.json"), key=lambda p: int(p.stem.split("-")[1]))
    if not pages:
        raise FileNotFoundError(f"no page-*.json files in {folder}")
    documents = [json.loads(path.read_text("utf-8"))["capabilities"] for path in pages]
    catalog = dict(documents[0])
    catalog["recipes"] = [row for doc in documents for row in (doc.get("recipes") or [])]
    return catalog


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=TOOL["description"])
    parser.add_argument("catalog", type=Path,
                        help="folder of exported pages: script-output/autoengineer/catalog/<save>/g<n>")
    parser.add_argument("item")
    parser.add_argument("per_minute", type=float)
    parser.add_argument("--external", nargs="*", default=[])
    parser.add_argument("--belt")
    parser.add_argument("--output", type=Path, help="write the blueprint string to this file")
    args = parser.parse_args(argv)
    result = generate(load_catalog(args.catalog), {
        "item": args.item, "per_minute": args.per_minute,
        "external": args.external, "belt": args.belt})
    result.pop("document", None)
    if args.output and result["status"] == "ok":
        args.output.write_text(result.pop("blueprint"), encoding="ascii")
    print(json.dumps(result, indent=2))
    return 0 if result["status"] == "ok" else 1


if __name__ == "__main__":
    raise SystemExit(main())

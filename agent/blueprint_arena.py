"""The arena: an AI designs a blueprint, a real game measures it, and the attempt is kept.

The generator's layouts are one source of training data.  This is the other: what
a model does when it must design a layout itself, which mistakes it makes and how
it fares against the generator on the same task.  Every attempt is stored with
the model's own words, what was wrong and what the game measured.

Tasks are either solid (belts and inserters) or fluid (pipes as well, for oil, water
and everything made from them).  Pipes are plain pipes and underground pipes; pumps and
tanks are left to the generator.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sqlite3
import sys
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence

from blueprint_assistant import LOCAL_AI_URL
from blueprint_encoder import encode_document
from blueprint_rows import _version_number, load_catalog
from blueprint_training import TRAINING_HOME, build, catalog_for, items_in, training_catalog
from blueprint_verify import GAME, batches, job_for, layout_id, run_game, verdict

DIRECTIONS = {"north": 0, "east": 4, "south": 8, "west": 12}
STEP = {"north": (0, -1), "east": (1, 0), "south": (0, 1), "west": (-1, 0)}
BEHIND = {"north": "south", "south": "north", "east": "west", "west": "east"}
LIMIT = 100                # tiles either side of the origin
MAX_PLACED = 400           # the most a design may hold
MAX_TASK = 250             # a task whose generated layout is bigger is left out
ATTEMPTS = 4
RATES = (15.0, 30.0, 60.0)
SCHEMA = """CREATE TABLE IF NOT EXISTS arena (
    run TEXT, player TEXT, item TEXT, per_minute REAL, belt TEXT, attempt INTEGER,
    created TEXT, status TEXT, issues TEXT, reason TEXT, measured REAL,
    entities INTEGER, machines INTEGER, reply TEXT, blueprint TEXT, detail TEXT)"""

Player = Callable[[Sequence[Mapping[str, str]]], str]


class ArenaError(RuntimeError):
    """The player could not be reached."""


@dataclass
class Task:
    item: str
    per_minute: float
    belt: str | None
    parts: Mapping[str, Any]            # the catalog the task is played with
    baseline: Mapping[str, Any]         # the generator's own answer
    raw: tuple[str, ...]                # solid items that may be fed in: untouched resources
    fluid_in: tuple[str, ...] = ()      # fluids that may be piped in

    @property
    def fluid(self) -> bool:
        return any(entry["kind"] == "pipe" for entry in self.baseline["inputs"] + self.baseline["outputs"])

    @property
    def label(self) -> str:
        return f"{self.item} {self.per_minute:g}/min"


def make_task(catalog: Mapping[str, Any], item: str, per_minute: float,
              belt: str | None = None, chosen: str = "Everything",
              fluids: bool = False) -> Task | None:
    """A task, or None when the generator cannot do it as one block of that kind.

    ``fluids`` False gives belt-only tasks; True gives tasks that use pipes.
    """
    parts = catalog_for(catalog, chosen)
    baseline = build(parts, item, per_minute, belt)
    if baseline["status"] != "ok" or baseline.get("copies", 1) != 1:
        return None
    ports = baseline["inputs"] + baseline["outputs"]
    if any(entry["kind"] not in ("belt", "pipe") for entry in ports):
        return None
    if any(entry["kind"] == "pipe" for entry in ports) != fluids:
        return None
    entities = baseline["document"]["blueprint"]["entities"]
    if len(entities) > MAX_TASK:
        return None
    if any(not entity_can_be_played(entity) for entity in entities):
        return None
    raw = sorted({name for entry in baseline["inputs"] if entry["kind"] == "belt"
                  for name in entry["items"]})
    piped = sorted({name for entry in baseline["inputs"] if entry["kind"] == "pipe"
                    for name in entry["items"]})
    return Task(item, per_minute, belt, parts, baseline, tuple(raw), tuple(piped))


def entity_can_be_played(entity: Mapping[str, Any]) -> bool:
    """Pumps and tanks are not offered to players, so a layout that needs one is left out."""
    return "pump" not in entity["name"] and "tank" not in entity["name"]


# --- what the model is told ------------------------------------------------------
def _usable(task: Task) -> tuple[list[dict], list[dict], list[dict]]:
    """Machines, logistics and recipes the model may use, as short rows."""
    wanted = {stage["recipe"] for stage in task.baseline["stages"]}
    recipes = [row for row in task.parts["recipes"] if row["name"] in wanted]
    wanted = {name for row in recipes for name in (row.get("categories") or [row.get("category")])}
    machines = [row for row in task.parts["machines"]
                if row.get("energy_source") == "electric" and row.get("size")
                and wanted & set(row["crafting_categories"])]
    kinds = ("transport-belt", "underground-belt", "splitter", "inserter", "electric-pole")
    if task.fluid:
        kinds += ("pipe", "pipe-to-ground")
    infra = [row for row in task.parts["infrastructure"]
             if row.get("type") in kinds and not row["name"].startswith("burner")]
    return machines, infra, recipes


def connections(row: Mapping[str, Any]) -> list[str]:
    """Where a machine's pipes connect, as tiles relative to its top-left tile.

    The pipe goes on the tile just outside the machine, in front of the connection.
    Machines are not rotated, so only the upright orientation is described.
    """
    width, height = row["size"]["width"], row["size"]["height"]
    if width % 2 == 0 or height % 2 == 0:
        return []
    ahead = {0: (0, -1), 4: (1, 0), 8: (0, 1), 12: (-1, 0)}
    found, seen = [], {"input": 0, "output": 0}
    for port in row.get("fluid_ports") or ():
        kind = port.get("production_type")
        if kind not in seen or not port.get("positions"):
            continue
        seen[kind] += 1
        spot = port["positions"][0]
        step = ahead.get(port.get("direction", 0))
        if step is None or any(float(spot[k]) != int(spot[k]) for k in "xy"):
            continue
        x = width // 2 + int(spot["x"]) + step[0]
        y = height // 2 + int(spot["y"]) + step[1]
        found.append(f"fluid {kind} {seen[kind]} at {x},{y}")
    return found


def _row_text(row: Mapping[str, Any]) -> str:
    width, height = row["size"]["width"], row["size"]["height"]
    extra = ""
    if row.get("type") == "inserter":
        reach = abs(row.get("inserter_pickup_position", {}).get("y", -1))
        extra = f", takes from {reach:g} tile(s) behind and drops {reach:g} tile(s) ahead"
    elif row.get("type") == "electric-pole":
        extra = f", powers {row['supply_area_distance'] * 2:g}x{row['supply_area_distance'] * 2:g} tiles"
    elif row.get("type") == "underground-belt":
        extra = f", goes under up to {row.get('max_distance', 4) - 1} tiles"
    elif row.get("type") == "pipe":
        extra = ", joins every pipe or machine connection next to it"
    elif row.get("type") == "pipe-to-ground":
        extra = (f", direction = the side its above-ground opening faces; the other end is up to "
                 f"{row.get('max_distance', 10)} tiles away in a straight line, facing back")
    elif row.get("belt_speed"):
        extra = f", carries {row['belt_speed'] * 480:g} items/s"
    return f"- {row['name']} ({width}x{height}{extra})"


def system_prompt(task: Task) -> str:
    machines, infra, recipes = _usable(task)
    lines = [
        "You design Factorio blueprints. Answer with ONE JSON object and nothing else.",
        "",
        "COORDINATES: x grows east, y grows south, whole tiles. An entity's x,y is the top-left "
        f"tile of its footprint. Stay within {-LIMIT}..{LIMIT}. Entities may not overlap.",
        "ENTITY FIELDS: name, x, y, and as needed:",
        "- direction (north/east/south/west): the way a belt, underground belt or splitter moves items.",
        "- recipe: required for every assembling machine and furnace.",
        "- pickup (north/east/south/west): for an inserter, the side it takes items FROM. It drops on "
        "the opposite side. An inserter touches the tile next to it (or 2 away for long-handed).",
        "- direction also gives the side an underground pipe (pipe-to-ground) opens to above ground; "
        "its other side goes underground toward its partner, which faces the opposite way.",
        "- type (input/output): for an underground belt: input is where items go under, output where they "
        "come up. Both use direction = the way items move.",
        "Machines are not rotated. Inserters move items between belts and machines, or from machine to "
        "machine; a machine's output is taken by an inserter that drops it on a belt.",
        "Every machine needs power: put electric poles so each machine and inserter is inside a pole's "
        "powered area, and poles within wire reach of each other (they join by themselves).",
        "",
        "PORTS: items enter and leave only on belts you declare.",
        '- "inputs": [{"x":..,"y":..,"items":["iron-ore"]}] -- x,y is a belt tile. The game supplies endless '
        "items onto it from behind (the tile behind it and the one before must be empty). The belt must "
        "point away from the empty tiles.",
        '- "outputs": [{"x":..,"y":..,"item":"' + task.item + '"}] -- x,y is the LAST belt tile; the game '
        "empties it ahead (the two tiles ahead must be empty).",
        "You may feed in only these items: " + (", ".join(task.raw) or "none") + ".",
        *(["FLUID PORTS: a fluid enters or leaves on a plain pipe, declared in the same lists. "
           '"inputs": {"x":..,"y":..,"items":["water"]} -- the game supplies the fluid from the tile '
           "directly NORTH of that pipe; that tile must be empty and no other pipe may touch it. "
           '"outputs": {"x":..,"y":..,"item":"lubricant"} -- the game drains the fluid '
           "through the tile directly SOUTH of that pipe; that tile must be empty (side-by-side output "
           "pipes may share a row). Every fluid a machine makes that you do not use, "
           "including by-products, needs its own output pipe or it will back up. You may pipe in only: "
           + ", ".join(task.fluid_in) + ".",
           "Pipes join whatever is next to them, so keep different fluids apart. Fluid machines connect "
           "where the MACHINES list says (a pipe on that tile joins it). Recipe lines say which fluid "
           "input a fluid ingredient uses."] if task.fluid else []),
        "",
        f"TASK: make {task.per_minute:g} {task.item} per minute, measured for 25 minutes after the "
        "factory fills. At least 95% of that counts as success. Use as few machines as you can; "
        "do the machine arithmetic yourself from crafting time and speed.",
        "",
        "RECIPES:"]
    for row in recipes:
        ins = ", ".join(f"{i['amount']:g} {i['name']}"
                        + (f" (fluid input {i['fluidbox_index']})" if i.get("fluidbox_index") else "")
                        for i in row["ingredients"])
        outs = ", ".join(f"{p['amount']:g} {p['name']}" for p in row["products"])
        lines.append(f"- {row['name']}: {ins} -> {outs} in {row['crafting_time']:g}s "
                     f"(category {row.get('category')})")
    lines += ["", "MACHINES (crafting speed multiplies the recipe speed):"]
    for row in machines:
        ports = connections(row) if task.fluid else []
        lines.append(_row_text(row).rstrip(")") + f", speed {row['crafting_speed']:g}, "
                     f"makes {'/'.join(row['crafting_categories'])}"
                     + (", " + "; ".join(ports) if ports else "") + ")")
    lines += ["", "OTHER ENTITIES:"] + [_row_text(row) for row in infra]
    if task.belt:
        lines.append(f"Use the {task.belt} for belts.")
    lines += ["", 'ANSWER FORMAT: {"entities":[{"name":"transport-belt","x":0,"y":0,"direction":"east"},...],'
              '"inputs":[...],"outputs":[...]}']
    return "\n".join(lines)


# --- reading what the model answered -----------------------------------------------
def _json(reply: str) -> Any:
    text = re.sub(r"<think>.*?</think>", "", reply, flags=re.DOTALL).strip()
    fenced = re.search(r"```(?:json)?\s*(.*?)```", text, flags=re.DOTALL)
    if fenced:
        text = fenced.group(1).strip()
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("there is no JSON object in the answer")
    return json.loads(text[start:end + 1])


@dataclass
class Design:
    document: dict[str, Any]
    inputs: list[dict[str, Any]]
    outputs: list[dict[str, Any]]
    grid: dict[tuple[int, int], int]       # tile -> index into entities
    entities: list[dict[str, Any]]
    machines: int


def _whole(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def read_design(reply: str, task: Task) -> tuple[Design | None, list[str]]:
    """Turn an answer into a design, or list everything that is wrong with it."""
    try:
        answer = _json(reply)
    except ValueError as exc:
        return None, [f"the answer is not valid JSON: {exc}"]
    if not isinstance(answer, dict) or not isinstance(answer.get("entities"), list):
        return None, ['the answer needs an "entities" list']
    machines, infra, recipes = _usable(task)
    known = {row["name"]: row for row in [*machines, *infra]}
    machine_names = {row["name"] for row in machines}
    recipe_names = {row["name"]: row for row in task.parts["recipes"]}
    problems: list[str] = []
    placed: list[dict[str, Any]] = []
    grid: dict[tuple[int, int], int] = {}
    count = 0
    for number, spec in enumerate(answer["entities"][:MAX_PLACED + 1]):
        where = f"entity {number} ({spec.get('name') if isinstance(spec, dict) else spec})"
        if not isinstance(spec, dict) or spec.get("name") not in known:
            problems.append(f"{where}: unknown entity; use only the names in the lists")
            continue
        row = known[spec["name"]]
        if not (_whole(spec.get("x")) and _whole(spec.get("y"))):
            problems.append(f"{where}: x and y must be whole numbers")
            continue
        kind = row.get("type")
        width, height = row["size"]["width"], row["size"]["height"]
        direction = spec.get("direction")
        if kind in ("transport-belt", "underground-belt", "splitter", "pipe-to-ground"):
            if direction not in DIRECTIONS:
                problems.append(f"{where}: needs a direction (north/east/south/west)")
                continue
            if kind == "splitter" and direction in ("east", "west"):
                width, height = height, width
        entity: dict[str, Any] = {"name": spec["name"]}
        if kind in ("transport-belt", "underground-belt", "splitter", "pipe-to-ground"):
            entity["direction"] = DIRECTIONS[str(direction)]
        if kind == "underground-belt":
            if spec.get("type") not in ("input", "output"):
                problems.append(f"{where}: an underground belt needs type input or output")
                continue
            entity["type"] = spec["type"]
        if kind == "inserter":
            if spec.get("pickup") not in DIRECTIONS:
                problems.append(f"{where}: an inserter needs pickup (north/east/south/west)")
                continue
            entity["direction"] = DIRECTIONS[spec["pickup"]]
        if row["name"] in machine_names:
            recipe = recipe_names.get(spec.get("recipe"))
            if recipe is None:
                problems.append(f"{where}: needs a recipe from the list")
                continue
            if not ({recipe.get("category"), *(recipe.get("categories") or ())}
                    & set(row["crafting_categories"])):
                problems.append(f"{where}: cannot make {spec['recipe']}")
                continue
            entity["recipe"] = spec["recipe"]
            count += 1
        tiles = [(spec["x"] + i, spec["y"] + j) for i in range(width) for j in range(height)]
        if any(abs(x) > LIMIT or abs(y) > LIMIT for x, y in tiles):
            problems.append(f"{where}: outside the area {-LIMIT}..{LIMIT}")
            continue
        clash = [tile for tile in tiles if tile in grid]
        if clash:
            other = placed[grid[clash[0]]]["name"]
            problems.append(f"{where}: overlaps a {other} at {clash[0][0]},{clash[0][1]}")
            continue
        for tile in tiles:
            grid[tile] = len(placed)
        entity["position"] = {"x": spec["x"] + width / 2, "y": spec["y"] + height / 2}
        placed.append(entity)
    if len(answer["entities"]) > MAX_PLACED:
        problems.append(f"too many entities (the limit is {MAX_PLACED})")
    if not any(row["name"] in {e["name"] for e in placed} for row in infra
               if row.get("type") == "electric-pole"):
        problems.append("there is no electric pole, so nothing has power")
    inputs = _ports(answer.get("inputs"), "inputs", placed, grid, task, problems)
    outputs = _ports(answer.get("outputs"), "outputs", placed, grid, task, problems)
    if outputs and not any(port["item"] == task.item for port in outputs):
        problems.append(f"no output carries {task.item}")
    problems += _mixed_fluids(placed, infra, inputs + outputs)
    if problems:
        return None, problems
    for number, entity in enumerate(placed, 1):
        entity["entity_number"] = number
    wires = _wire(placed, infra)
    document = {"blueprint": {
        "item": "blueprint", "label": f"arena {task.label}", "version": _version_number(task.parts.get("game_version") or "2.0.0"),
        "icons": [{"signal": {"name": task.item}, "index": 1}], "entities": placed,
        "wires": wires}}
    return Design(document, inputs, outputs, grid, placed, count), []


def _wire(placed: list[dict[str, Any]], infra: list[dict[str, Any]]) -> list[list[int]]:
    """Join the poles that can reach each other, nearest first, like the game's own auto-connect."""
    reach = {row["name"]: row.get("max_wire_distance") or 0 for row in infra}
    poles = [(number, entity) for number, entity in enumerate(placed, 1) if entity["name"] in reach
             and "pole" in entity["name"]]
    wires: list[list[int]] = []
    joined = {poles[0][0]} if poles else set()
    while len(joined) < len(poles):
        best = None
        for number, pole in poles:
            if number in joined:
                continue
            for other, near in poles:
                if other not in joined:
                    continue
                gap = ((pole["position"]["x"] - near["position"]["x"]) ** 2
                       + (pole["position"]["y"] - near["position"]["y"]) ** 2) ** 0.5
                if gap <= min(reach[pole["name"]], reach[near["name"]]) and (
                        best is None or gap < best[0]):
                    best = (gap, number, other)
        if best is None:
            # What is left cannot reach the rest: start a new group from it.
            joined.add(next(number for number, _ in poles if number not in joined))
            continue
        wires.append([best[1], 5, best[2], 5])
        joined.add(best[1])
    return wires


def _ports(listed: Any, key: str, placed: list, grid: dict, task: Task,
           problems: list[str]) -> list[dict[str, Any]]:
    if not isinstance(listed, list) or not listed:
        problems.append(f'the answer needs "{key}": at least one belt')
        return []
    ports = []
    for spec in listed:
        if not isinstance(spec, dict) or not (_whole(spec.get("x")) and _whole(spec.get("y"))):
            problems.append(f"{key}: each needs whole x and y")
            continue
        tile = (spec["x"], spec["y"])
        index = grid.get(tile)
        entity = placed[index] if index is not None else None
        if entity is not None and entity["name"] == "pipe":
            _pipe_port(key, spec, tile, grid, task, problems, ports)
            continue
        if entity is None or "belt" not in entity["name"] or "splitter" in entity["name"]:
            problems.append(f"{key} at {tile[0]},{tile[1]}: there is no belt on that tile")
            continue
        direction = next(name for name, value in DIRECTIONS.items() if value == entity["direction"])
        dx, dy = STEP[direction]
        behind = [(tile[0] - dx * n, tile[1] - dy * n) for n in (1, 2)]
        ahead = [(tile[0] + dx * n, tile[1] + dy * n) for n in (1, 2)]
        free = behind if key == "inputs" else ahead
        if any(spot in grid for spot in free):
            side = "behind" if key == "inputs" else "ahead of"
            problems.append(f"{key} at {tile[0]},{tile[1]}: the two tiles {side} the belt must be empty")
            continue
        if key == "inputs":
            items = spec.get("items")
            if (not isinstance(items, list) or not items or len(items) > 2
                    or any(name not in task.raw for name in items)):
                problems.append(f"inputs at {tile[0]},{tile[1]}: items must be one or two of "
                                + ", ".join(task.raw))
                continue
            ports.append({"items": items, "kind": "belt", "x": tile[0], "y": tile[1]})
        else:
            if not isinstance(spec.get("item"), str):
                problems.append(f"outputs at {tile[0]},{tile[1]}: needs an item")
                continue
            ports.append({"item": spec["item"], "kind": "belt", "x": tile[0], "y": tile[1]})
    return ports


def _mixed_fluids(placed: list[dict[str, Any]], infra: list[dict[str, Any]],
                  ports: list[dict[str, Any]]) -> list[str]:
    """Name the ports whose pipes join an input of another fluid.

    An input pours its fluid in endlessly, so a pipe that joins it to another fluid's
    port can never work.  Outputs only drain, so two of them may share pipes.
    """
    reach = {row["name"]: row.get("max_distance") or 0 for row in infra if row.get("type") == "pipe-to-ground"}
    nodes: dict[tuple[int, int], dict[str, Any]] = {}
    for entity in placed:
        if entity["name"] == "pipe" or entity["name"] in reach:
            nodes[(math.floor(entity["position"]["x"]), math.floor(entity["position"]["y"]))] = entity
    if not nodes:
        return []
    step = {value: STEP[name] for name, value in DIRECTIONS.items()}
    for port in ports:
        if port["kind"] == "pipe":      # the game's own pipe, which joins all four neighbours
            side = -1 if "items" in port else 1
            nodes[(port["x"], port["y"] + side)] = {"name": "pipe"}
    parent = {tile: tile for tile in nodes}

    def find(tile: tuple[int, int]) -> tuple[int, int]:
        while parent[tile] != tile:
            parent[tile] = parent[parent[tile]]
            tile = parent[tile]
        return tile

    def join(first: tuple[int, int], second: tuple[int, int]) -> None:
        parent[find(first)] = find(second)

    for (x, y), entity in nodes.items():
        if entity["name"] in reach:
            dx, dy = step[entity.get("direction", 0)]
            for tile in ((x + dx, y + dy),):
                other = nodes.get(tile)
                if other is not None and (other["name"] not in reach
                                          or step[other.get("direction", 0)] == (-dx, -dy)):
                    join((x, y), tile)
            for gap in range(1, reach[entity["name"]] + 1):
                tile = (x - dx * gap, y - dy * gap)
                other = nodes.get(tile)
                if other is not None and other["name"] in reach and step[other.get("direction", 0)] == (-dx, -dy):
                    join((x, y), tile)
                    break
            continue
        for tile in ((x + 1, y), (x, y + 1)):
            other = nodes.get(tile)
            if other is None:
                continue
            if other["name"] in reach:
                dx, dy = step[other.get("direction", 0)]
                if (tile[0] + dx, tile[1] + dy) != (x, y):
                    continue
            join((x, y), tile)
    carried: dict[tuple[int, int], dict[str, tuple[int, int]]] = {}
    pouring: set[tuple[int, int]] = set()
    for port in ports:
        if port["kind"] == "pipe":
            fluid = port["items"][0] if "items" in port else port["item"]
            root = find((port["x"], port["y"]))
            carried.setdefault(root, {}).setdefault(fluid, (port["x"], port["y"]))
            if "items" in port:
                pouring.add(root)
    found = []
    for root, fluids in carried.items():
        if root in pouring and len(fluids) > 1:
            names = sorted(fluids.items())
            found.append("these pipes join up, so different fluids would mix: "
                         + " and ".join(f"{name} at {spot[0]},{spot[1]}" for name, spot in names))
    return found


def _pipe_port(key: str, spec: Mapping[str, Any], tile: tuple[int, int], grid: dict,
               task: Task, problems: list[str], ports: list[dict[str, Any]]) -> None:
    """A fluid port: the game puts its supply pipe north of an input and its drain south of an output."""
    side = -1 if key == "inputs" else 1
    x, y = tile
    if (x, y + side) in grid:
        where = "north" if key == "inputs" else "south"
        problems.append(f"{key} at {x},{y}: the tile {where} of the pipe must be empty")
        return
    if key == "inputs":
        items = spec.get("items")
        if (not isinstance(items, list) or len(items) != 1
                or items[0] not in task.fluid_in):
            problems.append(f"inputs at {x},{y}: a pipe carries one fluid, one of " + ", ".join(task.fluid_in))
            return
        ports.append({"items": items, "kind": "pipe", "x": x, "y": y})
    elif isinstance(spec.get("item"), str):
        ports.append({"item": spec["item"], "kind": "pipe", "x": x, "y": y})
    else:
        problems.append(f"outputs at {x},{y}: needs an item")


# --- what the game is asked ----------------------------------------------------------
def job_for_design(design: Design, task: Task) -> dict[str, Any]:
    blueprint = encode_document(design.document)
    xs = [e["position"]["x"] for e in design.entities]
    ys = [e["position"]["y"] for e in design.entities]
    return {"id": layout_id(blueprint), "item": task.item, "per_minute": task.per_minute,
            "blueprint": blueprint, "expected": len(design.entities),
            "low_x": min(xs), "low_y": min(ys),
            "width": int(max(xs) - min(xs)) + 8, "height": int(max(ys) - min(ys)) + 8,
            "recipes": sorted({e["recipe"] for e in design.entities if "recipe" in e}),
            "inputs": design.inputs, "outputs": design.outputs}


def picture(design: Design) -> str:
    """The design as text, so the model can see what it built."""
    xs = [tile[0] for tile in design.grid]
    ys = [tile[1] for tile in design.grid]
    glyphs, names = {}, {}
    arrows = {0: "^", 4: ">", 8: "v", 12: "<"}
    for index, entity in enumerate(design.entities):
        name = entity["name"]
        if "recipe" in entity:
            names.setdefault(entity["recipe"], chr(ord("A") + len(names) % 26))
            glyphs[index] = names[entity["recipe"]]
        elif "underground" in name:
            glyphs[index] = "U" if entity["type"] == "input" else "u"
        elif "splitter" in name:
            glyphs[index] = "S"
        elif "belt" in name:
            glyphs[index] = arrows[entity["direction"]]
        elif name == "pipe":
            glyphs[index] = "="
        elif "pipe-to-ground" in name:
            glyphs[index] = "G"
        elif "inserter" in name:
            glyphs[index] = "i"
        else:
            glyphs[index] = "P"
    rows = []
    for y in range(min(ys), max(ys) + 1):
        rows.append("".join(glyphs[design.grid[(x, y)]] if (x, y) in design.grid else "."
                            for x in range(min(xs), max(xs) + 1)))
    legend = ", ".join(f"{glyph}={recipe}" for recipe, glyph in names.items())
    return (f"top-left tile is {min(xs)},{min(ys)}; ^>v< belts, U/u underground in/out, "
            f"S splitter, = pipe, G underground pipe, i inserter, P pole, {legend}\n" + "\n".join(rows))


def measure(jobs: Sequence[Mapping[str, Any]], tester: Callable[..., Mapping[str, Any]],
            game: Path) -> dict[str, Mapping[str, Any]]:
    """Build the jobs in the test game and return what it measured, by job id."""
    found: dict[str, Mapping[str, Any]] = {}
    for run in batches(jobs):
        for result in (tester(run, game).get("results") or ()):
            found[result["id"]] = result
    return found


# --- playing -------------------------------------------------------------------------
def local_player(url: str = LOCAL_AI_URL, think: bool = False, timeout: float = 900) -> Player:
    """The model on this PC, through its OpenAI-compatible server."""
    def play(messages: Sequence[Mapping[str, str]]) -> str:
        body = {"messages": list(messages), "temperature": 0.3, "max_tokens": 12000,
                "chat_template_kwargs": {"enable_thinking": think}}
        try:
            call = urllib.request.Request(url, json.dumps(body).encode(),
                                          {"Content-Type": "application/json"})
            with urllib.request.urlopen(call, timeout=timeout) as reply:
                return json.load(reply)["choices"][0]["message"]["content"] or ""
        except OSError as exc:
            raise ArenaError("the local AI is not answering; start it with Launch game") from exc
        except (ValueError, KeyError, IndexError) as exc:
            raise ArenaError("the local AI gave an unreadable reply") from exc
    return play


def claude_player(model: str = "sonnet", timeout: float = 900) -> Player:
    """Claude, through the ``claude`` command line in print mode (no tools, no saved session)."""
    import subprocess
    import tempfile

    def play(messages: Sequence[Mapping[str, str]]) -> str:
        system = "\n\n".join(m["content"] for m in messages if m["role"] == "system")
        talk = "\n\n".join(("Your earlier answer:\n" if m["role"] == "assistant" else "") + m["content"]
                            for m in messages if m["role"] != "system")
        command = ["claude", "-p", "--model", model, "--tools", "", "--no-session-persistence",
                   "--system-prompt", system]
        try:
            with tempfile.TemporaryDirectory() as folder:
                done = subprocess.run(command, input=talk, capture_output=True, text=True,
                                      encoding="utf-8", timeout=timeout, cwd=folder, check=False)
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise ArenaError("Claude did not answer") from exc
        if done.returncode or not done.stdout.strip():
            raise ArenaError("Claude gave no answer: " + (done.stderr or "").strip()[:200])
        return done.stdout
    return play


def play_task(task: Task, player: Player, database: Path, *, run: str, name: str,
              attempts: int = ATTEMPTS, game: Path = GAME,
              tester: Callable[..., Mapping[str, Any]] = run_game,
              baseline: bool = True) -> dict[str, Any]:
    """Let the player try one task up to ``attempts`` times, learning from each result."""
    connection = sqlite3.connect(database, timeout=300)
    connection.execute(SCHEMA)

    def keep(attempt: int, status: str, **values: Any) -> None:
        row = {"issues": "", "reason": "", "measured": None, "entities": None, "machines": None,
               "reply": "", "blueprint": "", "detail": "", **values}
        connection.execute(
            "INSERT INTO arena VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (run, row.pop("player", name), task.item, task.per_minute, task.belt, attempt,
             datetime.now(timezone.utc).isoformat(timespec="seconds"), status, row["issues"],
             row["reason"], row["measured"], row["entities"], row["machines"], row["reply"],
             row["blueprint"], row["detail"]))
        connection.commit()

    try:
        if baseline:
            base = task.baseline
            job = _baseline_job(task)
            report = measure([job], tester, game).get(job["id"]) or {}
            status, reason = verdict(job, report) if report else ("untested", None)
            keep(0, status, player="generator", reason=reason or "",
                 measured=report.get("per_minute"), blueprint=base["blueprint"],
                 entities=len(base["document"]["blueprint"]["entities"]),
                 machines=sum(stage["count"] for stage in base["stages"]),
                 detail=json.dumps(report.get("recipes") or {}))
        messages: list[dict[str, str]] = [
            {"role": "system", "content": system_prompt(task)},
            {"role": "user", "content": f"Design the blueprint for {task.label}."}]
        best = "no valid design"
        for attempt in range(1, attempts + 1):
            reply = player(messages)
            messages.append({"role": "assistant", "content": reply})
            design, issues = read_design(reply, task)
            if design is None:
                keep(attempt, "invalid", issues=json.dumps(issues), reply=reply,
                     reason=issues[0] if issues else "")
                messages.append({"role": "user", "content":
                                 "Not valid yet:\n- " + "\n- ".join(issues[:12]) + "\nAnswer again with "
                                 "the whole corrected JSON."})
                continue
            job = job_for_design(design, task)
            report = measure([job], tester, game).get(job["id"]) or {}
            status, reason = verdict(job, report)
            keep(attempt, status, reply=reply, blueprint=job["blueprint"],
                 reason=reason or "", measured=report.get("per_minute"),
                 entities=len(design.entities), machines=design.machines,
                 detail=json.dumps({"recipes": report.get("recipes"), "statuses": report.get("statuses")}))
            best = status
            if status == "pass":
                return {"status": "pass", "attempts": attempt}
            messages.append({"role": "user", "content":
                             f"The game built it and measured it. Result: {reason}.\n"
                             f"Machine states by recipe: {json.dumps(report.get('recipes') or {})}\n"
                             f"Your layout:\n{picture(design)}\n"
                             "Fix the problem and answer again with the whole corrected JSON."})
        return {"status": best, "attempts": attempts}
    finally:
        connection.close()


def oracle_reply(task: Task) -> str:
    """The generator's own layout written as a player's answer.

    Not a real player: it proves the arena's reading and testing work, and it is
    the best a player can score.
    """
    sizes = {row["name"]: row["size"] for row in
             [*task.parts["machines"], *task.parts["infrastructure"]] if row.get("size")}
    names = {value: name for name, value in DIRECTIONS.items()}
    entities = []
    for entity in task.baseline["document"]["blueprint"]["entities"]:
        size = sizes[entity["name"]]
        width, height = size["width"], size["height"]
        if "splitter" in entity["name"] and entity["direction"] in (4, 12):
            width, height = height, width
        spec: dict[str, Any] = {"name": entity["name"],
                                "x": int(entity["position"]["x"] - width / 2),
                                "y": int(entity["position"]["y"] - height / 2)}
        if "inserter" in entity["name"]:
            spec["pickup"] = names[entity.get("direction", 0)]
        elif any(word in entity["name"] for word in ("belt", "splitter", "pipe-to-ground")):
            spec["direction"] = names[entity.get("direction", 0)]
        for key in ("recipe", "type"):
            if key in entity:
                spec[key] = entity[key]
        entities.append(spec)
    keep = ("x", "y", "items", "item")
    return json.dumps({"entities": entities,
                       "inputs": [{k: v for k, v in port.items() if k in keep}
                                  for port in task.baseline["inputs"]],
                       "outputs": [{k: v for k, v in port.items() if k in keep}
                                   for port in task.baseline["outputs"]]})


def _baseline_job(task: Task) -> dict[str, Any]:
    return job_for({"item": task.item, "per_minute": task.per_minute,
                    "result": json.dumps({k: task.baseline[k] for k in
                                          ("blueprint", "inputs", "outputs", "stages")})})


def main(argv: list[str] | None = None) -> int:
    from blueprint_dataset import latest_export
    parser = argparse.ArgumentParser(description="Let the local AI design blueprints and measure them.")
    parser.add_argument("--home", type=Path, default=TRAINING_HOME)
    parser.add_argument("--game", type=Path, default=GAME)
    parser.add_argument("--items", nargs="*", help="items to try; the default is every simple one")
    parser.add_argument("--rates", nargs="*", type=float, default=list(RATES))
    parser.add_argument("--attempts", type=int, default=ATTEMPTS)
    parser.add_argument("--url", default=LOCAL_AI_URL, help="an OpenAI-compatible chat endpoint")
    parser.add_argument("--name", default="local", help="how the player is named in the records")
    parser.add_argument("--claude", nargs="?", const="sonnet", metavar="MODEL",
                        help="play with Claude through the claude command instead of the local AI")
    parser.add_argument("--kinds", choices=("solid", "fluid", "both"), default="both",
                        help="which tasks to play: belt-only, pipe tasks, or both")
    parser.add_argument("--think", action="store_true", help="let the model think first")
    parser.add_argument("--limit", type=int, help="stop after this many tasks")
    parser.add_argument("--no-baseline", action="store_true", help="skip testing the generator")
    args = parser.parse_args(argv)
    catalog = training_catalog(load_catalog(latest_export()))
    items = args.items or items_in(catalog, "Vanilla")
    args.home.mkdir(parents=True, exist_ok=True)
    database = args.home / "arena.sqlite"
    run = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    player = claude_player(args.claude) if args.claude else local_player(args.url, args.think)
    if args.claude and args.name == "local":
        args.name = f"claude-{args.claude}"
    done = passed = 0
    for rate in args.rates:
        for item in items:
            task = None
            for fluids, wanted in ((False, ("solid", "both")), (True, ("fluid", "both"))):
                if task is None and args.kinds in wanted:
                    task = make_task(catalog, item, rate, chosen="Vanilla", fluids=fluids)
            if task is None:
                continue
            if args.limit is not None and done >= args.limit:
                break
            print(f"task {done + 1}: {task.label}", flush=True)
            try:
                outcome = play_task(task, player, database, run=run, name=args.name,
                                    attempts=args.attempts, game=args.game,
                                    baseline=not args.no_baseline)
            except (ArenaError, OSError, RuntimeError) as error:
                print(f"Stopped: {error}", file=sys.stderr, flush=True)
                return 1
            done += 1
            passed += outcome["status"] == "pass"
            print(f"  {outcome['status']} after {outcome['attempts']} attempt(s); "
                  f"{passed} of {done} passed", flush=True)
    print(f"arena finished: {passed} of {done} tasks passed; records in {database}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

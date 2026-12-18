"""Deterministic arithmetic and synthetic graph tasks."""
import hashlib
import heapq
import json
import math
import random


def stable_int(value):
    return int(hashlib.sha256(str(value).encode()).hexdigest()[:16], 16)


def split_for(group):
    slot = stable_int(group) % 100
    return "train" if slot < 80 else "validation" if slot < 90 else "test"


def amount(part):
    if not isinstance(part, dict):
        return None
    n = part.get("amount")
    if type(n) not in (float, int) or not math.isfinite(n) or n <= 0:
        return None
    if part.get("amount_min") is not None or part.get("amount_max") is not None:
        return None
    if part.get("probability", 1) != 1 or part.get("independent_probability", 1) != 1:
        return None
    return float(n)


def eligible(recipe):
    t = recipe.get("crafting_time")
    return (type(t) in (int, float) and math.isfinite(t) and t > 0
            and isinstance(recipe.get("ingredients"), list)
            and bool(recipe.get("products"))
            and all(amount(x) is not None
                    for x in recipe["ingredients"] + recipe["products"])
            and not recipe.get("hidden", False))


def compatible(recipe, machines):
    cats = set(recipe.get("categories") or [recipe.get("category")])
    return [m for m in machines if isinstance(m, dict)
            and set(m.get("crafting_categories") or ()) & cats
            and type(m.get("crafting_speed")) in (int, float)
            and 0 < m["crafting_speed"] < 1_000_000]


def math_example(profile, recipe, machine, product, target):
    crafts = target / amount(product)
    utilization = crafts * recipe["crafting_time"] / machine["crafting_speed"]
    machine_count = math.ceil(utilization - 1e-12)
    ingredients = {x["name"]: round(crafts * amount(x), 6)
                   for x in recipe["ingredients"]}
    outputs = {x["name"]: round(crafts * amount(x), 6)
               for x in recipe["products"]}
    power = machine.get("energy_usage")
    watts = (machine_count * power if type(power) in (int, float)
             and math.isfinite(power) and power >= 0 else None)
    return {
        "profile_id": profile["profile_id"], "game_version": profile["game_version"],
        "source_fingerprint": profile["source_fingerprint"],
        "recipe": recipe["name"], "category": recipe.get("category"),
        "machine": machine["name"], "product": product["name"],
        "target_items_per_second": target, "inputs_per_second": ingredients,
        "products_per_second": outputs, "crafts_per_second": round(crafts, 6),
        "minimum_machine_count": machine_count,
        "theoretical_active_power_watts": round(watts, 5) if watts is not None else None,
        "assumptions": ["base_speed", "no_module_or_beacon_effects",
                        "continuous_input_supply", "unblocked_outputs",
                        "deterministic_quantities"],
        "evidence_tier": "derived_from_observed_catalog",
        "physically_verified": False
    }


def neighbors(pos, w, h, blocked):
    x, y = pos
    for q in ((x+1,y), (x,y+1), (x-1,y), (x,y-1)):
        if 0 <= q[0] < w and 0 <= q[1] < h and q not in blocked:
            yield q


def shortest_path(w, h, blocked, start, goal):
    queue = [(0, 0, start)]
    cost = {start: 0}
    parent = {}
    while queue:
        _, distance, current = heapq.heappop(queue)
        if distance != cost.get(current):
            continue
        if current == goal:
            result = [current]
            while current in parent:
                current = parent[current]
                result.append(current)
            return result[::-1]
        for nxt in neighbors(current, w, h, blocked):
            new = distance + 1
            if new < cost.get(nxt, 1000000):
                cost[nxt] = new
                parent[nxt] = current
                score = new + abs(nxt[0]-goal[0]) + abs(nxt[1]-goal[1])
                heapq.heappush(queue, (score, new, nxt))
    return None


def route_example(index):
    rng = random.Random(stable_int("routing:" + str(index)))
    w, h = rng.randint(9, 20), rng.randint(9, 20)
    start, goal = (0, rng.randrange(h)), (w-1, rng.randrange(h))
    blocked = {(x,y) for x in range(1,w-1) for y in range(h)
               if rng.random() < .18}
    path = shortest_path(w, h, blocked, start, goal)
    if path is None:
        corridor = {(x,start[1]) for x in range(w)}
        corridor.update((w-1,y) for y in range(min(start[1],goal[1]),
                                              max(start[1],goal[1])+1))
        blocked.difference_update(corridor)
        path = shortest_path(w, h, blocked, start, goal)
    assert path and all(
        abs(a[0]-b[0])+abs(a[1]-b[1]) == 1 for a,b in zip(path,path[1:]))
    assert all(p not in blocked for p in path)
    return {
        "task":"grid_shortest_path",
        "input":{"width":w,"height":h,
                 "blocked":[list(p) for p in sorted(blocked)],
                 "start":list(start),"goal":list(goal)},
        "output":{"path":[list(p) for p in path],"steps":len(path)-1},
        "verification":"algorithmically_checked_shortest_path",
        "evidence_tier":"original_synthetic_geometry",
        "physically_verified":False
    }


def fault_example(route, index):
    path = route["output"]["path"]
    where = 1 + (index % (len(path)-2))
    damaged = path[:where] + path[where+1:]
    assert len(damaged) == len(path)-1
    return {
        "task":"find_and_repair_route_gap",
        "input":{"route":damaged,"grid":route["input"]},
        "fault":{"type":"missing_segment","position":where},
        "repair":{"insert_at":where,"cell":path[where],
                  "verified_route":path},
        "verification":"synthetic_reversible_corruption",
        "evidence_tier":"original_synthetic_geometry",
        "physically_verified":False
    }


def row_id(kind, value):
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256((kind+":"+raw).encode()).hexdigest()

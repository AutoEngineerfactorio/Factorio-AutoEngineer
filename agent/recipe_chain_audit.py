"""Recipe Book/FNEI style recipe adjacency and Factory Planner style net balances.

Pure observed-catalog analysis; no claims about physical routing.
"""
from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Mapping, Sequence
from typing import Any

MAX_STAGES = 256
MAX_PARTS = 64


class RecipeChainError(ValueError):
    """Requested chain cannot be established from observed data."""


def _parts(recipe: Mapping[str, Any], field: str) -> dict[str, float]:
    rows = recipe.get(field)
    if not isinstance(rows, (list, tuple)) or len(rows) > MAX_PARTS:
        raise RecipeChainError(f"Missing or oversized observed {field}")
    totals: dict[str, float] = defaultdict(float)
    for row in rows:
        if not isinstance(row, Mapping):
            raise RecipeChainError("Invalid recipe part")
        name, kind = row.get("name"), row.get("type", "item")
        amount = row.get("amount")
        if (not isinstance(name, str) or not name or len(name) > 256
                or kind not in ("item", "fluid")
                or not isinstance(amount, (int, float)) or isinstance(amount, bool)
                or not math.isfinite(amount) or amount < 0):
            raise RecipeChainError("Recipe part has no deterministic positive-or-zero amount")
        if row.get("probability", 1) != 1 or row.get("amount_min") is not None or row.get("amount_max") is not None:
            raise RecipeChainError("Probabilistic recipe output requires separate handling")
        totals[f"{kind}:{name}"] += float(amount)
    return dict(totals)


def audit_recipe_chain(stages: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Compute per-craft inputs, outputs, net surplus, and upstream consumers.

    The calculation is not a per-second factory balance: stage craft rates are
    not known here. Surplus does not mean physically routed or disposable.
    """
    if not 1 <= len(stages) <= MAX_STAGES:
        raise RecipeChainError("Stage count outside bounded limits")
    recipes = []
    for stage in stages:
        row = stage.get("recipe", stage)
        if not isinstance(row, Mapping) or not isinstance(row.get("name"), str):
            raise RecipeChainError("Observed named recipe required")
        recipes.append({"name": row["name"], "inputs": _parts(row, "ingredients"),
                        "outputs": _parts(row, "products")})
    edges = []
    producers: dict[str, list[int]] = defaultdict(list)
    for i, recipe in enumerate(recipes):
        for part in recipe["outputs"]:
            producers[part].append(i)
    for j, recipe in enumerate(recipes):
        for part in recipe["inputs"]:
            for i in producers.get(part, ()):
                if i != j:
                    edges.append({"producer": i, "consumer": j, "material": part})
    produced: dict[str, float] = defaultdict(float)
    consumed: dict[str, float] = defaultdict(float)
    for recipe in recipes:
        for part, amount in recipe["outputs"].items():
            produced[part] += amount
        for part, amount in recipe["inputs"].items():
            consumed[part] += amount
    materials = sorted(set(produced) | set(consumed))
    # Totals are per one craft of each recipe, NOT balanced machine rates.
    return {"status": "observed_recipe_graph_unbalanced",
            "recipes": recipes, "edges": edges,
            "per_one_craft_each": [
                {"material": name, "produced": produced[name],
                 "consumed": consumed[name], "net": produced[name] - consumed[name]}
                for name in materials],
            "byproduct_candidates": sorted(
                part for part in produced if not any(
                    part in recipe["inputs"] for recipe in recipes)),
            "physical_routing": "not_verified",
            "craft_rate_balance": "not_computed"}

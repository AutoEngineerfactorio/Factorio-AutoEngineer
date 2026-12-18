"""Research-derived blueprint pattern hints for AutoEngineer AI Helper.

The knowledge base is advisory, never a substitute for observed prototype
physics, routing checks, research gating or in-game throughput evidence.
"""
from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from functools import lru_cache
from pathlib import Path
from typing import Any

PATTERNS_PATH = (
    Path(__file__).resolve().parents[1]
    / ".roo/skills/factorio-blueprint-design/references/design-patterns.json"
)
_CONSTRAINTS = frozenset({
    "item_inputs_min", "item_inputs_max", "item_outputs_min",
    "fluid_inputs_min", "fluid_inputs_max", "fluid_outputs_min",
    "machine_count_min", "byproducts_min", "custom_inserters_min",
    "circuit_controls_min", "robot_logistics_min", "space_platform_min",
    "quality_enabled_min", "spoilage_min", "heat_network_min",
    "rail_logistics_min", "stacked_transport_min",
})


@lru_cache(maxsize=1)
def load_design_patterns() -> tuple[Mapping[str, Any], ...]:
    """Load bounded project-owned rules, with strict format/constraint checks."""
    if not PATTERNS_PATH.is_file() or PATTERNS_PATH.stat().st_size > 262144:
        return ()
    try:
        data = json.loads(PATTERNS_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError, UnicodeError):
        return ()
    if data.get("schema_version") != 1:
        return ()
    patterns = data.get("candidate_patterns")
    if not isinstance(patterns, list) or not 1 <= len(patterns) <= 64:
        return ()
    seen: set[str] = set()
    verified: list[Mapping[str, Any]] = []
    for item in patterns:
        if not isinstance(item, dict):
            return ()
        identity = item.get("id")
        constraints = item.get("when")
        checks = item.get("verify")
        if (not isinstance(identity, str) or not identity
                or identity in seen or not isinstance(item.get("title"), str)
                or not isinstance(constraints, dict)
                or not isinstance(checks, list)
                or not checks or len(checks) > 25
                or any(not isinstance(c, str) or not c for c in checks)
                or any(key not in _CONSTRAINTS
                       or type(val) is not int or val < 0 or val > 10000
                       for key, val in constraints.items())
                or type(item.get("priority")) is not int
                or not 0 <= item["priority"] <= 200):
            return ()
        seen.add(identity)
        verified.append(item)
    return tuple(verified)


def observe_design_context(
    plan: Mapping[str, Any],
    infrastructure: Sequence[Mapping[str, Any]] = (),
) -> dict[str, int]:
    """Derive safe hints only from data already present in the active plan."""
    recipe = plan.get("recipe")
    target = plan.get("target")
    if not isinstance(recipe, Mapping):
        return {}
    ingredients = recipe.get("ingredients")
    products = recipe.get("products")
    if not isinstance(ingredients, (list, tuple)):
        return {}
    if not isinstance(products, (list, tuple)):
        return {}
    item_inputs = sum(isinstance(row, Mapping) and
                      row.get("type", "item") == "item" for row in ingredients)
    fluid_inputs = sum(isinstance(row, Mapping) and
                       row.get("type") == "fluid" for row in ingredients)
    item_outputs = sum(isinstance(row, Mapping) and
                       row.get("type", "item") == "item" for row in products)
    fluid_outputs = sum(isinstance(row, Mapping) and
                        row.get("type") == "fluid" for row in products)
    requested = target.get("name") if isinstance(target, Mapping) else None
    byproducts = sum(isinstance(row, Mapping) and row.get("name") != requested
                     for row in products) if requested else 0
    custom = sum(isinstance(row, Mapping) and
                 row.get("type") == "inserter"
                 and row.get("allow_custom_vectors") is True
                 for row in infrastructure)
    machines = plan.get("machine_count")
    context = {
        "item_inputs": item_inputs,
        "item_outputs": item_outputs,
        "fluid_inputs": fluid_inputs,
        "fluid_outputs": fluid_outputs,
        "machine_count": machines if type(machines) is int and machines > 0 else 0,
        "byproducts": byproducts,
        "custom_inserters": custom,
    }
    # Specialized 2.1 designs require flags provided by the *observed*
    # current-game capability adapter. A recipe name does not prove DLC,
    # Quality, robots, circuits or planet-specific technology is available.
    features = plan.get("observed_features")
    for key in ("circuit_controls", "robot_logistics", "space_platform",
                "quality_enabled", "spoilage", "heat_network",
                "rail_logistics", "stacked_transport"):
        context[key] = int(features.get(key) is True) if isinstance(
            features, Mapping) else 0
    return context


def recommend_patterns(
    plan: Mapping[str, Any],
    infrastructure: Sequence[Mapping[str, Any]] = (),
    *,
    limit: int = 4,
) -> list[dict[str, Any]]:
    """Recommend pattern families with explicit checks; no buildability claims."""
    context = observe_design_context(plan, infrastructure)
    if not context or type(limit) is not int or limit < 1:
        return []
    selected: list[dict[str, Any]] = []
    for pattern in load_design_patterns():
        applicable = True
        for condition, threshold in pattern["when"].items():
            base, comparator = condition.rsplit("_", 1)
            actual = context.get(base)
            if actual is None or not (
                actual >= threshold if comparator == "min"
                else actual <= threshold
            ):
                applicable = False
                break
        if applicable:
            selected.append({
                "id": pattern["id"],
                "name": pattern["title"],
                "priority": pattern["priority"],
                "checks": list(pattern["verify"]),
                "sources": list(pattern.get("sources", ()))[:4],
                "confidence": "research_pattern_only",
                "proof": "not_routed_or_physically_verified",
            })
    selected.sort(key=lambda item: (-item["priority"], item["id"]))
    return selected[:min(limit, 8)]

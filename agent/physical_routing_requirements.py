"""Fail-closed Phase D transport requirements for observed production chains."""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from recipe_chain_rates import audit_stage_rates


def physical_requirements(stages: Sequence[Mapping[str, Any]],
                          infrastructure: Sequence[Mapping[str, Any]],
                          available_items: set[str]) -> dict[str, Any]:
    """Identify transport, waste, and electric dependencies without inventing routes."""
    report = audit_stage_rates(stages)
    types = {str(p.get("type")) for p in infrastructure
             if isinstance(p.get("placed_by"), str)
             and p["placed_by"] in available_items}
    needs = []
    for row in report["rate_ledger"]:
        material = row["material"]
        if row["external_input_per_second"] > 1e-9:
            needs.append({"material": material, "purpose": "supply",
                          "rate_per_second": row["external_input_per_second"]})
        if row["surplus_requires_destination_per_second"] > 1e-9:
            needs.append({"material": material, "purpose": "storage_or_consumption",
                          "rate_per_second": row["surplus_requires_destination_per_second"]})
    prerequisites = set()
    for recipe in report["recipes"]:
        for material in recipe["inputs"].keys() | recipe["outputs"].keys():
            prerequisites.add("pipe" if material.startswith("fluid:") else "transport-belt")
    electric = any(isinstance(s.get("machine"), Mapping)
                   and s["machine"].get("energy_source") == "electric"
                   for s in stages)
    if electric:
        prerequisites.add("electric-pole")
    missing = sorted(prerequisites - types)
    return {"status": "requirements_only_not_routed",
            "material_requirements": needs,
            "transport_types_required": sorted(prerequisites),
            "missing_observed_infrastructure_types": missing,
            "routing_verified": False, "power_connected": False,
            "waste_disposal_verified": False,
            "unverified": [
                "Physical inserter/belt/pipe topology",
                "Per-lane and fluid throughput limits",
                "Electric wire connections and live power",
                "Byproduct storage, recycling or disposal",
                "Placement, production and UPS in game",
            ],
            "rate_ledger": report["rate_ledger"]}

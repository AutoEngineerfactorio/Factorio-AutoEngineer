"""Rate-aware multi-stage flow check using the observed deterministic recipe ledger."""
from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Mapping, Sequence
from typing import Any

from recipe_chain_audit import RecipeChainError, audit_recipe_chain


def audit_stage_rates(stages: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Balance all item/fluid materials at explicit crafts-per-second rates.

    Never treats a positive residual as safely disposable; no physical routes
    or researched processing methods are inferred from the catalog.
    """
    report = audit_recipe_chain(stages)
    rates: list[float] = []
    for stage in stages:
        rate = stage.get("crafts_per_second")
        if isinstance(rate, bool) or not isinstance(rate, (int, float)):
            raise RecipeChainError("Each stage needs finite positive crafts_per_second")
        value = float(rate)
        if not math.isfinite(value) or value <= 0:
            raise RecipeChainError("Each stage needs finite positive crafts_per_second")
        rates.append(value)
    supplied: dict[str, float] = defaultdict(float)
    consumed: dict[str, float] = defaultdict(float)
    for recipe, rate in zip(report["recipes"], rates):
        for material, amount in recipe["outputs"].items():
            supplied[material] += amount * rate
        for material, amount in recipe["inputs"].items():
            consumed[material] += amount * rate
    ledger: list[dict[str, Any]] = []
    for material in sorted(supplied.keys() | consumed.keys()):
        produced, used = supplied[material], consumed[material]
        residual = produced - used
        ledger.append({"material": material, "produced_per_second": produced,
                       "consumed_per_second": used, "net_per_second": residual,
                       "external_input_per_second": max(0.0, -residual),
                       "surplus_requires_destination_per_second": max(0.0, residual)})
    report["status"] = "observed_rate_ledger_not_physically_routed"
    report["craft_rate_balance"] = "computed_from_requested_rates"
    report["rate_ledger"] = ledger
    report["stage_rates_per_second"] = rates
    report["physical_routing"] = "not_verified"
    return report

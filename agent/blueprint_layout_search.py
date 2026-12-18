"""Bounded deterministic candidate search; never modifies the selected design."""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from blueprint_design_engine import generate_draft
from blueprint_quality_benchmark import compare_structural_variants


def explore_layouts(
    plan: Mapping[str, Any],
    infrastructure: Sequence[Mapping[str, Any]] = (),
    available_items: frozenset[str] = frozenset(),
    *,
    preferred_columns: int = 4,
    spacing: int = 8,
    max_trials: int = 6,
) -> dict[str, Any]:
    """Compare layout widths and return options for review/live testing.

    Results are drafts, not a claim that the lowest-cost geometry meets
    production targets. The user's selected width stays the default.
    """
    if (type(preferred_columns) is not int or not 1 <= preferred_columns <= 12
            or type(spacing) is not int or not 4 <= spacing <= 32
            or type(max_trials) is not int or not 1 <= max_trials <= 8):
        raise ValueError("Bounded column search required")
    count = plan.get("machine_count")
    if type(count) is not int or not 1 <= count <= 256:
        raise ValueError("Observed machine count required")
    widths = list(dict.fromkeys(
        [preferred_columns, 1, 2, 3, 4, 6, 8, 12, min(count, 12)]
    ))[:max_trials]
    results = []
    failures = []
    for width in widths:
        try:
            value = generate_draft(
                plan, columns=width, spacing=spacing,
                infrastructure=tuple(infrastructure),
                available_items=available_items,
            )
            results.append((width, value))
        except ValueError as exc:
            failures.append({"columns": width, "reason": str(exc)[:180]})
    ranked = compare_structural_variants(
        [result for _, result in results], infrastructure
    )
    summary = []
    for row in ranked:
        width, _ = results[row["candidate"]]
        summary.append({
            "columns": width,
            "spacing": spacing,
            "rank": row["structural_rank"],
            "metrics": row["metrics"],
            "geometry_status": row["status"],
            "pareto_candidate": row["pareto_candidate"],
            "verdict": "requires_actual_throughput_and_human_baseline",
            "user_selected": width == preferred_columns,
        })
    return {
        "selected_columns": preferred_columns,
        "selected_spacing": spacing,
        "candidates_tried": len(widths),
        "candidates": summary,
        "failures": failures,
        "best_structural_columns": summary[0]["columns"] if summary else None,
        "selection_applied": False,
        "human_superiority": "not_verified",
    }

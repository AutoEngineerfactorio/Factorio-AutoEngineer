"""Toolkit-neutral read-only catalog presentation model."""
from __future__ import annotations

from effective_yield import yield_of_part, yield_of_products
from recipe_feasibility import STATUS_LOCKED, assess_recipes

MAX_VISIBLE_RECIPES = 250

def _format_part(part):
    """Format one observed part with the mechanics it carries.

    The mechanics are shown next to the amount so a ranged, probabilistic,
    temperature-bound, quality-restricted or productivity-restricted part is
    never presented as a plain fixed amount.
    """
    entry = yield_of_part(part)
    amount = f"{part.get('amount', 0):g}"
    if entry.minimum is not None and entry.maximum is not None:
        if entry.minimum != entry.maximum:
            amount = f"{entry.minimum:g}-{entry.maximum:g}"
    details = []
    if entry.probability is not None:
        details.append(f"p={entry.probability * 100:g}%")
    temperature = part.get("temperature")
    if temperature is not None:
        details.append(f"{temperature:g} degC")
    low = part.get("minimum_temperature")
    high = part.get("maximum_temperature")
    if low is not None or high is not None:
        low_text = f"{low:g}" if low is not None else "any"
        high_text = f"{high:g}" if high is not None else "any"
        details.append(f"temperature {low_text}-{high_text} degC")
    quality_min = part.get("quality_min")
    quality_max = part.get("quality_max")
    if quality_min is not None or quality_max is not None:
        details.append(f"quality {quality_min or 'any'}..{quality_max or 'any'}")
    if part.get("quality_change") is not None:
        details.append(f"quality change {part['quality_change']:+g}")
    ignored = part.get("ignored_by_productivity")
    if ignored:
        details.append(f"{ignored:g} ignored by productivity")
    spoiled = part.get("percent_spoiled")
    if spoiled:
        details.append(f"{spoiled * 100:g}% spoiled")
    extra = part.get("extra_count_fraction")
    if extra:
        details.append(f"extra p={extra * 100:g}%")
    if not details:
        return amount
    return f"{amount} ({'; '.join(details)})"


def catalog_view_model(intelligence):
    capabilities = intelligence.get("capabilities")
    catalog_status = intelligence.get("catalog_status") or {}
    if not isinstance(capabilities, dict):
        # The empty model carries **every** key the full model carries, so a
        # consumer never has to guess whether a key is missing.
        return {
            "status": intelligence.get("reason", "Recipe/research catalog unavailable"),
            "metadata": "No same-tick capability snapshot",
            "recipes": [],
            "research": [],
            "unresearched_technologies": {},
            "unsupported_mechanics": [],
        }

    status = catalog_status.get("status")
    if status == "assembled" and capabilities.get("truncated"):
        catalog_note = (
            f"Recipe pages assembled, but snapshot data is truncated "
            f"({len(capabilities['recipes'])} recipes)"
        )
    elif status == "assembled":
        catalog_note = f"Complete catalog: {len(capabilities['recipes'])} recipes"
    elif status == "ok":
        total = catalog_status.get("total_count", "unknown")
        pages = catalog_status.get("total_pages", "unknown")
        catalog_note = (
            f"Partial catalog page {catalog_status.get('page', '?')} of {pages} "
            f"({total} total recipes)"
        )
    else:
        catalog_note = "Catalog completeness not established"

    recipes = []
    observed_research: set[str] = set(capabilities.get("research") or ())
    feasibility_by_name = assess_recipes(
        capabilities.get("recipes", []), observed_research
    )
    unsupported_mechanics: list[str] = []
    for recipe in capabilities.get("recipes", []):
        unlocks = recipe.get("unlock_technologies") or []
        if recipe.get("unlock_technologies") is None:
            unlock_summary = "Not reported"
        elif not unlocks:
            unlock_summary = "No unlock effect observed"
        else:
            unlock_summary = ", ".join(
                f"{unlock['name']} ({'researched' if unlock['researched'] else 'not researched'})"
                for unlock in unlocks
            )
        products = ", ".join(
            f"{_format_part(part)} {part['type']}:{part['name']}"
            for part in recipe["products"]
        )
        ingredients = ", ".join(
            f"{_format_part(part)} {part['type']}:{part['name']}"
            for part in recipe["ingredients"]
        ) or "(no ingredients reported)"
        feasibility = feasibility_by_name[recipe["name"]]
        availability = (
            "Hidden" if recipe["hidden"]
            else "Disabled" if not recipe["enabled"]
            else "Locked" if feasibility.status == STATUS_LOCKED
            else "Enabled"
        )
        # Factorio 2.1 recipes may declare several categories. The first is the
        # primary category; the rest are additional crafting categories.
        categories = list(recipe.get("categories") or [])
        if recipe["category"] and recipe["category"] not in categories:
            categories.insert(0, recipe["category"])
        # The observed yield mechanics decide whether the outputs of this
        # recipe are a fixed amount. An uncertain yield is reported, never
        # hidden and never presented as a plain number.
        part_yields = yield_of_products(recipe["products"])
        ingredient_yields = [
            yield_of_part(part) for part in recipe["ingredients"]
        ]
        yield_uncertain = any(
            entry.is_uncertain for entry in part_yields + ingredient_yields
        )
        for entry in part_yields + ingredient_yields:
            for reason in entry.reasons:
                if reason not in unsupported_mechanics:
                    unsupported_mechanics.append(reason)
        recipes.append({
            "name": recipe["name"],
            "availability": availability,
            "category": recipe["category"],
            "categories": categories,
            "crafting_time": recipe["crafting_time"],
            "ingredients": ingredients,
            "products": products,
            "unlock_summary": unlock_summary,
            "yield_uncertain": yield_uncertain,
            "feasibility_status": feasibility.status,
            "feasibility_reasons": list(feasibility.reasons),
            "blocked_by": list(feasibility.blocked_by),
            "search": " ".join([
                recipe["name"], recipe["category"], *categories, ingredients,
                products, availability, unlock_summary,
                *(unlock["name"] for unlock in unlocks),
                *(reason for entry in part_yields + ingredient_yields
                  for reason in entry.reasons),
            ]).casefold(),
            "recipe": recipe,
        })

    research = capabilities.get("research", [])
    # The backend reports researched technology names, and reports the
    # technology that unlocks each recipe with its researched/enabled state.
    # The union of those observed unlock technologies is therefore the set of
    # technologies this profile actually exposes. A technology that unlocks no
    # observed recipe is not reported and is not invented here.
    technology_states = {}
    for recipe in capabilities.get("recipes", []):
        for unlock in recipe.get("unlock_technologies") or []:
            name = unlock.get("name")
            if not name:
                continue
            state = technology_states.setdefault(name, {
                "name": name,
                "researched": bool(unlock.get("researched")),
                "enabled": bool(unlock.get("enabled")),
            })
            # A technology is researched if any observed source says so.
            if unlock.get("researched"):
                state["researched"] = True
    unresearched_technologies = {
        name: state for name, state in technology_states.items()
        if not state["researched"]
    }
    enabled_content = capabilities.get("enabled_content", [])
    if len(enabled_content) > 12:
        enabled_content_label = (
            ", ".join(enabled_content[:12]) + f", ... (+{len(enabled_content) - 12})"
        )
    else:
        enabled_content_label = ", ".join(enabled_content) or "not reported"
    source_fingerprint = capabilities.get("source_fingerprint", "not reported")
    mechanics = intelligence.get("mechanics", {})
    dimensions = mechanics.get("dimension_counts", {})
    coverage_note = (
        "Mechanics evidence: "
        f"{mechanics.get('categories_with_evidence', 0)}/"
        f"{mechanics.get('total_categories', 0)} categories have evidence; "
        f"{dimensions.get('observed', 0)} observed, "
        f"{dimensions.get('verified', 0)} verified, "
        f"{dimensions.get('regression_passed', 0)} regression-passed"
    )
    ready_note = (
        "Catalog observed; planning is enabled only for independently qualified profiles."
        if intelligence.get("planner_ready")
        else "Planning disabled: " + intelligence.get("reason", "capability checks incomplete")
    )
    metadata = (
        f"{capabilities['game_version']}  |  Force: {capabilities['force']}  |  "
        f"Surface: {capabilities['surface']}  |  Tick: {capabilities['tick']}\n"
        f"{catalog_note}  |  {len(research)} researched technologies observed\n"
        f"Unresearched recipe-unlocking technologies observed: "
        f"{len(unresearched_technologies)}\n"
        f"Enabled content: {enabled_content_label}"
        f" (profile kind: {intelligence.get('content_kind', 'unknown')})\n"
        f"Source change fingerprint: {source_fingerprint} (not authentication)\n"
        f"{coverage_note}"
    )
    if unsupported_mechanics:
        metadata += (
            f"\nObserved output mechanics that are not exactly modelled "
            f"({len(unsupported_mechanics)}): "
            + "; ".join(unsupported_mechanics[:4])
            + ("; ..." if len(unsupported_mechanics) > 4 else "")
        )
    return {
        "status": ready_note,
        "metadata": metadata,
        "recipes": recipes,
        "research": research,
        "unresearched_technologies": unresearched_technologies,
        "unsupported_mechanics": sorted(unsupported_mechanics),
    }

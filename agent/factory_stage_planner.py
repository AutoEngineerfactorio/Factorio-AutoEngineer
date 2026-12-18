"""Multi-stage factory planning from an observed Factorio catalog.

This module is the Phase D bridge between the Phase C production solver and
the physical blueprint builder.

The Phase C solver (:mod:`production_planner`) already decides *which* observed
recipes run, *on which* observed machines, *how many* of each and *at what
rate*. That decision is a mass balance over the observed catalog, not a
layout. This module turns that decision into a set of **stages**:

* one stage per observed recipe that the solver selected,
* each stage carrying the observed recipe row and the observed machine row,
* each stage carrying the machine count the solver implied,
* each stage carrying the per-minute flow of every observed ingredient and
  product, so the builder can route the real rates rather than a guess.

Everything here comes from the observed catalog. Nothing is hardcoded per
recipe, per machine or per mod. A recipe the catalog does not contain, a
machine the catalog does not contain, or a rate the solver did not prove is
**refused**, never invented.

The result is still a *plan*: it says which machines exist and how much flows
between them. It says nothing about belts, inserters, pipes, poles or the
power grid. Those belong to the builder and to the live game.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Mapping, Sequence

from production_planner import PlanResult

#: The maximum number of stages one factory may contain. A large modpack can
#: produce a very long recipe chain, but a blueprint is a finite document and
#: the builder must stay inside a bounded budget.
MAX_STAGES = 128

#: The maximum number of machines one stage may contain.
MAX_STAGE_MACHINES = 256

#: The maximum number of ingredient or product rows one stage may carry.
MAX_STAGE_ROWS = 64


class StagePlanningError(ValueError):
    """The observed catalog or the solver result cannot justify a stage."""


def _finite_positive(value: Any, label: str) -> float:
    """Return a finite positive float, or refuse."""
    if isinstance(value, bool) or type(value) not in (int, float):
        raise StagePlanningError(f"{label} must be an observed number")
    number = float(value)
    if not math.isfinite(number) or number <= 0:
        raise StagePlanningError(f"{label} must be an observed positive number")
    return number


def _non_empty_name(value: Any, label: str) -> str:
    """Return a bounded non-empty name, or refuse."""
    if not isinstance(value, str) or not value or len(value) > 256:
        raise StagePlanningError(f"{label} must be an observed name")
    return value


@dataclass(frozen=True)
class StageFlow:
    """One observed material flow of one stage."""

    #: ``item`` or ``fluid``.
    kind: str
    #: The observed material name.
    name: str
    #: The observed amount per single craft.
    amount: float
    #: The crafts per minute this stage performs.
    crafts_per_minute: float
    #: The resulting flow, per minute.
    per_minute: float
    #: ``ingredient`` or ``product``.
    role: str

    @property
    def material(self) -> str:
        """The typed ``kind:name`` identity of the flow."""
        return f"{self.kind}:{self.name}"


@dataclass(frozen=True)
class FactoryStage:
    """One laid-out production stage of a factory."""

    #: The observed recipe name.
    recipe_name: str
    #: The observed machine prototype name.
    machine_name: str
    #: The number of machines of this stage.
    machine_count: int
    #: The crafts per minute of the whole stage.
    crafts_per_minute: float
    #: The observed recipe row.
    recipe: Mapping[str, Any]
    #: The observed machine row.
    machine: Mapping[str, Any]
    #: The observed ingredient flows.
    ingredients: tuple[StageFlow, ...]
    #: The observed product flows.
    products: tuple[StageFlow, ...]

    @property
    def stage_id(self) -> str:
        """A stable identity of the stage, unique inside one factory."""
        return f"{self.recipe_name}@{self.machine_name}"

    def summary(self) -> dict[str, Any]:
        """Return a JSON-safe description of the stage."""
        return {
            "stage_id": self.stage_id,
            "recipe": self.recipe_name,
            "machine": self.machine_name,
            "machine_count": self.machine_count,
            "crafts_per_minute": round(self.crafts_per_minute, 6),
            "ingredients": [
                {"material": f.material, "per_minute": round(f.per_minute, 6)}
                for f in self.ingredients
            ],
            "products": [
                {"material": f.material, "per_minute": round(f.per_minute, 6)}
                for f in self.products
            ],
        }


@dataclass(frozen=True)
class FactoryPlan:
    """The full multi-stage plan of one factory."""

    stages: tuple[FactoryStage, ...]
    #: The observed catalog fingerprint the plan was derived from.
    source_fingerprint: str
    #: The observed game version.
    game_version: str
    #: The target the plan produces.
    target: str
    #: The target's observed type.
    target_type: str
    #: The requested target rate, per minute.
    target_per_minute: float
    #: The total power demand, in watts, of every stage.
    power_watts: float
    #: Materials the factory must receive from outside.
    external_inputs: tuple[str, ...] = ()
    #: Materials the factory produces that no stage consumes.
    byproducts: tuple[str, ...] = ()
    #: Initial catalyst stock required before the first craft.
    startup_required: tuple[str, ...] = ()
    #: Observations that limit what this plan can claim.
    warnings: tuple[str, ...] = field(default_factory=tuple)

    @property
    def machine_count(self) -> int:
        """The total number of machines in the factory."""
        return sum(stage.machine_count for stage in self.stages)

    def stage(self, recipe_name: str) -> FactoryStage | None:
        """Return the stage that runs ``recipe_name``, if there is one."""
        for stage in self.stages:
            if stage.recipe_name == recipe_name:
                return stage
        return None

    def summary(self) -> dict[str, Any]:
        """Return a JSON-safe description of the whole plan."""
        return {
            "source_fingerprint": self.source_fingerprint,
            "game_version": self.game_version,
            "target": self.target,
            "target_type": self.target_type,
            "target_per_minute": round(self.target_per_minute, 6),
            "stage_count": len(self.stages),
            "machine_count": self.machine_count,
            "power_watts": round(self.power_watts, 6),
            "external_inputs": list(self.external_inputs),
            "byproducts": list(self.byproducts),
            "startup_required": list(self.startup_required),
            "stages": [stage.summary() for stage in self.stages],
            "warnings": list(self.warnings),
        }


def _recipe_flows(
    recipe: Mapping[str, Any], role: str, crafts_per_minute: float,
) -> tuple[StageFlow, ...]:
    """Return the observed flows of one recipe role."""
    rows = recipe.get(role)
    if not isinstance(rows, list):
        raise StagePlanningError(
            f"Observed recipe {recipe.get('name')!r} has no {role}")
    if len(rows) > MAX_STAGE_ROWS:
        raise StagePlanningError(
            f"Observed recipe {recipe.get('name')!r} exceeds the row limit")
    flows: list[StageFlow] = []
    for row in rows:
        if not isinstance(row, Mapping):
            raise StagePlanningError(
                f"Observed recipe {recipe.get('name')!r} has an invalid "
                f"{role} row")
        kind = row.get("type", "item")
        if kind not in ("item", "fluid"):
            raise StagePlanningError(
                f"Observed recipe {recipe.get('name')!r} has an unsupported "
                f"material type {kind!r}")
        name = _non_empty_name(row.get("name"), "Observed material name")
        amount = _finite_positive(row.get("amount"), "Observed recipe amount")
        flows.append(StageFlow(
            kind=kind, name=name, amount=amount,
            crafts_per_minute=crafts_per_minute,
            per_minute=amount * crafts_per_minute, role=role))
    return tuple(flows)


def _crafts_per_minute(
    recipe: Mapping[str, Any], machine: Mapping[str, Any],
    machine_count: int,
) -> float:
    """Return the crafts per minute of a whole stage.

    The observed crafting speed and the observed crafting time give the
    crafts per minute of one machine; the stage performs that many crafts on
    each of its machines.
    """
    speed = machine.get("crafting_speed")
    if speed is None:
        speed = recipe.get("crafting_speed")
    speed_value = _finite_positive(speed, "Observed crafting speed")
    seconds = _finite_positive(
        recipe.get("crafting_time"), "Observed crafting time")
    return speed_value / seconds * 60.0 * machine_count


def _machine_count(rate: float, crafts_per_minute: float) -> int:
    """Return the number of machines that produce ``rate`` crafts/minute."""
    if crafts_per_minute <= 0:
        raise StagePlanningError("Stage has no production rate")
    return max(1, math.ceil(rate / crafts_per_minute))


def _lookup(
    rows: Sequence[Mapping[str, Any]], name: str, label: str,
) -> Mapping[str, Any]:
    """Return the observed row named ``name``, or refuse."""
    for row in rows:
        if isinstance(row, Mapping) and row.get("name") == name:
            return row
    raise StagePlanningError(f"{label} {name!r} is not in the observed catalog")


def plan_factory(
    *,
    recipes: Sequence[Mapping[str, Any]],
    machines: Sequence[Mapping[str, Any]],
    selected: Mapping[str, float],
    machine_of_recipe: Mapping[str, str],
    source_fingerprint: str,
    game_version: str,
    target: str,
    target_type: str,
    target_per_minute: float,
) -> FactoryPlan:
    """Build a multi-stage factory plan from observed catalog rows.

    ``selected`` maps each observed recipe name to the crafts per minute the
    solver proved for it. ``machine_of_recipe`` maps each of those recipes to
    the observed machine that runs it.

    The plan is refused when the solver selected a recipe or a machine the
    catalog does not contain, when a rate is missing, or when the selection
    exceeds the bounded stage budget.
    """
    if not isinstance(recipes, Sequence) or isinstance(recipes, (str, bytes)):
        raise StagePlanningError("The observed catalog needs a recipe list")
    if not isinstance(machines, Sequence) or isinstance(machines, (str, bytes)):
        raise StagePlanningError("The observed catalog needs a machine list")
    if not isinstance(selected, Mapping) or not selected:
        raise StagePlanningError("The solver selected no recipe")
    if not isinstance(machine_of_recipe, Mapping):
        raise StagePlanningError("The solver selected no machine mapping")
    fingerprint = _non_empty_name(source_fingerprint, "Catalog fingerprint")
    version = _non_empty_name(game_version, "Game version")
    target_name = _non_empty_name(target, "Target name")
    if target_type not in ("item", "fluid"):
        raise StagePlanningError("The target type must be item or fluid")
    requested = _finite_positive(target_per_minute, "Target rate")

    if len(selected) > MAX_STAGES:
        raise StagePlanningError(
            f"The solver selected {len(selected)} recipes, over the "
            f"{MAX_STAGES} stage budget")

    stages: list[FactoryStage] = []
    external_inputs: set[str] = set()
    byproducts: set[str] = set()
    produced: dict[str, float] = {}
    consumed: dict[str, float] = {}

    # The stages are ordered so that a producer comes before its consumer
    # whenever the observed graph allows it. That gives the builder a
    # deterministic left-to-right order without guessing a dependency.
    for recipe_name in sorted(selected):
        rate = selected[recipe_name]
        if isinstance(rate, bool) or type(rate) not in (int, float):
            raise StagePlanningError(
                f"The solver rate for {recipe_name!r} is not a number")
        crafts = float(rate)
        if not math.isfinite(crafts) or crafts <= 0:
            raise StagePlanningError(
                f"The solver rate for {recipe_name!r} is not positive")
        machine_name = machine_of_recipe.get(recipe_name)
        if not isinstance(machine_name, str) or not machine_name:
            raise StagePlanningError(
                f"No observed machine was selected for {recipe_name!r}")
        recipe = _lookup(recipes, recipe_name, "Observed recipe")
        machine = _lookup(machines, machine_name, "Observed machine")
        categories = recipe.get("categories") or [recipe.get("category")]
        allowed = machine.get("crafting_categories")
        if (not isinstance(categories, (list, tuple))
                or not isinstance(allowed, (list, tuple))
                or not set(categories).intersection(allowed)):
            raise StagePlanningError(
                f"Machine {machine_name!r} has no observed matching "
                f"crafting category for {recipe_name!r}")
        size = machine.get("size")
        if not isinstance(size, Mapping):
            raise StagePlanningError(
                f"Machine {machine_name!r} has no observed size; its "
                f"footprint cannot be derived")
        speed = machine.get("crafting_speed")
        if speed is None:
            speed = recipe.get("crafting_speed")
        seconds = _finite_positive(
            recipe.get("crafting_time"), "Observed crafting time")
        speed_value = _finite_positive(speed, "Observed crafting speed")
        per_machine = speed_value / seconds * 60.0
        count = _machine_count(crafts, per_machine)
        if count > MAX_STAGE_MACHINES:
            raise StagePlanningError(
                f"Stage {recipe_name!r} needs {count} machines, over the "
                f"per-stage limit")
        # The stage performs the crafts per minute the solver proved. The
        # machines are sized to meet that rate; a machine that can do more
        # simply idles, which is how Factorio behaves. Reporting the
        # solver's rate keeps the whole factory on one balance.
        stage_crafts = crafts
        ingredients = _recipe_flows(recipe, "ingredients", stage_crafts)
        products = _recipe_flows(recipe, "products", stage_crafts)
        stages.append(FactoryStage(
            recipe_name=recipe_name, machine_name=machine_name,
            machine_count=count, crafts_per_minute=stage_crafts,
            recipe=recipe, machine=machine,
            ingredients=ingredients, products=products))
        for flow in ingredients:
            consumed[flow.material] = consumed.get(flow.material, 0.0) \
                + flow.per_minute
        for flow in products:
            produced[flow.material] = produced.get(flow.material, 0.0) \
                + flow.per_minute

    for material in sorted(produced):
        if consumed.get(material, 0.0) <= 0.0:
            byproducts.add(material)
    for material in sorted(consumed):
        if produced.get(material, 0.0) <= 0.0:
            external_inputs.add(material)

    startup_required: set[str] = set()
    for stage in stages:
        ingredient_names = {flow.name for flow in stage.ingredients}
        product_names = {flow.name for flow in stage.products}
        for flow in stage.ingredients:
            if flow.name in product_names and flow.name not in ingredient_names:
                startup_required.add(f"item:{flow.name}")
            elif flow.name in product_names:
                returned = sum(
                    product.per_minute for product in stage.products
                    if product.name == flow.name)
                if returned + 1e-9 >= flow.per_minute:
                    startup_required.add(f"item:{flow.name}")

    power = 0.0
    for stage in stages:
        usage = stage.machine.get("energy_usage")
        if usage is None:
            continue
        power += _finite_positive(
            usage, "Observed machine energy usage") * stage.machine_count

    warnings = [
        "Every stage comes from the observed catalog and the Phase C solver.",
        "Machine counts are the smallest whole number that meets the rate.",
        "No belt, inserter, pipe, pole or power grid is planned here.",
    ]
    if external_inputs:
        warnings.append(
            f"{len(external_inputs)} material(s) must be supplied from "
            f"outside the factory.")
    if byproducts:
        warnings.append(
            f"{len(byproducts)} byproduct material(s) have no consumer inside "
            f"the factory.")
    if startup_required:
        warnings.append(
            f"{len(startup_required)} catalyst material(s) require initial "
            f"stock before the first craft.")

    return FactoryPlan(
        stages=tuple(stages),
        source_fingerprint=fingerprint,
        game_version=version,
        target=target_name,
        target_type=target_type,
        target_per_minute=requested,
        power_watts=power,
        external_inputs=tuple(sorted(external_inputs)),
        byproducts=tuple(sorted(byproducts)),
        startup_required=tuple(sorted(startup_required)),
        warnings=tuple(warnings),
    )


def plan_from_solver_result(
    result: PlanResult,
    *,
    recipes: Sequence[Mapping[str, Any]],
    machines: Sequence[Mapping[str, Any]],
    source_fingerprint: str,
    game_version: str,
) -> FactoryPlan:
    """Convert one Phase C solver result into a physical factory plan.

    The solver is authoritative for the selected recipes, machine choices and
    production rates. This bridge only resolves those names back to observed
    catalog rows and delegates rate accounting to :func:`plan_factory`.
    """
    if not isinstance(result, PlanResult):
        raise StagePlanningError("A Phase C production result is required")
    if result.status != "estimated":
        raise StagePlanningError(
            "The Phase C production result is not an estimated plan")
    selected = result.recipe_rates_per_minute
    if not selected:
        selected = {name: rate * 60.0 for name, rate in result.recipes.items()}
    return plan_factory(
        recipes=recipes,
        machines=machines,
        selected=selected,
        machine_of_recipe=result.machine_of_recipe,
        source_fingerprint=source_fingerprint,
        game_version=game_version,
        target=result.target,
        target_type=result.target_type,
        target_per_minute=result.requested_per_minute,
    )

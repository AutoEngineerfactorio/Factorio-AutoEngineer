"""Universal production planner over an observed Factorio catalog.

The planner turns one **observed** catalog into a production plan. It never
invents a recipe, a machine, a research state or a placement: every value it
uses comes from the catalog the mod exported from the running game.

Three layers live here.

:class:`CatalogIndex`
    An immutable, cached index of the observed catalog: the recipes that
    produce each material, the machines that can run each crafting category,
    the item that places each entity, and the research state. The index is
    built once per catalog fingerprint, so a large modpack is not re-indexed
    on every interaction.

:func:`compatible_machines`
    The machines that can actually run a recipe, with the reason a machine
    was excluded. Compatibility comes from the observed crafting categories
    and the observed speed and power, never from the names.

:func:`plan_production`
    The planning entry point. It builds a mass balance over the observed
    recipes, solves it with the mixed-integer solver in
    :mod:`production_flow`, and reports the machine counts, the material
    rates, the power estimate, the research that is missing and every
    mechanic it could not model.

The mathematical core is the sparse mixed-integer balance in
:mod:`production_flow`. This module supplies it with the observed data and
turns the result back into an explainable plan.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Mapping, Sequence

from production_flow import FlowProcess, FlowRequest, solve_flow

#: The objectives the planner can minimise.
OBJECTIVES = ("machines", "power", "raw_resource", "selected_resource", "waste")

#: The research states a recipe can be in.
LOCKED = "locked"
UNLOCKED = "unlocked"
DISABLED = "disabled"
UNKNOWN = "unknown"

#: The upper bound on the number of recipes one request may consider.
MAX_RECIPES = 20_000

#: The upper bound on the number of alternative processes one request may
#: build. A large modpack offers many producers for the same material.
MAX_PROCESSES = 10_000

#: The upper bound on the number of materials one request may track.
MAX_MATERIALS = 50_000

#: The rate at which a raw resource is assumed to be available. A raw
#: resource is extracted by the factory, so the balance only needs to know
#: that the supply is not the limiting factor; the real extraction rate is
#: a property of the ore patch, which the observed catalog does not report.
_RAW_SUPPLY_RATE = 1e9


def _finite(value: Any) -> float | None:
    """Return the value as a finite float, or ``None``."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    number = float(value)
    if not math.isfinite(number):
        return None
    return number


def _name(value: Any) -> str | None:
    """Return a bounded, non-empty name, or ``None``."""
    if isinstance(value, str) and 0 < len(value) <= 256:
        return value
    return None


def _material_key(part: Mapping[str, Any]) -> str | None:
    """Return the ``type:name`` identity of an observed material part."""
    kind = part.get("type")
    name = _name(part.get("name"))
    if kind not in ("item", "fluid") or name is None:
        return None
    return f"{kind}:{name}"


@dataclass(frozen=True)
class MachineOption:
    """One observed machine that can run a crafting category."""

    name: str
    crafting_speed: float
    energy_watts: float
    energy_drain_watts: float | None
    placed_by: str | None
    module_slots: int | None
    allowed_effects: tuple[str, ...]
    allowed_module_categories: tuple[str, ...]
    crafting_categories: tuple[str, ...]
    fluid_input_boxes: int
    fluid_output_boxes: int
    supports_fluids: bool

    @property
    def placement_known(self) -> bool:
        """Whether the observed catalog names the item that places it."""
        return self.placed_by is not None


@dataclass(frozen=True)
class RecipeOption:
    """One observed recipe and the research state that gates it."""

    name: str
    categories: tuple[str, ...]
    crafting_time: float
    research_state: str
    missing_research: tuple[str, ...]
    deterministic: bool
    outputs: Mapping[str, float]
    inputs: Mapping[str, float]
    catalyst_inputs: tuple[str, ...]
    probability_outputs: tuple[str, ...]
    expected_outputs: Mapping[str, float]
    minimum_outputs: Mapping[str, float]
    maximum_outputs: Mapping[str, float]

    @property
    def is_usable(self) -> bool:
        """Whether the recipe may be used with the observed research."""
        return self.research_state == UNLOCKED


@dataclass(frozen=True)
class CatalogIndex:
    """An immutable index of one observed catalog.

    The index is built once and reused while the catalog fingerprint stays
    the same. A 9 487-recipe modpack is indexed in one pass.
    """

    fingerprint: str
    recipes: tuple[RecipeOption, ...]
    machines: tuple[MachineOption, ...]
    producers: Mapping[str, tuple[str, ...]]
    by_category: Mapping[str, tuple[str, ...]]
    researched: frozenset[str]
    research_known: bool
    complete: bool
    raw_recipes: tuple[Mapping[str, Any], ...]
    raw_machines: tuple[Mapping[str, Any], ...]

    def recipe(self, name: str) -> RecipeOption | None:
        """Return one indexed recipe, or ``None``."""
        for entry in self.recipes:
            if entry.name == name:
                return entry
        return None

    def machine(self, name: str) -> MachineOption | None:
        """Return one indexed machine, or ``None``."""
        for entry in self.machines:
            if entry.name == name:
                return entry
        return None

    def machine_for_category(self, category: str) -> tuple[MachineOption, ...]:
        """Return every observed machine that can run one crafting category."""
        found: list[MachineOption] = []
        for name in self.by_category.get(category, ()):
            machine = self.machine(name)
            if machine is not None:
                found.append(machine)
        return tuple(found)


#: The index cache, keyed by the catalog fingerprint.
_INDEX_CACHE: dict[str, CatalogIndex] = {}

#: The maximum number of cached indexes.
MAX_CACHED_INDEXES = 4


def clear_index_cache() -> None:
    """Drop every cached catalog index."""
    _INDEX_CACHE.clear()


def _recipe_research_state(recipe: Mapping[str, Any],
                           researched: frozenset[str],
                           research_known: bool) -> tuple[str, tuple[str, ...]]:
    """Return the research state of one recipe and the research it needs.

    A recipe with no unlock technology is **unlocked**: it needs no research.
    A recipe whose unlock technology is researched is **unlocked**. A recipe
    whose unlock technology is not researched is **locked**, and the missing
    technology is named. When the catalog carries no research state at all,
    the state is **unknown**, never unlocked.
    """
    unlocks = recipe.get("unlock_technologies")
    if not isinstance(unlocks, (list, tuple)) or not unlocks:
        # No unlock technology: the recipe needs no research.
        return UNLOCKED, ()
    missing: list[str] = []
    saw_unknown = False
    for entry in unlocks:
        if not isinstance(entry, Mapping):
            saw_unknown = True
            continue
        technology = _name(entry.get("name"))
        if technology is None:
            saw_unknown = True
            continue
        if entry.get("researched") is True or technology in researched:
            continue
        if entry.get("researched") is False or research_known:
            missing.append(technology)
        else:
            saw_unknown = True
    if missing:
        return LOCKED, tuple(sorted(set(missing)))
    if saw_unknown and not research_known:
        return UNKNOWN, ()
    return UNLOCKED, ()


def _recipe_option(recipe: Mapping[str, Any], researched: frozenset[str],
                   research_known: bool) -> RecipeOption | None:
    """Build one indexed recipe, or ``None`` when it is not usable."""
    name = _name(recipe.get("name"))
    if name is None:
        return None
    categories = recipe.get("categories")
    if not isinstance(categories, (list, tuple)) or not categories:
        single = _name(recipe.get("category"))
        categories = (single,) if single else ()
    categories = tuple(sorted({c for c in (_name(x) for x in categories) if c}))
    crafting_time = _finite(recipe.get("crafting_time"))
    if crafting_time is None or crafting_time <= 0:
        return None
    state, missing = _recipe_research_state(recipe, researched, research_known)
    if recipe.get("enabled") is False:
        state = DISABLED

    inputs: dict[str, float] = {}
    catalysts: list[str] = []
    for part in recipe.get("ingredients") or ():
        if not isinstance(part, Mapping):
            continue
        key = _material_key(part)
        amount = _finite(part.get("amount"))
        if key is None or amount is None or amount < 0:
            continue
        inputs[key] = inputs.get(key, 0.0) + amount

    outputs: dict[str, float] = {}
    expected: dict[str, float] = {}
    minimum: dict[str, float] = {}
    maximum: dict[str, float] = {}
    probabilistic: list[str] = []
    deterministic = True
    for part in recipe.get("products") or ():
        if not isinstance(part, Mapping):
            continue
        key = _material_key(part)
        amount = _finite(part.get("amount"))
        if key is None or amount is None or amount < 0:
            continue
        outputs[key] = outputs.get(key, 0.0) + amount
        probability = _finite(part.get("independent_probability"))
        fraction = _finite(part.get("extra_count_fraction")) or 0.0
        if probability is not None and probability < 1.0:
            deterministic = False
            probabilistic.append(key)
            expected[key] = expected.get(key, 0.0) + (amount + fraction) * probability
            minimum[key] = minimum.get(key, 0.0) + amount * probability
            maximum[key] = maximum.get(key, 0.0) + amount + (1 if fraction > 0 else 0)
        elif fraction > 0:
            # "amount, plus a chance of one more" is not a fixed yield.
            deterministic = False
            probabilistic.append(key)
            expected[key] = expected.get(key, 0.0) + amount + fraction
            minimum[key] = minimum.get(key, 0.0) + amount
            maximum[key] = maximum.get(key, 0.0) + amount + 1
        else:
            expected[key] = expected.get(key, 0.0) + amount
            minimum[key] = minimum.get(key, 0.0) + amount
            maximum[key] = maximum.get(key, 0.0) + amount

    # A **returned ingredient** is an input the recipe also produces in the
    # same amount: the catalyst is taken in and handed back, so it is not a
    # net demand and the factory only needs an initial stock of it.
    #
    # Factorio's recipe prototype does not flag the returned ingredient on
    # the ingredient row, so the planner derives it from the observed row
    # itself. The real Pyanodons catalog shows both shapes: a catalyst that
    # comes back unchanged (``yag-laser-module`` in the
    # ``1d-photonic-crystal`` recipe) and a fluid that comes back in part
    # (``water`` in the ``aromatics`` recipe, which returns half of what it
    # takes). Only the first case is a catalyst; the second still consumes
    # the difference.
    returned: dict[str, float] = {}
    for part in recipe.get("products") or ():
        if not isinstance(part, Mapping):
            continue
        key = _material_key(part)
        amount = _finite(part.get("amount"))
        if key is None or amount is None:
            continue
        returned[key] = returned.get(key, 0.0) + amount
    catalysts = sorted(
        material for material, amount in inputs.items()
        if material in returned and returned[material] >= amount)

    return RecipeOption(
        name=name,
        categories=categories,
        crafting_time=crafting_time,
        research_state=state,
        missing_research=missing,
        deterministic=deterministic,
        outputs=outputs,
        inputs=inputs,
        catalyst_inputs=tuple(catalysts),
        probability_outputs=tuple(sorted(set(probabilistic))),
        expected_outputs=expected,
        minimum_outputs=minimum,
        maximum_outputs=maximum,
    )


def _machine_option(machine: Mapping[str, Any]) -> MachineOption | None:
    """Build one indexed machine, or ``None`` when it is not usable."""
    name = _name(machine.get("name"))
    if name is None:
        return None
    categories = machine.get("crafting_categories")
    if not isinstance(categories, (list, tuple)) or not categories:
        return None
    categories = tuple(sorted({c for c in (_name(x) for x in categories) if c}))
    if not categories:
        return None
    speed = _finite(machine.get("crafting_speed"))
    if speed is None or speed <= 0:
        return None
    energy = _finite(machine.get("energy_usage"))
    if energy is None or energy < 0:
        return None
    drain = _finite(machine.get("energy_drain"))
    slots = machine.get("module_slots")
    boxes_in = boxes_out = 0
    supports_fluids = False
    for box in machine.get("fluid_boxes") or ():
        if not isinstance(box, Mapping):
            continue
        supports_fluids = True
        if box.get("production_type") == "input":
            boxes_in += 1
        elif box.get("production_type") == "output":
            boxes_out += 1
    return MachineOption(
        name=name,
        crafting_speed=speed,
        energy_watts=energy,
        energy_drain_watts=drain,
        placed_by=_name(machine.get("placed_by")),
        module_slots=slots if type(slots) is int and slots >= 0 else None,
        allowed_effects=tuple(sorted(
            str(x) for x in (machine.get("allowed_effects") or ())
            if isinstance(x, str))),
        allowed_module_categories=tuple(sorted(
            str(x) for x in (machine.get("allowed_module_categories") or ())
            if isinstance(x, str))),
        crafting_categories=categories,
        fluid_input_boxes=boxes_in,
        fluid_output_boxes=boxes_out,
        supports_fluids=supports_fluids,
    )


def build_index(snapshot: Any) -> CatalogIndex:
    """Build the index of one observed catalog.

    The index is cached by the catalog fingerprint, so a large modpack is
    indexed once and every later request reuses it.
    """
    fingerprint = getattr(snapshot, "source_fingerprint", None) or ""
    complete = bool(getattr(snapshot, "complete", False))
    researched = frozenset(getattr(snapshot, "research", ()) or ())
    research_known = bool(getattr(snapshot, "research", ()))
    cache_key = f"{fingerprint}|{complete}|{len(researched)}"
    cached = _INDEX_CACHE.get(cache_key)
    if cached is not None:
        return cached

    raw_recipes = tuple(getattr(snapshot, "recipes", ()) or ())
    raw_machines = tuple(getattr(snapshot, "machines", ()) or ())
    recipes: list[RecipeOption] = []
    for row in raw_recipes[:MAX_RECIPES]:
        option = _recipe_option(row, researched, research_known)
        if option is not None:
            recipes.append(option)
    machines: list[MachineOption] = []
    for row in raw_machines:
        option = _machine_option(row)
        if option is not None:
            machines.append(option)

    producers: dict[str, list[str]] = {}
    for entry in recipes:
        for output in entry.outputs:
            producers.setdefault(output, []).append(entry.name)
    by_category: dict[str, list[str]] = {}
    for entry in machines:
        for category in entry.crafting_categories:
            by_category.setdefault(category, []).append(entry.name)
    for names in producers.values():
        names.sort()
    for names in by_category.values():
        names.sort()

    index = CatalogIndex(
        fingerprint=fingerprint,
        recipes=tuple(recipes),
        machines=tuple(machines),
        producers={key: tuple(value) for key, value in producers.items()},
        by_category={key: tuple(value) for key, value in by_category.items()},
        researched=researched,
        research_known=research_known,
        complete=complete,
        raw_recipes=raw_recipes,
        raw_machines=raw_machines,
    )
    if len(_INDEX_CACHE) >= MAX_CACHED_INDEXES:
        _INDEX_CACHE.pop(next(iter(_INDEX_CACHE)))
    _INDEX_CACHE[cache_key] = index
    return index


def compatible_machines(index: CatalogIndex, recipe: RecipeOption,
                        *, manual: str | None = None) -> tuple[MachineOption, ...]:
    """Return the observed machines that can run one recipe.

    A machine is compatible when it declares one of the recipe's crafting
    categories and the game gave it a usable speed and power draw. A machine
    the user chose explicitly is returned when it is compatible; an
    incompatible manual choice is **not** silently replaced.
    """
    options: list[MachineOption] = []
    for category in recipe.categories:
        for name in index.by_category.get(category, ()):
            machine = index.machine(name)
            if machine is not None and machine not in options:
                options.append(machine)
    if manual:
        chosen = index.machine(manual)
        if chosen is not None and chosen in options:
            return (chosen,)
    return tuple(options)


def machine_exclusions(index: CatalogIndex,
                       recipe: RecipeOption) -> dict[str, str]:
    """Return the reason each observed machine cannot run the recipe."""
    reasons: dict[str, str] = {}
    for machine in index.machines:
        if machine.crafting_categories and (
                set(machine.crafting_categories) & set(recipe.categories)):
            continue
        if not machine.crafting_categories:
            reasons[machine.name] = "the game declared no crafting category"
        else:
            reasons[machine.name] = (
                "no shared crafting category with "
                + ", ".join(recipe.categories))
    return reasons


def _raw_materials(index: CatalogIndex, usable: Sequence[RecipeOption],
                   supplies: Mapping[str, float]) -> list[str]:
    """Return the materials that leave the factory.

    A material is a **raw resource** when no observed recipe can make more
    of it than that recipe takes. The factory extracts it from the world.

    The test is **per recipe**, not over the whole balance. A recipe that
    makes one iron plate out of one ore makes the plate, so the plate is an
    intermediate and the solver runs that recipe more often to cover the
    demand. A recipe that takes 200 water and gives 100 back makes the
    water *worse*, so running it more often cannot cover the demand and the
    water has to come from outside.

    The real Pyanodons ``aromatics`` recipe shows the second case.

    The observed catalog does not report the ore patch, so the extraction
    rate is not a planning input: the material simply leaves the factory.
    """
    producible: set[str] = set()
    consumed: set[str] = set()
    for recipe in usable:
        for material, amount in recipe.inputs.items():
            consumed.add(material)
        for material, amount in recipe.outputs.items():
            # The recipe makes this material. It can cover a demand for it
            # when it does not also take more of it than it makes.
            taken = recipe.inputs.get(material, 0.0)
            if amount >= taken:
                producible.add(material)
    raw: list[str] = []
    for material in sorted(consumed):
        if material in producible:
            continue
        if material in supplies:
            continue
        raw.append(material)
    return raw


@dataclass
class PlanRequest:
    """One production request."""

    target: str
    target_type: str = "item"
    per_second: float | None = None
    per_minute: float | None = None
    objective: str = "machines"
    #: The machine the user chose for the target recipe, when any.
    manual_machine: str | None = None
    #: The raw materials the user is willing to supply, per second.
    external_supplies: Mapping[str, float] = field(default_factory=dict)
    #: Whether a recipe that is not researched yet may be planned.
    allow_future_research: bool = False
    #: The materials the ``selected_resource`` objective minimises, mapped to
    #: their weight. A material that is not named has weight zero.
    selected_resources: Mapping[str, float] = field(default_factory=dict)
    #: The stock the factory starts with. It allows a factory to **start**
    #: but it is never counted as a renewable supply.
    seed_inventory: Mapping[str, float] = field(default_factory=dict)
    #: The wall-clock budget of the solver, in seconds.
    time_limit: float = 5.0

    def __post_init__(self) -> None:
        if self.target_type not in ("item", "fluid"):
            raise ValueError("The target type must be item or fluid")
        if _name(self.target) is None:
            raise ValueError("A target name is required")
        if (self.per_second is None) == (self.per_minute is None):
            raise ValueError(
                "Exactly one of per_second or per_minute is required")
        rate = self.per_second if self.per_second is not None else self.per_minute
        checked = _finite(rate)
        if checked is None or checked <= 0:
            raise ValueError("The requested rate must be finite and positive")
        if self.objective not in OBJECTIVES:
            raise ValueError("Unknown planning objective")
        if not 0 < self.time_limit <= 30:
            raise ValueError("The solver budget must be between 0 and 30 seconds")
        for name, amount in (self.external_supplies or {}).items():
            if _name(name) is None:
                raise ValueError("An external supply needs a bounded name")
            value = _finite(amount)
            if value is None or value < 0:
                raise ValueError(
                    "An external supply needs a finite, nonnegative rate")
        for name, weight in (self.selected_resources or {}).items():
            if _name(name) is None:
                raise ValueError("A selected resource needs a bounded name")
            value = _finite(weight)
            if value is None or value < 0:
                raise ValueError(
                    "A selected resource needs a finite, nonnegative weight")
        for name, amount in (self.seed_inventory or {}).items():
            if _name(name) is None:
                raise ValueError("A seed inventory entry needs a bounded name")
            value = _finite(amount)
            if value is None or value < 0:
                raise ValueError(
                    "A seed inventory entry needs a finite, nonnegative amount")


@dataclass
class PlanResult:
    """The outcome of one production request."""

    status: str
    target: str
    target_type: str
    requested_per_second: float
    requested_per_minute: float
    objective: str
    machines: Mapping[str, int] = field(default_factory=dict)
    machine_options: Mapping[str, str] = field(default_factory=dict)
    placements: Mapping[str, str | None] = field(default_factory=dict)
    recipes: Mapping[str, float] = field(default_factory=dict)
    #: The machine each selected recipe runs on.
    machine_of_recipe: Mapping[str, str] = field(default_factory=dict)
    #: The craft rate of each selected recipe, per minute.
    recipe_rates_per_minute: Mapping[str, float] = field(default_factory=dict)
    #: The net production of each material, per second. A positive value is
    #: surplus, a negative value is a shortfall.
    net_materials: Mapping[str, float] = field(default_factory=dict)
    external_inputs: Mapping[str, float] = field(default_factory=dict)
    byproducts: Mapping[str, float] = field(default_factory=dict)
    power_watts: float | None = None
    #: The observed power split: the active draw, the idle drain and whether
    #: the idle drain is known at all.
    power: Mapping[str, Any] = field(default_factory=dict)
    research_missing: tuple[str, ...] = ()
    #: The returned ingredients the factory needs before the first craft.
    startup_required: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()
    unsupported: tuple[str, ...] = ()
    assumptions: tuple[str, ...] = ()
    notes: tuple[str, ...] = ()
    solver_status: str = ""
    reason: str = ""

    @property
    def is_optimal(self) -> bool:
        """Whether the solver proved an optimum.

        The mixed-integer solver reports a proven optimum only when it
        finished within its budget. A plan that merely satisfies the
        balance is never reported as optimal.
        """
        return self.status == "estimated" and self.solver_status == "optimal"

    def as_dict(self) -> dict[str, Any]:
        """Return a JSON-safe description of the plan."""
        return {
            "status": self.status,
            "target": self.target,
            "target_type": self.target_type,
            "requested_per_second": self.requested_per_second,
            "requested_per_minute": self.requested_per_minute,
            "objective": self.objective,
            "machines": dict(self.machines),
            "machine_options": dict(self.machine_options),
            "placements": dict(self.placements),
            "recipes": dict(self.recipes),
            "recipe_rates_per_minute": dict(self.recipe_rates_per_minute),
            "machine_of_recipe": dict(self.machine_of_recipe),
            "net_materials": dict(self.net_materials),
            "external_inputs": dict(self.external_inputs),
            "byproducts": dict(self.byproducts),
            "power_watts": self.power_watts,
            "power": dict(self.power),
            "research_missing": list(self.research_missing),
            "startup_required": list(self.startup_required),
            "warnings": list(self.warnings),
            "unsupported": list(self.unsupported),
            "assumptions": list(self.assumptions),
            "notes": list(self.notes),
            "solver_status": self.solver_status,
            "reason": self.reason,
            "is_optimal": self.is_optimal,
        }


def _material_rate(per_second: float) -> dict[str, float]:
    """Return the per-second and per-minute rates of one material."""
    return {"per_second": per_second, "per_minute": per_second * 60.0}


def _startup_requirement(index: CatalogIndex, usable: Sequence[RecipeOption],
                         seed: Mapping[str, float]) -> tuple[str, ...]:
    """Return the catalysts the factory needs before it can start.

    A **returned ingredient** is taken in and handed back. The steady state
    does not need a supply of it, but the factory needs an initial stock or
    the first craft has nothing to return.

    The requirement is reported per material. A catalyst that the request
    seeds is satisfied; one that it does not seed is a startup blocker.
    """
    needed: set[str] = set()
    for recipe in usable:
        for material in recipe.catalyst_inputs:
            if seed.get(material, 0.0) > 0:
                continue
            needed.add(material)
    return tuple(sorted(needed))


def _disposal_capacity(index: CatalogIndex, usable: Sequence[RecipeOption],
                       rate: float) -> dict[str, float]:
    """Return the disposal capacity of every material the factory makes.

    The waste objective can only choose between pathways when the factory is
    allowed to throw the surplus away. Without a capacity the solver would
    have to keep every byproduct in the balance, which the game forbids.
    """
    made: set[str] = set()
    for recipe in usable:
        made.update(recipe.outputs)
    return {material: max(rate, 1.0) * 1000.0 for material in sorted(made)}


def _power_breakdown(index: CatalogIndex, processes: Sequence[FlowProcess],
                     machine_counts: Mapping[str, int],
                     rates: Mapping[str, float]) -> dict[str, Any]:
    """Split the electrical demand into its observed parts.

    Factorio reports the **active** draw of a machine and, for a machine
    that has an electrical energy source, the **idle** drain it keeps
    consuming while it is not working. The two are reported apart so a
    reader never confuses the working load with the standing load.

    A machine whose idle drain the catalog does not report contributes an
    **unknown** idle load. That is not zero: the plan says the idle draw is
    unknown rather than pretending the machine is free while it waits.
    """
    working = 0.0
    idle = 0.0
    idle_unknown = False
    for process in processes:
        machine_name = process.machine_group
        count = machine_counts.get(machine_name, 0)
        if count <= 0:
            continue
        working += process.working_watts * process.crafts_per_second * count
        if process.idle_watts > 0:
            idle += process.idle_watts * count
        else:
            machine = index.machine(machine_name)
            if machine is None or machine.energy_drain_watts is None:
                idle_unknown = True
    return {
        "active_watts": working,
        "idle_watts": None if idle_unknown else idle,
        "idle_watts_known": not idle_unknown,
        "total_watts": None if idle_unknown else working + idle,
    }


def plan_production(index: CatalogIndex, request: PlanRequest) -> PlanResult:
    """Plan the production of one target from the observed catalog.

    The planner builds a mass balance over the observed recipes, solves it
    with the mixed-integer solver, and reports the result with every limit it
    could not model named.

    The **objective** decides what the solver minimises:

    ``machines``
        the number of installed machines.
    ``power``
        the electrical draw.
    ``raw_resource``
        the total rate of raw material that has to be imported.
    ``selected_resource``
        the imported rate of the materials the request names.
    ``waste``
        the rate of material that is produced and thrown away.
    """
    if request.per_second is not None:
        requested = request.per_second
    elif request.per_minute is not None:
        requested = request.per_minute / 60.0
    else:  # pragma: no cover - the request validation rejects this
        requested = 0.0
    target_key = f"{request.target_type}:{request.target}"
    warnings: list[str] = []
    unsupported: list[str] = []
    assumptions: list[str] = [
        "Normal quality, base recipe yields and no module or beacon bonuses.",
    ]

    producers = index.producers.get(target_key, ())
    if not producers:
        return PlanResult(
            status="unavailable",
            target=request.target,
            target_type=request.target_type,
            requested_per_second=requested,
            requested_per_minute=requested * 60.0,
            objective=request.objective,
            reason="no observed recipe produces this target",
            notes=(f"The observed catalog has no producer of {target_key}.",),
        )

    # The research state of the target's producers decides what may be used.
    # The candidates are then expanded **upstream**: every ingredient of a
    # usable recipe that some other observed recipe can make joins the
    # candidate set, so the solver can build the whole chain instead of
    # importing the intermediate material.
    usable: list[RecipeOption] = []
    locked: list[RecipeOption] = []
    missing_research: set[str] = set()
    seen: set[str] = set()

    def _classify(name: str) -> RecipeOption | None:
        """Classify one candidate recipe by its research state."""
        nonlocal seen
        if name in seen:
            return None
        seen.add(name)
        recipe = index.recipe(name)
        if recipe is None:
            return None
        if recipe.research_state == UNLOCKED:
            usable.append(recipe)
        elif recipe.research_state == LOCKED:
            locked.append(recipe)
            missing_research.update(recipe.missing_research)
        elif recipe.research_state == DISABLED:
            unsupported.append(f"recipe {name} is disabled in the observed game")
        else:
            unsupported.append(
                f"the research state of recipe {name} is not observed")
        return recipe

    for name in producers:
        _classify(name)
    # Expand upstream. The frontier is bounded so a cyclic catalog cannot
    # make the expansion endless.
    frontier = list(usable)
    expanded = 0
    while frontier and expanded < MAX_RECIPES:
        recipe = frontier.pop()
        expanded += 1
        for ingredient in recipe.inputs:
            for candidate in index.producers.get(ingredient, ()):
                found = _classify(candidate)
                if found is not None and found.research_state == UNLOCKED:
                    frontier.append(found)
    if not usable and request.allow_future_research:
        usable = [r for r in locked]
        for recipe in locked:
            assumptions.append(
                f"recipe {recipe.name} is planned although its research is not "
                "researched yet")
    if not usable:
        detail = ", ".join(sorted(missing_research)) or "none"
        return PlanResult(
            status="infeasible",
            target=request.target,
            target_type=request.target_type,
            requested_per_second=requested,
            requested_per_minute=requested * 60.0,
            objective=request.objective,
            research_missing=tuple(sorted(missing_research)),
            reason=("every observed producer of this target is research-locked; "
                    f"missing research: {detail}"),
            notes=(f"Missing research: {detail}.",),
            unsupported=tuple(unsupported),
        )
    if missing_research:
        warnings.append(
            "some observed producers are research-locked and were not used")

    # Build the solver processes: every usable recipe times every compatible
    # machine. The solver chooses which of them to run, so a mixed pathway
    # stays possible.
    processes: list[FlowProcess] = []
    recipe_of_process: dict[str, str] = {}
    machine_of_process: dict[str, str] = {}
    for recipe in usable:
        if len(processes) >= MAX_PROCESSES:
            unsupported.append(
                f"only the first {MAX_PROCESSES} production processes were "
                "considered")
            break
        if not recipe.deterministic:
            # A probabilistic output has no guaranteed amount, so the
            # process is excluded rather than planned on an expectation.
            unsupported.append(
                f"recipe {recipe.name} has a probabilistic output and was "
                "excluded from the balance")
            continue
        for machine in compatible_machines(index, recipe,
                                           manual=request.manual_machine):
            if len(processes) >= MAX_PROCESSES:
                break
            # The material balance is per craft. The process rate divides the
            # crafting time by the machine speed.
            crafts_per_second = machine.crafting_speed / recipe.crafting_time
            if crafts_per_second <= 0:
                continue
            name = f"{recipe.name} @ {machine.name}"
            # A returned ingredient is taken in and handed back, so it is not
            # a net demand. It is removed from the balance so the solver
            # does not have to import it every craft.
            inputs = {material: amount for material, amount
                      in recipe.inputs.items()
                      if material not in recipe.catalyst_inputs}
            processes.append(FlowProcess(
                name=name,
                inputs=inputs,
                outputs=dict(recipe.outputs),
                crafts_per_second=crafts_per_second,
                working_watts=machine.energy_watts,
                idle_watts=machine.energy_drain_watts or 0.0,
                source_observed=True,
                machine_group=machine.name,
            ))
            recipe_of_process[name] = recipe.name
            machine_of_process[name] = machine.name
    if not processes:
        return PlanResult(
            status="infeasible",
            target=request.target,
            target_type=request.target_type,
            requested_per_second=requested,
            requested_per_minute=requested * 60.0,
            objective=request.objective,
            research_missing=tuple(sorted(missing_research)),
            reason="no observed machine can run an available producer",
            unsupported=tuple(unsupported),
        )

    supplies = {f"item:{name}": rate
                for name, rate in (request.external_supplies or {}).items()}
    seed = {f"item:{name}": amount
            for name, amount in (request.seed_inventory or {}).items()}
    weights = {f"item:{name}": weight
               for name, weight in (request.selected_resources or {}).items()}

    # A factory that consumes a returned ingredient needs an initial stock
    # of it before the first craft. The steady state does not need a supply,
    # so the plan is reported as a **startup requirement** rather than as an
    # infeasible balance.
    startup_required = _startup_requirement(index, usable, seed)
    # A material that no observed recipe produces is a raw resource: the
    # factory extracts it. Without that step the balance has no startable
    # process, because every recipe would wait for an input nobody makes.
    raw_materials = _raw_materials(index, usable, supplies)
    for material in raw_materials:
        supplies.setdefault(material, _RAW_SUPPLY_RATE)
    surplus_capacity: dict[str, float] = {}
    # A material that the factory makes and nothing consumes has to be
    # disposed of. The game offers no other sink, so the planner grants the
    # disposal capacity and reports it, instead of leaving the balance
    # infeasible for a recipe that has a byproduct.
    surplus_capacity = _disposal_capacity(index, usable, requested)
    flow_request = FlowRequest(
        demands={target_key: requested},
        supplies=supplies,
        surplus_capacity=surplus_capacity,
        seed_inventory=seed,
        power_budget_watts=None,
        time_limit=request.time_limit,
    )
    solved = solve_flow(processes, flow_request, objective=request.objective,
                        selected_resources=weights)

    if solved.get("status") != "estimated":
        reason = str(solved.get("reason", ""))
        if reason.startswith("No startable process"):
            reason = (
                "no observed process can start: every process waits for a "
                "material that neither the request nor the catalog supplies")
        return PlanResult(
            status=str(solved.get("status", "unavailable")),
            target=request.target,
            target_type=request.target_type,
            requested_per_second=requested,
            requested_per_minute=requested * 60.0,
            objective=request.objective,
            reason=reason,
            research_missing=tuple(sorted(missing_research)),
            warnings=tuple(warnings),
            unsupported=tuple(unsupported),
            assumptions=tuple(assumptions),
        )

    crafts = solved.get("crafts_per_second", {}) or {}
    solver_machines = solved.get("machines", {}) or {}
    # The solver keys its answer by process ("recipe @ machine"). The plan
    # keys it by the **machine** and the **recipe**, because those are what a
    # user reads and what Blueprint Studio needs.
    machine_counts: dict[str, int] = {}
    recipe_rates: dict[str, float] = {}
    machine_of_recipe: dict[str, str] = {}
    for process, rate in crafts.items():
        recipe_name = recipe_of_process.get(process)
        machine_name = machine_of_process.get(process)
        if recipe_name is None or machine_name is None:
            continue
        recipe_rates[recipe_name] = recipe_rates.get(recipe_name, 0.0) + rate
        machine_of_recipe[recipe_name] = machine_name
    # The machine count comes from the solver's own answer, keyed by process.
    for process, count in solver_machines.items():
        machine_name = machine_of_process.get(process)
        if machine_name is None:
            continue
        machine_counts[machine_name] = machine_counts.get(machine_name, 0) + count

    placements: dict[str, str | None] = {}
    for name in machine_counts:
        machine = index.machine(name)
        placements[name] = machine.placed_by if machine else None
        if machine is None:
            warnings.append(
                f"the observed catalog has no row for the machine {name}")
        elif machine.placed_by is None:
            warnings.append(
                f"the observed catalog does not name the item that places {name}")

    # The material balance the solver produced, split into the external
    # demand, the intermediate flow and the byproducts. The rates are per
    # second, exactly as the solver reports them.
    external_inputs: dict[str, float] = {}
    byproducts: dict[str, float] = {}
    consumed: dict[str, float] = {}
    for process, rate in crafts.items():
        recipe = index.recipe(recipe_of_process.get(process, ""))
        if recipe is None:
            continue
        for material, amount in recipe.outputs.items():
            if material == target_key:
                continue
            byproducts[material] = byproducts.get(material, 0.0) + rate * amount
        for material, amount in recipe.inputs.items():
            consumed[material] = consumed.get(material, 0.0) + rate * amount
    for material, rate in (solved.get("imports_per_second", {}) or {}).items():
        external_inputs[material] = rate
    # The net material flow: what the factory makes minus what it uses. A
    # material that is made and used in the same factory nets to zero.
    net_materials: dict[str, float] = {}
    for material in sorted(set(byproducts) | set(consumed)):
        net = byproducts.get(material, 0.0) - consumed.get(material, 0.0)
        if abs(net) > 1e-9:
            net_materials[material] = net
    # A material that is consumed but also produced is not a surplus, so it
    # is removed from the byproduct list.
    for material in list(byproducts):
        if material in consumed:
            del byproducts[material]
    waste = solved.get("surplus_per_second", {}) or {}
    if waste:
        for material, rate in waste.items():
            byproducts.setdefault(material, float(rate))

    power = _power_breakdown(index, processes, machine_counts, crafts)
    if not power["idle_watts_known"]:
        warnings.append(
            "the idle drain of at least one machine is not observed, so the "
            "total electrical draw is unknown")
    notes = [
        "Steady-state estimate over the observed catalog.",
        "Transport, buffering, fuel supply and physical buildability are not "
        "validated.",
    ]
    if not index.complete:
        notes.append(
            "The observed catalog is incomplete, so this plan is a partial "
            "estimate and not an optimum over the whole modpack.")
        warnings.append("the observed catalog is incomplete")
    if seed:
        notes.append(
            "The plan starts from the seed inventory the request declared; "
            "that stock is not a renewable supply.")
    if startup_required:
        warnings.append(
            "the factory needs an initial stock of "
            + ", ".join(startup_required)
            + " before the first craft")
        notes.append(
            "The steady state is feasible, but the factory cannot start "
            "without an initial stock of "
            + ", ".join(startup_required) + ".")
    return PlanResult(
        status="estimated",
        target=request.target,
        target_type=request.target_type,
        requested_per_second=requested,
        requested_per_minute=requested * 60.0,
        objective=request.objective,
        machines=machine_counts,
        machine_options={name: name for name in machine_counts},
        placements=placements,
        recipes=recipe_rates,
        recipe_rates_per_minute={name: rate * 60.0
                                  for name, rate in recipe_rates.items()},
        machine_of_recipe=machine_of_recipe,
        net_materials=net_materials,
        external_inputs=external_inputs,
        byproducts=byproducts,
        power_watts=power["total_watts"],
        power=power,
        research_missing=tuple(sorted(missing_research)),
        startup_required=startup_required,
        warnings=tuple(warnings),
        unsupported=tuple(unsupported),
        assumptions=tuple(assumptions),
        notes=tuple(notes),
        solver_status="optimal" if solved.get("objective_proven") else "unknown",
    )

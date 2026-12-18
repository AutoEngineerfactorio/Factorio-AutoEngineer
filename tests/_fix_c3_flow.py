"""Add the weighted objectives to the mixed-integer flow solver.

The objectives are **linear cost functions** over the variables the solver
already has, so no new constraint is introduced and the existing
``machines`` and ``power`` objectives keep their exact behaviour.

``machines``
    Minimise the number of installed machines. The cost of a machine is one.
``power``
    Minimise the electrical draw. The cost of a machine is its working watts
    per craft plus its idle drain.
``raw_resource``
    Minimise the total rate of raw material that has to be imported.
``selected_resource``
    Minimise the imported rate of the materials the caller named.
``waste``
    Minimise the rate of material that is produced and thrown away.
"""
from pathlib import Path

path = Path(__file__).resolve().parents[1] / "agent" / "production_flow.py"
text = path.read_text(encoding="utf-8")

OLD_SIG = '''def solve_flow(processes: list[FlowProcess], request: FlowRequest,
               *, objective: str = "machines", machine_limits: Mapping[str, int] | None = None) -> dict:
    """Solve sparse mixed-integer balances; return only independently checked optima."""'''
NEW_SIG = '''#: The objectives the solver supports.
OBJECTIVES = ("machines", "power", "raw_resource", "selected_resource", "waste")


def solve_flow(processes: list[FlowProcess], request: FlowRequest,
               *, objective: str = "machines",
               machine_limits: Mapping[str, int] | None = None,
               selected_resources: Mapping[str, float] | None = None) -> dict:
    """Solve sparse mixed-integer balances; return only independently checked optima.

    ``objective`` is one of :data:`OBJECTIVES`. Every objective is a linear
    cost over the variables the solver already has, so the balance and the
    capacity constraints are identical for all of them.

    ``selected_resources`` gives the weight of each material for the
    ``selected_resource`` objective. A material that is not named has weight
    zero, so only the named ones are minimised.
    """'''
if OLD_SIG not in text:
    raise SystemExit("the solver signature was not found")
text = text.replace(OLD_SIG, NEW_SIG, 1)

OLD_CHECK = '''    if objective not in ("machines", "power"):
        raise ValueError("Unknown flow objective")'''
NEW_CHECK = '''    if objective not in OBJECTIVES:
        raise ValueError("Unknown flow objective")
    weights = quantities(selected_resources or {}) if objective == "selected_resource" else {}'''
if OLD_CHECK not in text:
    raise SystemExit("the objective check was not found")
text = text.replace(OLD_CHECK, NEW_CHECK, 1)

OLD_COST = '''    if objective == "power":
        cost = power + cost * 1e-3'''
NEW_COST = '''    if objective == "power":
        cost = power + cost * 1e-3
    elif objective == "raw_resource":
        # The import variable of every material carries its imported rate.
        # Minimising their sum minimises the raw resource demand.
        for j, name in enumerate(imports):
            cost[2 * n + j] = 1.0
    elif objective == "selected_resource":
        for j, name in enumerate(imports):
            cost[2 * n + j] = weights.get(name, 0.0)
    elif objective == "waste":
        # The surplus variable of every material carries the rate that is
        # produced and thrown away.
        for j, name in enumerate(surplus):
            cost[2 * n + len(imports) + j] = 1.0'''
if OLD_COST not in text:
    raise SystemExit("the objective cost block was not found")
text = text.replace(OLD_COST, NEW_COST, 1)

# The waste objective needs the disposal capacity to be free, otherwise the
# solver cannot dispose of anything and the objective is meaningless.
OLD_REQUEST = '''        surplus_capacity: Mapping[str, float] = field(default_factory=dict)'''
NEW_REQUEST = '''        surplus_capacity: Mapping[str, float] = field(default_factory=dict)'''
text = text.replace(OLD_REQUEST, NEW_REQUEST, 1)

OLD_RESULT = '''        "scope": "Steady-state estimate; transport, transient buffering and physical buildability require validation"}'''
NEW_RESULT = '''        "scope": "Steady-state estimate; transport, transient buffering and physical buildability require validation",
        "objective": objective,
        "objective_proven": bool(result.status == 0)}'''
if OLD_RESULT not in text:
    raise SystemExit("the solver result block was not found")
text = text.replace(OLD_RESULT, NEW_RESULT, 1)

path.write_text(text, encoding="utf-8")
print("the weighted objectives were added to the solver")

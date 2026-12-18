"""Reorder the seed definition before the startup check."""
from pathlib import Path

path = Path(__file__).resolve().parents[1] / "agent" / "production_planner.py"
text = path.read_text(encoding="utf-8")

OLD = '''    # A factory that consumes a returned ingredient needs an initial stock
    # of it before the first craft. The steady state does not need a supply,
    # so the plan is reported as a **startup requirement** rather than as an
    # infeasible balance.
    startup_required = _startup_requirement(index, usable, seed)

    supplies = {f"item:{name}": rate
                for name, rate in (request.external_supplies or {}).items()}
    seed = {f"item:{name}": amount
            for name, amount in (request.seed_inventory or {}).items()}
    weights = {f"item:{name}": weight
               for name, weight in (request.selected_resources or {}).items()}'''

NEW = '''    supplies = {f"item:{name}": rate
                for name, rate in (request.external_supplies or {}).items()}
    seed = {f"item:{name}": amount
            for name, amount in (request.seed_inventory or {}).items()}
    weights = {f"item:{name}": weight
               for name, weight in (request.selected_resources or {}).items()}

    # A factory that consumes a returned ingredient needs an initial stock
    # of it before the first craft. The steady state does not need a supply,
    # so the plan is reported as a **startup requirement** rather than as an
    # infeasible balance.
    startup_required = _startup_requirement(index, usable, seed)'''

if OLD not in text:
    raise SystemExit("the seed block was not found")
text = text.replace(OLD, NEW, 1)

# The result carries the startup requirement.
OLD_FIELDS = '''    research_missing: tuple[str, ...] = ()'''
NEW_FIELDS = '''    research_missing: tuple[str, ...] = ()
    #: The returned ingredients the factory needs before the first craft.
    startup_required: tuple[str, ...] = ()'''
if OLD_FIELDS not in text:
    raise SystemExit("the result fields were not found")
text = text.replace(OLD_FIELDS, NEW_FIELDS, 1)

OLD_DICT = '''            "research_missing": list(self.research_missing),'''
NEW_DICT = '''            "research_missing": list(self.research_missing),
            "startup_required": list(self.startup_required),'''
if OLD_DICT not in text:
    raise SystemExit("the result dictionary was not found")
text = text.replace(OLD_DICT, NEW_DICT, 1)

OLD_RESULT = '''        research_missing=tuple(sorted(missing_research)),
        warnings=tuple(warnings),
        unsupported=tuple(unsupported),
        assumptions=tuple(assumptions),
        notes=tuple(notes),
        solver_status="optimal" if solved.get("objective_proven") else "unknown",'''
NEW_RESULT = '''        research_missing=tuple(sorted(missing_research)),
        startup_required=startup_required,
        warnings=tuple(warnings),
        unsupported=tuple(unsupported),
        assumptions=tuple(assumptions),
        notes=tuple(notes),
        solver_status="optimal" if solved.get("objective_proven") else "unknown",'''
if OLD_RESULT not in text:
    raise SystemExit("the plan result was not found")
text = text.replace(OLD_RESULT, NEW_RESULT, 1)

# A factory that cannot start is reported, not silently planned.
OLD_NOTES = '''    if seed:
        notes.append(
            "The plan starts from the seed inventory the request declared; "
            "that stock is not a renewable supply.")'''
NEW_NOTES = '''    if seed:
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
            + ", ".join(startup_required) + ".")'''
if OLD_NOTES not in text:
    raise SystemExit("the notes block was not found")
text = text.replace(OLD_NOTES, NEW_NOTES, 1)

path.write_text(text, encoding="utf-8")
print("the startup requirement is reported")

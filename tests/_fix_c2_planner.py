"""Report explicit rate units and net the byproducts."""
from pathlib import Path

path = Path(__file__).resolve().parents[1] / "agent" / "production_planner.py"
text = path.read_text(encoding="utf-8")

# The result carries the rates in both units.
OLD_FIELDS = '''    recipes: Mapping[str, float] = field(default_factory=dict)
    #: The machine each selected recipe runs on.
    machine_of_recipe: Mapping[str, str] = field(default_factory=dict)'''
NEW_FIELDS = '''    recipes: Mapping[str, float] = field(default_factory=dict)
    #: The machine each selected recipe runs on.
    machine_of_recipe: Mapping[str, str] = field(default_factory=dict)
    #: The craft rate of each selected recipe, per minute.
    recipe_rates_per_minute: Mapping[str, float] = field(default_factory=dict)
    #: The net production of each material, per second. A positive value is
    #: surplus, a negative value is a shortfall.
    net_materials: Mapping[str, float] = field(default_factory=dict)'''
if OLD_FIELDS not in text:
    raise SystemExit("the result fields were not found")
text = text.replace(OLD_FIELDS, NEW_FIELDS, 1)

OLD_DICT = '''            "recipes": dict(self.recipes),
            "machine_of_recipe": dict(self.machine_of_recipe),'''
NEW_DICT = '''            "recipes": dict(self.recipes),
            "recipe_rates_per_minute": dict(self.recipe_rates_per_minute),
            "machine_of_recipe": dict(self.machine_of_recipe),
            "net_materials": dict(self.net_materials),'''
if OLD_DICT not in text:
    raise SystemExit("the result dictionary was not found")
text = text.replace(OLD_DICT, NEW_DICT, 1)

# The byproduct and net computation.
OLD_BYP = '''    external_inputs: dict[str, float] = {}
    byproducts: dict[str, float] = {}
    for process, rate in crafts.items():
        recipe = index.recipe(recipe_of_process.get(process, ""))
        if recipe is None:
            continue
        for material, amount in recipe.outputs.items():
            if material == target_key:
                continue
            byproducts[material] = byproducts.get(material, 0.0) + rate * amount
    for material, rate in (solved.get("imports_per_second", {}) or {}).items():
        external_inputs[material] = rate
'''
NEW_BYP = '''    external_inputs: dict[str, float] = {}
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
'''
if OLD_BYP not in text:
    raise SystemExit("the byproduct block was not found")
text = text.replace(OLD_BYP, NEW_BYP, 1)

OLD_RESULT = '''        recipes=recipe_rates,
        machine_of_recipe=machine_of_recipe,'''
NEW_RESULT = '''        recipes=recipe_rates,
        recipe_rates_per_minute={name: rate * 60.0
                                  for name, rate in recipe_rates.items()},
        machine_of_recipe=machine_of_recipe,
        net_materials=net_materials,'''
if OLD_RESULT not in text:
    raise SystemExit("the plan result block was not found")
text = text.replace(OLD_RESULT, NEW_RESULT, 1)

path.write_text(text, encoding="utf-8")
print("the plan now reports both rate units and net materials")

"""Save every recipe of the running save to recipes.json and recipes.csv.

Load a save with the AutoEngineer mod, then run this from the project folder.
"""
import csv
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "agent"))

from blueprint_rows import load_catalog  # noqa: E402


def parts(rows):
    """Write ingredients or products as '2 iron-plate; 1 gear'."""
    text = []
    for part in rows or []:
        amount = part.get("amount", f"{part.get('amount_min')}-{part.get('amount_max')}")
        chance = part.get("probability", 1)
        text.append(f"{amount} {part['name']}" + (f" ({chance:.3g} chance)" if chance != 1 else ""))
    return "; ".join(text)


def main():
    base = Path(os.environ["APPDATA"]) / "Factorio/script-output/autoengineer/catalog"
    current = json.loads((base / "current.json").read_text("utf-8"))
    folder = base / current["save_id"] / f"g{current['generation']}"
    if not (folder / "complete.json").is_file():
        raise SystemExit("The game is still writing its recipe list; try again in a minute.")
    catalog = load_catalog(folder)
    recipes = sorted(catalog["recipes"], key=lambda row: row["name"])
    document = {"game_version": catalog.get("game_version"),
                "mods": current["mod_signature"].split(";"), "recipes": recipes}
    (HERE / "recipes.json").write_text(json.dumps(document, indent=1), "utf-8")
    with open(HERE / "recipes.csv", "w", newline="", encoding="utf-8-sig") as file:
        writer = csv.writer(file)
        writer.writerow(["recipe", "category", "seconds", "ingredients", "products",
                         "hidden", "unlocked_in_save"])
        for row in recipes:
            writer.writerow([row["name"], row.get("category"), row.get("crafting_time"),
                             parts(row.get("ingredients")), parts(row.get("products")),
                             row.get("hidden", False), row.get("enabled")])
    print(f"Saved {len(recipes)} recipes to {HERE}")


if __name__ == "__main__":
    main()

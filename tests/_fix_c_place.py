"""Add the item-to-entity placement mapping to the machine observation."""
from pathlib import Path

path = Path(__file__).resolve().parents[1] / "factorio-mod" / \
    "autoengineer-input_2.1.23" / "observation_capabilities.lua"
raw = path.read_bytes()
newline = "\r\n" if b"\r\n" in raw else "\n"
text = raw.decode("utf-8").replace("\r\n", "\n")

OLD_NAMES = (
    "                local machine_names = {}\n"
    "                for name in pairs(entity_prototypes) do"
)

NEW_NAMES = "\n".join([
    "                -- The item that places an entity is the authoritative",
    "                -- item-to-entity mapping. Factorio 2.1.23 declares",
    "                -- LuaItemPrototype.place_result as a LuaEntityPrototype,",
    "                -- so the index is read from the item prototypes and never",
    "                -- guessed from the names. A modded machine whose item",
    "                -- name differs from its entity name is therefore mapped",
    "                -- correctly, and a machine with no observed item keeps an",
    "                -- unknown placement instead of an invented one.",
    "                local placed_by = {}",
    "                local item_prototypes = prototypes and prototypes.item or {}",
    "                for item_name in pairs(item_prototypes) do",
    "                    local placed = member(item_prototypes[item_name],",
    "                        \"place_result\")",
    "                    if placed then",
    "                        local entity_name = member(placed, \"name\")",
    "                        if type(entity_name) == \"string\" and #entity_name >= 1",
    "                            and #entity_name <= 128 then",
    "                            if placed_by[entity_name] == nil then",
    "                                placed_by[entity_name] = item_name",
    "                            end",
    "                        end",
    "                    end",
    "                end",
    "                local machine_names = {}",
    "                for name in pairs(entity_prototypes) do",
])

OLD_ROW = (
    "                    if categories then\n"
    "                        local row = {name=name,\n"
    "                            crafting_categories=categories}"
)

NEW_ROW = "\n".join([
    "                    if categories then",
    "                        local row = {name=name,",
    "                            crafting_categories=categories}",
    "                        -- The crafting item that places this machine, when",
    "                        -- the game declares one. The planner uses it to",
    "                        -- place the machine and to report an unknown",
    "                        -- placement honestly.",
    "                        local placing_item = placed_by[name]",
    "                        if type(placing_item) == \"string\" and #placing_item >= 1",
    "                            and #placing_item <= 128 then",
    "                            row.placed_by = placing_item",
    "                        end",
])

for old, new, label in ((OLD_NAMES, NEW_NAMES, "machine names"),
                        (OLD_ROW, NEW_ROW, "machine row")):
    if old not in text:
        raise SystemExit("anchor not found: %s" % label)
    text = text.replace(old, new, 1)

out = text.replace("\n", newline) if newline == "\r\n" else text
path.write_bytes(out.encode("utf-8"))
print("the placement mapping was added to the machine observation")

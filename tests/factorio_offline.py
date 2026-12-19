"""Run Factorio's own data scripts without the game.

The installed game ships its data stage as plain Lua, plus a machine readable
description of the runtime API.  This module executes the former in a Lua 5.2
runtime, which yields the same ``data.raw`` the game builds from its prototypes.
"""
import json
import os
from pathlib import Path
from typing import Any

from lupa import lua52

ROOT = Path(__file__).resolve().parents[1]
GAME_ROOTS = (
    os.environ.get("FACTORIO_PATH", ""),
    r"D:\AI\Factorio-Isolated-2.1.25\Factorio_2.1.25",
    r"C:\Program Files (x86)\Steam\steamapps\common\Factorio",
    r"C:\Program Files\Factorio",
)
#: Load order of the Space Age mod set: every mod follows its dependencies.
GAME_MODS = ("base", "elevated-rails", "recycler", "quality", "space-age")


def game_root():
    """Return a Factorio 2.1 installation, or ``None`` when there is none."""
    for candidate in filter(None, GAME_ROOTS):
        root = Path(candidate)
        info = root / "data/base/info.json"
        if info.is_file() and json.loads(info.read_text("utf-8"))["version"].startswith("2.1."):
            return root
    return None


def runtime_api(root):
    """Return the runtime API description shipped with the game."""
    return json.loads((root / "doc-html/runtime-api.json").read_text("utf-8"))


def defines_tree(api):
    """Turn the API description of ``defines`` into nested dictionaries."""
    def build(node):
        tree = {value["name"]: value.get("order", index)
                for index, value in enumerate(node.get("values", []))}
        for child in node.get("subkeys", []):
            tree[child["name"]] = build(child)
        return tree
    return {node["name"]: build(node) for node in api["defines"]}


def lua_value(lua, value):
    """Convert nested Python containers to Lua tables."""
    if isinstance(value, dict):
        return lua.table_from({key: lua_value(lua, item) for key, item in value.items()})
    if isinstance(value, (list, tuple)):
        return lua.table_from([lua_value(lua, item) for item in value])
    return value


BOOTSTRAP = r"""
local read_file, mod_roots, lualib = ...
local loaded, stack = {}, {}

local function resolve(name)
    name = name:gsub("%.lua$", "")
    local mod, rest = name:match("^__([%w_%-]+)__[%./](.+)$")
    local bases = {}
    if mod then
        bases[1] = mod_roots[mod]; name = rest
    else
        -- relative to the requiring file, then its mod root, then core
        local current = stack[#stack]
        if current then
            bases[#bases+1] = current.dir
            bases[#bases+1] = current.root
        end
        bases[#bases+1] = lualib
        bases[#bases+1] = mod_roots.core
    end
    if not name:find("/") then name = name:gsub("%.", "/") end
    for _, base in ipairs(bases) do
        local path = base .. "/" .. name .. ".lua"
        local source = read_file(path)
        if source then return path, source, mod and mod_roots[mod] end
    end
end

local function run(path, source, root)
    local parent = stack[#stack]
    stack[#stack+1] = {dir = path:match("^(.*)/"), root = root or (parent and parent.root)}
    local chunk = assert(load(source, "@" .. path))
    local result = chunk()
    stack[#stack] = nil
    return result
end

function require(name)
    local path, source, root = resolve(name)
    if not path then
        if package.loaded[name] then return package.loaded[name] end
        error("module not found: " .. name)
    end
    if loaded[path] == nil then
        local result = run(path, source, root)
        if result == nil then result = true end
        loaded[path] = result
    end
    return loaded[path]
end

function run_stage(mod, file)
    local path = mod_roots[mod] .. "/" .. file
    local source = read_file(path)
    if not source then return false end
    loaded = {}
    run(path, source, mod_roots[mod])
    return true
end

function table_size(t) local n = 0 for _ in pairs(t) do n = n + 1 end return n end
function log() end
serpent = {block = function() return "?" end, line = function() return "?" end}
"""


def load_prototypes(root, extra_mods=None):
    """Execute the data stage and return ``(lua, data_raw)``.

    ``extra_mods`` maps a mod name to its folder; they load after the game.
    """
    lua: Any = lua52.LuaRuntime(unpack_returned_tuples=True)
    game = root / "data"
    mods = {name: game / name for name in ("core",) + GAME_MODS}
    mods.update(extra_mods or {})

    def read_file(path):
        path = Path(path)
        return path.read_text("utf-8-sig") if path.is_file() else None

    lua.execute(
        BOOTSTRAP,
        read_file,
        lua_value(lua, {name: path.as_posix() for name, path in mods.items()}),
        (game / "core/lualib").as_posix(),
    )
    api = runtime_api(root)
    versions = {name: api["application_version"] for name in mods}
    globals_ = lua.globals()
    globals_.defines = lua_value(lua, defines_tree(api))
    globals_.mods = lua_value(lua, versions)
    globals_.settings = lua_value(lua, {"startup": {}})
    globals_.feature_flags = lua_value(lua, dict.fromkeys(
        ("quality", "space_travel", "spoiling", "freezing", "rail_bridges",
         "segmented_units", "expansion_shaders"), True))
    lua.execute('require("dataloader"); util = require("util")')
    for stage in ("data.lua", "data-updates.lua", "data-final-fixes.lua"):
        for mod in mods:
            lua.globals().run_stage(mod, stage)
    return lua, lua.globals().data.raw


class Game:
    """The observation mod running on real prototypes, with no game process."""

    def __init__(self, root, mod, extra_mods=None):
        mods = {"autoengineer-input": mod}
        mods.update(extra_mods or {})
        self.lua, self.raw = load_prototypes(root, mods)
        api = runtime_api(root)
        classes = {entry["name"]: entry for entry in api["classes"]}

        def members(name):
            entry = classes[name]
            names = {item["name"] for kind in ("attributes", "methods") for item in entry[kind]}
            return names | members(entry["parent"]) if entry.get("parent") else names

        globals_ = self.lua.globals()
        self.lua.execute(
            (ROOT / "tests/factorio_offline_runtime.lua").read_text("utf-8"),
            lua_value(self.lua, {name: dict.fromkeys(members(name), True) for name in classes}),
        )
        versions = {name: api["application_version"] for name in GAME_MODS}
        versions["autoengineer-input"] = json.loads((mod / "info.json").read_text("utf-8"))["version"]
        globals_.build_game(self.raw, lua_value(self.lua, versions))
        self.messages = []
        globals_.helpers = self.lua.table_from({
            "table_to_json": lambda table: json.dumps(to_python(table)),
            "write_file": lambda *args: None,
        })
        globals_.rcon = self.lua.table_from({"print": self.messages.append})
        globals_.run_stage("autoengineer-input", "control.lua")

    def observe(self, parameter):
        self.messages.clear()
        command = self.lua.globals().registered_commands["autoengineer-observe"]
        command(self.lua.table_from({"parameter": parameter}))
        assert len(self.messages) == 1, parameter
        return json.loads(self.messages[0])

    def first_page(self):
        """Start a catalog read and tick the game until page 1 is ready."""
        first = self.observe("capabilities page=1 page_size=32")
        for _ in range(100):
            if first["status"] == "ok":
                break
            self.lua.globals().advance(10)
            first = self.observe("capabilities page=1 page_size=32")
        assert first["status"] == "ok", first
        return first

    def pages(self):
        first = self.first_page()
        return [first] + [self.observe(f"capabilities page={page} page_size=32")
                          for page in range(2, first["catalog_status"]["total_pages"] + 1)]


def to_python(value):
    """Convert a Lua value the way the game's JSON helper would."""
    if not hasattr(value, "items"):
        return value
    keys = list(value.keys())
    if keys and all(isinstance(key, int) for key in keys) and sorted(keys) == list(range(1, len(keys) + 1)):
        return [to_python(value[key]) for key in range(1, len(keys) + 1)]
    return {str(key): to_python(item) for key, item in value.items()}

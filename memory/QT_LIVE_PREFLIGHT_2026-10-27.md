# Live acceptance preflight - 2026-10-27

**Status: the read-only preflight is COMPLETE. No Factorio process was
running, none was started, no save was read or written, no gameplay
command was issued, no credential value was printed, nothing was
committed and nothing was pushed. The live test itself has NOT been run:
it needs the human's explicit authorization.**

## Which profile is under test

Two active Factorio **2.1.23** profiles exist. Both were inspected. Both
are ready for the live test; neither was launched.

| profile | executable | mod directory | mod list |
| --- | --- | --- | --- |
| **Vanilla / Space Age** (the GUI profile) | `D:\AI\Factorio-Isolated-2.1.23\Factorio_2.1.22\bin\x64\factorio.exe` | `D:\AI\Factorio-Isolated-2.1.23\Factorio_2.1.22\mods` | base, elevated-rails, quality, recycler, **space-age**, **autoengineer-input** - all enabled |
| **Pyanodons** (the large-modpack profile) | the same executable | `D:\AI\Factorio-AutoEngineer-Source\.local\mod-test-mods\2.1.23` | base + the full Pyanodons set + **autoengineer-input** - enabled; space-age **disabled** |

The **executable** is Factorio **2.1.23.87750**, verified from the Windows
file version (`FileVersion=2.1.23.87750`, `ProductVersion=2.1.23`). The
inner directory name `Factorio_2.1.22` is stale, not the game version.
The archived 2.1.22 installation was **not** used.

## The mod is installed and identical to the source

Every observation file was compared by SHA-256 against
`factorio-mod/autoengineer-input_2.1.23`.

| file | source | GUI profile | Pyanodons profile |
| --- | --- | --- | --- |
| `control.lua` | `0C3D4E04...26A3D0D` | **MATCH** | **MATCH** |
| `info.json` | `90D7A37A...7185FD3` | **MATCH** | **MATCH** |
| `observation.lua` | - | **MATCH** | - |
| `observation_telemetry.lua` | - | **MATCH** | - |
| `observation_parse.lua` | - | **MATCH** | - |

The GUI profile's installed folder holds **all eleven** observation
modules: `observation.lua`, `observation_capabilities.lua`,
`observation_catalog.lua`, `observation_inventory.lua`,
`observation_map.lua`, `observation_overlay.lua`,
`observation_overlay_entities.lua`, `observation_parse.lua`,
`observation_telemetry.lua`, `observation_terrain.lua`.

## The patched backend is deployed

The backend is an **MCP server** launched over stdio, not an in-game DLL,
so it is not installed into the Factorio profile.

| item | value |
| --- | --- |
| patched backend directory | `.local\live-pillow-2.1.23\backend-patched-2.1.23` |
| `FactorioMCP.dll` | 751,616 bytes, sha256 `EFD93D34...671B6FF8` |
| the combined source patch | `backend-safety\backend-safety.patch`, 169,263 bytes, sha256 `EDD29E24...EFFCE4B` |
| the upstream checkout | `D:\AI\Factorio-AutoEngineer\FactorioMCP`, **clean** on `master` (`## master...origin/master`) |

The deployed binary was searched for the tool names the dashboard needs:

| symbol | present in the deployed DLL |
| --- | --- |
| `autoengineer_view` | **yes** |
| `autoengineer_telemetry` | **yes** |
| `autoengineer_status` | **yes** |
| `ModObservation` | **yes** |
| `ViewComposer` | **yes** |

## Authentication state

Only the **presence** of the token was checked. No value was printed,
logged or written.

| profile | `player-data.json` | token present |
| --- | --- | --- |
| Vanilla / Space Age | `D:\AI\Factorio-Isolated-2.1.23\Factorio_2.1.22\player-data.json` | **yes** |
| Pyanodons client | `.local\live-pillow-2.1.23\client-profile\data\player-data.json` | **yes** |

The Pyanodons client profile keeps its authentication under
`client-profile\data\`, which is where the game writes it. The profile
itself was **not** cleared, replaced or duplicated.

## No process was running

`tasklist` reported **no** `factorio.exe` and **no** `factorio-debug.exe`
before and after the inspection. Nothing was started.

## What the live test must prove

The offline evidence covers the whole path **except** the last hop. What
is still unproven is:

1. that a **real** Factorio 2.1.23 observation reaches the Qt charts;
2. that the observation is **bounded** in the real game, so the game's
   UPS does not move;
3. that the dashboard's own CPU and memory cost does not slow the game;
4. that the chart shows the **observed** rate and not a derived estimate.

## The live test, once authorized

The steps, in order. Each one is read-only.

1. Start the **server** of the chosen profile at its **normal** speed.
   The game must not be paused, accelerated or otherwise altered.
2. Record the game's own UPS and FPS **before** the dashboard connects.
3. Start the **client** with the same mod directory.
4. Start the Qt dashboard against the patched backend.
5. Let the observation run for a **fixed** window - ten minutes - and
   record the game's UPS and FPS every second.
6. Compare the two series. The UPS must not fall.

The **Vanilla / Space Age** profile must be tested through the **actual
graphical client**, because the dashboard's value is the graphical
observation. The **Pyanodons** profile is the large-modpack stress test
and may run headless with the client attached.

Both profiles need their own series. A result on vanilla says nothing
about a full Pyanodons factory.

## The safety rules that still hold

* the AI Helper stays **read-only**: no gameplay command, no placement,
  no blueprint in the game;
* the game runs at its **normal** speed;
* the **five-tile** movement limit and the **locked** Full Autonomy are
  unchanged;
* the emergency stop and the approval prompt are unchanged;
* **Space Age** is treated as vanilla, and third-party mods come last;
* no save is replaced, deleted or written;
* nothing is published and nothing is committed.

## The blockers that are not mine

* the **pinned .venv** for the full dependency set is not installed, so
  `python -B memory\code_quality_gate.py --stage full` stays **BLOCKED**;
* `psutil` is not installed, so the dashboard's own **memory** figure was
  not measured by the GUI probe;
* the **VS Code Problems** count is still 3, all in the stale editor
  buffer of `.local/_require_probe.py`. The file itself is clean.

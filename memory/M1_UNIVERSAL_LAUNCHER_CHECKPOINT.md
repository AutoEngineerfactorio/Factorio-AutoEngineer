# Phase 1 checkpoint — universal Factorio launcher and profile management (2026-10-28)

## What exists now

The project had **no** universal launcher. Three different things were
called "the launcher":

| what | file | what it is |
| --- | --- | --- |
| the test-host launcher | `agent/launcher_services.py` | a strict **isolated test profile**; it *requires* `test_profile is True` and enforces save and RCON isolation |
| the tkinter launcher | `agent/launcher_app.py` | the GUI of that test-host launcher |
| the Qt shell | `agent/qt_shell.py` | the approved dashboard; it had a Settings entry that showed one preference and four honest "not connected" labels |

`agent/dashboard_icons.py` also carried **hardcoded** installation paths.

Phase 1 adds the missing layer without duplicating the existing systems.

## `agent/factorio_profiles.py` — the universal profile manager

A profile is one Factorio installation plus one mod configuration plus its
own saves, configuration and cache.

* **Detection** — `detect_installation()` looks for
  `bin/x64/factorio.exe` (and the debug and root variants) and reads the
  version from the **Windows file-version resource**. The version is
  never taken from the directory name: the verified 2.1.23 install lives
  in a directory called `Factorio_2.1.22`.
* **Discovery** — `discover_installations()` searches the common Steam and
  standalone locations and always includes a manually selected root.
* **Mods** — `read_mod_list()` reads the installation's own
  `mod-list.json` and the `info.json` of the mod folders. A mod that is
  enabled but not installed is reported, not hidden. Versions and
  dependencies come from the mod itself.
* **CRUD** — `create`, `update`, `rename`, `duplicate`, `import_profile`,
  `export_profile`, `delete`. Every write is atomic.
* **Fingerprint** — SHA-256 over the game version and the authoritative
  mod identity (name, enabled flag, version, dependencies). A mod change
  changes the fingerprint, so a cached catalog is invalidated correctly.
* **Selection** — remembered in the profile root, so the application opens
  on the same profile. Selecting never modifies a profile.
* **Diagnostics** — `validate()` and `status()` report missing mods,
  unsatisfied dependencies, a changed game version and missing
  directories.

**No mod, recipe, machine or technology name appears anywhere in the
module.** Vanilla, Space Age and Pyanodons are only test profiles; an
arbitrary modpack is handled by the same code path.

### The design decision the tests forced

The first version refused to create a profile unless the game version was
readable. That was wrong: an installation with a working executable and
an unreadable version is still perfectly playable. The module now
separates the two facts:

* `usable` — the directory holds a Factorio executable;
* `valid` — the version was read **and** it is the supported 2.1.23;
* `version_problem` — the reason the version is not usable.

A profile can therefore be created for any usable installation, and the
version mismatch is reported as a problem the user has to see.

## `agent/factorio_session.py` — the game session

Launch, stop, restart and save for one profile, with the **ownership
rule** of the R02 launcher unchanged:

* a game this service started is **owned** and may be stopped, and only
  after a save was requested;
* a game that was already running is **attached**: it is never stopped,
  never adopted and never saved through this service;
* a second Factorio binary — from **any** installation — blocks the
  start, which is the same duplicate-instance rule the R02 graphical
  host applies.

Every state-changing method takes an explicit `confirm` flag, so a
mis-wired button cannot start or stop a game by accident.

**No console Lua.** The only commands are the mod's registered ones
(`/autoengineer-status`, `/autoengineer-save`,
`/autoengineer-observe status`); anything else is refused.

The RCON connection uses the application's own configuration and the
password from the **environment**. A universal user profile stores no
secret, so exporting or importing a profile can never leak a credential.

## Evidence

| command | result |
| --- | --- |
| `python -B -m unittest tests.test_factorio_profiles` | **Ran 44 tests, OK** |
| `python -B -m unittest tests.test_factorio_session` | **Ran 18 tests, OK** |
| `python -m ruff check` on the four new files | **All checks passed!** |
| `python -m pyright agent/factorio_profiles.py agent/factorio_session.py` | **0 errors, 0 warnings, 0 informations** |
| `chunk_guard.py --verify 3ce09095788d4beb848a41064fd12e7a --test-file test_factorio_profiles.py` | **CHUNK VERIFIED** — changed=2/5, lines=1323/2000, targeted tests 44 OK |

No Factorio process was started and no save was touched. The session
tests substitute the process, so the decision logic is what is verified.

## Changed files

* `agent/factorio_profiles.py` — **new**
* `agent/factorio_session.py` — **new**
* `tests/test_factorio_profiles.py` — **new**
* `tests/test_factorio_session.py` — **new**

## The environment finding

The pinned `.venv` **is present** (Python 3.12.10, PySide6 6.9.1), which
the earlier checkpoints said was missing. The `full` stage of the quality
gate can therefore run, and the Qt interface can be exercised.

## Still open

* The universal launcher does **not** yet start the game with a
  per-profile `config.ini`; the profile's config directory exists, but
  the file itself is not written, because writing a Factorio
  configuration is a game-side decision that needs its own verification.
* The profile manager does not yet drive the **Qt** interface; that is
  Phase 2 and Phase 3.
* The old tkinter launcher and the R02 test-host launcher are untouched.
  The universal launcher is an additional layer, not a replacement.

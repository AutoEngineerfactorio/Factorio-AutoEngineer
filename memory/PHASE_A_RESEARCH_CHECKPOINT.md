# Phase A — Research workspace checkpoint

**Date:** 2026-10-29
**Scope:** Roadmap priority 2 (Research), Phase A of the AI Helper mission.
**Target:** Factorio 2.1.23 only. Profiles: `vanilla-2-1-23`, `pyanodons-2-1-23`.

## Goal

Replace the local-only Research Planner with a research workspace driven by
**real observed Factorio research state**: the technology browser, the
technology details, the dependency tree and the game's own research queue.

## What was implemented

### New modules

- `agent/research_model.py` — the technology graph model. Parses one observed
  research document into typed `Technology` records and derives each
  technology's research state: `Researched`, `Queued`, `Available`,
  `Blocked` or `Disabled`. An unobserved technology is `Unknown`, never
  `Available`. An unobserved *prerequisite* blocks the technology instead of
  being assumed satisfied. Also holds the pure `ResearchPlan` (the local
  ordering) and the catalog-derived helpers `observed_technologies`,
  `unlocks_from_snapshot` and `model_from_snapshot`. No Qt dependency.
- `agent/research_observation.py` — the read-only reader for
  `script-output/autoengineer/research/current.json`. Validates the save
  identifier, the mod signature, the observation age and the catalog marker
  before the data is shown. Fails closed; it never turns a missing or
  mismatched observation into an empty "successful" view.

### Rewritten

- `agent/qt_research_queue.py` — the research workspace: searchable and
  sortable technology table, per-state filter buttons, a details panel with
  the observed cost and prerequisites, a dependency tree, the **observed
  in-game research queue** and the **clearly separated local plan**. The
  table renders at most 600 rows so a 1 198-technology Pyanodons set does not
  stall the Qt thread.

### Extended

- `agent/qt_shell.py` — a `researchObservationReady` signal, an off-thread
  loader (`_check_singleplayer_research`) and `_apply_research_observation`.
  The loader runs at most once every 8 seconds and never touches a widget
  from the worker thread. The busy flag is released on the UI thread.

## API verification (2.1.23, offline archive)

Every field was looked up in `.local/factorio-api-offline/2.1.23/files/`
through `agent/factorio_api_2123.py`; absent names would raise
`UnknownApiError` and were reported as UNVERIFIED.

| Name | Stage | Verdict |
|---|---|---|
| `LuaTechnology.researched` | runtime | VERIFIED, boolean |
| `LuaTechnology.enabled` | runtime | VERIFIED, boolean |
| `LuaTechnology.level` | runtime | VERIFIED, uint32 |
| `LuaTechnology.prerequisites` | runtime | VERIFIED, dictionary name → `LuaTechnology` |
| `LuaTechnology.research_unit_ingredients` | runtime | VERIFIED, `ResearchIngredient[]` |
| `LuaTechnology.research_unit_count` | runtime | VERIFIED, uint32 |
| `LuaTechnology.research_unit_energy` | runtime | VERIFIED, double |
| `LuaTechnology.visible_when_disabled` | runtime | VERIFIED, boolean |
| `LuaForce.research_queue` | runtime | VERIFIED |
| `LuaForce.current_research` | runtime | VERIFIED, optional |
| `LuaForce.research_progress` | runtime | VERIFIED |
| `TechnologyPrototype.unit` | prototype | VERIFIED — **data stage only** |
| `TechnologyPrototype.max_level` | prototype | VERIFIED, `uint32` or `infinite` |
| `TechnologyPrototype.effects` | prototype | VERIFIED, `Modifier[]` |

**`tech.prototype.unit` is confirmed a data-stage-only field.** The runtime
`LuaTechnology` class in the 2.1.23 archive has no `unit` attribute. The
exporter at `factorio-mod/autoengineer-input_2.1.23/observation_singleplayer_export.lua`
reads `tech.research_unit_ingredients`, `tech.research_unit_count` and
`tech.research_unit_energy` instead, and the regression test
`tests/test_time_tools_export_pacing.py::LiveTechnologyApiRegression`
pins that contract.

`LuaTechnology` has **no** `visible` attribute; the exporter uses
`visible_when_disabled`, which the 2.1.23 archive documents. The observed
live capture shows `visible: false` for all 1 198 technologies because that
flag means "shown in the tree even when disabled", not "hidden".

## Live evidence used

`.local/factorio-profiles/pyanodons-2-1-23/script-output/autoengineer/research/current.json`
— a real captured observation: 1 198 technologies, 1 030 enabled, 3 researched,
`queue: []`, `active: null`, `progress: 0`, save `9464-519638285`, tick
217 140, 480 922 bytes. The model's parser is tested against this exact file
(`tests/test_research_model.py::LiveCaptureShapeTests`).

## Tests

| Command | Result |
|---|---|
| `python -B -m unittest discover -s tests -p test_research_model.py -q` | 39 tests, OK |
| `python -B -m unittest discover -s tests -p test_qt_research_queue.py -q` (system Python 3.12, no PySide6) | 16 tests, OK (11 skipped) |
| `.venv\Scripts\python.exe -B -m unittest discover -s tests -p test_qt_research_queue.py -q` (PySide6 6.9.1) | 16 tests, OK |
| `python -m ruff check agent tests` | clean except one **pre-existing** `F401` in `tests/test_save_manager.py` |
| `python -B memory/chunk_guard.py --verify 609343e1137b420885fb978373197e1c --test-file test_qt_research_queue.py` | CHUNK VERIFIED, 4/5 files, 185/2000 lines |

### Chunk sessions

- `2b89b9def5c74123a584b5afd6fbe90d` — A1+A2 (model + observation reader). VERIFIED.
- `609343e1137b420885fb978373197e1c` — A3 (workspace + shell routing). VERIFIED.

## Pre-existing failures that this work did NOT cause

Established by `git stash`-ing this work and re-running the same tests:

- `tests/test_input_helper.py` — 9 errors. The Lua mock in the test defines
  only `script.on_event`, while the committed `control.lua` requires
  `observation_singleplayer_export`, which calls `script.on_load`,
  `script.on_init` and `script.on_configuration_changed`.
- `tests/test_mod_observation_contract.py` — 8 errors, same root cause.
- `tests/test_r10b_mod_logistics.py` — 29 errors, same root cause.
- `tests/test_catalog_builder.py` — 2 errors, 2 failures, same root cause.
- `tests/test_qt_shell.py::test_the_profile_says_unknown_when_it_was_not_observed`
  — the machine has a profile auto-selected, so the header names it.
- `tests/test_save_manager.py` — one `F401` for the unused `os` import.

`tests/test_mod_stage_consistency.py` was **failing** before this work and is
now **OK**: the sanctioned `python -B tests/sync_mod_stage.py` re-synced the
stale Vanilla profile copy of `control.lua`.

## Deliberate corrections made during this work

1. **No byte-order mark.** `agent/qt_shell.py` in HEAD has no BOM. The
   repository's own regression tests parse it with `ast.parse` after reading
   it with `encoding="utf-8"`, and a BOM is not valid Python source. The four
   touched modules are BOM-free.
2. **`qt_shell.py` ends with one newline.** The staged copy had a trailing
   blank line, which `git diff --check` reports. Fixed and re-staged.
3. **The stale staged whitespace** in `memory/QT_LIVE_ACCEPTANCE_2026-10-27.md`,
   `memory/R06_BLUEPRINT_READINESS_CHECKPOINT.md` and
   `memory/UNIVERSAL_RECIPE_MATH.md` was normalised and re-staged so the
   whole-tree whitespace gate can pass. No content was changed.
4. **One orphaned chunk session** (`84a3f5ef3a464ac2b26f06f5da475551`, "Shell:
   the real Saves workspace and the selected profile in the header") held a
   lock on `agent/qt_shell.py`. Its work is committed in HEAD, so the session
   was aborted with that reason to release the lock.

## Known limitations

- The workspace is **read-only** towards the game. Nothing in this chunk sends
  a gameplay command, and `tests/test_qt_shell.py::ResearchObservationRoutingTests::test_the_research_path_adds_no_gameplay_write_path`
  asserts that no research command is reachable from the shell. Adding,
  removing and reordering entries **in the game's own queue** still needs an
  authorized action path and is not implemented.
- The technology-to-recipe unlock map comes from the observed recipe catalog,
  not from the research document. The mod does not export the unlock effects
  yet (chunk A4).
- The icons are not technology icons. The observed document carries no icon
  path, so the browser shows names; the existing
  `agent/qt_factorio_icons.py` resolver can be wired once the mod exports the
  prototype icon.

## Next chunk (A4)

Extend the Lua exporter so the research document also carries what the model
still has to guess at:

- the technology prototype's `max_level` (repeatable / infinite research);
- the recipe and entity unlock effects, so the details panel can list the
  unlocks from the research document itself;
- the `visible_when_disabled` semantics under a clearer name than `visible`.

Every new field must be looked up in the 2.1.23 archive first, and the
exporter must keep its 15-second pacing and its bounded document size.

---

# Phase A — chunks A4 and A5 (exporter and model)

## A4 — the exporter

`factorio-mod/autoengineer-input_2.1.23/observation_singleplayer_export.lua`

The research snapshot was moved out of the export loop into a local
`research_snapshot(force)` function, so it can be **executed** in the offline
test suite. The export loop now only writes the document.

New observed fields, all read from verified 2.1.23 runtime attributes:

| Field | Source | Notes |
|---|---|---|
| `max_level` | `LuaTechnologyPrototype.max_level` | `uint32`; `nil` when the technology is unbounded |
| `upgrade` | `LuaTechnologyPrototype.upgrade` | boolean |
| `repeatable` | derived | true when there is no level limit, or the limit is beyond `UNBOUNDED_LEVEL` (1 000 000) |
| `visible_when_disabled` | `LuaTechnology.visible_when_disabled` | renamed from `visible` to match the attribute it reads |
| `unlocks` | `LuaTechnologyPrototype.effects` | the `unlock-recipe`, `unlock-quality` and `unlock-space-location` effect names |

Bounds: `MAX_UNLOCKS = 64` per technology and per effect kind. The 15-second
research pacing is unchanged.

### The Lua is executed, not just grepped

`tests/test_research_export_lua.py` extracts the exporter's own
`research_snapshot` body and runs it in a **real Lua runtime** (`lupa 2.8`)
against a strict mock of the 2.1.23 objects. Ten tests cover the cost, the
prerequisite names, the visibility flag, the unbounded level limit, the
unlock effects, the unlock bound, the game queue, the sorting and the
missing prototype.

Two real defects were found by running the code instead of reading it:

1. A Lua **local does not cross a chunk boundary**, so the constants and the
   function must be executed in one chunk. The exporter's own file already
   declares them together for this reason.
2. The first mock used a *map* for `research_unit_ingredients` and
   `prototype.effects`. The runtime exposes **arrays** of objects. The mock
   now matches the archive.

## A5 — the model reads the new shape

`agent/research_model.py`, `agent/qt_research_queue.py`,
`tests/test_research_model.py`

- `Technology.visible_when_disabled` replaces `Technology.visible`; a
  `visible` property keeps the old name working for the observations that
  were captured before the rename.
- `Technology` gained `max_level`, `upgrade` and `repeatable`.
- `is_repeatable` uses the observed `repeatable` flag and falls back to the
  observed level when the flag was not exported.
- The unlock map reads the new `{recipes, qualities, locations}` entry and
  still accepts the older plain list.
- The details panel shows the maximum level, the repeatable flag and the
  upgrade flag.

## Tests

| Command | Result |
|---|---|
| `python -B -m unittest discover -s tests -p test_research_export_lua.py -q` | 10 tests, OK |
| `python -B -m unittest discover -s tests -p test_time_tools_export_pacing.py -q` | 11 tests, OK |
| `python -B -m unittest discover -s tests -p test_research_model.py -q` | 46 tests, OK |
| `.venv\Scripts\python.exe -B -m unittest discover -s tests -p test_qt_research_queue.py -q` | 16 tests, OK |
| `python -m ruff check agent/research_model.py agent/qt_research_queue.py tests/test_research_model.py` | clean |
| `python -B memory/chunk_guard.py --verify 4a0b081b31aa4963b9f470125fbddefe --test-file test_research_export_lua.py` | CHUNK VERIFIED, 2/5 files, 193/2000 lines |
| `python -B memory/chunk_guard.py --verify 0b616989b729449d95f95bbc254a9379 --test-file test_research_model.py` | CHUNK VERIFIED, 3/5 files, 147/2000 lines |

## Phase A status

**Implemented and offline tested:**

- the technology browser with search, sorting and per-state filters;
- the technology details with the observed cost, prerequisites, level limit
  and unlock list;
- the dependency tree;
- the observed **in-game** research queue, shown separately from the local
  plan;
- the local research plan, clearly labelled as a plan;
- the single-player transport that reads the research document off-thread,
  validates it and shows it;
- fail-closed handling of a missing, stale or mismatched observation.

**Not implemented (deliberately):**

- adding, removing or reordering entries **in the game's own research
  queue**. That needs an authorized write path, and the safety rules keep
  gameplay mutations out of the read-only observation path. The shell has no
  such path, and a regression test asserts that.
- technology icons. The observed document carries no icon path; the
  existing `agent/qt_factorio_icons.py` resolver can be wired once the mod
  exports the prototype icon.

**Not live verified.** Every claim above is offline evidence against the
2.1.23 API archive and the captured Pyanodons observation. A live run of
the extended exporter against a running 2.1.23 game has **not** been
performed and needs separate authorization.

---

# Phase A — full offline suite result

| Suite | Before this work | After this work |
|---|---|---|
| Tests run | 3 073 | **3 115** (+42) |
| Errors | 63 | **63** (unchanged) |
| Failures | 4 | **3** (−1) |
| Skipped | 327 | 341 |

The 42 added tests all pass. The error count is **identical** to the
baseline, so this work introduced **no regression**. The failure count went
*down* by one because `tests/test_mod_stage_consistency.py` was failing on a
stale staged mod copy and now passes.

The 3 remaining failures are the pre-existing ones, confirmed by stashing
this work and re-running:

1. `test_catalog_builder.CatalogBuilderTests.test_changed_force_inputs_never_commit_a_mixed_catalog`
2. `test_catalog_builder.CatalogBuilderTests.test_force_rename_invalidates_the_capture`
3. `test_factorio_profiles.ProfileSessionGuardTests.test_the_first_selection_of_a_running_profile_is_refused`

The 63 errors are the pre-existing ones: the Lua mock in
`tests/test_input_helper.py` and `tests/test_mod_observation_contract.py`
defines only `script.on_event`, while the committed `control.lua` requires
`observation_singleplayer_export`, which calls `script.on_load`,
`script.on_init` and `script.on_configuration_changed`; plus four
`setUpClass` errors in the Qt suites because the **system** Python 3.12 has
no PySide6 (the project's `.venv` has PySide6 6.9.1 and those suites pass
there).

Ruff over `agent tests memory` reports **one** pre-existing `F401` in
`tests/test_save_manager.py` (an unused `os` import in a file this work
does not touch). Every file this work added or changed is ruff-clean.

## Commands run for this phase

```
python -B tests/sync_mod_stage.py
python -B -m unittest discover -s tests -q
python -m ruff check agent tests memory
.venv\Scripts\python.exe -B -m unittest discover -s tests -p test_qt_research_queue.py -q
python -B memory/chunk_guard.py --verify <each chunk id> --test-file <its test>
```

## Next step

Phase B (production and power telemetry). The research workspace is
read-only towards the game by design; wiring the in-game research queue
mutations needs a separate authorized write path and is **not** part of
Phase A.

# Phase 1 checkpoint — mod staging regression repaired (2026-10-28)

## The reported symptom

`tests/test_mod_stage_consistency.py::test_staged_mod_matches_source` failed
with:

```
AssertionError: Items in the first set but not the second:
WindowsPath('observation_catalog_builder.lua') : Staged mod differs in file list
```

## The root cause (two defects in `tests/sync_mod_stage.py`)

The removal loop computed the set difference in the wrong direction:

```python
for relative in sorted(set(files) - staged_files):   # source-only files
    removed.append(str(relative))
    if not arguments.check:
        (target_root / relative).unlink()
```

`set(files) - staged_files` is the set of **source** files that are missing
from the stage — exactly the files that the copy loop had just created (or
that still had to be created). The set that has to be removed is the
**stage-only** files: `staged_files - set(files)`.

Consequences, both verified in a temporary sandbox:

1. A staged file that no longer exists in the source (`obsolete.lua`) was
   **never removed** — the stage accumulated stale modules forever.
2. The report labelled the source files that merely *needed copying* as
   `removed`, so `python -B tests/sync_mod_stage.py --check` printed
   `removed observation_catalog_builder.lua` for a file that was in fact
   **missing** from both stages. The message described the opposite of the
   truth, which is why the missing file was never noticed.

The file itself was missing because the sync had not been run since
`observation_catalog_builder.lua` was added to the source tree; the broken
report made that invisible.

## The fix

`tests/sync_mod_stage.py`:

* the copy loop now distinguishes **added** (target missing) from **updated**
  (target present with a different digest), and both are copied;
* the removal loop uses `staged_files - set(files)`, so only a staged file
  that no longer exists in the source is deleted;
* the summary reports `added / updated / removed` separately.

## Staging verification — both active 2.1.23 profiles

`python -B tests/sync_mod_stage.py` reported for **both** targets:

```
MOD STAGE synced D:\AI\Factorio-AutoEngineer-Source\.local\mod-test-mods\2.1.23\autoengineer-input_2.1.23: 17 source files, 1 added, 2 updated, 0 removed
  added observation_catalog_builder.lua
MOD STAGE synced D:\AI\Factorio-Isolated-2.1.23\Factorio_2.1.22\mods\autoengineer-input_2.1.23: 17 source files, 1 added, 2 updated, 0 removed
  added observation_catalog_builder.lua
```

* **Pyanodons** — `.local/mod-test-mods/2.1.23/autoengineer-input_2.1.23`
* **Vanilla + Space Age** — `D:\AI\Factorio-Isolated-2.1.23\Factorio_2.1.22\mods\autoengineer-input_2.1.23`

Both now hold the same 17 files as
`factorio-mod/autoengineer-input_2.1.23`, byte-identical by SHA-256.

## Tests

`tests/test_mod_stage_consistency.py` now covers:

* `test_staged_mod_matches_source` — the Pyanodons stage (the original check).
* `test_vanilla_profile_staged_mod_matches_source` — **new**: the Vanilla
  profile was never covered offline; only the Pyanodons stage was asserted.
* `test_sync_removes_only_staged_files_missing_from_source` — **new**
  regression: a sandboxed sync must end with exactly the source file set, must
  remove a stale `obsolete.lua`, and must still contain
  `observation_catalog_builder.lua`.

The failing assertion was **not** weakened, skipped or hidden.

## Commands and results

| command | result |
| --- | --- |
| `python -B -m unittest tests.test_mod_stage_consistency tests.test_catalog_builder -v` | **7 tests, OK** |
| `python -B -m unittest discover -s tests -q` | **Ran 2553 tests, OK (skipped=254)** |
| `python -m ruff check agent tests memory` | **All checks passed!** |
| `git diff --check` | clean (only the pre-existing LF/CRLF notices) |

The 254 skips are the live/profile-gated tests; they are skipped in the
offline suite by design and were skipped before this change as well.

No Factorio process was started, no save was touched, and the pinned `.venv`
is still absent, so the pinned `memory/code_quality_gate.py --stage full` gate
remains **BLOCKED** (not passed).

## Changed files

* `tests/sync_mod_stage.py` — the fix (source-only set difference corrected,
  added/updated/removed reporting).
* `tests/test_mod_stage_consistency.py` — Vanilla coverage and the sync
  regression test.

The staged mod directories are outside the repository; they are refreshed by
`python -B tests/sync_mod_stage.py`.

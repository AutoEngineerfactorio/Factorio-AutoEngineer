# R10-A — Shared observed catalog and Qt recipe/research integration checkpoint

**Status:** PARTIAL — the shared observed catalog snapshot and the first Qt
Recipes & Research workspace are implemented and verified offline. R10-A is
not complete: live vanilla/Pyanodons acceptance and the remaining Qt
inventory/logistics integration were not run in this bounded session.

**Target:** Factorio 2.1.23 only.

## Implemented in this session

1. `agent/qt_catalog.py` provides one immutable, bounded catalog snapshot for
   both consumers. It preserves observed recipes, researched technology names,
   machine prototypes, catalog status/counts, truncation and fingerprint. It
   never infers unlocks or calculates production. Missing, partial, stale and
   unavailable states remain distinct.
2. `agent/qt_catalog_widget.py` renders the shared snapshot as a searchable
   recipe table and machine table. Search covers the complete observed
   catalog; table rendering is capped at 500 rows for UI responsiveness.
3. `agent/qt_shell.py` now hosts the real Recipes & Research workspace and
   applies observed catalog frames through the shared snapshot.
4. `agent/qt_observation_bridge.py` retains the cheap status/telemetry poll and
   adds an explicit, bounded catalog-page request. The frequent poll still
   never walks the recipe catalog. Catalog requests continue through the
   shared coordinator, so deduplication, caching and request bounds apply.

## Defects addressed

- The prior Qt shell exposed Recipes & Research as a placeholder even though
  the Tkinter dashboard and AI Helper already had an observed catalog model.
- The prior Qt observation bridge had no on-demand catalog path, so the new
  workspace could not consume the authoritative registered read-only
  observation without coupling itself to a transport.
- An invalid on-demand catalog page initially produced an uncaught local
  variable error in the new bridge path; the regression test now requires a
  bounded unavailable frame with no backend request.

## Verification actually performed

| check | command | result |
| --- | --- | --- |
| Chunk 1 | `python -B memory/chunk_guard.py --verify efd9d9c29d0d4e038588b80d8bf60181 --test-file test_qt_catalog.py` | CHUNK VERIFIED; 8 tests, OK; 2 files / 277 changed lines |
| Chunk 2 | `python -B memory/chunk_guard.py --verify 8c61604637ed42b0915270eb0e38c9aa --test-file test_qt_catalog_widget.py` | CHUNK VERIFIED; 6 tests, OK (skipped=6, PySide6 unavailable); 2 files / 327 changed lines |
| Chunk 3 | `python -B memory/chunk_guard.py --verify 7166044a87144b22b906f267aac1ea5d --test-file test_qt_shell.py` | CHUNK VERIFIED; 64 tests, OK (skipped=64, PySide6 unavailable); 2 files / 49 changed lines |
| Chunk 4 | `python -B memory/chunk_guard.py --verify de3cd569c14e4400b5bc09a565323435 --test-file test_qt_observation_bridge.py` | CHUNK VERIFIED; 38 tests, OK; 2 files / 45 changed lines |
| Full offline suite | `python -B -m unittest discover -s tests -q` | 2204 tests, OK, skipped=156 |
| Quick quality gate | `python -B memory/code_quality_gate.py --stage quick` | CODE QUALITY GATE: PASS |
| Ruff | `python -m ruff check agent tests memory` | All checks passed |
| Pyright | `python -m pyright` | 0 errors, 0 warnings, 0 informations |
| Whitespace | `git diff --check` | clean; only existing LF/CRLF notices |

The pinned `.venv` is absent, so the full quality gate remains **BLOCKED**, not
passed.

## Evidence classification

- Source and regression evidence: **OFFLINE**.
- Build evidence: not repeated in this Python-only session; the existing R09
  isolated backend build evidence remains historical and was not revalidated.
- Live read-only evidence: **NOT RUN**. Factorio was not started or operated.
- Gameplay evidence: **NOT RUN**.
- UPS/FPS performance: **NOT MEASURED** in this session.

## Existing functionality confirmed by inspection

- The registered `/autoengineer-observe` transport, mod-side observation modules,
  restricted backend source/patch, observation coordinator, performance
  governor, telemetry validation, production/power charts and stale/error
  states were already substantially implemented by R09/R10 work in the dirty
  tree.
- The frequent Qt bridge already polls only status and telemetry, and the
  existing coordinator owns deduplication, caching, bounded concurrency,
  timeouts and backoff.

## Remaining R10-A work and blockers

1. Run separately authorized live read-only verification for vanilla/Space Age
   and the isolated Pyanodons profile through the rebuilt/deployed backend and
   current mod files.
2. Exercise the Qt workspace in an environment with PySide6 installed; the
   current environment skipped all 64 PySide6 shell tests and all 6 catalog
   widget tests.
3. Complete Qt inventory and logistics workspaces using the same observed
   snapshot/state pattern.
4. Add a user-driven load/refresh action for the on-demand catalog page and
   pagination controls; this session added the bounded bridge method but did
   not add a Qt button or full multi-page assembly to the new widget.
5. Measure actual dashboard latency, memory use and Factorio UPS against the
   approximately 60 UPS / no sustained below 58 UPS target. No measurement was
   taken here.
6. Reconcile the remaining Pyanodons catalog completeness/unknown-field gaps
   and the same-tick whole-catalog limitation documented in
   `docs/R04_R06_PRE_R07_ACCEPTANCE.md`.
7. The existing chunk `270f22c805e94144b8fc64666288a2db` and other active locks
   were preserved. No lock was force-released and no concurrent work was
   overwritten.

## Changed files in this session

- `agent/qt_catalog.py` — new shared immutable observed catalog snapshot.
- `agent/qt_catalog_widget.py` — new searchable Qt catalog workspace.
- `agent/qt_shell.py` — catalog workspace wiring and frame routing.
- `agent/qt_observation_bridge.py` — explicit bounded on-demand catalog page.
- `tests/test_qt_catalog.py` — new snapshot regression coverage.
- `tests/test_qt_catalog_widget.py` — new widget regression coverage.
- `tests/test_qt_shell.py` — catalog workspace integration regressions.
- `tests/test_qt_observation_bridge.py` — on-demand catalog transport regressions.
- `memory/R10_A_OBSERVATION_CATALOG_CHECKPOINT.md` — this checkpoint.

No commit, push, publish, gameplay action, save modification, provider change,
credential access or license change was performed.

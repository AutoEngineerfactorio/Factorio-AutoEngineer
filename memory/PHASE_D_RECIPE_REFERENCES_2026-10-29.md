# Phase D Recipe Reference Integration — 2026-10-29

## Reference sources
- FNEI 0.4.7 (Factorio 2.1): local checkout at `.local/reference-mods/FNEI`. Recipe-oriented producer/consumer lookup is an architectural reference.
- Factory Planner 2.1.21 (Factorio 2.1): local checkout at `.local/reference-mods/FactoryPlanner`. Contains sequential, Gaussian, and simplex calculation implementations used as conceptual references.
- **No source code copied into AutoEngineer.** The observed 2.1.23 catalog remains authoritative.

## Safe isolated installation and startup
- Both mods installed into `.local/mod-test-mods/2.1.23` and enabled in that mod-list only.
- Mod-list backup: `mod-list.pre-recipe-reference-20261029-224040.json`.
- Vanilla/Space Age mod directory unchanged.
- Existing disposable save `.local/factorio-profiles/pyanodons-2-1-23/saves/phase-d-fresh-disposable.zip` used for a ten-tick read-only benchmark.
- The isolated Pyanodons log recorded additions of FNEI 0.4.7 and factoryplanner 2.1.21, and reached `Goodbye` without startup failure. Warnings issued by pypostprocessing were observed; not treated as benchmark failure or resolved.
- This is **mod-load/startup acceptance**, not actual factory-placement, fluids, power or production acceptance.

## Implementation
- New `agent/recipe_chain_audit.py`: observed input/output material identities, typed item/fluid edges, per-one-craft ledger, terminal output candidates and explicit lack of physical/rate verification.
- New `tests/test_recipe_chain_audit.py`: multi-input / multi-output / fluid and byproduct case, probabilistic outputs fail closed, missing amounts fail closed.
- `agent/qt_blueprint_designer.py`: new **Inspect ingredients and byproducts** control displays all observed inputs and outputs; uses the same catalog rather than inferred recipe names.
- `tests/test_qt_blueprint_designer.py`: GUI regression for inspector.
- Existing `agent/blueprint_stage_connector.py` still handles only one item lane per two-stage connection. No claim of universal routed factory support.

## Remaining Phase D work
- Actual multi-item lane balancing, mixed fluids, byproducts with recycling/disposal, connected power generation/wires, Qt interactive stage selection and chain editing.
- Physical blueprint import and throughput correctness test on an isolated disposable save.
- Save/fingerprint/regression and UPS evidence on both Vanilla and Pyanodons.
- Linux acceptance is unverified; implementation additions use portable Python/PySide6 constructs.

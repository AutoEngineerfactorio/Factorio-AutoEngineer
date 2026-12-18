# Universal Factorio recipes, research and production math — agent memory

**Applies to:** Factorio AutoEngineer R04–R08, AI Helper, Semi-Autonomous and Fully Autonomous.
**Authority:** The running game's versioned prototype/runtime data. This file is a design and QA reference, **not** an alternate authoritative API or permission to execute gameplay commands.
**Read with:** `ROADMAP.md`, `docs/R04_R06_PRE_R07_ACCEPTANCE.md`, `docs/FACTORIO_MECHANICS_REFERENCE.md`, `docs/CODING_QUALITY_RULES.md`, and the most recent `memory/SESSION_CHECKPOINT.md`.

## 1. Universal compatibility contract

- Build one engine for vanilla, Space Age, Pyanodons, Space Exploration, and any compatible mod combination; **do not hardcode mod, recipe, machine, technology, planet, or quality-tier lists**. Pyanodons is a continuous scalability and correctness benchmark, *not* the default gameplay model.
- Dynamically discover the current game's enabled mods, version, force, surface, technologies, recipes, ingredient/product types, qualities, crafting categories, machines, modules, temperatures and constraints. Discover capabilities separately from feasibility; a prototype's existence is not proof that the force can currently use it.
- Key caches and conclusions by game version, mod/config fingerprint, force, relevant surface, research/recipe unlock state, and source schema. Invalidate on changed capabilities or context. Never reuse stale vanilla results to answer a modded game.
- Unknown, unsupported, unobserved, truncated, stale, or unqualified data must stay **explicitly unknown**. No guessed totals, machine speeds, recipes or progression. Model observations, predictions, and actual measurements separately.
- The same validated planner serves all three modes; mode changes permissions, not mathematics. Helper cannot place entities, alter research, or send gameplay-writing commands.

## 2. Recipe identity and semantics

- Represent a recipe as a typed, versioned object: name; crafting category/categories; time per craft (seconds in simulation time); enabled/unlocked/hidden flags; technology unlock relationships; inputs/outputs with item/fluid type and full amount semantics; special constraints and provenance.
- Preserve **all declared fields** allowed by that game's authoritative API, even those the solver cannot use yet, with a clear unsupported flag. Reject wrong type, unknown untrusted fields, nonfinite numbers, inverted ranges and unsafe/malformed payloads; never silently coerce booleans to numbers.
- Represent individual ingredients/products separately. Multiple outputs, byproducts and recycling are native graph edges, never a special case.
- For 2.1.23, currently handled part metadata includes fluid temperature and min/max temperature, quality_min/max/change, amount_min/max, extra_count_fraction, ignored_by_productivity, freshness/spoilage fields and optional fluidbox indexes; consult the actual offline/runtime API before relying on precise semantics or expanding this list.
- Do **not** invent a generic catalyst flag when the active API does not supply one. If an input material is returned by outputs, solve its *net* consumption with an explicit assumption and lifecycle constraints; don't grant free startup materials.
- Fluid temperature, fluidbox compatibility, recipe category, surface restrictions, module/beacon rules, productivity eligibility, quality and freshness are feasibility constraints, not decorative UI annotations.
- Research is force-specific. Separate `recipe exists`, `recipe enabled`, `recipe unlocked`, `technology researched`, `machine exists`, `machine accessible`, and `currently feasible`; do not equate any pair.

## 3. Rate equations and honest uncertainty

For one machine using a fully specified feasible recipe, let `t` = nominal seconds per craft and `s_eff` = verified effective speed after all *applicable* modifiers. Then `crafts/s = s_eff / t`, provided `t>0` and all requirements hold.

For product `j` with known expected units per craft `E[Y_j]`: `expected_output_j/s = machines * crafts/s * E[Y_j]`. For input `i` with known consumption `E[X_i]`: `expected_input_i/s = machines * crafts/s * E[X_i]`. Convert per second to per minute by multiplying by 60. Distinguish **simulation-time** rates from real wall-clock throughput when UPS < 60.

- **Fixed amounts:** deterministic `min=max=expected=amount` only if *all* associated probability, range, productivity, quality and spoilage modifiers are known not to alter it.
- **Independent probability:** for fixed amount `a` and independently verified Bernoulli occurrence `p`, `E[Y]=p*a`; lower bound may be zero, upper bound `a`. For correlated/shared chances, preserve the correlation; never multiply independent factors blindly.
- **Ranged outputs:** retain `[min,max]`. Do not use the midpoint unless the game's sampling distribution has been verified for that field and version. Unknown expectation means no falsely precise machine count.
- **Fractional extra output:** incorporate only using API-verified semantics (for example a one-unit Bernoulli bonus) and its interaction with other modifiers; preserve uncertainty and bounds.
- **Productivity:** apply only to eligible output portions under the actual recipe/machine/module rules. A modifier may apply to some products but not others. Compute before/after amounts with justified ordering; never add productivity to all products indiscriminately.
- **Spoilage/freshness:** model time, survival rate and transformation where known. `percent_spoiled` does not by itself establish a complete storage/transport spoilage model. Don't silently treat disappearing or transformed items as usable output.
- **Quality:** qualities can be added by mods. Preserve actual quality identity, probabilities and requirements; never assume five vanilla levels. Product quality cannot be substituted for another quality without an explicitly supported transformation.
- **Fluids:** use fluid units and actual temperature windows and machine connections. A throughput number that ignores incompatible pipes/temperature is a hypothetical upper bound, not feasible production.
- **Power:** compare observed energy per tick to energy/time units carefully: `W = J/tick * 60 ticks/s` for nominal Factorio simulation. Display actual supply/demand and satisfaction separately; show limited local network sampling as limited, not whole-base totals.
- **Factory validation:** compare calculated amounts to independently observed flow and power over explicit windows. Factorio `LuaFlowStatistics.get_flow_count` values are per-minute for item/fluid statistics and per-tick for electricity (per the 2.1.23 runtime API); never label them with the wrong unit.

## 4. Graph solver, constraints and targets

- Model recipes as a directed **hypergraph**, since one craft consumes several materials and yields several outputs. Nodes are typed `(type,name,quality,temperature/other applicable state)`; edges are feasible recipe-machine choices with amounts/rates and research requirements.
- For target output rate `d`, find a nonnegative recipe execution vector `x` and relevant import/supply vectors such that all internal material balances are satisfied. Conceptually, `outputs(x) - inputs(x) + imports - exports >= demand`; include co-products, byproducts, waste and unavoidable disposal/storage constraints.
- Use SCC/cycle detection and bounded, reproducible optimization. Never count an infinitely recycled loop as free net material/energy. Guard against impossible/unbounded solutions and numerical instability.
- Select alternative recipes by a declared objective (machine count, energy, resources, logistics, byproduct/waste, footprint, throughput or user preference). Explain the choice and tradeoffs; do not silently pick the first recipe.
- `required_machines = ceil(required_crafts/s / per_machine_crafts/s)` only for a fully characterized feasible machine and *justified* expected output model. Report bounds, warnings or an unresolved target if probability/distribution/data/constraints are unknown.
- Incorporate belts, inserters, pumps, train/logistic capacity, machine inputs, power, pollution, quality, surfaces/planets, fluid connections and module constraints when observed and applicable. Clearly mark unsolved transport and physical-layout assumptions.
- Support huge goals (science chains, multi-planet factories, megabases) with decomposed subplans, reusable subgraphs and bounded resource estimates rather than exponential expansion.

## 5. Large modpack data acquisition and runtime performance

- **Never attach a heavy map/terrain/entity scan to every recipe page.** Separate recipes/research discovery from the map and from high-frequency power/production telemetry.
- Fetch compact, bounded catalog pages; keep server-side loops and output payloads bounded. Avoid sorting/scanning *all* prototypes and technologies for every page when an indexed/cache strategy can be validated. Heavy work must be infrequent, cancelable and off the Tkinter UI thread.
- A multi-page catalog from a running game necessarily spans ticks. Preserve per-page tick/time and qualified identity/fingerprints; **never call it a same-tick snapshot**. Detect changed mods, version, force, surface or research; reject inconsistent page ordering and duplicate/missing rows. A null source fingerprint **does not prove** page consistency.
- Large results should stream/progressively populate or use page-backed search; do not require a 15-second total timeout for hundreds of pages. Use bounded per-page timeouts, total budget configurable by catalog size, explicit cancellation and reconnect/backoff limits.
- Prefer deterministic page/content fingerprints and invalidation without rescanning giant JSON blobs on each poll; keep exact evidence status (verified, unverified, partial, stale). Cache only validated results.
- Telemetry should use the game's bounded **flow statistics** and a limited selection of observed electric networks; distinguish factory-wide force/surface statistics from the small number of series displayed. Do not infer that a missing item is producing zero. Preserve separate items, fluids, power and units.
- Measure UPS/game stutter, worst and mean page latency, elapsed sweep time, UI event-loop blocking, memory, cache hit rate, and invalidation costs, not just Python unit-test speed.

## 6. Current known evidence and open gaps (historical, not fixed targets)

- October 25, 2026 R06 game-side reports: Factorio 2.1.23 with 30 enabled mods, 10,146 recipe names, **9,467 uniquely represented** in one successful test, **318 pages**, zero duplicates; 679 unrepresented names still need classification. Prior catalog readings had smaller coverage and different page size.
- R06 GUI integration and production/power telemetry are not fully accepted. The older observer calls `autoengineer_view` with terrain work; `agent/catalog_assembly.py` historically imposed a 15-second full-assembly budget and same-tick/fingerprint requirements incompatible with a 318-page live sweep.
- Blueprint R07 codec/encoder tests exist, but actual Factorio 2.1.23 importability was unproven at the last R07 checkpoint. A valid recipe plan is not by itself a legal, placeable or functioning blueprint.
- Offline Factorio 2.1.23 runtime and prototype API files live under `.local/factorio-api-offline/2.1.23/files/`. These are locally available reference sources; verify them for each asserted engine-specific mechanic.
- Keep Pyanodons, vanilla and Space Age test profiles isolated. Never rewrite personal saves. All gameplay modifications require the separate verified disposable-save permissions; Helper remains read-only.

## 7. Required evidence before declaring a mechanic complete

1. Give the exact Factorio version, enabled content, force, surface, research state and relevant API/schema version.
2. Test fixed, probabilistic, multi-output, cyclic, fluid, machine-category, quality, spoilage and modded edge cases including malformed payloads.
3. Compare a real in-game observation against the predicted per-craft and per-second/per-minute values, with timing/UPS and units stated; distinguish measured from planned.
4. Verify representative vanilla, Space Age and Pyanodons catalogs (and Space Exploration when a compatible profile is available), not a special-cased pY implementation.
5. Report missing coverage, uncertainty, reasons for omitted recipes, and latency/memory/UPS impact. Keep unsupported functionality visible.
6. Run chunk guard, targeted and offline tests, Ruff, Pyright, backend-build where relevant, and read-only/live gates. Never claim passed gates from a missing dependency or absent Factorio session.

**Agent usage:** Read this file before modifying `agent/effective_yield.py`, `agent/production_solver.py`, `agent/recipe_material_planner.py`, `agent/catalog_assembly.py`, `agent/planning_view.py`, `backend-safety/Tools/RecipeResearchAdapter.cs`, or any recipe/research observer. If observed API behavior conflicts with these notes, record new evidence and update this memory file in a separate reviewed chunk.

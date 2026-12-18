# Factorio AutoEngineer — recipe/research mathematics and observer guardrails

Updated: 2026-10-25 | Source profile: Factorio 2.1.23 | Applies to MiniMax, Zoo Code and ChatGPT

## Source of truth and performance

- Telemetry and recipe/research observations have different schedules. `autoengineer_telemetry` is the recurring bounded/map-free read. A recipe catalog is requested **once on demand** from the Recipes & Research tab; full paging is explicitly opt-in. Never put catalog assembly inside the dashboard's recurring live-map refresh.
- The current map-free item flow is restricted to at most eight inventory-matched prototypes, and power to up to four visible networks within a bounded local scan. It must not be described as whole-factory coverage. Flow count `input` means item/fluid **production** and `output` means **consumption**; the counts are per minute even at ten-minute precision. A rate divided by 60 is a per-second *equivalent of that average*, not a fresh 1-second sample.
- Electricity `flow_last_tick` is J/tick; multiply by 60 for W at standard 60 ticks/s, and by 3600 for J/min at that same assumed load. Never mistake a forecast at the current rate for measured minute-long energy. Sort power network IDs; `status=ok, partial=true` means a capped instantaneous network survey, not the legacy partial-statistics data model.
- Catalog force, surface, game version, enabled mods, research and source fingerprint must be carried with every result. **Never infer** unknown recipes, hidden status, unlock prerequisites, machine compatibility or missing ingredients. In a multi-tick sweep with no verified fingerprint the catalog can be browsed but is *unverified* for planning.
- Historical live measurement: 10,146 catalog prototype names, 9,467 representable recipe rows, 318 pages at 32 rows per page. This is a past observation, **not an always-current cache**, and is still incomplete. Do not claim the excluded 679 recipes are fixed without live evidence.

## Calculation rules (read-only)

- Target output `R` items/s and deterministic guaranteed output `q` items/craft: required crafts/s = `R/q`. Ingredients/s = crafts/s × exact observed ingredient amount, accounting for recipe-specific return products where the model supports them.
- With observed crafting time `t` seconds, machine crafting speed `s`, and no other bonuses: required machine count = `ceil((R/q) × t/s)`. Add only *observed* modules, beacons, quality, productivity, machine compatibility, fluid temperature and power; unknowns remain unresolved.
- For `amount_min/max`, probabilistic outputs, spoilage, quality branching and extra count fractions, preserve yield bounds. Never replace uncertainty with an invented expected yield. If the game does not establish guaranteed output, do not present an exact machine count or exact ingredient demand.
- Technologies are force-specific. A recipe that exists is not necessarily unlocked; its availability, unlock effects, hidden/disabled flags, and actual machine compatibility are independent evidence fields. Do not plan locked recipes as currently craftable.
- Production graph traversal must detect cycles using a per-path visited set or strongly connected components. Return a named unresolved cycle with path and candidate alternatives; do **not** retry the same cycle in a loop. Replan only when the target, unlocked research, available recipes, requested rates, source snapshot or user choice changes.

## Cache design — not yet implemented as persistent data

A future reusable cache may index only validated observed recipes by `(game version, force, surface, enabled-mod versions, research state, source fingerprint)`, with provenance, completeness flag, page count and measured time. Invalidate on mod, force, surface, research, recipe fingerprint or game-version changes; treat null fingerprint/multi-tick results as browsable unverified data only. Never silently use old cached rows to establish current unlock or blueprint buildability.

Current performance protections implemented in source:
1. Live dashboard avoids repeated full-catalog assembly; user-requested full paging is one-shot.
2. Recipes & Research builds its model on a worker, restarts newer observations after stale build results and renders at most 250 visible recipes per search, without truncating the searchable catalog.
3. Lightweight observed item rates can be charted from bounded local snapshots; this uses no extra Factorio game read.

## MiniMax task loop guard

Before editing, check `memory/SESSION_CHECKPOINT.md`, `docs/CODING_QUALITY_RULES.md`, git status and targeted tests. Write the symptom, exact failing reproduction, modified files and done/not-done checklist in the task handoff. Never repeat an already-passing chunk or reread all catalog pages without changed evidence or an explicit user command. If a cycle or unknown mechanic is found, report it once with a stable identifier, stop that plan, and work the next distinct verified issue. Do not reset the dirty tree, alter the active save, bypass helper read-only policy, or commit/push without authorization.

## Remaining separate acceptance

Actual Factorio 2.1.23 GUI and RCON read-only verification, large-pY time/UPS comparison, full telemetry coverage (including fluids and machinery outside the inventory sample), and persistent cache invalidation have **not** been proven by these local code changes. Keep them explicitly open.

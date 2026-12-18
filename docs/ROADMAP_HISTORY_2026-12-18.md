> **Archived 2026-12-18. Not current.** The current plan is [ROADMAP.md](../ROADMAP.md). Version targets and delivery orderings below are historical.

# Development roadmap

This is a planning roadmap, not a promise of release dates. **The highest development priorities are (1) AI Helper + dashboard, (2) blueprint studio + reference discovery, and (3) AI Helper release acceptance.** New Semi-Autonomous and Fully Autonomous gameplay development is deferred until the [AI Helper-first H1 gate](HELPER_FIRST_GATE_H1.md) is met. See also the [October 19 development decisions](DEVELOPMENT_DECISIONS_2026-10-19.md) for the current three-mode priority, online reference research, time-tools guardrails, Zoo Code review and pY benchmark agreement.

The long-term target is autonomous operation with human supervision. **Current binding priority: finish and independently validate AI Helper and Dashboard before expanding Semi-Autonomous or Fully Autonomous gameplay.** Preserve R01–R03 Stop, takeover, bounded dispatch, durable jobs and tested supervised safety regressions; do not extend autonomy while Gate H1 is open. See [Helper-first contract and Gate H1](HELPER_FIRST_GATE_H1.md).

The user can monitor, pause, override or stop permitted activities. Risky or out-of-scope decisions require approval. Per-movement approval remains a development safeguard until supervised autonomy is independently validated.

**Final development policy: Factorio AutoEngineer supports Factorio 2.1.23 stable only.** Future game-version upgrades require a deliberate compatibility review rather than automatic assumptions.

Complete and validate coverage of all areas of vanilla Factorio, including Space Age,
before claiming third-party modded gameplay compatibility. Space Age is part of
the vanilla scope for this project. Full modded gameplay remains the final phase.
**Continuous development exception:** benchmark R04–R06 data handling and solver
complexity against synthetic pY-shaped scenarios now, then version-pinned, read-only
Pyanodons (pY) catalogs in a separate isolated test profile once the safe telemetry
adapter exists. This is early performance/architecture testing, **not** an R20
gameplay acceptance claim. See [continuous modded benchmarks](CONTINUOUS_MOD_BENCHMARKS.md).

## Binding roadmap amendment — October 26, 2026: Universal AI Helper first

**This section supersedes older delivery ordering wherever it conflicts, while retaining
R01–R20 identifiers, safety gates, historical evidence, and future autonomy scope.**
Factorio 2.1.23 remains the sole active runtime target.

**Immediate order (no major codebase consolidation until Helper acceptance):**

1. **Finish the current R09 observation-transport project (Phase 7 / Test F):** prove
   registered-mod-command reads, telemetry, reconnect behavior, dashboard data truth,
   achievement-warning behavior and performance **live** in both isolated vanilla
   and full Pyanodons profiles. Test the dedicated server **and graphical client**.
   Offline success is not live acceptance. Normal Helper reads must remain free of
   Lua console calls; do not represent movement/gameplay writes as achievement-safe.
2. **Finish R06 — universal production intelligence:** dynamically discover runtime
   prototypes, modded recipes, technologies, unlocks, machines, modules, qualities,
   surfaces and constraints. Complete multi-output, catalyst, byproduct, cyclic,
   probabilistic, fluid, temperature, power and logistics planning; validate measured
   versus predicted production; benchmark 1K/5K/10K-node graphs and profile budgets.
   Reuse fingerprinted/cached catalogs; avoid expensive repeat game scans.
3. **Finish R07 — universal Blueprint Studio:** validate the codec and blueprint books
   in a real 2.1.23 client; generate research-aware, connected, feasible layouts,
   with belts/inserters/pipes/power and capability-dependent circuits, trains, robots,
   quality, platforms and mod-added entities as supported. Provide preview, revise,
   save, import/export, provenance and explicit unsupported-capability reporting.
   Helper mode must never place entities or execute gameplay writes.
4. **Finish the *entire* read-only universal AI Helper + Dashboard:** integrate live
   factory understanding, bottleneck/throughput/power diagnosis, recipe and technology
   browsing, production targets, machine/material plans, blueprint design, research
   recommendations and approved external blueprint/reference discovery. Every feature
   must derive supported functionality from the active game/mod profile rather than
   hardcoding vanilla or Pyanodons names. pY is a continuous **stress-test**, not
   the compatibility boundary. Unobservable or unsupported mod mechanics must be
   reported honestly rather than silently guessed.
5. **Pass Helper Gate H1 end-to-end:** independently validate server and actual Windows
   graphical client in vanilla and full pY, including mod data, generated blueprint
   import, real factory predictions, performance/UPS/FPS, stale caches, failures,
   restart/reconnect, security and achievement-safe read behavior. Record PASS/FAIL/
   BLOCKED with evidence per profile. No offline-only or partial result closes H1.
6. **Only after H1: full code cleanup and consolidation:** first capture test,
   performance and dependency baselines; audit Python/Lua/C#/dashboard/test/docs,
   remove dead paths and duplicates, combine *unnecessarily* fragmented modules,
   simplify coordinator/telemetry/catalog ownership, and rerun all relevant tests
   and both-profile live performance comparisons. Preserve readable cohesive
   boundaries, contracts, safety and compatibility. The **200-line guidance limits
   edit chunks, not Python file length**; documented atomic exceptions are allowed.
   Small bug fixes and narrowly required refactors may occur before this phase.
7. **After cleanup: new Semi-Autonomous gameplay development**, followed only after
   separate acceptance and explicit authorization by Fully Autonomous development.
   Maintain Stop, takeover, approval boundaries and existing safety tests throughout.

**Numbering clarification:** the *current workstream* called “R09 Phase A/B/7
observation transport” is distinct from the older roadmap index's **R09 —
First self-expanding block**. Completing the former does **not** constitute
acceptance of the latter or authorize autonomous construction.

**Compatibility scope distinction:** universal *read-only Helper planning and
blueprint design* must be built for dynamically modded content now; full automated
third-party-mod gameplay execution/adaptation stays under later R20 gates. First
party Space Age support is also part of Helper coverage; neither vanilla nor pY
testing proves every mod is supported.

## M5 — runtime integration, performance and model management (October 28, 2026)

- [x] The Settings reach the services that use them: the model endpoint, the
  model name and the timeout are read at every request, the observation
  interval, the request budget and the concurrency limit reach the
  observer, the cache limits reach the catalog pager, the chunk cache and
  the telemetry history, and the UPS thresholds reach the guard.
- [x] The caches are bounded and profile-aware: a cache entry belongs to a
  profile, a game version, a mod fingerprint, a surface and a research
  state, and a mod change invalidates the recipe, machine, research and
  blueprint caches.
- [x] The model can be tested without starting anything: the endpoint
  reachability, the model discovery, the inference and the tool calling
  are reported separately, and a reachable endpoint is never reported as
  a capable model. No credential is ever exposed.
- [x] The resource limits say what they do: the CPU limit is the priority
  of the owned model process, the memory limit is **advisory** and is
  labelled as such.
- [x] A profile switch is refused while that profile's game runs, and the
  reason reaches the interface.
- [x] The offline quality gate passes: 2,913 tests, Ruff and Pyright clean.
- [ ] The live acceptance — a real Factorio start, a real save, a real
  observation and a real model — remains **unverified** and is reserved for
  separate authorisation. See
  [M5 completion](../memory/M5_COMPLETION_CHECKPOINT.md) and
  [the launcher and Settings guide](UNIVERSAL_LAUNCHER_AND_SETTINGS.md).

## Helper-first delivery order — October 19, 2026

This priority amendment controls delivery sequencing while preserving R01–R20
traceability. It supersedes conflicting sequencing in the older Phase 0–6 plan;
it does not weaken safety gates or change deployed services, saves, or permissions.

**Current runtime target (updated October 20, 2026):** Factorio **2.1.23** is the
sole supported development and testing version. Factorio 2.1.22 and 2.0.77 are
archived/rollback only: their installations, profiles and saves are preserved
unchanged and carry no further development, testing or maintenance work.
Source-level support and offline tests do not constitute installed-runtime acceptance.
The previously captured 2.1.22 telemetry evidence remains historical; new 2.1.23
live tests must be version-pinned and independently verified. Do not migrate normal
saves. See `.clinerules/17-factorio-2-1-23-primary.md`.

| Track | Requirements | Delivery outcome |
|---|---|---|
| Foundation: preserve and harden | R01–R03 | Safe startup/ownership, Stop and takeover, bounded dispatch, durable jobs and rollback; no autonomy expansion |
| **Phase 1A: AI Helper + Dashboard** | R04–R06; R05 telemetry | Trustworthy read-only observation, recipe/research browser, generalized item/fluid planning, measured power/production views, bottleneck and recommendation explanations |
| **Phase 1B: Blueprint Studio** | R07 and read-only/preflight R08 | Version-aware create/import/export/revise/preview, footprint/recipe/wiring/technology/module/material checks; no placement |
| **Phase 1C: Discovery and Compatibility** | Read-only R04/R07 and relevant R20 discovery | Authorized reference research with source/license/version provenance and explicit compatibility limits |
| **Gate H1: Helper + Dashboard acceptance** | New mandatory gate | Deterministic, live-data, UI, security, stress and recovery evidence for declared profiles; user sign-off before gameplay expansion |
| Phase 2: Semi-Autonomous | Gameplay portions of R08–R16 | User-approved physical operations only after H1; preserve approval, Stop and takeover |
| Phase 3: Fully Autonomous | R09–R20 and separate safety/endurance gates | Remains locked until a separate explicit acceptance and approval |

R07's offline codec, private library and preview belong in Phase 1B after the
specific R04–R06 data-truth and data/math prerequisites in the pre-R07 gate pass.
They must not be delayed by physical construction, and must never place blueprints
in Helper mode. H1 does not unlock Semi or Full Autonomy. The **pre-R07 data/math/safety readiness** check is still mandatory before Blueprint Studio proceeds; provisional R05 parking does not waive it.

## Complete roadmap index: R01-R20 (read this before selecting the next Zoo task)

**The R milestones continue through R20. R09 is not the end of the project.**
R01-R09 establish safe control, game-aware engineering, blueprint construction and the first supervised self-expansion. R10-R16 cover circuits, trains, robots, recovery, combat, Space Age and quality. R17-R20 cover in-game cooperation, full progression and endurance, public onboarding and then modded Factorio.

**How to interpret status:** "Published / offline tested" describes source or unit-test evidence **only**, not complete gameplay acceptance. Milestones with open real-world tests remain open. The canonical detailed criteria are in [R01-R20 requirements](PLANNING_REQUIREMENTS.md); this table is a navigation index, not a replacement. Phases 0–6 and G0–G9 remain traceability/technical milestones, but the **Helper-first Gate H1 controls permission to expand autonomy**.

### Binding delivery sequence (October 19)

1. **Preserve R01–R03 foundations:** emergency Stop, takeover, bounded movement, ownership, journal, safety regressions; fix critical bugs without increasing autonomous scope.
2. **Phase 1A — AI Helper + Dashboard (R04–R06/R05):** authenticated versioned telemetry, live recipe/research/machine catalog, all-product item/fluid/quality planning, actual power/production diagnostics, visually tested read-only dashboard, stale/error handling.
3. **Phase 1B — Blueprint Studio (R07 + read-only R08):** after the narrow pre-R07 catalog/math/safety readiness check, implement blueprint/book/parameter codec, local editor, preview, alternatives, material/tech/prototype/geometry validation, attribution and versioned library; **never place entities in Helper mode**.
4. **Phase 1C — Design discovery + compatibility:** approved Factorio wiki/portal, video and community blueprint research with provenance and rights; game/version/profile checks; bounded read-only mod recognition and qualified planning. Benchmark pY continuously in isolation without claiming live modded gameplay support.
5. **Gate H1 — mandatory Helper + Dashboard acceptance:** pass security, live telemetry, deterministic planning, real factory prediction checks, blueprint fidelity, Windows visual QA, stress, shutdown/restart and stale/error cases. Require explicit human signoff; offline unit tests alone do not pass H1.
6. **Phase 2 — Semi-Autonomous growth:** only after H1, expand approved R08–R16 gameplay construction/logistics/circuits/trains/bots/combat with verification and emergency takeover; narrow preexisting supervised safety tests remain permitted.
7. **Phase 3 — Fully Autonomous:** remains locked until its later independent gameplay/endurance gates and explicit authorization. R20 live third-party mod adaptation remains a later scoped compatibility milestone.

R milestone numbers are unchanged. This sequence supersedes older descriptions that placed all of R07–R09 or mod recognition only after autonomous construction; **read-only blueprint and mod discovery are allowed earlier once their own prerequisites are verified**.

| Requirement | Delivery phase | What the AI is being taught | Evidence / next work |
|---|---|---|---|
| **R01 - Human control** | 3 | Stop, manual takeover, cancel stale approvals, re-observe before resume | Tested local foundation, scope-limited |
| **R02 - Safe launcher** | 3 | Start/attach/check/stop only owned services; Windows launcher prototype | Tested local prototype; public setup still R19 |
| **R03 - Durable jobs** | 3-5 | Remember goals, actions, uncertainty and crash-safe restart without duplicates | Tested journal foundation; full graph later |
| **R04 - Game capability truth** | 3 | Observe actual game version, enabled content, research, recipes, machines, surfaces and freshness | Snapshot source/offline tests published; live coverage open |
| **R05 - Mechanics evidence ledger** | 3-5 | Record observed/planned/permitted/verified/regression evidence per mechanic and profile | **COMPLETE FOR NOW / provisionally parked by user (2026-10-20)**. Passing 2.1.22 telemetry suite, 2.1.23 Lua/mod-load and offline checks preserved; 2.1.23 full live mechanics, pY and breadth remain deferred, **not accepted or H1-passed**. All new R05 evidence is collected against Factorio 2.1.23 only; the 2.1.22 and 2.0.77 results stay historical. Reopen only when a concrete bug, dependency or later gate requires it; see R05 ledger. |
| **R06 - Production mathematics** | 3 | Solve every producible item/fluid/science/intermediate with configurable per-output throughput targets, full recipe-chain constraints and per-output measured-versus-predicted coverage; 300 gears/min is one baseline fixture | **Local work in progress**; acceptance open |
| **R07 - Blueprint fidelity** | 1B | Safely read/write blueprint strings, books and parameters; maintain private revisioned library and no-placement preview | Offline Helper work follows the specific R04–R06 prerequisites; no placement |
| **R08 - Build feasibility** | 1B preflight; Phase 2 gameplay | Validate terrain, collision, item bills, belt/pipe/inserter/rail/wire/power connections | Read-only preview before H1; gameplay remains later |
| **R09 - First self-expanding block** | Phase 2 then 3 | From demand to approval, real materials, physical construction and measured throughput | Planned; does **not** unlock Full Autonomy |
| **R10 - Circuit networks** | 3 | Type-check signals, combinators, red/green wires and real feedback/latency behavior | Planned |
| **R11 - Railway engineering** | 3 then 5 | Rails, signals, train limits, schedules/interrupts, refueling, throughput, congestion/recovery | Planned |
| **R12 - Three robot types** | 3 | Construction, logistics and temporary combat robots; charging, reach, inventory and costs | Planned |
| **R13 - Factory recovery** | 3 | Repair shortages, blocked production, power/fluid/heat faults, spoilage and depletion | Planned |
| **R14 - Defense, combat and eggs** | 3 then 5 | Research-appropriate defenses, safe supervised combat, biter eggs and captive spawners | Planned |
| **R15 - Space Age platforms** | 3 then 5 | Space logistics, asteroid processing, platform construction, power, fuel, defense and routes | Planned |
| **R16 - Item/entity quality** | 3 then 5 | Quality-aware inventories, upgrade/recycling probabilities and cost/rate tradeoffs | Planned |
| **R17 - In-game companion UI** | 4 | Show plans and approvals in Factorio; pause/stop/takeover and cooperate safely | Planned |
| **R18 - Progression and endurance** | 5 | Start-to-victory proof, megafactory scalability, recovery and long-duration tested autonomy | Planned |
| **R19 - Public launcher and providers** | 5 | Install wizard, one-folder release, model/hardware profiles, upgrades, secure onboarding | Planned |
| **R20 - Third-party mods (last)** | 6 | Versioned adapters for Space Exploration, LTN, Cybersyn, Recursive Blueprints+ and modpacks | Planned **after** vanilla + Space Age acceptance |

### Required Factorio knowledge for every milestone

Zoo Code, Cline and other coding agents must consult [Factorio mechanics and Space Age reference](FACTORIO_MECHANICS_REFERENCE.md), the [Lua scripting and mod API reference](FACTORIO_SCRIPTING_API_REFERENCE.md), [quirks / edge-case test catalog](FACTORIO_QUIRKS_AND_EDGE_CASES.md), [open coverage gap register](FACTORIO_COVERAGE_GAP_REGISTER.md), and [the R01-R20 acceptance requirements](PLANNING_REQUIREMENTS.md). These documents link to live official Factorio documentation; they do **not** replace authoritative game prototype/runtime data. Record the exact game version, enabled base/Space Age/Quality/Elevated Rails content, mods, surface, force, research state and observation rights for relevant tests.

**Current development gate:** pass the defined R04–R06 data-truth and data/math prerequisites in [R04-R06 pre-R07 acceptance](R04_R06_PRE_R07_ACCEPTANCE.md) before Phase 1B codec/library/preview work. This does not claim live all-product telemetry, full flow-balance acceptance or Space Age support.

**No milestone is completed merely by a model response, video, unit test or generated blueprint.** Real-world acceptance needs separately authorized fixtures and observed game outcomes. Keep gameplay expansion behind H1 and Full Autonomy behind its separate safety gates.

## Planning guidance and delivery order

All 24 files in the reviewed complete planning archive now guide requirements, design and acceptance evidence, including `SOURCES_AND_PROJECT_STATUS.md`. The [requirements and file-by-file mapping](PLANNING_REQUIREMENTS.md), [research sources](PLANNING_SOURCES.md) and [archive manifest](PLANNING_ARCHIVE_MANIFEST.json) preserve their scope. Archived prompts, paths, tool counts, license status, old checkmarks and unverified release-watch claims are historical context, not new execution instructions or current implementation evidence.

Next delivery order is the helper-first track table above: preserve and harden the foundation; complete Phase 1A Helper/Dashboard, then Phase 1B offline Blueprint Studio and Phase 1C authorized read-only discovery; pass H1 before Phase 2 Semi-Autonomous gameplay. Phase 3 Full Autonomy remains separately gated. Shared deterministic services support all modes; the model explains options while code calculates recipes, rates, geometry and feasibility.

Completed work retains its documented scope. Requirements are checked only for their documented tested scope; later acceptance remains unchecked. Emergency stopping and the five-tile development movement limit remain active.

## Phase 0 — Tested proof of concept
- [x] Local LLM responds via llama.cpp
- [x] Connect Python MCP client to FactorioMCP
- [x] Read live player state
- [x] AI proposes and validates a movement
- [x] Execute supervised movement and verify position
- [x] Basic desktop UI approvals and logs

## Phase 1 — Safe, reproducible development release
- [x] Audit tool implementations and establish a strict dispatch boundary
- [x] Replace temporary RCON credentials and isolate configuration
- [x] Address dependency vulnerability warnings
- [x] Package only authorized project source, with tested installation instructions
- [x] Detect stalled, repeated, and failed movements reliably
- [x] Add concise, structured agent event logs

## Phase 2 — Intelligent exploration
- [x] Persistent visited-area and failed-target map
- [x] Objective-based navigation and path validation
- [x] Efficient discovery of nearby resources
- [x] Live 2D dashboard map and inventory display

## Phase 3 — Factory gameplay
- [x] **R01–R03: tested local foundation:** manual takeover arbitration, owned-service start/attach/health/stop, and the Windows one-folder launcher prototype. Real input, live crash checkpoints, readiness, port/duplicate checks, cancellation, source/frozen Stop, actual GUI restart/shutdown and save integrity passed. See [validation](FOUNDATION_VALIDATION.md); production graphs, clean-PC onboarding and endurance remain later work.
- [ ] **Phase 1A / R04–R06: Helper engineering:** live profile/research/recipe/machine snapshots, per-mechanic coverage evidence, deterministic item/fluid production math, dashboard telemetry and explanations; 300 gears/minute is one baseline fixture only
- [ ] **Phase 1B / R07 and read-only R08:** bounded faithful blueprint/book codec, private revisions, preview and buildability validation; no gameplay placement
- [ ] **Phase 2 / gameplay R08–R16:** approved physical construction, real materials, logistics and measured throughput; ghosts alone do not count
- [ ] Production acceptance for every supported producible output (items, intermediates, fluids, science, equipment and expansion/mod content as separately qualified): multi-output/cyclic/catalyst/probabilistic flows, fluid temperatures, legal machine/module/beacon/quality effects and supply constraints; configurable item-specific targets; compare predicted versus real physical-factory 1/5/10-minute measurements per output and track untested/unavailable/unsupported cases explicitly. Begin with representative classes, never substitute a gear fixture for all-item evidence
- [ ] Robot acceptance: distinct construction, logistic and temporary combat-robot adapters; coverage, payload/travel/charging, shortages and real costs; Stop prevents new actions without claiming to undo independent game jobs
- [ ] Circuit/train acceptance: typed signals/ports/wires, red/green isolation, hysteresis, tick latency and power-loss recovery; safe two-station route, interrupts/refueling, failed/full destinations, deadlocks and a 20+ train fixture

- [x] Three operating modes enforced at dispatch: AI Helper (default; no gameplay writes), Semi-Autonomous (approved actions/batches), Fully Autonomous (visibly locked until acceptance gates pass)
- [x] Mode-switch and manual-takeover arbitration: revoke pending permits, cancel owned actions, reject stale approvals, re-observe before resume; emergency stopping remains available in every mode
- [ ] Per-mechanic coverage matrix: profile/version, observe, plan, validated action or justified N/A, outcome verification, mode permission and regression evidence
- [ ] Read-only research/recipe/machine snapshots and Helper browser, with freshness, unlocks, surface conditions and profile fingerprints
- [ ] Helper production-target calculator: any supported item/fluid/quality with a configurable target, complete prerequisite recipe graph, feasible alternative plans, utilization margin, machine/transport/power/material limits, and per-output measured-versus-predicted physical-factory rates. Keep 300 gears/minute only as a benchmark example, not a product restriction
- [ ] Safe blueprint/book/parameter codec and import/export: size/depth limits, version checks, preserved circuit/recipe/quality fields and round-trip tests
- [ ] Private blueprint library and preview: immutable revisions, provenance/redistribution rights, checksums, material bills and missing-prototype detection; no live placement in Helper mode
- [ ] Typed circuit compiler: signal/wire validation, hysteresis, tick latency, feedback/power-loss recovery and measured truth-table tests
- [ ] Train capacity and safety planner: payload/round-trip rates, station buffers, signals/interrupts, refueling, congestion and deadlock recovery
- [ ] Supervised single-block self-expansion: demand deficit, feasible design, approval, legitimate ghosts, real train/bot material supply, physical construction and measured production
- [ ] Expansion checkpoints and bounded recovery: no duplicate blocks after restart/retry, no phantom materials, protected player structures and explicit demolition approval
- [ ] Engineering dashboard workspace: tech/recipe explorer, item/fluid/equipment views, production/power graphs, blueprint previews, train/bot overlays, threats, job queues and observed-versus-estimated values
- [x] Attach/health/configuration foundation for existing services, without duplicate starts or stopping user-owned processes; full executable packaging remains Phase 5
- [ ] Chart/fog and stale-state acceptance tests across every observation adapter, beyond the completed bounded dashboard map

- [ ] Runtime capability registry: version, enabled expansions, research, surface, quality and charted observation rights
- [x] Durable goal/action journal foundation: persistent goal, sequential action dependencies, checkpoints, uncertain-result re-observation and duplicate-safe restart; full production graph expansion follows R06/R09
- [ ] Deterministic recipe/rate solver, machine ratios, material bills, layout constraints and measured throughput
- [ ] Closed-loop shortage, brownout, fluid/heat, depletion and spoilage recovery
- [ ] Construction/logistic robot capacity, coverage, charging and legitimate material checks
- [ ] Separate Space Age platform engineering: asteroid processing, fuel, defense, cargo routes and safe return
- [ ] Quality-aware production/recycling solver: expected yields, uncertainty and measured outcomes
- [ ] Researched defense/combat, retreat/resupply, captive-spawner and biter-egg safety

- [x] Verified starter mining and crafting operations (bounded basic resources, gears and cable)
- [ ] Extend verified operations across vanilla and Space Age resources and recipes
- [x] Factorio-style dashboard map: terrain, water, resource patches, buildings, enemies, player markers, pan and zoom
- [x] Player-style inventory grid: item icons, stack counts and quality indicators; initially read-only
- [ ] Resource-aware factory building and placement checks
- [ ] Production, power, research, and recovery planning
- [ ] Enemy detection, threat avoidance, and defensive building
- [ ] Human-approved combat, equipment, ammunition, and recovery checks
- [ ] Blueprint creation, saving, and a reusable blueprint library
- [ ] Blueprint placement, material availability, and construction verification
- [ ] Logistics, trains, signals, fluids, circuits, modules, and beacons
- [ ] Pollution, enemy evolution, exploration, and expansion
- [ ] Base-game progression through rocket launch and endgame production
- [ ] Space Age planets, space platforms, interplanetary logistics, and progression
- [ ] Space Age quality, spoilage, elevated rails, and planet-specific production
- [ ] Human/AI task handoff

## Phase 4 — In-game companion
- [ ] Compact, expandable Factorio UI panel
- [ ] In-game plan visualization and status
- [ ] Manual pause/takeover and optional assistance
- [ ] Blueprint selection and combat-assistance controls
- [ ] Evaluate separate-player cooperative control feasibility

## Phase 5 — Vanilla completion and optional autonomy
- [ ] Scaling acceptance: independently benchmark recipe solvers at 100/1,000/10,000 science per minute, and bounded telemetry/UPS at 100/1,000/10,000+ physical entities; report actual hardware and limits
- [ ] Reproducible public alpha: sanitized build/dependency manifests, model/license provenance, clean installation/attach/shutdown, updates and rollback; signing where practical; no game assets, private saves, credentials or model weights bundled

- [ ] Enable Full Autonomy only for individually validated capabilities and an explicit save/profile, mission, zones, budgets and risk policy; no self-expanding permissions
- [ ] Multi-block self-expansion endurance: shortage/congestion recovery, restart idempotency, manual takeover and bounded telemetry/UPS at increasing factory sizes
- [ ] Provider/model selection and capability tests: schema compliance, cancellation, latency and safe actions; hardware free-VRAM/context checks distinguish loading from gameplay validation
- [ ] Windows one-folder executable and startup wizard: isolated profiles, process ownership, readiness/port checks, secure credentials and reproducible install/attach/shutdown tests

- [ ] Fresh-save beginner factory, sustained production/research and complete victory acceptance scenarios
- [ ] Measured 1-hour/8-hour endurance, restart/network recovery, manual takeover and resource budgets
- [ ] Launcher start/attach/health/stop lifecycle, provider adapters and tested hardware profiles
- [ ] Deliberate game-version upgrade review for a future supported Factorio version; no automatic save migration and no parallel 2.0 compatibility track

- [ ] Audit and validate all vanilla systems, including multiplayer and remaining edge cases
- [ ] Validate complete vanilla progression and recovery in the dedicated test save
- [ ] Safe unattended execution with budgets, watchdogs, and recovery
- [ ] Evaluate unattended combat only after supervised combat is validated
- [ ] User-friendly packaging and onboarding
- [ ] Complete the vanilla and Space Age acceptance checklist before modded compatibility

## Phase 6 — Modded gameplay (last)
- [ ] Optional LTN, Cybersyn and Recursive Blueprints+ adapters, with explicit opt-in, license/version checks and no required mod dependency
- [ ] Extend the validated expansion/blueprint/solver pipeline to modpacks only after vanilla and Space Age completion

- [ ] Separate Space Exploration profile and versioned spaceship adapter: hull/integrity, fuel, docking, cargo and victory
- [ ] Mod-specific megafactory/logistics integrations after vanilla and Space Age acceptance

- [ ] Runtime discovery of modded prototypes and recipes
- [ ] Validate selected mod and overhaul compatibility
- [ ] Revalidate movement, combat, blueprints, and safety for each supported mod

## Detailed planning and acceptance gates

The [archive-derived requirements R01–R20](PLANNING_REQUIREMENTS.md) provide the acceptance detail for all phases, including vehicles/death/recovery, science/victory, fluids/heat/spoilage, combat/egg safety, platform cargo/return, quality distributions, provider/hardware onboarding, co-op and the final modded adapters. Each implementation records its fixture, profile/version, expected and observed outcome, permission mode and evidence. A design reference or successful model load never checks off gameplay support.


The [reconciled work handoff](WORK_HANDOFF_2026-10-18.md) and
[full-autonomy gap audit](FULL_AUTONOMY_GAP_AUDIT_2026-10-18.md) expand the requirements and G0–G9 acceptance gates.
Their research leads are unverified until checked against primary sources and the installed game.
Space Age remains vanilla scope; Space Exploration is modded and stays in Phase 6.
G7 (SE) runs only after vanilla/Space Age completion, regardless of its numeric position.
All new tasks remain unchecked; planning does not establish implementation or test coverage.

Dashboard completion is scoped to the bounded read-only view; see [display validation and limitations](DASHBOARD_MAP_VALIDATION.md). It stays live independently of AI execution.

## Coverage and sequencing contract

AI Helper, Semi-Autonomous and Fully Autonomous are permission modes; Navigate/Mine/Craft are tasks, not substitutes for those modes. Helper permits read-only game observations and user-selected local blueprint save/import/export, but no gameplay execution. Controller-owned emergency cleanup is always available. Switching to a less permissive mode cancels pending gameplay work; the model cannot grant itself permissions. Full Autonomy never authorizes installs, account/GitHub changes, save migration or access outside the selected gameplay scope.

The mechanics matrix must cover character survival/death/vehicles; discovery and charted knowledge; manufacturing; belts/inserters/storage; fluids/heat/power; science/research/victory; modules/beacons; construction/deconstruction; robots; rails/signals/schedules; circuits; combat/defense; world dynamics; and cooperative control. Base-only and first-party expansion profiles require separate evidence. Space Age, Quality and Elevated Rails remain within this project's vanilla completion scope; separate testing does not move them to the modded phase.

Self-expansion proceeds from offline math and blueprint preview/library to one supervised block, then real construction supply and measured production, then Phase 5 multi-block endurance/autonomy. Vanilla circuits regulate demand and delivery; they do not themselves grant arbitrary blueprint placement. Space Age platform and quality variants are validated before modded integrations.

The helper-first tracks above control current delivery order; repository Phases 0–6 and G0–G9 retain historical traceability and acceptance mapping, not permission to bypass H1. G1/G2 require a legitimate beginner factory and sustained research, G3/G4 blueprint/bot/circuit/train proof, G5/G6 Space Age platform and quality proof, G8 vanilla/Space Age completion and G9 endurance. G7 Space Exploration remains Phase 6 after vanilla completion. Use dedicated isolated fresh-start scenarios when needed, while retaining the reusable save for routine regression tests.

Historical starter documents, old tool counts and pending-license/setup claims do not override published implementation status. Compatibility catalogs are research candidates until primary-source checks and capability tests pass. New requirements above are unchecked; completed starter operations and bounded dashboard milestones retain their documented limits.

Three-mode permission enforcement and the locked Full choice are tested; [mode behavior and validation](OPERATING_MODES.md). Helper recipe/blueprint planning and full takeover arbitration remain separate unchecked work.

### Launcher and map preview (October 18, 2026)
- [x] Local Windows one-folder launcher prototype: start/attach readiness, process ownership, profile validation, collision checks, cancellation, service health and verified owned shutdown. See [scope and setup](LAUNCHER.md). Full public installer remains Phase 5.
- [x] Read-only local map overlays: pollution, electric supply/connections, logistics/construction coverage, nominal turret range, station names and force tags; tested with temporary fixtures. See [bounds and evidence](MAP_TELEMETRY.md).
- [ ] Extend map browsing beyond the local window, surface selection and search; remote commands require separate mode-aware validation.

Current work: R04/R05 source and offline tests are published with full live acceptance still open; R06 deterministic production solver is in local development. The roadmap explicitly continues through **R20**: Phase 1B delivers non-gameplay blueprint capability before physical construction; R08–R19 gameplay, progression, endurance and onboarding remain gated; R20 third-party gameplay mods remain last. The full R01–R20 index, helper-first tracks and docs/PLANNING_REQUIREMENTS.md govern next tasks.

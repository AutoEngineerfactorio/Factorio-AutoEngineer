# Development roadmap

Revised 2026-12-18. This is the only current delivery order. It is a plan, not a promise of release dates.
Earlier orderings, amendments and checklists are in [roadmap history](docs/ROADMAP_HISTORY_2026-12-18.md).

**Goal:** one assistant with three modes, AI Helper, Semi-Autonomous and Fully Autonomous, each proven in the real game
before the next is opened. The long-term target is autonomous operation with human supervision.

## The three modes

**AI Helper is a recipe and production planner, like Helmod, with a blueprint maker built on it.** You pick what you want and
how fast; it works out recipes, machines, modules, inputs, byproducts and power, then turns the plan into a blueprint.
The Dashboard shows how the real factory compares.

| | AI Helper (default) | Semi-Autonomous | Fully Autonomous |
|---|---|---|---|
| Who acts in the game | You | The AI, after you approve each action or batch | The AI, within a mission and limits you set |
| What it does | Recipe browser and production planner (like Helmod), blueprint maker, factory dashboard | Also moves, mines, crafts, builds and operates | Also chooses its own goals and expands the factory |
| Writes to the game | None | Approved actions only | Actions inside the granted scope only |
| Status today | Being built and proven (steps 0–5) | Small supervised movement, mining and crafting exist; expansion waits for H1 | Locked; cannot be selected |

Modes are permissions. Navigate, Mine and Craft are tasks within them. All three share the same observation, recipe math and
blueprint services. The model cannot raise its own permissions, and switching to a lower mode cancels pending work.
Current behavior and tests: [operating modes](docs/OPERATING_MODES.md).

**Game version:** Factorio 2.1.25 stable. The app still accepts 2.1.23 observations. Each upgrade needs a compatibility review.

## Rules that do not change

- AI Helper never writes to the game: **never place entities in Helper mode**.
- Emergency Stop, manual takeover, approval boundaries and the movement limit stay in force. Fully Autonomous stays locked.
- Keep the pre-R07 data/math/safety readiness check ([criteria](docs/R04_R06_PRE_R07_ACCEPTANCE.md)).
- A unit test, model reply or generated blueprint is not acceptance. Only an observed result in an isolated test profile is.
- Saved blueprints are private and stay in `blueprints/`, which git ignores.

## Delivery order

Work top to bottom. A step is finished when its "done when" is met.

- **Mode 1, AI Helper:** steps 0–5
- **Mode 2, Semi-Autonomous:** steps 6–9
- **Mode 3, Fully Autonomous:** steps 10–11
- **Third-party mods:** step 12

**Already done** (tested local foundation, within documented limits): Stop, takeover and owned-service launcher (R01–R03),
three-mode permission enforcement, durable job journal, supervised movement, starter mining and crafting,
exploration memory and resource discovery, and a read-only map and inventory dashboard.

## Mode 1: AI Helper

### 0. Housekeeping

- Commit the 2.1.25 upgrade and the private blueprint folder.
- Remove or rename leftover scripts in `tests/` and `memory/`, including any that test collection can run.
- Define the supported game version and mod folder in one place.
- Finish the 2.1.25 test profile: sign in once, then run the live read-only scripts.

**Done when:** the full test suite passes, running it changes no files, and a version upgrade edits one definition.

### 1. Recipe and production planner (R04, R06)

- Recipe, item, fluid, machine and technology browser for the loaded game, showing unlocked now versus later.
- Target rates for any item, fluid or science pack, for one output or several together.
- Choose between alternative recipes; handle multiple outputs, byproducts, recycling loops and probabilities.
- Machine counts, modules, beacons, quality, fuel and power, plus belt, pipe and inserter needs.
- Production blocks you can nest, edit, save and reload, with a total of raw inputs, leftovers and power.

**Done when:** a set of vanilla and Space Age plans, from gears to science packs and fluids, gives the same numbers as
hand calculation or Helmod, and unsupported cases are labelled.

### 2. Blueprint maker: one complete path (R07, R08)

Turn a plan from step 1 into a blueprint. Preview, edit, import and export it, keep it in your private library,
then import it in vanilla, build it by hand and measure it.

**Done when:** the blueprint imports without errors, the built block runs, and predicted and measured output are recorded side by side.

### 3. Widen the blueprint generator

Fix what step 2 breaks, then add one class at a time, each repeating step 2:

1. Multi-ingredient and multi-stage solid items.
2. Fluids, underground belts and underground pipes.
3. Multiple lanes, modules and beacons.

Trains, quality and circuits wait until these work.

**Done when:** each class has a built and measured example, and unsupported cases are reported instead of guessed.

### 4. Dashboard and AI explanations

- Live production, power, research and bottleneck views with units, timestamps and stale or missing states.
- Compare the running factory with your plan and explain the deficits, with recommendations.
- The local model explains options; the code does all the math and geometry.
- Settings, model setup and resource limits, checked with a real model.

**Done when:** the values match what the game shows for the same factory over 1, 5 and 10 in-game minutes, with differences documented.

### 5. Gate H1 — mandatory Helper + Dashboard acceptance

Vanilla with Space Age, on a dedicated server and the graphical client. Covers the
[H1 checklist](docs/HELPER_FIRST_GATE_H1.md): safety, live data, blueprint fidelity, visual checks, restart and failure recovery, performance.

**Done when:** every item is recorded as pass, fail or blocked with evidence, and you sign off.

## Mode 2: Semi-Autonomous

Starts only after H1. Every step keeps per-action or per-batch approval, Stop and takeover, and verifies the result in the game.
Each capability is proven in an isolated test save before the next.

### 6. One supervised factory block (R08, R09)

Navigation, mining and crafting extended beyond the starter set; then demand, feasible design, approval, ghosts,
real material supply, physical construction and measured output.

**Done when:** one approved block is built with real materials and survives a restart and a takeover without duplicates.

### 7. Logistics and control (R10, R11, R12)

Circuits, then trains and signals, then construction, logistic and combat robots as three separate adapters.

**Done when:** a two-station train route, a typed circuit and each robot type pass their failure tests, then a 20+ train stress test.

### 8. Recovery and defense (R13, R14)

Shortages, brownouts, fluid and heat faults, depletion, spoilage and pollution; then defense, supervised combat,
ammunition, recovery after death and biter eggs.

**Done when:** each seeded failure is detected, fixed with approval and verified.

### 9. Space Age and quality (R15, R16, R17)

Platforms, interplanetary logistics, planet production, spoilage, elevated rails and quality. An in-game panel for plans,
approvals, pause, takeover, blueprint and defense controls; then a feasibility check of a separate AI player.

**Done when:** a platform completes a cargo route and safe return, quality results match expectations over repeated runs,
and you can supervise from inside Factorio.

## Mode 3: Fully Autonomous

Stays locked until each capability has passed in Semi-Autonomous mode. Needs its own gate and your explicit approval,
with a chosen save and profile, mission, build zones, budgets and risk policy. No self-expanding permissions.

### 10. Bounded autonomy

Multi-block self-expansion, watchdogs, automatic recovery within budget, and restart safety. Unattended combat is
evaluated only after supervised combat passes.

**Done when:** measured 1-hour and 8-hour runs survive interrupted model, network and server, with takeover and a replayable log.

**Experience memo.** After each run, the AI rereads its own decision log and writes a short lessons file (what failed,
what to avoid, what worked). The next run on a fresh map starts with that memo, so mistakes are not repeated. Each decision
already records a goal, the current state and the next step; a line about every 4 game minutes is enough to build the memo from.
The memo is plain text you can read and edit, is versioned per profile, and is shown to the AI as advice, never as a permission.
Idea taken from the public AI Megabase channel, where a Claude run carried such a memo into a new world.

**Done when (memo):** a second run on a new seed uses the first run's memo, and its repeated-mistake count is lower in the replayable log.

### 11. Full game and public release (R18, R19)

Fresh start to rocket launch and Space Age victory; multiplayer and remaining edge cases; megafactory scaling at 100, 1,000 and 10,000 science per minute;
and a one-folder installer with setup wizard, model and hardware profiles, updates and rollback.

**Done when:** a complete run is recorded from observed game state, and a clean PC can install, run and remove the app.

## Third-party mods (last)

### 12. Modded gameplay (R20)

Adapters for Space Exploration, LTN, Cybersyn, Recursive Blueprints+ and modpacks, each opt-in, version-checked and
in its own profile. Movement, combat, blueprints and safety are re-tested for every supported mod.

**Done when:** each supported mod has its own recorded evidence. Unsupported mods are reported as unsupported.

## Also after H1

- **Experience memo in Semi-Autonomous mode.** Offer the same lessons file to the supervised agent early, so approved
  runs also learn from earlier ones. You approve every line before it is used.
- **Community blueprint and reference research** (wiki, mod portal, forums, video), with source, license and version
  recorded. Never auto-place a downloaded design.
- **Code cleanup and consolidation**, done before step 6, with tests and performance measured before and after.

## Pyanodons: stress test, not a release blocker

Benchmark pY continuously in isolation for catalog size, recipe cycles, memory and latency, and report it separately.
It does not block H1. Its results never count as modded support.
As of 2026-12-18 the installed pY versions do not load on 2.1.25; newer releases are untested.

## Requirement index (R01–R20)

Full acceptance detail is in [planning requirements](docs/PLANNING_REQUIREMENTS.md). Evidence so far is in
[roadmap history](docs/ROADMAP_HISTORY_2026-12-18.md) and `memory/`.

| Requirement | Mode | Step |
|---|---|---|
| R01 Human control, R02 Safe launcher, R03 Durable jobs | All | Done locally; preserve |
| R04 Game capability truth, R05 Mechanics evidence, R06 Production math | Helper | 1–4 |
| R07 Blueprint fidelity | Helper | 2–3 |
| R08 Build feasibility | Helper preview, then Semi | 2–3, 6 |
| R09 Self-expansion | Semi, then Full | 6, 10 |
| R10 Circuits, R11 Railways, R12 Robots | Semi | 7 |
| R13 Recovery, R14 Defense and combat | Semi | 8 |
| R15 Space Age platforms, R16 Quality, R17 In-game companion | Semi | 9 |
| R18 Progression and endurance, R19 Public launcher | Full | 11 |
| R20 Third-party mods | All, qualified per mod | 12 |

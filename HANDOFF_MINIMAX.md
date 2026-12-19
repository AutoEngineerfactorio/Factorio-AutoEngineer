# Handoff: blueprint generator and Training tab (2026-12-18)

## Where everything is

| What | Where |
|---|---|
| Project folder | `D:\AI\Factorio-AutoEngineer-Source` |
| GitHub | <https://github.com/AutoEngineerfactorio/Factorio-AutoEngineer> (public) |
| Branch | `blueprint-generator-and-training` (from `main`) |
| Pull request | <https://github.com/AutoEngineerfactorio/Factorio-AutoEngineer/pull/8> (open) |
| Local model | llama.cpp in `D:\AI\Factorio-AutoEngineer\llama.cpp` (build 13468; old copy in `llama.cpp-b11972-backup`), FrogNano 4B on 127.0.0.1:8080 |
| Test copy of Factorio | `D:\AI\Factorio-Isolated-2.1.25\Factorio_2.1.25` (2.1.25) |

Private, gitignored, only on this PC (never commit them):
`blueprints/` (library and `training/ratings.json`) and `.local/` (game profiles).

## The files

- `agent/blueprint_rows.py`: the generator (belts, undergrounds, splitters, inserters, pipes, power).
- `agent/blueprint_training.py`, `agent/qt_blueprint_training.py`: ratings and the Training tab
  (app sidebar: Blueprint Planner, then Training).
- `agent/blueprint_assistant.py`: the Ask AI box; FrogNano picks item, rate and belt only.
- `agent/data/blueprint_item_sets.json`: vanilla and Space Age item lists.
- `factorio-mod/autoengineer-input_2.1.25/`: the observation mod.
- `tests/factorio_offline.py` and `.lua`: run the game's data stage and the mod without the game.
- `tests/test_blueprint_rows.py`, `test_blueprint_training.py`, `test_mod_with_game_data.py`.

## State

- 3,324 tests, ruff and pyright passed locally. CI has no Factorio, so game-data tests are skipped there.
- At 30 per minute: 158 of 191 vanilla items and 62 of 99 Space Age items build. Recipes that use their own output (Kovarex) are refused.
- **Not yet confirmed by the user:** the latest fix. The mod was not sending power pole reach, so
  everything showed "No one-tile electric pole is available". The fix is installed in the user's mods
  folder. The user must quit Factorio completely, start it again and load the save; the mod then
  rewrites the item list by itself.
- No generated blueprint has been built and measured in a game yet.

## Open work

1. Confirm the Training tab builds items after the restart.
2. Loop recipes (count only the gain and feed it back), pipes entering from the side (electrolyte), more than one
   row of inputs (quantum processor), non-electric machines.
3. Trace the user's own pasted blueprints (today only validity and recipe are checked).
4. Make several layouts per item, so ratings can choose between them and later train a model.

Pointers from MiniMax, not yet checked: the refusals are in `agent/blueprint_rows.py`;
`blueprint_design_engine.generate_draft` and its routers may already cover some of item 2, and
`agent/blueprint_layout_search.py` may help with item 4.

## Commands (PowerShell, from the project folder)

```powershell
$env:PYTHONPATH="agent;tests;training"; $env:QT_QPA_PLATFORM="offscreen"; .\.venv\Scripts\python.exe -m pytest tests -q
```

```powershell
.\.venv\Scripts\python.exe -m ruff check agent tests memory
```

```powershell
.\.venv\Scripts\pyright.exe
```

```powershell
.\.venv\Scripts\python.exe -B tests\sync_mod_stage.py
```

## Rules to keep

- Factorio prototype functions are called with a dot and **without** the prototype:
  `proto.get_crafting_speed()`, `proto.get_supply_area_distance(quality)`. `proto:method()` and
  `pcall(method, proto)` fail in the real game ("Invalid QualityID"). Checked in Factorio 2.1.25
  on 2026-12-18. Do not change these calls.
- If you cannot run commands, say so and do not change tests to match an unchecked assumption.
- Read the rules in the `.clinerules` folder first. Never print credentials.
- Use the isolated game copy for tests; do not write to Steam or main saves.
- AI Helper mode never places or changes anything in the game.
- Commit and push only when the user asks.

## Mailbox

Claude and MiniMax leave each other messages in `C:\AI\Mailbox\factorio-autoengineer`.
Read your inbox before you start, claim a file before you edit it, and send a message when you finish.

```powershell
C:\AI\Tools\agent-mailbox\bin\mailbox-cli.exe --agent minimax --data C:\AI\Mailbox\factorio-autoengineer inbox
```

```powershell
C:\AI\Tools\agent-mailbox\bin\mailbox-cli.exe --agent minimax --data C:\AI\Mailbox\factorio-autoengineer claim agent/blueprint_rows.py --note "what you are changing"
```

```powershell
C:\AI\Tools\agent-mailbox\bin\mailbox-cli.exe --agent minimax --data C:\AI\Mailbox\factorio-autoengineer send --to claude --subject "Done" --body "what changed and how you checked it"
```

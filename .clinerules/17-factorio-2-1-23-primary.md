# Primary development target: Factorio 2.1.25

Updated 2026-12-18. (The file name is historical.)

- **Factorio 2.1.25 is the only active target.** 2.1.23, 2.1.22 and 2.0.77 are archived; their
  reports are history and do not show that anything passes on 2.1.25.
- Game copy for tests: `D:\AI\Factorio-Isolated-2.1.25\Factorio_2.1.25`. Never test against the
  user's Steam saves.
- Mod: `factorio-mod/autoengineer-input_2.1.25`.
- API reference: `.local/factorio-api-offline/2.1.25/files/`. Changes since 2.1.23 and the way to
  call prototype methods are in `docs/FACTORIO_2_1_25_UPDATE.md`.
- Launcher profile: `.local/launcher-profiles/2.1.25/launcher.local.json`. Never print credentials.
- Verify Pyanodons' exact compatible release before loading its separate test profile.
- Keep Helper read-only rights, approvals, Stop, model-inference isolation and earlier safety rules.

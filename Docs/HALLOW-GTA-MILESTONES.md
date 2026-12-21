# GTA 5 inside HALLOW: milestones and blockers

Owner: Codex. Updated 10 December 2026. Target: the original single-player
game, inside HALLOW, with the user's game and prepared content in Telegram.
The performance targets are 120 FPS, around 10% phone CPU/GPU usage, and low
heat over at least five hours. These are not achieved or guaranteed.

Mark a milestone done only with its own evidence. A street scene or a generic
game is not GTA gameplay.

- [x] **1. Restore the preparation toolchain for the observed library.** The qualified instruction
  decoder and one original library's generated entry were removed. Restore
  the pinned source, rebuild, validate the decoder and regenerate checked
  preparation outputs. The pinned source was restored, the decoder rebuilt, and
  all 17 regenerated units, instruction count and unsupported stops match the
  earlier library preparation. The new decoder binary hash differs, so this
  comparison qualifies only that input; wider decoder equivalence remains open.
- [ ] **2. Initialize the real title's runtime.** The last actual GTA startup
  observation stopped at `BinkStartAsyncThread`. The callback-registration
  subset is improved on owned fixtures; actual callback execution, worker
  threads, scheduling, required waits and library lifetimes remain open.
  Advance real, authorized input without patching the game or bypassing
  protections. Capture actual next errors and fix justified semantics.
  A separate original-library diagnostic progressed through FLS registration
  and several source-checked indirect targets. Its v13 run stops at another
  unprepared indirect target (`0x180001040`); the library is not initialized.
  Its command line, locale, module path and CPU profile are explicitly chosen
  for an owned test root, not observations of GTA's actual environment. See
  `JSNOW-OWNED-STARTUP.md` for the limits and receipts.
  This is the alternative native-EXE route. Following the creator's Witcher
  clarification, the immediate product path is the prepared-world provider
  in milestone 3; finishing Bink/EXE startup is not assumed to be its dependency.
- [ ] **3. Bind the actual game state.** Connect the original title's live
  player, mission, vehicle, NPC, physics, input, audio and persistent save
  state through the bridge. The current test-world simulation is not this.
  The new readable-definition retriever inventories common.rpf with its
  Telegram source hash and retains one fragment/damage tuning XML definition;
  the other 528 candidate entries are encrypted. No GTA behavior provider is
  supplied by this data inventory. Research and the remaining implementation
  map are in `JSNOW-RULES-RETRIEVER-20261210.md`.
- [ ] **4. Complete the original scene.** The existing street is partial:
  missing objects, LOD relationships, original shaders, animation and broader
  coverage. Prepare and validate genuine game assets with rights respected.
- [ ] **5. Deliver through Telegram.** Produce a hash-verified game package,
  connect it to the same-account HALLOW library and restore/sync actual saves.
  Preserve the account and existing files; check iOS execution/distribution
  rules for the selected runtime path.
- [ ] **6. Play GTA on the iPhone.** Launch within HALLOW and verify real
  interactive play and saved progress. Record the actual title and device run.
- [ ] **7. Qualify the requested experience.** On real GTA, measure frame
  times, CPU/GPU activity, storage, battery and temperature; compare visual
  output and complete a five-hour session. Record misses and optimize.

Immediate product work is milestone 3's prepared-world state provider and
milestone 4's source scene; the separate native runtime remains milestone 2.
Decoder receipt:
`Reports/local/jsnow-library-fls-20261210/decoder-restoration.json`.
Latest library observation: `Reports/local/jsnow-library-fls-20261210/original-observation-v13/receipt.json`.
Previous project evidence and detailed
limits are in `JSNOW-GTA-PREPARATION.md`, `JSNOW-OWNED-STARTUP.md` and
`JSNOW-GTA-EXECUTION-PLAN-20261210.md`.

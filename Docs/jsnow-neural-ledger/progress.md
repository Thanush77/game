# SDD ledger — plan: Docs/JSNOW-NEURAL-PROTOTYPE-PLAN.md

Design approved 3 December 2026. Inline implementation on isolated branch codex/jsnow-neural-world-20261203.
Pre-flight: Task 1 produces numeric frames/actions; Task 2 consumes four normalized frames plus aligned controls; Task 3 samples transitions at t>=3 and keeps split groups separate. Shapes and 0.05s timestep agree.
Ruling: reuse the exact historical sealed native dylib read-only — no rebuild or modifications to existing engine/game/account state.
Ruling: start with the compact direct predictor control before diffusion — establish action response and complete cost first; this does not claim AAA visual quality. Current creator steering asks for AAA-level training and a compact phone model; suitable labeled GTA data remains required.
Task 1 tests: missing functionality failed first; data, bounded-process and action/split checks pass.
Task 2 tests: missing functionality failed first; corrected a test injecting NaN into an inference tensor and normalized corrupt ZIP errors. Prediction, control gradient, save/restore and rejection checks pass.
Task 3 tests: direction scoring rejects swapped/identical branches; full experiment suite 12 tests passes.
No training, autonomous quality, phone or GTA qualification is yet recorded.

First actual capture: stopped at active lq_e3m1 after seed 11 entered another original level; no training occurred. Diagnostic retained under main Reports/local/jsnow-neural-world-20261203/investigate-seed11-v1.stderr. Ruling: admit valid active original level changes and record map per snapshot instead of assuming map=start forever. Still reject inactive/disconnected/wrong-geometry source.
Fresh review found five material gaps. Regression checks first failed for exited-leader descendant leakage, state identity, invalid-save replacement and level-change admission. Fixed owned-group draining, vanished-temp-name sampling, explicit encoder/filter threads, full checkpoint validation and canonical live-weight identity. Corrupt metadata object roots reject. A Darwin exited-group signal race surfaced in the new suite and was corrected by reaping/checking live owned members before signaling.

2026-12-03 (Claude, user-directed lane): v2 stopped at episode-025 seed 202 because one 20-Hz observation landed mid sign-on (engine step 1482, signon 3, lq_e2m1, server clock 13.6→1.3 s). Reproduced exactly with a per-engine-step trace. v2 also had a latent defect: training episode-010 (seed 11) crossed start→lq_e3m1 at observation 87 and labelled the load as an ordinary control outcome. Ruling: a level change closes the segment; sign-on is skipped; the next segment resumes at the first fully connected frame. 11 new tests (classification, segmentation, reset start state, and a real-engine seed-202 replay, byte-identical across two fresh processes) failed first, then passed; the full suite is 27/27. Boundary frames inspected visually: no loading image is admitted. Test set declared before capture: seeds 201/202/203 random plus 900 left/right/left-repeat. Training raised to 3000 steps (0.22 s/step measured) before any result was seen.

compact-world-v3 (Claude): COMPLETED within budget; dataset complete and verified (33 segments, 6,493 transitions, 3 recorded level changes, identical branch prefix, byte-identical repeat). Model trained (340,715 params, 3,000 steps, 1,165 s). Result NEGATIVE: loses to repeat-last on all 5 held-out correct-control rollouts (seed 201 30 s: 93.6 vs 13.8 MAE); real controls no better than zero/shuffled; collapses to noise within ~5 s (see Reports/local/jsnow-neural-world-20261203/compact-world-v3/FINDINGS.md and rollout PNG). Checkpoint continuation identical. Mac step median 7.8 ms. No phone/Telegram/GTA work; packaging is not justified by this candidate.

compact-world-v4 (Claude): WarpWorldModel + 8-step own-prediction unrolls + context noise + L1, on the re-hashed v3 dataset. Training run hit the 30-min cap at evaluation (contention); added SIGTERM→receipt handling and an --evaluate-weights stage. Eval: 30 s MAE 22.6 (v3 93.6), beats repeat-last in the first second (7.4 vs 8.5) and controls matter there; whole-horizon gates still FAIL; visually smears by ~1 s. Ruling: the deterministic regression baseline is at its useful limit; a generative predictor is next and needs accelerator time beyond this Mac. 30/30 tests.

2026-12-03 (Claude): user chose free Colab/Kaggle GPU (existing Google account). Added prepare_dataset.py and compact-world-v5-data (200x150 training resets: 29,950 transitions; held-out jobs byte-identical to v3; 27 level changes; 4 short segments listed). Added diffusion.py (EDM diffusion world model, context-noise corruption, 3-step deterministic Euler seeded from context bytes; width 64 = 3.3M params, ~2 s/frame on Mac CPU), train_gpu.py (AMP, EMA, resumable numeric checkpoints with hash marker, previews), device-aware NeuralSession/trial evaluation, and JSNOWNeuralWorld_Colab.ipynb. Smoke checks: train→checkpoint→resume on CPU; formal evaluation path end-to-end with a tiny diffusion model (caught and fixed a missing --model diffusion choice). Bundle: Reports/local/jsnow-neural-world-20261203/colab-bundle/jsnow-colab-bundle.zip (973 MB). No diffusion quality result yet.

2026-12-03 17:45 IST (Claude): Colab drive.mount failed twice ("credential propagation was unsuccessful") without the Photos/contacts/messages scopes. Those were not granted. Replaced it with Drive-API access (download bundle by id, SHA-256 checked; 5-min hash-consistent sync back to jsnow/). The user approved the Drive + Cloud consent themselves. On the T4: 10/10 component tests OK; diffusion training at 2.35 steps/s, batch 32; loss 1.38 (step 200) -> 0.042 (step 1600); first checkpoint at step 1402. No quality result yet.
Added verify_run.py (end-to-end tested on a 3-step CPU run: VERIFIED; a 1-byte tamper of a resume archive -> FAILED) and export_coreml.py. Structure-only width-64 export (Reports/local/jsnow-neural-world-20261203/coreml-structure-w64/receipt.json): fp16 mlpackage 6.97 MB; parity vs PyTorch max 2.09 / mean 0.13 RGB levels (CPU_ONLY); 38.7 GMAC per frame (3 Euler steps x 12.9 G); 774 GMAC/s at 20 Hz, ~4.6 TMAC/s at 120 Hz. Arithmetic only, not a phone measurement. It says this architecture is about an order of magnitude too heavy for the <=10% phone-workload target, whatever its quality. Cheaper candidates must come next even if gates pass: latent-space denoising, 1-2 step distillation, lower full-resolution width.

2026-12-03 ~18:30 IST (Claude, user asked to solve the 10x phone-cost gap; searched GitHub, Reddit and HN): two working references reach phone/browser real time with ~5M-parameter models:
- madebyollin "World emulation via DNN": a one-pass GAN-style UNet, ~1 GFLOP/frame, run through ONNX in the browser on an iPhone 13 Pro.
- njkumar's DIAMOND Flappy Bird: 381M -> 5M parameters, latent autoencoder, 1-step EDM; 13.7 FPS in Safari on an iPhone 14 Pro.

Built the `onestep` candidate: onestep.py, train_onestep.py, test_onestep.py (5 tests; 23/23 across the onestep/diffusion/model/data suites), registered in MODELS/trial.py, export_coreml.py --model, verify_run.py (model taken from the receipt). Width 32 = 4.69M params, 0.797 GMAC/frame, 49x below the diffusion model; Core ML fp16 9.5 MB, parity max 0.07 RGB levels; 84-118 ms/frame on this Intel Mac vs 4,258-5,920 ms for diffusion. CPU smoke test: train -> resume -> VERIFIED. Quality unknown; GPU run queued after diffusion in the same Colab session.

## 2026-12-03 ~21:00 IST — storage tests and the single plan

- `storage_lookup.py`: plain lookup of stored real frames (29,950 frames, 603 held-out frames scored) FAILS as a
  replacement for computing: best stored frame 9.37 MAE vs repeat-last 6.13 (one step); 1/16 of the library 11.81.
  Receipt: `Reports/local/jsnow-neural-world-20261203/storage-lookup-v1/receipt.json`.
- `viewcells.py` (synthetic maze, panorama + distance cells, 4-cell re-projection, 20 unseen poses): PASSED the gate
  fixed before the run (MAE <= 6, >= 3x better than no-depth lookup at 0.25 spacing): 3.75 vs 13.35, PSNR 26.4 dB,
  0 holes; 3.83 at spacing 1.0. Residual is one-pixel edge shifts from the point splat (median error < 0.5).
  Receipt: `Reports/local/jsnow-neural-world-20261203/viewcells-synthetic-v1/`. Tests: `test_viewcells.py` (3).
- Colab diffusion/onestep results NOT collected (Chrome JS automation was switched off); state unknown.
- iPhone lane released; the probe app was never built or installed.
- Everything a new session needs is in `Docs/JSNOW-ONE-PLAN.md` (mechanism, JSNOW-1 gates G1-G6, steps W0-W9, limits).

## 2026-12-03 ~21:15 IST — A-to-Z plan as PDF

User asked for one complete A-to-Z plan as a PDF, planning only (no tests, no phone). `Docs/JSNOW-ONE-PLAN.md` was
rewritten as "Time-Shifted Execution" (Recorder with slow clock + software GPU on the Mac, Explorer, Distiller,
Telegram package, Player = state engine + storage renderer + presenter; 20 problem/solution rows; stages 0-8) and
printed to `Docs/JSNOW-ONE-PLAN.pdf` (regenerate: `python3 Docs/jsnow-neural-ledger/make_pdf.py IN.md OUT.html`, then
headless Chrome `--print-to-pdf`). No new measurement. Identical play of a closed title is stated as not promised.

## 2026-12-03 ~22:00 IST — God's Eye (files-only) test

User asked for an upload-time gate ("God's Eye") that learns the game from its files instead of running it, plus one
quick test. `godseye.py` reads LibreQuake's PAK/BSP directly (no engine code), renders with its own software renderer
at the camera poses the earlier engine capture recorded, and compares with the real frames (3D view rows only).
- Run 1 (`godseye-v1`) FAILED the preset gate: 17.2 vs hold-first 17.1. Cause: the reader drew brush entities the
  game does not spawn in single-player (spawnflags & 512) and omitted closed doors.
- Run 2 (`godseye-v2`, same gate, engine spawn rule applied) PASSED: direct-from-files 5.78 MAE (median 3.0) on 96
  held-out start-map frames vs hold-first 17.1 and repeat-last 7.2; stored cube-map cells on a 64x64x32 lattice
  (52 built, 4 per view) 5.84 on 16 frames, 0.5% holes. Other levels (30 frames, no gate) 16.4: one segment 6.3,
  one poor and not yet explained.
- Not drawn: weapon, HUD, flames, monsters/items, view bob. Camera model calibrated on 8 training frames only.
- Tests: `test_godseye.py` (4). Plan and PDF updated: God's Eye is now the main preparation path; the slow-clock
  Recorder is the fallback.

## 2026-12-04 ~21:45 IST — first iPhone measurement, bridge v2, big scene

- Stored-view renderer (`Experiments/JSNOWCells`: Core.swift shared by Mac tools and the iPhone app; proxy mesh drawn once,
  each pixel takes the first of up to six stored views that sees it; packages `.jsnw` from `pack.py`).
- Mac: LibreQuake start level 200 real positions 4.43 MAE (gate 6) from the package, same from Metal. Big ray-traced hall
  (`mac/big/main.swift`, 136 cells, 64 spp, denoised) 3.88 vs a 4096-spp reference (first read 6.33 against a grainy
  512-spp reference). Fresh gameplay through bridge v2 (`bridge_host.c`, `capture_bridge.py`, `bridge.py`; true view,
  tints, engine flash-light rule with light-row packages `--lit`): 5.63 (gate 6), 599 frames, two levels.
- iPhone 17 Pro Max, iOS 27.0.1 (`run_phone.sh replace`, signed with the UITests-Runner profile, user approved):
  big hall at true 2868x1320: 120.0 fps, 0% late, GPU 1.92 ms = 23% busy (6 views), 19% (1 view), CPU 3%, heat nominal,
  5-minute sustained run the same; half resolution 0.81 ms = 8.9% but 110 fps with 9.5% late in that 20 s run (unexplained).
  Off-screen cross-check: hall 1.25 ms native / 0.37 half; game level 0.65 ms native (about 8% at 120 fps) / 0.22 half.
  Pictures on the phone: hall equals the Mac renderer (0.02), game level 4.43 vs the real game. The game level's on-screen
  timed runs did NOT complete (app stopped during its first step; not diagnosed). Receipts: `Reports/local/
  jsnow-neural-world-20261203/package-start-g128/phone-20261204-212424/final/`.
- Three earlier phone attempts crashed at the end of the first timed step (Int(NaN) from MTKView.drawableSize with
  autoResizeDrawable off); fixed by using contentScaleFactor and the drawable texture's size. Their "6%" readings were invalid.
- Simulator rehearsal hung on this Mac and was abandoned. Disk filled once; 18 GB of repeated compiled outputs removed
  from older GTA build folders (record in that folder). User says Codex is out; ownership recorded in AGENT-COORDINATION.
- Not done: moving things drawn (bridge carries them), HALLOW + Telegram integration, any closed title.

## 2026-12-04 ~22:15 IST — real game playable on the iPhone with the stored-view engine

- `Experiments/JSNOWCells` app now links the open engine host for iOS (`jsnow/Phase0/TitleHost.c` + `bridge_host.c` +
  `ThirdParty/build/jsnow-phase0-native-ios-v1/libjsnow_phase0.a`; the stricter `core-ios-v1` build rejects LibreQuake's
  16384-byte colormap). `RulesHost` steps the real LibreQuake rules at 120 Hz from touch input (left stick move, right drag
  look, FIRE/JUMP), takes the true view and flash lights from the bridge, and the stored-view renderer draws.
  Level changes swap packages (start, lq_e2m1 in light-row format); levels without a package show the engine's own 320x200
  picture as a fallback. `run_phone.sh replace play` builds, signs, installs and opens it.
- Measured from the phone's heartbeat in game mode, hub level, internal 1434x660 scaled to the screen: 120 frames/s,
  GPU 0.53 ms/frame = 6.3% busy, heat nominal. At full 2868x1320 the same build read 33-44% busy, so game mode uses half
  internal resolution (the level's stored views are far coarser than the screen). Shader now reads colour from one view only.
- Not verified by me: how the controls feel, sound (none), anything visual on the phone screen. Not drawn: weapon, monsters,
  doors as moving things, status bar, screen tints on the phone. Only two levels have stored views.

## 2026-12-04 ~22:50 IST — gun across the bridge (reference renderer)

- `bridge_host.c/.h` now also report the gun's origin, angles and engine light level, and each visible thing's light level
  (`R_LightPoint`). `godseye.load_model` reads the game's model files; `godseye.draw_model` draws a model with the engine's
  own turn and light rule. `bridge.py play --content` composites the gun (numpy, on the Mac) before screen tints.
- Fresh gameplay seed 777: 5.41 MAE (start 5.30, lq_e2m1 5.57; gate 6), from 5.63 without the gun. Visual check: gun in the
  right place and shape. Known differences: no back-face culling yet (an orange flash polygon shows through on some
  frames), status bar not drawn, lq_e2m1 floor looks lighter in ours on some frames (suspect: a screen tint applied
  that the engine does not show; not diagnosed).
- Not yet in the Metal renderer or on the phone: gun, monsters, flames, doors, tints, status bar.
- Level packages building in the background: lq_e3m1 (671 cells), then lq_e1m1, lq_e4m1 (`package-more-levels.log`).

## 2026-12-04 ~23:55 IST — moving things, 30/s rules, GPU preparation, God's Eye in the app

- **Moving things in the phone renderer** (`Experiments/JSNOWCells/Sources/Core.swift`: `PakFiles`, `ThingModel`, `ThingRenderer`,
  `thingLight`, `tintPair`). Gun, flames and monsters are drawn every frame from the game's own model files with the engine's
  own rule (turn with reversed pitch, light per corner from the floor light plus flash lights, colour from the light table,
  back faces hidden, affine texture). Screen tints are one multiply-add in both shaders. Replay of fresh gameplay on the Mac
  with this code: **5.32** (limit 6; 5.63 with no moving things). Receipt `bridge2-seed777/play-metal-things/`.
  Not drawn yet: doors and other level pieces that move (still stored closed), sprites, the status bar.
- **Rules at 30 steps a second, picture at 120** (`App.swift`: `RulesHost`, `Game.stepGame`). Positions are blended between the
  last two steps; the look direction belongs to the display side (`jn_bridge_set_angles` / `jn_bridge_get_angles` in
  `bridge_host.c`), so turning never waits for a step; turns the engine makes itself (teleporters) are adopted. Sound from the
  rules side is played (`SoundOut`). `jsnow/Phase0/TitleHost.c` is NOT changed (HALLOW's build pins its bytes): the test app
  compiles a copy that also accepts 30. Phone, user playing, half internal resolution: 120.0 FPS, GPU 0.53 ms = 6.3% busy,
  rules 1.28 ms per step (about 3.9% of one core), sound on. Receipt `phone-20261204-232539/play-status.json`.
- **Preparation on the GPU** (`mac/prepare/main.swift`, `pack.py build --gpu`). Hub level: 262 s -> 15 s; 99.6% of texels
  identical to the CPU package; picture check against the real game unchanged at 4.43. `lq_e1m1` (1057 lattice points,
  40,729 triangles) in 95 s, `lq_e4m1` (858) in 85 s; before, 671 points took about 45 minutes.
- **God's Eye inside the app** (`Sources/Prepare.swift`: `LevelFile`, `ViewPreparer`, `GodsEye.prepare`). Level reader, reachable
  lattice, open-space map, shape and stored views in Swift + Metal. Checked on the Mac against the Python reference for `start`
  and `lq_e1m1`: same lattice points, same open-space map, same shape, stored views byte-identical; picture check 4.43.
  Receipt `prepare-swift/compare-with-python.json`, `prepare-swift/image-gate.json`. The app now prepares a level on the phone
  when the player enters one that has no package, and can start from game files alone (`-hallow` start mode).
- **Benchmark bugs found and fixed**: (1) it ended at the first scene without a camera path, which is why the hub level was
  never timed in earlier runs; (2) a scene loaded from inside a frame made the path position negative and crashed
  (`phone-20261204-232539/crash.ips`, index out of range in `followPath`).
- **On-screen GPU time is not a stable measure on this phone**: the same hall scene read 1.9 ms, 2.2 ms, 3.5 ms and 5.0 ms in
  different runs and steps, while the off-screen time (GPU working without pauses) stayed near 1.0 ms. The phone slows its GPU
  when the work is light. Both numbers are reported from now on and named for what they are.
- Mac tests re-run: `test_godseye` 4, `test_pack` 4, `test_viewcells` 3, all pass (one regression from `--gpu` found and fixed).

## 2026-12-05 ~01:30 IST — doors and lifts live, wider reach, engine inside HALLOW, final phone run

All on LibreQuake (open game). Picture limit 6.0, unchanged.

- **Doors, lifts, buttons, platforms** are left out of the stored views and drawn live where the rules report them; item boxes
  (`maps/b_*.bsp`) are drawn too. Real recorded play on the Mac: doors opening in `lq_e0m5` 2.32 (stored closed, the old way: 9.29,
  FAILED); 599-frame replay 4.85 (was 5.32).
- **Wider reach**: stored views also where a player rides a lift, falls off a ledge, swims, or stands in slime or lava. Places:
  start 201 to 204, lq_e3m1 671 to 2018, lq_e1m1 1057 to 1336, lq_e4m1 858 to 1531, lq_e0m5 111 to 1956, lq_e2m1 54 to 61.
  Lift ride in `lq_e3m1`: 4.33 (before: 26.58, FAILED). Of its 200 frames, 140 with the player alive: 2.63; 60 dead in lava: 8.28
  (the game's wavy picture under liquid is not reproduced; that part alone would fail).
- **Camera roll** added (death view, hit tilt). **No texture is created while playing** any more: all stored-view memory is made at
  the start. Largest level before: 97 to 107 frames/s, up to 23% late; after: 120.0, 0.00%.
- **Final phone benchmark** `phone-20261205-005515`: every test 119.9 to 120.0 frames/s, late 0.00 to 0.08%. Cost at full speed:
  hall 0.88 ms (11%) full resolution, 0.15 ms (2%) half; lq_e3m1 1.83 ms (22%) full, 0.57 ms (7%) half; with 300 characters
  2.11 ms (25%) full, 1.20 ms (14%) half. Level prepared on the phone and drawn by the phone, 200 positions: 4.43.
  On-phone preparation: start 204 places 3.7 s; lq_e1m1 1336 places 25.0 s, 328 MB.
- **Engine inside HALLOW**: `StoredViewPlayerController` follows the first player's contract (Exit = save + pause, Continue =
  resume, start = load the save). `build_hallow_unified_app.py --stored-view-engine`: `hallow-stored-views-v2` PASS (unsigned, not
  installed). v1 is INCOMPLETE because engine sources were edited during its build; never edit sources while that build runs.
- **HALLOW rehearsal** on the phone in the test app, final build, `phone-20261205-011021`: 7 of 7. The earlier attempt
  (`phone-20261205-003133`) failed check 7 (72 units against a limit of 48) because the test pressed Exit while running; the test now
  stands still first. The limit was not changed.
- **Long automatic play** added (`run_phone.sh replace longplay MINUTES`, judged by `longplay_table.py`, gates fixed in that file
  before the first run). 3-minute trial `phone-20261205-011429`: 119.9 frames/s, 0.05% late, graphics chip 7.8% busy, rules
  1.66 ms a step, heat normal: PASSED. The test-app code moved out of `App.swift` into `Sources/TestApp.swift`, so the test app can
  change without touching a file HALLOW's build pins.
- Not done: HALLOW with the engine installed on the phone and a live Telegram run; sprites; status bar; wavy picture under
  liquid; pieces that turn; animated button faces.

## 2026-12-05 ~10:20 IST — HALLOW v3 signed; first five-hour run cut off at 140 minutes

- `hallow-stored-views-v3` PASS (final sources, engine included); `hallow-stored-views-v3-signed` SIGNED, NOT INSTALLED.
- Long play `phone-20261205-012122` (LibreQuake, real rules, automatic player, `lq_e3m1`): asked 300 minutes, ran 140.5. The Mac was
  on battery; at 03:45 it hit 2% and slept, the phone lost USB power (charging state 2 to 1 in the last two lines) and the test ended.
  **FAILED: did not run the full time.** For the 140 minutes: 119.9 frames/s, 0.07% late, graphics chip 7.9% busy, rules 1.70 ms a
  step, heat normal in every second, free memory flat, 371 deaths and restarts by the game itself. To repeat: Mac on its charger.

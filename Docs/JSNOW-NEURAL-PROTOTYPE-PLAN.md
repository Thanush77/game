# JSNOW neural prototype implementation plan

> **For agentic workers:** Use superpowers:executing-plans to implement these
> tasks sequentially. The creator approved the design on 3 December 2026.

**Goal:** Produce a trained, action-conditioned autonomous 3D-image predictor,
with controlled evaluation and a restorable neural checkpoint.

**Architecture:** Capture the already qualified local LibreQuake adapter in
fresh processes. Train an original compact recurrent image predictor; evaluate
its own generated history against held-out real outcomes and simple baselines.
This is the direct-prediction control for later diffusion experiments, not a
GameNGen reproduction or GTA/phone qualification.

**Tech stack:** Python, existing CPU PyTorch/NumPy/Pillow environment, existing
sealed native title adapter. No new dependency, model or game download.

**Spec:** `Docs/JSNOW-GAMENGEN-DESIGN.md`.

## Global constraints

- Two CPU threads, 2 GiB process-group RSS, 1 GiB new artifacts, 30 minutes.
- Fresh isolated output; no account, original game, save or app changes.
- Explicit 160×96 RGB images, four-frame context, 20-Hz source observations.
- Seven action fields: move x/y, look x/y, fire, jump, elapsed seconds.
- CPU timing is Mac timing, not iPhone inference/FPS/energy evidence.
- All gameplay/phone/RTX-5090/120-FPS/10%-usage/thermal flags remain unqualified.

## Review focus

- Neighboring frames leaking across training/test boundaries: split by reset seed.
- An action-insensitive model: include zero/shuffled/opposite controls from the same history.
- Teacher images leaking into rollout: inference accepts only initial context and future actions.
- Untrusted checkpoint arrays: bounded ZIP/NPY shapes, no pickle, finite values and identity checks.
- Resource exhaustion or abandoned children: supervise only this trial's process group and retain its stop reason.

## Task 1: trajectory contract and actual source capture

Files: `Experiments/JSNOWNeuralWorld/data.py`, `capture.py`, `bounded.py`,
`test_data.py`. Interface: `validate_episode(frames, actions)`;
`load_episode(path, expected_sha)` returns frames/actions; collector writes a
manifest of source hashes, reset seeds, split identity and actual snapshots.

- [ ] Write tests rejecting wrong frame/action types/shapes, NaN/range/timestep
  errors, mismatched transitions, tampering and oversized/unsafe arrays.
- [ ] Run tests before implementation and observe missing-function failures.
- [ ] Implement bounded arrays and capture from the unchanged sealed dylib/PAKs.
- [ ] Collect independent training/test seeds and same-seed left/right branches.
  Repeat one branch in a fresh process and compare all frames and snapshots.
- [ ] Run the task tests; retain actual capture hashes and reset limitations.

## Task 2: original recurrent predictor and neural persistence

Files: `model.py`, `test_model.py`. Interface:
`WorldModel.forward(context, action, hidden)` → `(next_frame, next_hidden)`;
`rollout(model, context, actions)` accepts no teacher frames;
`save_state(path, model_hash, context, hidden, tick)` and matching load reject
corrupt/incompatible state and preserve the previous valid destination.

- [ ] Write and run failing shape, finite-output, action-gradient, autonomous
  continuation and checkpoint identity/corruption tests.
- [ ] Implement a compact convolutional recurrent predictor with an image
  residual decoder; small width is a resource-bounded baseline, not a quality claim.
- [ ] Implement safe checkpoint arrays and atomic replacement.
- [ ] Run all component tests. Exact continuation establishes codec/numerical
  behavior on this backend, not semantic object permanence.

## Task 3: bounded training and held-out autonomous evaluation

Files: `trial.py`. Reuses Tasks 1/2; supervised child stages run sequentially.

- [ ] Train with whole-episode splits, actual synchronized actions and short
  generated-history unrolls. Keep raw loss history, source/model/data hashes.
- [ ] Evaluate 600 future frames (30 simulated seconds) after four initial
  frames, with no teacher refresh. Compare repeat-last, zero/shuffled controls
  and actual paired left/right outcomes. Do not qualify from pixel loss alone.
- [ ] Save midway, reload, and verify identical generated continuation.
- [ ] Export labeled comparison videos and a raw receipt with model size,
  complete step timings, resource measurements and honest quality results.
- [ ] Fresh reviewer examines the complete code and evidence; resolve material
  findings, publish the new files back to the current project, and update its
  engineering log. No Git merge/push or app installation is selected.

## Execution rulings

- Work in `/tmp/hallow-jsnow-neural-20261203`, referring read-only to the main
  project's ignored historical engine/assets via explicit paths. Publish only
  this experiment's new files after verification. Existing dirty work is untouched.
- Use direct execution in this session; the user's design approval is sufficient
  to start the authorized implementation without another approval cycle.
- Preserve the full trained output even if quality is inadequate. A scientifically
  negative model result is not to be relabeled a successful game.

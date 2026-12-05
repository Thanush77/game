# JSNOW neural-world experiment

An original compact recurrent next-frame predictor with player-control inputs.
This is the **direct-prediction baseline** for the approved GameNGen-inspired
research path. It is not GameNGen's diffusion architecture, an RTX replacement,
an AAA model, or a playable HALLOW feature.

`capture.py` uses the existing sealed local LibreQuake native adapter. It records
real 160×96 images, seven aligned controls and actual world snapshots. Each reset
starts a new process with a controlled C random seed and input prefix. Training
and evaluation use different reset groups. A repeated held-out branch must match
all recorded images and observable snapshots; this is not a full game-memory
snapshot proof.

Original level changes (a portal to another map, or a same-map reload that
restarts the server clock) split a capture into continuous same-level
**segments**. Sign-on observations are skipped (at most 40), the action that
spans the load is not a training transition, and the next segment starts at the
first fully connected frame. Segments under eight transitions are listed as
dropped, not kept silently. Inactive, unnamed, wrong-geometry, never-completing
sign-on, or a sign-on drop without a level change still stop the capture.
Each reset must begin fully connected on `start`. Paired branches must remain
one full-length segment. Data splits use the reset group, so every segment of a
reset stays on the same side. Rollouts use each held-out segment's real length;
the 30-second gate needs at least one full-length held-out segment.

`model.py` predicts an RGB residual and a convolutional recurrent state. After
four conditioning images, `NeuralSession.step()` has no engine or teacher-image
input. Neural checkpoints retain history, recurrent state, tick, package identity
and a digest of the actual model weights. They do not implement semantic object
memory, missions, audio, or original-game save compatibility.

`data.py` validates numeric ZIP/NPY arrays before loading, rejects pickle/object
data, and atomically writes valid state. `bounded.py` supervises a newly owned
process group; sampled time, RSS and output-size limits may have short sampling
overshoot. It never selects or terminates unrelated processes.

`trial.py` collects, trains on CPU, reloads numeric weights, generates held-out
30-second trajectories, tests zero/shuffled/opposite controls and save/restore,
and exports labeled comparisons. Inspect every outcome in `receipt.json`;
training completion, distinct images and nonzero action gradients do not establish
usable gameplay. The videos are silent 20-Hz source/model comparisons.

Use the existing local environment (Torch 2.2.2, NumPy 1.26.4, Pillow available)
and the unchanged source adapter/content recorded by the historical preparation:

```sh
Reports/local/jsnow-graphics-preview-20261201/neural-env/bin/python -B \
  -m unittest discover -s Experiments/JSNOWNeuralWorld -p 'test_*.py'

Reports/local/jsnow-graphics-preview-20261201/neural-env/bin/python -B \
  Experiments/JSNOWNeuralWorld/trial.py --source-root . \
  --output Reports/local/jsnow-neural-world-20261203/compact-world-NEXT \
  --steps 800
```

The output must be fresh. The supervised trial caps are two PyTorch CPU threads,
2 GiB process-group resident memory, 1 GiB new artifacts and 30 minutes. Capture,
training, inference and video encoding occur sequentially. No phone, network
account, new model download, paid service or game-file modification is involved.
Mac inference milliseconds do not qualify phone frame rate, energy or heat.

## Diffusion world model and GPU training (developer-side)

`diffusion.py` is an original compact EDM-style diffusion world model in the
GameNGen/DIAMOND family. It predicts the next frame from four context frames
and the current control. The context is noise-corrupted during training
(GameNGen-style), and sampling uses three deterministic Euler steps whose noise
is seeded from the context bytes, so `NeuralSession` save/restore continues
identically. Width 64 has 3.3 M parameters (13 MB); Mac CPU takes about 2 s per
frame, so training and formal evaluation run on a GPU.

Per supported title this runs once, on our side. HALLOW users never train.

1. `prepare_dataset.py --episodes 200 --steps 150` captures a larger verified
   dataset. The held-out jobs are byte-identical to earlier trials.
2. Upload `jsnow-colab-bundle.zip` (code + data, no game/account/save files) to
   Drive `jsnow/`. Open `JSNOWNeuralWorld_Colab.ipynb` on a free T4 runtime.
3. `train_gpu.py` trains with AMP and EMA. It checkpoints to Drive every 10
   minutes as numeric arrays only, plus a `train-step.json` hash marker, and
   resumes after disconnects. The notebook reaches Drive through the Drive API
   (`auth.authenticate_user`), not `drive.mount`: the mount path failed with
   "credential propagation was unsuccessful" unless Photos/contacts/messages
   scopes were also granted. Outputs sync to `jsnow/` every 5 minutes, and only
   hash-consistent checkpoint snapshots are uploaded. It also writes preview rollouts.
4. `trial.py --child --model diffusion --evaluate-weights … --device cuda`
   applies the same gates as v3/v4. Colab runs are not under `bounded.py`
   (Linux `ps` differs); their receipts say so implicitly by device name.
5. `verify_run.py --run … --eval … --data …` checks the returned run on the
   Mac: marker hashes, weights hash across receipts, data and source hashes,
   strict numeric weight load, and a CPU spot rollout against repeat-last.
   Any mismatch makes the verdict FAILED.
6. `export_coreml.py --weights … --out …` exports one whole frame (all Euler
   steps) as an fp16 Core ML package. Noise is an input, so the host owns the
   seeded RNG. It records parity with PyTorch, MACs per frame and Mac timing.
   Mac timing is not an iPhone measurement.

## One-pass phone-budget candidate (`onestep`)

The width-64 diffusion model costs 38.7 GMAC per frame (three UNet passes). That is about 10x
over the phone-workload target, whatever its quality. `onestep.py` follows the published
single-pass recipe family instead. The reference point is Ollin Boer Bohan's "World emulation
via DNN" (2025): about 5M parameters, about 1 GFLOP per 192x256 frame, L1 plus adversarial loss,
and multi-scale noise. A DIAMOND-style model was also shrunk from 381M to about 5M parameters to
reach 13.7 FPS in Safari on an iPhone 14 Pro (njkumar, 2025).

- One generator pass per frame, with no denoising loop.
- An asymmetric UNet: a strided encoder, residual blocks at 6x10 and 12x20, and a reduced
  full-resolution decoder block. The action uses FiLM conditioning.
- One full-resolution noise input, pooled to each scale. The host seeds it from the context
  bytes, so restored sessions continue byte-identically.
- The output is the last frame plus a zero-initialized residual, so the untrained model is
  exactly repeat-last.
- `train_onestep.py` trains with L1 plus a hinge adversarial loss from a conditional patch
  critic, ramped in after 2k steps. It does 4-step rollouts on the model's own predictions over
  corrupted history, keeps an EMA of the weights, and saves resumable hash-marked checkpoints.

| width | params | GMAC/frame | vs diffusion w64 | Core ML on this Intel Mac |
|---|---|---|---|---|
| 16 | 1.19 M | 0.21 | 185x less | — |
| 24 | 2.26 M | 0.44 | 89x less | — |
| 32 | 4.69 M | 0.80 | 49x less | 84–118 ms (diffusion: 4,258–5,920 ms) |

These are arithmetic counts and Intel-Mac timings, not iPhone measurements. Quality is unknown
until the GPU run and the formal evaluation.

## Where to continue

Read `Docs/JSNOW-ONE-PLAN.md`. `viewcells.py` is the reference re-projection for step W4; `storage_lookup.py` is the negative control.

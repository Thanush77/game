# AAA-level learning and the phone workload

3 December 2026. Creator steering during implementation: train toward GTA or
other demanding AAA environments, and preserve the low-phone-workload target.

Training and playing are different workloads. The selected design permits
one-time preparation on the Mac. The trained model then performs inference
inside HALLOW on the iPhone; that inference uses physical CPU/GPU/Neural Engine
resources and must be counted. Telegram stores packages and checkpoints.
It does not supply the model's computation. Training on larger data does not
by itself determine how much phone work will be needed.

The proposed large-teacher/small-student route is to learn rich behavior and
appearance during preparation, then train a compact predictor to reproduce the
useful results. A candidate passes only if both its generated behavior/quality
and total phone cost are acceptable. Distillation can lose information; it is
an experiment, not a guarantee of RTX 5090 quality, 120 FPS or ≤10% usage.

## A reference already trained with GTA-level material

[Matrix-Game 2.0's author project](https://matrix-game-v2.github.io/) reports a
data pipeline spanning Unreal Engine and GTA5, approximately 1,200 hours of
annotated video, frame-level input conditioning and released weights/code.
Its reported 25 FPS is a desktop accelerator result, not our phone result.
[The paper](https://arxiv.org/html/2508.13009v1) describes synchronized GTA5
image/control recording and teacher-to-causal-student distillation.

The inspected
[pinned implementation](https://github.com/SkyworkAI/Matrix-Game/blob/51913b2bfa78a6d54de912b8348b1d318f4d36e2/Matrix-Game-2/README.md)
lists a tested Linux/NVIDIA setup with at least 24 GB GPU memory and 64 GB RAM.
That is not the current Intel Mac or iPhone. A public checkpoint link does not
establish that its complete training corpus is public, suitably licensed for
our use, or runnable/distillable on available resources. No large weights,
datasets, extra hardware or hosted service were acquired by this research.

## What to establish before a GTA-specific training claim

- [ ] Obtain suitable legitimate paired images/actions, or a usable licensed
  teacher and a way to evaluate it within the no-purchases/no-live-host limits.
  An installed-game archive or an unlabelled recording is not that corpus.
- [ ] Validate and bind the actual control convention, timestamps, frame order,
  initial state, content terms, model terms and held-out scene/episode splits.
- [ ] Cover driving/turning/stopping, disocclusions, collisions, on-foot actions,
  characters, lighting/weather changes and persistent return visits. Label
  actual supported coverage rather than claiming every AAA game.
- [ ] Compare a larger teacher and the compact student on the same unseen
  action sequences, including long autonomous rollouts. Report lost detail,
  incorrect actions and failures; neither good one-frame loss nor nice footage
  qualifies a usable generated world.
- [ ] Run the compact candidate inside HALLOW and measure complete inference,
  copies, reconstruction, audio, networking, display, memory and energy. CPU
  percentage is not a proxy for GPU/accelerator power or whole-chip usage.

The first local LibreQuake experiment builds the synchronized-data, autonomous
prediction and neural-checkpoint machinery. It is not the AAA training stage
and cannot establish GTA-level visuals. Its scope remains explicit in every
receipt and preview. The original GTA compatibility state and user data remain
untouched while this newly approved approximate neural route is investigated.

# JSNOW: an interactive neural game world

3 December 2026. Design and research, not a trained model or gameplay result.

The creator requests a GameNGen-like system with an RTX 5090 quality target and
answers the key scope question: **“Accept an approximate AI-generated version.”**
This permits investigating a learned replacement for original game behavior.
It does not establish universal AAA support or permission to call generated
behavior the original GTA executable. The existing compatibility work and all
game/account/save data are retained. This task selects a separate experimental
neural path; it does not turn on GTA Play in HALLOW.

The intended flow remains HALLOW → connect Telegram → prepare/upload → Play →
synced progress. Telegram holds private packages and saves. Model inference
runs inside HALLOW on the iPhone. One-time Mac preparation remains allowed;
there is no live external rendering host or paid resource. Necessary downloaded
model data, working memory and bounded caches must be counted as phone usage.

## What the research actually establishes

[GameNGen's paper, revision 2](https://arxiv.org/html/2408.14837v2), describes
action-conditioned diffusion: previous images and controls predict subsequent
images. Its DOOM experiment reports 20 FPS on a TPU; a distilled single-step
variant reaches 50 FPS with a quality tradeoff. The images are 320×240, padded
to 320×256. Training used 70 million examples and 128 TPU-v5e devices. The paper
explicitly calls the simulation inexact and discusses limited memory and
inconsistent behavior. This is evidence for interactive learned simulation,
not an iPhone/GTA/120-FPS result. The
[author project](https://gamengen.github.io/) links research and demonstrations;
the inspected page supplies no downloadable implementation or trained model.
That observation is not an exhaustive claim that no release exists elsewhere.

[DIAMOND's pinned CS:GO branch](https://github.com/eloialonso/diamond/tree/851cefb497733d27f1b85c804104638765860fca)
does release a playable world-model implementation and identifies downloadable
weights. Its README describes 1.5 GB of model weights, 87 hours of training
gameplay, and a training configuration taking 12 days on an RTX 4090. The
higher-quality configuration is reported at 10 FPS on an RTX 3090. These are
upstream reports, not measurements here. Its source is MIT licensed; checkpoint
and underlying content terms require separate review before use or redistribution.
Do not run its general requirements install, which also includes Atari tooling,
or fetch its roughly 660-GB source dataset for this project.

[NVIDIA's RTX 5090 specifications](https://www.nvidia.com/en-us/geforce/graphics-cards/50-series/rtx-5090/)
describe a hardware GPU, including 32 GB of GDDR7 memory. A learned game's
appearance cannot be converted into an equivalent GPU specification. Here,
“RTX 5090-like” means an eventual visual-quality comparison against a declared
reference game, scene, resolution and settings, with latency and frame counts
reported separately. It is an unqualified target.

## Approaches and the selected engineering proposal

| Approach | What it offers | Why select or defer it |
|---|---|---|
| Reproduce the full GameNGen experiment | A close research-method reference | The reported training/inference resources do not fit the current free, local preparation and phone budget. Defer full reproduction. |
| Start from DIAMOND's full CS:GO model | Available code and a trained interactive reference | Useful for inspecting action conditioning and rollout behavior; it is not GTA, mobile optimized, or a universal game converter. Treat it as a reference rather than the shipping runtime. |
| Build a compact JSNOW world model with saved memory | A model we can size, train and deploy for HALLOW | **Recommended.** Start with one bounded, labeled 3D environment, then qualify a GTA-specific model when suitable training data exists. Savings and quality must be measured. |

The compact design is an engineering proposal, not a claim of scientific novelty
or an already demonstrated path to all AAA games. Approximation is now allowed;
controls must still matter, the world must remain usable, and the product must
identify the experience as a neural simulation.

## The runtime we would build

1. **Action input.** HALLOW samples controls and records their ordering and
   duration. The model receives normalized movement/look axes, buttons and the
   elapsed simulation time. Opposite inputs from the same starting state must
   produce meaningfully different, appropriate outcomes.
2. **World memory.** Keep a compact recurrent state and a persistent object/event
   ledger, rather than relying only on the last few pictures. The ledger records
   objects and events in the generated world, such as a moved vehicle or opened
   door. Learning useful updates is a separate required implementation; merely
   adding a tensor or ledger does not solve memory or collision consistency.
3. **Frame prediction.** A small action-conditioned model predicts the next
   visual latent and memory update. A decoder generates the next image. Initial
   experiments compare a direct recurrent predictor with a one/few-step diffusion
   predictor, at the same data, resolution and total timing scope. Select on
   long-rollout quality and cost, not architecture fashion.
4. **Appearance reconstruction.** A separate, measured reconstruction stage may
   increase output resolution. It cannot manufacture verified game detail or
   certify original max settings. The previous REGEN/color-preview work is not
   a world model: it required the original game image at every step.
5. **Audio and interface.** Audio events and HUD values must come from the
   generated world's state. Screen-only prediction does not supply synchronized
   sound, menus, missions, pause, death/restart or persistence automatically.
   Begin with explicit supported events and visible unsupported states.
6. **Save/restore.** Save model/package identity, recurrent state, object/event
   ledger, random-generator state, timestep and action position. Version the
   checkpoint and upload through existing Telegram save storage. These are
   **JSNOW neural saves**, not guaranteed-compatible original GTA save files.
7. **Phone deployment.** Export a qualified compact candidate to Core ML and
   use HALLOW's existing input/display/audio/lifecycle integration. The signed
   app contains runtime code; Telegram packages contain validated model data.
   Inspect device operator placement rather than assuming Neural Engine support.
   GPU/CPU/accelerator work, copies, memory, networking and display all count.

[Apple documents stateful Core ML models](https://apple.github.io/coremltools/docs-guides/source/stateful-models.html)
from iOS 18/macOS 15. Explicit state inputs/outputs are also an option. Core ML
state is computational memory, not a proof that the model remembers the world
correctly. Its availability does not establish low power or 120 FPS.

## The critical missing input: actions paired with outcomes

The creator reconfirms AAA-level training during implementation. See
[large-teacher/small-phone-model requirements](JSNOW-NEURAL-AAA-TRAINING.md),
including the newly inspected GTA5/Unreal-trained Matrix-Game 2.0 reference.
This does not turn the small pipeline experiment into GTA training.

An uploaded game archive is not a training set of what happens after each
control. A short unlabelled GTA video is not one either. The existing six-second
appearance preview has neither an action log nor counterfactual branches.
The GTA startup trace has no interactive GTA images to train from.

For every training episode collect images, synchronized actions, timestep,
reset/termination events, source/content identity and capture settings. Include
turning, stopping, reversals, interactions, collisions, disocclusions and return
visits. Split entire episodes/initial conditions, not neighboring frames from
one video. Keep a sealed set of paired branches from the same initial state for
testing action response. A branch must start from a verified identical engine
reset/checkpoint and random state; recording two different play sessions is
not a controlled branch. Retain actual outcomes for both actions. If a title
cannot reproduce its initial state, report that limitation and do not certify
the branch comparison. Exact observable state, where available from an open
source game, is supervision; it must not be secretly supplied during autonomous
inference.

The available LibreQuake source/native adapter can produce controlled 3D
trajectories legally and locally. Its previous native gameplay proof does not
qualify a new learned model. Use it only to establish the new learning/data
pipeline, clearly labeled LibreQuake. A GTA-specific learned world needs
suitable legitimate GTA action/outcome data or an independently constructed,
licensed environment. Obtaining that corpus is a prerequisite; no current
source of sufficiently broad GTA data has been established. Do not download
random repacks, invent action labels from an unlabelled clip and call them
ground truth, or announce automatic conversion of arbitrary uploaded games.

Preparation may run while upload proceeds, but finishing file transfer does
not establish that learning has finished. Enable neural Play only after its
model package is actually ready. No new manual user steps are selected; the
time needed for first preparation must be measured and shown honestly.

## Experiments and acceptance checklist

The numbers below are **proposed experiment gates**, not measured results or
a probability of success. Reject a cheaper model if it only repeats images or
forgets controls. Do not call a short prototype GTA or universal AAA support.

- [x] Recheck the Invention PDF and current GTA checklist.
- [x] Research GameNGen and an inspectable released interactive reference.
- [x] Confirm that approximate AI-generated behavior is acceptable.
- [ ] **Data:** collect source-bound episodes and held-out action branches;
  verify timings, shapes, hashes, episode boundaries and content provenance.
- [ ] **Learning:** train a small model on the Mac with bounded RAM/CPU/disk.
  Proposed initial grid: 160×96 RGB, four image/action observations, 1–4 million
  parameters; these are starting experiments, not a fixed shipping specification.
  Initial Mac trial caps: two CPU threads, 2 GiB process resident memory, 1 GiB
  new artifacts and 30 minutes wall time. A supervisor must enforce the caps.
  Log actual duration, peak memory and complete model size. No paid training.
  These caps limit the experiment; they do not imply successful training or
  adequate visual quality within the budget.
- [ ] **Autonomous rollout:** after initial conditioning, run 30-second held-out
  control sequences using the model's own outputs, without real-game image
  refreshes. Compare repeat-last-frame, action-disabled and shuffled-action
  baselines. Report failure sequences, semantic outcomes and uncertainty;
  one-step pixel loss alone cannot pass this gate.
- [ ] **Persistence:** checkpoint, close/reopen, restore and continue; check
  model/state identity, player control, object permanence and event consistency
  after leaving a location. Corrupt, oversized and incompatible checkpoints
  reject without destroying the last valid save.
- [ ] **GTA coverage:** establish a suitable corpus and separately qualify a
  bounded GTA-like area and actions. Add driving, collisions, characters,
  interactions and progression with explicit supported coverage. Approximation
  does not justify claiming every mission, location or modern AAA title.
- [ ] **Phone:** export the candidate, check numerical conversion error and run
  its autonomous controls inside HALLOW. Report the game/model identity clearly.
  Use the existing account/container; do not replace or erase user data.
- [ ] **120-FPS delivery:** measure input → state update → generation →
  reconstruction → drawable. The full 120-Hz interval is 8.333 ms. Report fresh
  model-generated frames, interpolated frames and repeated frames separately.
  A 30-Hz model displayed/interpolated at 120 Hz is not a 120-Hz world simulation.
- [ ] **Quality and heat:** compare declared scenes to a named PC reference;
  measure input latency, visual artifacts, consistency and subjective quality.
  Report process CPU seconds / wall seconds × 100 as percentage of one core,
  and additionally divide by logical core count for a normalized CPU figure.
  Report GPU activity, accelerator activity, memory and energy independently.
  A low CPU percentage cannot certify ≤10% chip power or total phone usage.
  Until a denominator and an observable method are fixed for a claimed aggregate
  percentage, leave that aggregate unqualified and publish the component data.
  The ≤10% target must not hide work on another unit. Attempt six continuous hours only after shorter gameplay is
  stable, retaining thermal state, power/battery and frame-time logs. An ambient
  temperature/brightness/network-controlled comfort test remains necessary.

## First implementation deliverable

Build the source-bound trajectory collector and one compact autonomous predictor
on the existing open 3D title. Deliver an input-controlled rollout, action-ablation
comparison, full timing/memory receipt and a restorable neural checkpoint. This
is a new learning experiment, not another original GTA startup replay. If the
candidate only copies frames or ignores actions, change the model/data rather
than relabeling it as gameplay. Keep the original runtime and its readiness
guards intact while this separate route is evaluated.

Current result: a researched design with a newly authorized approximation
contract. No model was trained, no neural game was installed, and no graphics,
frame-rate, battery or thermal target was qualified by writing this document.

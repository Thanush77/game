# Research proposal: a Telegram-backed game capsule on an approved Cocoon worker

2026-10-24. User asks for an inventive route worth testing. This is a research
proposal, not a deployed Cocoon feature, a novelty guarantee or GTA success.
Client integration stays parked; this work addresses provider execution.

User subsequently authorized testing now and iPhone USB later. The original
local Metal compute control now passes900hardware-encoded frames and900hardware
decodes, with independent pixel/depth and sanitizer checks. CUDA/provider
execution is still NOT RUN. The portable source bundle is prepared and its
no-CUDA refusal tested. See [instructions](../CloudGaming/computeProbe/README.md)
and [evidence](../Reports/compute-graphics-20261024.json). No USB request yet.

## The idea

Add a provider-approved game-worker class to Cocoon. It loads a verified
runtime/game package from Telegram, leases CPU/RAM/GPU/working storage on one
worker for the session, runs the game there, and sends compressed video/audio
directly to HALLOW. Input travels back to that worker. Save checkpoints return
to Telegram. The phone never installs the game or executes game simulation.

The research question is how to make Cocoon's confidential GPU environment
support a real graphics workload, rather than assuming AI throughput implies
game support. Test two routes in order:

1. **Native graphics on a suitable confidential GPU.** NVIDIA's documented
   confidential-VM hardware now includes RTX PRO 6000, and its Server Edition
   product documents graphics and NVENC capabilities. Ask the Cocoon operator
   whether this exact server SKU, CPU TEE, driver/firmware and worker image can
   be approved. Then test graphics and encoding inside the actual confidential
   configuration. These separate advertised features do not establish that
   they operate simultaneously in CC mode. Use one full GPU first; do not assume
   that MIG, CC and graphics/encoding can be combined.
2. **A CUDA graphics backend if native graphics is unavailable.** Implement
   triangle coverage, depth, texture sampling and shading as GPU compute work.
   Run CPU game logic on the worker CPU. Initially encode video using that
   worker's CPU if NVENC is absent or unavailable. This keeps every game/render/
   encode operation off the phone. NVIDIA Research's CUDA rasterization work
   establishes that compute rendering is a real technique; it does not supply
   a complete Direct3D driver or establish GTA performance.

The first route is the practical candidate. The second is a substantially more
ambitious runtime/graphics research project. Neither grants access to hardware.

## First experiment: prove the actual worker can draw and stream

Prerequisite: an operator-authorized test allocation and approved image. No
payment, external message or deployment is implied by saving this proposal.
The existing approved operator request is Cocoon issue #79; this new proposal
has not been posted. No duplicate issue or automatic follow-up is authorized.

Start with an original bounded probe, not the 49 GB game:

| Stage | Experiment and evidence | Decision |
|---|---|---|
| Identity | Record CPU/GPU/driver/runtime, exact CC mode, approved worker/image identity and independently verified attestation. | Device strings alone do not prove Cocoon origin or trust. No allocation means NOT RUN. |
| Native path | Render overlapping textured triangles with a real graphics API; verify depth, texture and readback against known controls. Attempt real video encoding in the same confidential configuration. | Prefer this path if correct and supported. Failed graphics/encoding is recorded, not hidden with a CPU renderer. |
| CUDA alternative | Render the same controlled scene using CUDA kernels only, without OpenGL/Vulkan interop. Verify image/depth controls, then run bounded animation. | This isolates the compute-rendering hypothesis. Rendering must execute on the provider GPU, not CPU fallback. |
| Encoding | Encode actual rendered frames off-phone. Measure GPU work, readback, conversion and encoder delay separately, plus the complete sequential pipeline. Decode the output and verify frame count/dimensions. | GPU-only timing cannot qualify the stream. CPU encoding is allowed on the worker but must meet the measured budget. |
| Interactive state | Add a small original game's movement/collision logic on the worker CPU. Apply sequenced controls and prove state/frame changes. | A prerecorded clip or generated guess at game frames does not pass. |
| Streaming | Send those actual encoded frames to the existing thin-client path and measure input-to-decoded-frame separately from input-to-display. | Only then resume further client integration for the approved transport. |

Proposed initial feasibility target: 640x360 at 30 frames/s for a bounded
30-second probe, with no unbounded frame queue and a 33.3 ms frame service
budget after warmup. Report p50/p95/p99 and stalls; do not declare sustained
capacity from an average FPS figure. This is a cheap go/no-go target, not an
AAA performance promise. Increase to 720p/60 only after the full pipeline passes.

Stop before building a full graphics translator if neither path produces
correct output at the modest initial target. A CUDA proof may succeed for an
original game while still being unsuitable for GTA. That is a valid negative
result for the AAA hypothesis.

## What remains between the probe and GTA

The GTA executable still needs its full Windows compatibility environment on
the worker CPU. The exact GTA edition, game dependencies, storage, graphics
features and account/launcher behavior need actual qualification.

A CUDA-rendered triangle does not make DXVK or GTA run on CUDA. A new backend
would require shader translation and the required Direct3D semantics: resources,
formats, barriers, draw/compute dispatch, blending, depth/stencil, render targets,
queries and synchronization. Build an original D3D fixture next and establish
feature coverage before attempting GTA. This may be too costly or too slow;
native supported graphics is preferable when available.

Do not try to disguise the workload as a permitted LLM request. The current
inference validator, image registry and attestation policy remain intact.
Operators must approve the game runtime, session routing and accounting.

## What may be distinctive, and what already exists

- Remote game execution with a video-only phone is established cloud gaming.
- Telegram-launched cloud/mobile games have been announced previously, including
  now.gg's 2024 nowStore announcement. We cannot claim first cloud gaming in Telegram.
- CUDA rasterization exists; checkpointed runtimes and remote storage are also
  established techniques.
- A provider-approved Cocoon AAA game worker, combined with a Telegram-backed
  verifiable runtime/game/save capsule, is a candidate integration contribution.
  This limited source review has not established worldwide novelty, patentability
  or that no private implementation exists.

The engineering contribution must be demonstrated by actual execution and
measured behavior. A new name or a manifest wrapping existing components is
not evidence of an invention.

## Sources checked

- [Cocoon architecture and registry](https://cocoon.org/architecture)
- [Cocoon GPU production requirements](https://cocoon.org/docs/gpu)
- [NVIDIA confidential-VM supported platforms, Dev documentation](https://docs.nvidia.com/confidential-computing/virtual-machines/dev/supported-platforms)
- [RTX PRO 6000 Blackwell Server Edition graphics/video features](https://www.nvidia.com/en-us/data-center/rtx-pro-6000-blackwell-server-edition/)
- [NVIDIA Hopper R570 CC restrictions, version-specific](https://docs.nvidia.com/570TRD1-trusted-computing-solutions-release-notes.pdf)
- [NVIDIA Research nvdiffrast: CUDA graphics primitives](https://nvlabs.github.io/nvdiffrast/)
- [now.gg's own August 2024 Telegram announcement](https://www.prnewswire.com/news-releases/nowgg-announces-a-telegram-store-for-mobile-games-and-ai-apps-with-payments-via-ton-302228386.html)

No GPU or driver was changed, no package installed, no game copied, no paid
resource provisioned and no provider experiment executed in this research turn.

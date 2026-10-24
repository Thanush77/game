# HALLOW: resolve Cocoon execution before further client integration

Historical plan, superseded on2026-10-24: the user explicitly retires Cocoon
and authorizes no paid resources. Do not keep polling issue79 or present its
approval as the active next step. Latest scope and the unresolved Telegram-only
execution requirement are recorded in HALLOW-PRODUCT-FLOW.md and the newest
Codex coordination entry. The following preserves earlier investigation.

User priority, 2026-10-24: first establish that game CPU/GPU execution can run
on Telegram/Cocoon infrastructure; only then apply the streaming architecture.
Codex is the sole engineer. Client/audio integration is parked at its existing
checkpoint. This document does not report a successful allocation or GTA run.

Latest user milestone is actual GTA first. The exact Legacy1.0.2845 target and
combined Telegram-to-launch worker job are prepared; do not use another small
geometry demo as the primary milestone. Original probes remain diagnostics for
specific failures after a supported worker is supplied.

Research continuation: the user requests an inventive route worth testing.
[Game-capsule experiment](COCOON-GAME-CAPSULE-EXPERIMENT.md) describes native
confidential graphics first, then a CUDA rendering alternative. This is local
research preparation; provider support/allocation gates below remain unmet.

## Current decision

**Execution is blocked by provider support and allocation.** The approved
request is now public as
[TelegramMessenger/cocoon#79](https://github.com/TelegramMessenger/cocoon/issues/79),
created under `andrewroshan42-hash`. The authenticated GitHub read confirms its
title/body and open state. At verification it had zero comments. Publication
does not imply operator acceptance, scheduling, a server reservation or funding.
Do not create another copy of this request or ask for publication approval again.

Telegram stores packages; execution requires a physical CPU, RAM, GPU, drivers
and working storage on a provider machine. A game engine uploaded as a Telegram
file cannot allocate those resources. The phone remains a video/audio/input
client; the Mac is a development control, not the requested provider.

## Verified constraints

- [Cocoon architecture](https://cocoon.org/architecture) describes AI inference,
  model-based routing and an allowlist of image/model measurements managed by
  the Cocoon team. It does not offer a documented persistent game reservation.
- Official repository HEAD was rechecked as
  `9060ce5b4b9892b4e2ec419c9e952ca06015f774`. Its
  [request validator](https://github.com/TelegramMessenger/cocoon/blob/9060ce5b4b9892b4e2ec419c9e952ca06015f774/runners/helpers/ValidateRequest.cpp)
  accepts chat completions, completions and audio transcription. Its worker
  init starts the inference backend. A HALLOW client change cannot add a new
  workload to deployed proxies or approve a new measured image.
- [Production GPU requirements](https://cocoon.org/docs/gpu) require supported
  confidential-computing hardware; consumer RTX workers are not currently a
  supported production tier. Issue #21 is a community proposal, not an approval.
- GPU AI throughput does not establish game graphics or encoding compatibility.
  [NVIDIA's H100 description](https://developer.nvidia.com/blog/nvidia-hopper-architecture-in-depth/)
  identifies only two graphics-capable TPCs, and the
  [NVENC matrix](https://developer.nvidia.com/video-encode-decode-support-matrix)
  lists zero NVENC engines for H100 SXM, PCIe and NVL. Do not interpret this as
  proof that all Cocoon hardware is incapable of any graphics; qualify the
  particular allocated GPU/driver/API/encoding configuration.

## Required path and completion evidence

| Gate | Required result before proceeding | Current state |
|---|---|---|
| 1. Supported workload | Cocoon operator confirms an approved game-worker extension path and who can authorize it. | Request #79 published; no response at verification. |
| 2. Actual allocation | Authorized persistent worker, approved runtime/image, CPU/GPU/RAM/storage identity, connection method, session lifetime, network route and agreed usage/payment terms. | None available. No spending or wallet transaction authorized. |
| 3. Exact GTA preparation | Worker directly restores the199files/202parts from the linked Telegram account and verifies the exact Legacy target before launch. | Combined worker job implemented; local controls pass. Live linked bot, full game restore and provider identity remain unqualified. |
| 4. Actual GTA execution | Legacy1.0.2845 starts on that worker with supported PC runtime/drivers and normal authorized game/account access. Diagnose its real startup result first. | Not started. Current Mac fails runtime/allocation gates before downloading or launching. |
| 5. Interactive provider stream | That GTA session receives ordered input and returns off-phone encoded video/audio. Verify gameplay responds to iPhone input and Exit/disconnect cleanup. | Not run. The installed original-Arena client does not establish GTA transport compatibility. Resume client integration against the approved worker transport. |
| 6. GTA performance | Capture >60 actual game presentations/s during responsive gameplay; distinguish menus, encode frames and decoded frames. | Acceptance parser controls pass; no actual game measurements. Windows PresentMon and Linux graphics/runtime remain unexecuted. |
| 7. Sustained acceptance | Measure game frame times, encode/decode failures, actual input-to-display latency, phone power/temperature and save recovery through extended play. | Not qualified. Five-hour comfort and AAA performance are targets, not guarantees. |

All game CPU execution, simulation, rendering and video encoding must stay on
the allocated provider worker. The phone still necessarily powers its screen,
radio, video decoder, audio and UI. Source package storage in Telegram and an
off-phone temporary working installation are compatible with this requirement.

## Implementation boundary after operator acceptance

Use the operator-approved session and transport contract. A candidate extension
needs session reservation/affinity, an approved measured game-worker image,
authorized package access, direct interactive media/input, bounded lifetime,
cleanup/save checkpoints and session-based resource accounting. These are
requirements for discussion, not existing Cocoon API names or deployed features.

If a supported extension requires upstream changes, agree on the image registry,
client/proxy/worker protocol and accounting changes with Cocoon before building
them. A local fork can implement a prototype but cannot grant access to other
operators' GPUs or declare its image trusted on their network. Keep inference
validation and attestation intact.

If Cocoon declines game workloads or cannot provide compatible graphics/encoding,
the strict Cocoon-only requirement remains unmet. Report that result and seek
the user's direction before adopting a different provider. Do not silently run
GTA on the Mac/phone or relabel an unrelated cloud host as Telegram compute.

## Immediate next action

Review the operator response on #79 and obtain the supported workload decision
and test allocation. There is no server deployment command we can honestly run
with the access currently available. Do not resume unrelated client work merely
to conceal this dependency. No background monitoring service has been started.

Evidence: `Reports/cocoon-compute-priority-20261024.json` and the private raw
snapshots under `Reports/local/hallow-worker-20261024/cocoon-compute-priority-v1/`.

Latest concrete path: [GTA worker instructions](../CloudGaming/gta/README.md),
`Scripts/run_hallow_telegram_gta.py` and
`Reports/telegram-gta-worker-job-20261024.json`. Public HTTPS comments read at
2026-10-24T06:21:36Z succeeded with0comments; no operator approval/allocation.
The new job cannot provision hardware or attest Cocoon identity.55service tests
and9acceptance tests pass, also from the freshly extracted source bundle.

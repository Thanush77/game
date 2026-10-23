# Telegram-centered compute investigation

## Verified findings

The ordinary Telegram APIs provide messaging/client integration; bot processing is hosted by a developer backend. Mini Apps run in a client webview. These APIs do not establish a general remote game runtime. [Telegram APIs](https://core.telegram.org/), [Mini Apps client API](https://core.telegram.org/api/bots/webapps).

Cocoon is a real Telegram-associated compute candidate. Its architecture uses GPU owners, attested workers/proxies and TON payments for AI inference. The reviewed revision is `9060ce5b4b9892b4e2ec419c9e952ca06015f774`. [Architecture](https://cocoon.org/architecture), [deployment prerequisites](https://github.com/TelegramMessenger/cocoon/blob/9060ce5b4b9892b4e2ec419c9e952ca06015f774/docs/deployment.md).

The pinned request validator accepts chat completions, completions and audio transcription; other paths return an unsupported-method error. Standard images launch vLLM or SGLang. This source audit is not a live compute test. [Request validator](https://github.com/TelegramMessenger/cocoon/blob/9060ce5b4b9892b4e2ec419c9e952ca06015f774/runners/helpers/ValidateRequest.cpp), [worker service](https://github.com/TelegramMessenger/cocoon/blob/9060ce5b4b9892b4e2ec419c9e952ca06015f774/spec/spec-worker/cocoon-vllm.service).

## Executable research gates

1. **Storage gate:** upload a known artifact, confirm the remote reference, evict only its synthetic local copy, download it, and compare its bytes and SHA-256. Original Arena level and remote engine artifact pass. The restored engine actually runs on the named Mac hardware.
2. **Worker gate:** retrieve a bounded task and its assets, verify integrity and authorization, execute it on named hardware, verify the result independently, and recover after a worker fails. Local-process prototype passes; live Telegram-to-worker integration remains open.
3. **Thin-client gate:** render/encode on the worker, transmit using pinned TLS, decode/display on iPhone, and return input. Original Arena passes on the physical phone, including audio/touch/Pause/Resume/Exit. Worker is this Mac, not Telegram infrastructure.
4. **Cocoon extension gate:** establish a supported game-worker image and protocol contract, image/model approval, persistent session affinity and accounting. Qualify actual graphics and encoding on the offered GPUs. Approval/access/payment and suitable server hardware are prerequisites; current inference support is insufficient evidence of game support.
5. **Product gate:** worker-side Telegram retrieval and bounded cache, save checkpoints, automatic allocation/recovery, real remote networking, resource/cost measurements and release review.

2026-10-24 live repository HEAD recheck matches the audited revision. The
request validator still has inference-only paths; no game execution request
was sent. NVIDIA's current matrix lists zero NVENC encoders for H100 SXM/PCIe/NVL,
so an approved image also needs actual rendering and off-phone encoder
qualification. A supported provider session/image and allocation remain
necessary. The user explicitly approved posting the concrete operator request
in [the proposal](COCOON-GAME-WORKER-PROPOSAL.md). The connected GitHub
integration returned403 on upstream issue creation; it remains unsent. A
prefilled browser page is saved in game 2. This approval does not allocate
hardware or authorize spending. Do not request posting approval again.

## Three additional testable approaches

- **Asset-local worker scheduling:** select workers already holding verified chunks; transfer only missing content. Local CAS experiment reconstructs 4 MiB exactly; a one-chunk patch fetches 64 KiB. Next measure worker scheduling against cold preparation.
- **Deterministic sparse state transport:** baseline-bound binary state deltas reduce bytes while retaining an exact state digest. Tested at 180 and 10,000 objects. This could support worker recovery or a separate hybrid mode; client scene rendering is outside the current thin-client requirement.
- **Reusable neighborhood index:** one stable cell index serves many collision/interest queries. Five paired Mac samples show a 21.75× median improvement for 512 queries over 10,000 bodies, including index construction and exact brute-force comparisons. Default single-player simulation keeps its simpler scan.

These are independently implemented HALLOW experiments, not proof of novel prior art or a claim that arbitrary game CPU/GPU work runs inside Telegram storage. Keep the engine package's storage location, worker operator and physical execution hardware explicit in every receipt.

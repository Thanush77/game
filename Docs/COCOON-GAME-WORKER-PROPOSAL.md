# Request: supported persistent game workers and streaming on Cocoon

HALLOW is researching a thin-client gaming architecture: game, engine and save
packages live in the user's Telegram storage, a remote worker executes the
game, and an iPhone receives video/audio and sends controls. Our final target
includes GTA V/AAA workloads, beginning with an original lightweight acceptance
game. We are seeking a supported integration path, not an inference endpoint
workaround or an exemption from image/model verification.

We have implemented an original deterministic game, verified resumable packages,
worker preparation/save recovery, and a real Mac-to-iPhone hardware video/input
control. We have not run a game on Cocoon, provisioned a Cocoon game worker,
demonstrated GTA streaming or qualified an approved game runtime.

At revision `9060ce5b4b9892b4e2ec419c9e952ca06015f774`, the client/worker request
validator permits completions/chat completions/audio transcription. Standard
workers start vLLM/SGLang. We understand that permitted image/model measurements
and proxy routing are controlled by the current network registry.

Could maintainers clarify whether this use case has an approved extension path?

1. Can Cocoon support an explicitly approved non-inference game-worker image,
   or is this outside the project's supported scope?
2. Is there a supported protocol for persistent sessions with worker affinity,
   bounded input messages, ordered controls, pause/resume and session teardown?
3. How should a game worker obtain authorized Telegram package references and
   return save checkpoints while keeping account credentials out of the game?
4. Which attested GPU/driver configurations expose supported game graphics APIs?
   H100 boards documented in NVIDIA's matrix have no NVENC. Would an approved
   configuration permit measured CPU encoding or a separate graphics/encoder
   resource while preserving the intended trust boundary?
5. How would session resource reservation, bandwidth, usage accounting and
   payment work for game workloads rather than inference token usage?
6. What operator agreement, review process and test allocation would be needed
   to run an original graphics/encoding probe before any commercial game test?

We can provide a small original probe and a proposed versioned session contract.
Acceptance would record actual CPU/GPU/driver/runtime identity, graphics API
results, real encoded/decoded frames, input acknowledgements and teardown. A
successful inference response would not count as game-worker qualification.

No user game files, Telegram account/session information, credentials or wallet
material are included in this request. No provider affiliation is claimed.

References:

- https://cocoon.org/architecture
- https://github.com/TelegramMessenger/cocoon/blob/9060ce5b4b9892b4e2ec419c9e952ca06015f774/runners/helpers/ValidateRequest.cpp
- https://developer.nvidia.com/video-encode-decode-support-matrix

---

Local status: user explicitly approved posting this request on 2026-10-24.
Published: https://github.com/TelegramMessenger/cocoon/issues/79 under the user's
existing andrewroshan42-hash account; authenticated read verified the approved
title/body. Zero comments at verification; no provider approval or allocation.
The earlier authenticated connector returned403 Resource not accessible by
integration; publication was verified subsequently through GitHub web/read.
Do not create another copy or repeat the denied connector write.
The local status footer is excluded from the approved publication body.

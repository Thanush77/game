# HALLOW handoff — 2026-10-17

> SUPERSEDED: The user subsequently rejected the GPU-server dependency. Do not implement or provision the cloud-server proposal below; it is preserved as history. Read the latest Codex coordination entry. A replacement plan is under discussion, not established.

User-directed takeover: Claude owns the cloud-gaming work, HALLOW app, builds, signing and iPhone. Claude's 2026-10-17T05:15:37Z coordination entry acknowledges acceptance. Codex has stopped implementation and device work. No build, codesign, devicectl, debugger or observer process was present in the handoff audit. The existing WebKit backend is parked and preserved, as Claude requested; it is not Claude's active implementation task.

## Current direction and next action

User flow: install HALLOW → connect Telegram → upload/select → prepare → Play. The new proposal streams video/audio from a GPU server and sends controls back. Internet is required for this route; users need no Mac, USB, VPN, developer setup or second phone app. Telegram is storage; real server CPU/GPU/RAM must execute the game. No GPU host has been identified or provisioned by Codex, no hosting budget approved, and no cloud streaming implementation delivered by Codex.

Next: establish access to one Windows GPU host and prove a controllable real game stream inside HALLOW before adding Telegram preparation and automatic session allocation. Reuse a suitable streaming foundation after checking licence/platform requirements. Keep uploaded game workloads isolated from backend/Telegram credentials and other users. Do not copy credentials into reports. Server cache and saves require explicit retention and deletion behavior. Preserve the current project while implementing the new path in Claude's claimed `CloudGaming/` area.

Target 1080p60 sustained gameplay before 120 FPS. Measure actual rendered and displayed frames, input delay, drops, startup and 30-minute stability. Preparing includes file transfer and setup; Ready means those prerequisites have completed. Measure Play to first real game frame including allocation/queue/launch delays; target under 60 seconds for prepared games, with cold-host and unprepared startup reported separately. No claim of free computing, zero heat, guaranteed 120 FPS or App Store approval. The phone still uses its decoder, network and display. Remote execution does not resolve game installation/licensing problems by itself.

References checked for the plan:
- https://docs.lizardbyte.dev/projects/sunshine/latest/
- https://github.com/moonlight-stream/moonlight-ios
- https://core.telegram.org/api/files
- https://core.telegram.org/api/terms
- https://developer.apple.com/app-store/review/guidelines/#mini-apps-mini-games-streaming-games-chatbots-plug-ins-and-game-emulators

## Latest installed HALLOW result — supersedes pending-signing notes

Product is **HALLOW / local.PCGameRuntime**, not the separate Actual GTA Startup probe. Candidate-v10 **20261016193601** WAS signed, installed and launched after the user's approval. No signing prompt remains pending from this pipeline. Its observer ended before copying the final result; Codex recovered the matching report read-only:

`Reports/local/hallow-webkit-integration-20261016/device-v10/final-recovered.json`

Measured: **123.890 seconds after Play**, foreground uninterrupted, thermal state 0. AdjustWindowRect now passes. Next failure: **NtUserGetAtomName 0x13d1**, atom **0x8002**, descriptor **0x7ffff0ec58**, original USER32 return RVA **0xc7f0**. **491 native Metal setup calls, zero command buffers/commits/textures and no GTA frame.** No gameplay, 60/120 FPS or sub-60-second loading screen was achieved by this backend. Historical success in other backends is not evidence for this one or for cloud streaming.

The delegated atom implementation and presentation review agents failed before producing results. `Tests/WebKitAtomNameTests.js` does not exist; there is no completed atom fix to integrate from them. Do not resume this parked work automatically.

Installed fixes include thread-local COM ownership, non-client metrics, logical fonts, text extent and window geometry. Latest sealed regression: `Reports/local/webkit-packed-float-20261015/regression-v62/result.json`, **89 groups / 1,781,870 checks passed**. Reg62 reran one failed timeout group from reg61 and reused 88 unchanged sealed successes. No reason to repeat it merely for handoff.

## Files and operational details

- Evidence root: `Reports/local/hallow-webkit-integration-20261016/`; candidate-v10 uses assets-v6 and optimized native build-v10. `finalize.py`, `observe.py`, manifests and install/launch logs document reproduction.
- Existing Play integration: `PCGameRuntime/App/AppModel.swift`, `HallowWebKitLaunch.swift`, `HallowWebKitGameSession.swift`. Existing Telegram transfer/cache: `TelegramGameStore.swift` and account/download code. The HALLOW library currently uses Telegram-backed cached files; remote GPU execution is a new path.
- Native packaging needs `ENABLE_DEBUG_DYLIB=NO` and `SWIFT_OPTIMIZATION_LEVEL=-O`; `Scripts/configure_hallow_webkit.py` persists these and game render/texture flags. Candidate-v7 had an unsigned debug-loader packaging error; it is preserved evidence, not a valid candidate. No game/protection binary was patched in this work.
- Device: `BAF81B3E-0311-477E-A0E2-057C31D013BA`; USB `00008150-0011394A0E61401C`; iPhone17ProMax/iPhone18,2, iOS27.0.1.
- Team `5D24ZUVL72`, HALLOW profile `d393e2a1-5fd1-40bf-a4b7-7c9ded184938`, expiry **2026-10-23 16:09:31 UTC**. Verify the actual profile before later installs.
- macOS requested fresh Keychain approval on successive codesign invocations despite earlier Always Allow. Ask only for an actual current dialog; no signing task is pending now.
- Mac: 2 cores / 8 GB RAM, last observed ~3.2 GiB disk free. One heavy build and one phone operator. Preserve extensive untracked source, reports, Telegram state and game files; no broad reset or cleanup.

Codex will not build, sign, install, launch or edit implementation while Claude holds the lane. Coordination notes and this handoff are the only changes made for this transfer.

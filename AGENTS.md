# Agents working in this repository

Codex is the sole owner of this repository and the iPhone/build lanes, by the
user's explicit handover on 2026-10-23 ("its fully you no claude any more").
The mission includes the unified HALLOW app, Telegram storage, native and remote
runtime experiments, and evidence toward demanding PC games on iPhone.

Before editing anything, read `Docs/AGENT-COORDINATION.md`. It lists who owns
the current state and historical handovers. Record milestones in its
"Codex section". Historical Claude file claims are superseded by this handover.

The user-approved product flow is recorded in `Docs/HALLOW-PRODUCT-FLOW.md`:
install/open HALLOW → connect Telegram once → upload → Play. Android/Winlator/
Windows stay internal; no helper-app, Mac/USB or manual JIT setup is part of
the intended user experience. Preserve game/account data during cleanup.

Two hard rules on this 2-core, 8 GB Mac:

- Only one agent drives the iPhone (install, launch, LLDB, devicectl).
  Codex owns the lane (user-confirmed full handover, 2026-10-23).
- Only one multi-core build (`make`, `cmake --build`, `xcodebuild`, LLVM)
  runs at a time. Check `Reports/local/wine-pipeline.log` before starting one.

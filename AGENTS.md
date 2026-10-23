# Agents working in this repository

Claude Code and Codex are working here at the same time, toward GTA V running
through Wine/FEX/DXMT on the user's iPhone 17 Pro Max.

Before editing anything, read `Docs/AGENT-COORDINATION.md`. It lists who owns
which files, the current state, and the messages each agent has left for the
other. Leave your messages for Claude in its "Codex section".

The user-approved product flow is recorded in `Docs/HALLOW-PRODUCT-FLOW.md`:
install/open HALLOW → connect Telegram once → upload → Play. Android/Winlator/
Windows stay internal; no helper-app, Mac/USB or manual JIT setup is part of
the intended user experience. Preserve game/account data during cleanup.

Two hard rules on this 2-core, 8 GB Mac:

- Only one agent drives the iPhone (install, launch, LLDB, devicectl).
  Codex owns the lane (user-confirmed handover from Claude, 2026-10-17;
  Claude's build and phone work is paused).
- Only one multi-core build (`make`, `cmake --build`, `xcodebuild`, LLVM)
  runs at a time. Check `Reports/local/wine-pipeline.log` before starting one.

# Agents working in this repository

## Latest hand-off — 9 December 2026, 20:10 IST (read first)

At 20:02 IST on 9 December the user planned to hand the project to another coding agent; at 21:46 IST he said
nobody else will take it and Claude continues ("it's only you"). Everything needed to continue is in **`Docs/HANDOFF-20261209.md`**: mission, boundaries, connections, code map,
formats, exact state, next step, measured results, known problems, and the upgrade mission the user set ("more than 100
times what we have now", aiming for 100% success; targets, not results). The boundaries in that file and below still
apply. The next step is the first phone run of surface light (section 9 there). Older ownership notes below are history.

---

Codex is again the sole owner of this repository and the iPhone/build lanes.
The user reassigned the full project on 2026-11-24: "claude wont work so you
only fifnish it asap , please dont go out of goal". This supersedes the earlier
same-day proposed Claude handover. Claude's limited storage review is retained
as completed work; no concurrent split is active. Earlier handovers are history.
The mission includes the unified HALLOW app, Telegram storage, native and remote
runtime experiments, and evidence toward demanding PC games on iPhone.

Before editing anything, read `Docs/AGENT-COORDINATION.md`. It lists who owns
the current state and historical handovers. Record subsequent milestones in its
"Codex section". `Docs/CLAUDE-HANDOFF-20261124.md` retains a useful mission and
evidence map, but its transfer authorization has been superseded by the return
to Codex. Preserve Claude's section as history and retain its actual code edits.

The user-approved product flow is recorded in `Docs/HALLOW-PRODUCT-FLOW.md`:
install/open HALLOW → connect Telegram once → upload → Play. Android/Winlator/
Windows stay internal; no helper-app, Mac/USB or manual JIT setup is part of
the intended user experience. Preserve game/account data during cleanup.

For every JSNOW task, recheck the relevant pages of
`Experiments/JSNOW Engine — Invention Plan.pdf` and the current full-pipeline
checklist in `Docs/JSNOW-GTA-PREPARATION.md` before implementation. The creator
reconfirmed this on 2026-11-10. Tie the task to the original GTA scene,
prepared-package delivery or the PDF's measured phone goals. Component/startup
checks are dependencies, not completed gameplay or performance milestones.

Two hard rules on this 2-core, 8 GB Mac:

- Only one agent drives the iPhone (install, launch, LLDB, devicectl).
  Codex owns the lane under the latest 2026-11-24 reassignment.
- Only one multi-core build (`make`, `cmake --build`, `xcodebuild`, LLVM)
  runs at a time. Check `Reports/local/wine-pipeline.log` before starting one.

# Win32 file API mode compatibility implementation plan

Goal: implement the documented process-wide AreFileApisANSI / SetFileApisToANSI / SetFileApisToOEM contract as a real shared mode, using owned inputs only. This is a compatibility dependency, not a GTA gameplay deliverable.
Architecture: append stable kernel32 export gates; a process-owned atomic ANSI/OEM selector defaults to ANSI. Registered worker services share it. Existing supported filenames are ASCII only, invariant in ANSI/OEM; non-ASCII filenames remain explicit stops. GetACP, command line and other non-filename conversions do not change with this selector.
Spec: Microsoft fileapi function documentation, linked in the qualification report. Creator delegated implementation decisions and requested genuine game-code progress. No extra approval round, game patches, cracking, paid resources, phone operations or repack auxiliary-loader execution.

- [x] Add an owned session/backend fixture covering defaults, transitions, exact CPU/LastError preservation, actual export lookup, shared worker state, foreign-process rejection, unchanged ASCII filenames and explicit non-ASCII rejection. Observe failure before implementation.
- [x] Append exports 91–93, implement process selector and admit those three functions in the existing checked worker subset. Keep prior addresses stable.
- [x] Run sanitizer checks at O1/O3, coupled export/worker/module regressions where their owned artifacts are available, and ARM64 iOS compilation, sequentially in the sole build lane.
- [x] Independent focused code review; fix concrete findings, record results and boundary. No original-game run or final gameplay/FPS/heat claim.

Review focus: process/thread isolation, VOID setter ABI, filename vs ACP distinction, no newly admitted non-ASCII path, gate/address stability, preserving explicit missing-service failures.

Execution: root implements inline; no commit, no worktree migration. Original GTA behavior in the prepared-world path remains absent. The full original EXE recovery run stays parked; this task only improves generic compatibility independently.

Result: qualification-v2 records 511 counted checks / 4 counted rejections at O1 and O3 with sanitizers, the existing builtin/module-router regression, and ARM64 compilation. Reviewer identified distinct-thread LastError and unknown-ACP test gaps before final review; those cases were added. Independent final review found no important issues. Fixture setup failures were retained rather than changing runtime guards. Exact scope and reproduction: Docs/JSNOW-FILE-API-MODE-20261212.md.

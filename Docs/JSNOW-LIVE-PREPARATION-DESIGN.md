# Proposed Mac preparation runner

**27 November — owned-static core experiment qualified; GTA admission still absent.**

`mac-preparation-owned-checked-v1/receipt.json` under the GTA intake reports
passes at O1/O3 with ASan/UBSan: 29 admission checks / 23 rejections and three
no-write protected-output path checks. An owned 21-instruction/one-API program
matches when all modules are installed before entry versus two actual
pause/install/resume additions in the same session. The proof compares full
CPU/result state and guest/backend/heap/TLS/FLS/VM/observer state across each
admission, repeated calls/returns, quotas, permissions, changed bytes, terminal
errors, cancellation and deadline expiry. Deadline cases use a controlled
monotonic clock; this is not a measured GTA pause/resume or long-duration run.

The source lives in `Tests/PreparedMacPreparation.h`, `.inc`,
`PreparedMacPreparationChecks.c`, `Scripts/stage_jsnow_mac_preparation.py`
and `Scripts/check_jsnow_mac_preparation.py`. Only a fresh staged copy changes;
root and frozen runtime remain intact. Peer review found masked cancellation
and outputs nested under the frozen tree; both were corrected and independently
reviewed before the first build. The actual proof includes regression controls.

This version trusts sealed owned static descriptors. Generated native-artifact
and qualification-receipt admission, dynamic module loading, general changed-byte
frontiers and GTA integration are not implemented or qualified. No original run
or iPhone uses the mechanism, and no preparation speedup is measured for GTA.
The full production/GTA criteria below stay open; the owned result supplies
bounded evidence toward them without marking those gates complete.

19 November 2026 — original design (historical): no implementation, qualification
or GTA run used the mechanism at that date. The current original-entry replay and its closed post-stop
reader are unchanged. This is a possible way to accelerate the PDF pages 6/9
one-time bake; it is not a phone execution or performance result.

The present process repeats the original startup for every small coverage
addition. A separate preparation runner could retain the actual guest session,
pause before a known uncovered instruction, and admit a locally compiled and
independently qualified extension. It must still execute every original guest
instruction. The final static package requires a fresh original-entry run and
the original first scene before publication.

## Required implementation boundaries

1. Pause only at manifest-declared unsupported entries, before instruction
   effects, guard execution and accounting. An explicit diagnostic budget hook
   can return BUDGET before those operations. CPU state, guest/backend memory,
   remaining quota and native/API totals must stay unchanged by the pause and
   installation. Ordinary `session_step` resumes BUDGET; never clear a terminal
   CODE_CHANGED, ACCESS, unsupported API or backend error.
2. Add a separate preparation-only root dispatcher. Select an admitted module
   by exact guest IP before entering the old root dispatcher. Local jumps inside
   old groups can still reach placeholders: their pre-instruction pause must
   return to the wrapper. A module must yield before an instruction it does not
   own. Existing auxiliary-image admission cannot overlay the original image.
3. Admit process-owned unions of code targets and return sites under the
   execution lease. New CALL return sites must exist before the CALL executes.
   Initially permit only unsupported-placeholder replacement and uncovered
   instructions. Reject overlaps with supported instructions, existing modules
   or conflicting instruction boundaries. Do not support competing code versions.
4. Keep immutable expected instruction bytes and current executable-page checks
   on every instruction. Admission checks alone cannot replace execution guards.
   Stale bytes and changed permissions remain terminal. Bind each module to the
   original input, captured bytes, compiler/emitter closure, runtime ABI and
   independent qualification receipt.
5. Load only the qualified local native artifact through normal Mac developer
   APIs, with unique symbols and a versioned explicit runtime-function ABI.
   Atomically publish immutable descriptors under the execution lease. Retain
   module handles until session destruction. Initially support one root thread,
   the same backend, no unload, no backend replacement and no new DLL lifecycle.
6. Preserve cumulative native/API counts, post-anchor allowance and observer
   history. The original monotonic deadlines continue during compilation and
   qualification; paused time is not subtracted. Guest-visible clocks continue
   normally. Expiry ends the attempt. The 1,485/1,500-second limits are unchanged.

## Evidence required before any GTA use

- [ ] A versioned implementation separate from the current frozen runtime and
  closed diagnostic reader.
- [ ] An owned real-core fixture comparing full-static execution against
  pause/install/resume, including repeated calls and cross-module returns.
- [ ] Exact CPU state (including `completed`), guest/backend memory, observer
  history, counters and remaining-quota comparison across admission.
- [ ] Rejection checks for wrong ABI/input/hash, stale bytes, non-executable
  pages, overlapping ownership, invalid return sites, installation during
  execution, expired deadlines and attempted resumption after backend errors.
- [ ] A bounded original GTA preparation run, preserving all cumulative limits.
- [ ] A fresh full-static original-entry replay and first original scene before
  a playable Telegram package or phone deployment is claimed.

## Current source boundaries

`Tests/PreparedStartupObserverExpanded.c` checks its diagnostic budget hook before
the generated instruction's guard, effects and accounting. Generated groups have
local branches, so changing only the outer dispatch is insufficient.
`jsnow/Windows/PreparedPE.c` currently resumes only OK/BUDGET, uses static root
target/return tables, and admits separate nonoverlapping auxiliary images.
`jsnow/Compiler/PartitionPrepared.py` emits the static grouped dispatcher.
None of those current APIs implements the proposed extension mechanism.

This design may reduce repeated preparation time. It supplies no new Windows
API behavior, unknown instruction semantics, archive bindings or graphics path.
It does not establish gameplay, iPhone code-delivery permission, 120 FPS,
10% whole-app phone workload or five-hour thermal stability.

## Lower-risk alternative: batch already-captured code

A read-only comparison of `captured-frontier-plan-v1` against
`gta-pointer-array-reset-code-v2` found compatible overlapping bytes. Retaining
the current 108-byte pointer-array routine gives a possible union of 486 windows
and 1,648,671 captured bytes, with the same 8,092 roots. That fits the existing
window/byte limits. The current 125,019 operations leave only 6,053 slots below
the 131,072-operation limit; discovered graph growth has not been measured.

A lightweight decoder pass examined only 82 instructions across seven possible
frontiers, ending at their first control-flow boundary. Those instructions have
existing emitters. This does not establish complete function semantics, graph
size or which function GTA will actually reach next.

The existing `prepare_jsnow_captured_frontiers.py` still parents the older
Object16 preparation. It must not be run as though it preserved the newer
pointer-array coverage. A new version would need an exact current-parent ledger,
normal bounded graph discovery, preservation checks and independent qualification.
Exceeding the operation limit must remain an explicit offline rejection. No
rebased preparation, compiler run or guest batch execution has occurred.

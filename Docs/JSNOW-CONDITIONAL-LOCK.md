# Reached conditional critical-section wrapper — 16 November 2026

This is startup compatibility work under invention PDF pages 6/9. First original
interactive scene, private Telegram delivery and iPhone qualification remain
separate gates. Evidence is under `Reports/local/jsnow-gta-intake-20261109/`.

## Actual boundary and evidence

`conditional-lock-investigation-v1.json` binds the completed empty-format run,
unchanged executable/mapped image, frozen runtime, paired current code/data,
actual stack return and caller. The changed-code guard stops at `0x1412e5608`.
Its 21 bytes contain six instructions: reserve 40 stack bytes, compare QWORD
[RCX] with zero, skip the import if zero, otherwise call EnterCriticalSection,
restore the stack and return. Its current bytes differ from the mapped original;
no executable or asset is patched and the exact mutation writer remains unknown.
Constant expected-byte and permission guards remain mandatory.

Actual RCX is `0x142c52928`. Its 40 captured bytes match the initialized critical
section representation, and actual handled record 921 initialized that exact
object with spin count 1000. No enter/leave/delete of that object appears before
this stop. The current nonzero first QWORD selects the import branch. The import
cell at `0x1418d43ac` matches the existing kernel32 EnterCriticalSection binding
`0x7fff00001067`. This is an existing real backend call, not an invented answer.

RSP `0x7000ff18` points to `0x141303ae7`, the continuation of the already guarded
direct call at `0x141303ae2`. Other stack words are not used as a made-up unwind.
No loader write overlaps the routine, and the prepared original image reconstructs
byte-identically from the original file. This is a bounded code/input binding,
not a complete Windows behavior oracle.

## Small implementation and qualification scope

`gta-conditional-lock-code-v1/receipt.json` uses existing instruction/import
emitters. Only group 54 changes; five new instructions enter group 285.
Totals are 124,739 operations, 453 windows and 1,512,901 admitted bytes. Roots,
all earlier semantics, runtime/backend, game/assets, permissions and observation
bounds remain unchanged. The existing critical-section backend must be used in
the game run; a fixture model must never be linked there.

`conditional-lock-qualified-v1/receipt.json` passes O1/O3 with ASan/UBSan and
`-Wall -Wextra -Werror`: 256 complete Intel caller returns and 24 explicit
rejections per optimization. Inputs cover zero, captured nonzero and high-only
QWORD values, all GPR/XMM/defined flags/MXCSR, full owned object/gaps/stack,
import argument, helper RSP and pushed return token. Only the two known return
slots are normalized. Rejections cover stale/execute/read/write/short/null
memory, invalid import binding/slot/continuation, stack alignment/frame/return,
unsupported entry and budget boundaries. All 124,754 route probes pass per
optimization and affected groups compile for ARM64 iOS. The internal completed
marker assertion was corrected during source review before qualification; no
runtime change was needed. Actual stopped MXCSR was not captured.

The controlled import contract is fixture-only and does not qualify real
Windows critical-section internals. Actual game builds use the retained real
critical-section backend. Owned guard/reader checks are not new real-core
lifecycle evidence. Compile-only ARM64 checks are not iPhone execution.

The new tail's FLS/last-error audit passes with 23 rejected altered controls
(`empty-format-api-tail-qualified-v2.json`), while its failed generic v1 audit
is retained. `gta-conditional-lock-startup-v1` is starting a fresh original-entry
build/run, bound to both qualification receipts and all 31,864 prior handled
records. Same 18-billion / four-million post-anchor / 1,485 native / 1,500
process bounds, no checkpoint restore, no skipped original instructions,
no fixture model linked into game execution. Its actual result is pending.

No game frame, complete title initialization, playable package, iPhone GTA,
120 FPS, <=10% phone work or five-hour thermal result has been demonstrated.

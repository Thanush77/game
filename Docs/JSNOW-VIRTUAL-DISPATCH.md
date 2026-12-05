# Original GTA virtual-method investigation

14 November 2026. This is a startup dependency for the PDF's first-original-scene
gate. It does not establish GTA initialization, graphics or gameplay. The native
run uses the Mac's processor for preparation/research; the partial ARM64 compile
does not establish a signed iPhone run or low phone workload.

Think of the stopped call as a request sent to a department. The department's
address was present in GTA's own memory, but JSNOW had not prepared its code.
The new preparation adds that exact department. Its original code asks child
objects whether they handle the request, then delegates to a selected child.
The test checks those decisions and the information handed to each child. It
does not make up a child's answer to force the game to continue.

## What the saved execution establishes

`gta-object-page-startup-v1` stops with `JN_PREPARED_CONTROL` at
`0x140001346`, targeting `0x1412e1978`. The original instruction `FF 50 50`
reads eight bytes from `[RAX+0x50]`; its generated body also reads eight bytes.
The runtime rejects an unknown entry before pushing a new guest call frame.
The failure is missing prepared entry coverage, rather than an incorrect
four-byte read or a missing import.

The final RAX is `0x141b4b9f0`. The complete terminal image observation includes
512 bytes there, and the cell at `0x141b4ba40` contains
`78 19 2e 41 01 00 00 00`, the little-endian target pointer. Earlier reports
looked only at the separate 32-byte probe and incorrectly said the slot had
not been captured. The 512-byte observation corrects that evidence limitation.
The original self/count/child-array state is not independently established by
that vtable capture.

The first 1,096 bytes of the target's current terminal capture match an existing
admitted original window starting at RVA `0x12e0dc0`. The target was not a root
or prepared operation. This is one current capture matched to previously
admitted bytes; it is not a newly paired capture.

## Exact bounded behavior

The 162-byte method contains 46 reachable instructions. Without symbols, the
purpose of its game objects remains unknown. Its observable machine behavior is:

1. A null request returns without reading the object or creating a stack frame.
2. A non-null request saves nonvolatile registers and reads the signed child
   count at object offset `+0x48`. Child pointers begin at `+0x08`.
3. It calls each child's method at vtable offset `+0x100`. It tests only AL,
   the low eight return bits, then rereads the current child count when looping.
4. A matching child normally receives the request through its `+0x50` method.
   Indices 1 and 3 additionally check a guest-TLS field before delegation.
   The selected child pointer is reread after the earlier callback.
5. A nonpositive count or exhausted search calls original helper
   `0x1412fecb4` with `ECX=0x1b714461`. That helper is prepared and leads toward
   another helper and an INT3. It is an explicit helper/error path, not a
   fabricated successful or false return.

Neither child callback's actual behavior or return value has been established
by this investigation. GTA must reach those targets with its own state.

## Changes and independent checks

`Scripts/prepare_jsnow_virtual_method.py` adds one exact root, keeps the entire
captured-byte union unchanged, and retains every earlier operation's semantics
and all 274 earlier generated groups byte for byte. The isolated preparation
capacity is inherited; native execution limits are unchanged. The resulting
`gta-virtual-method-code-v1` has 123,805 operations and 275 stable groups.

`Scripts/check_jsnow_virtual_method.py`,
`Tests/PreparedCapturedVirtualMethodChecks.c` and
`Tests/PreparedVirtualMethodNative.S` qualify the method at O1 and O3 with
AddressSanitizer/UndefinedBehaviorSanitizer and compiler warnings as errors:

| Check | Result and scope |
|---|---|
| Original Intel bounded execution | 1,184 cases per optimization; null requests, signed counts, AL-only decisions, changed count/selected-pointer inputs, stack, registers, flags and XMM comparisons |
| Guest TLS | 64 independently constructed model cases; indices 1/3, module slots and enabled/disabled flag; not Intel execution using the Mac's GS state |
| Rejected behavior | 18 cases: access, stale bytes, budgets, short ranges, invalid pointers/TLS and unapproved callback targets |
| Dispatch graph | 123,820 probes per optimization; owned dispatch stubs only |
| iOS compilation | New group compiles for ARM64; no device installation or performance result |

The Intel fixture runs the method's unchanged original bytes. Nonreturning owned
gates capture its call-boundary state; the helper trampoline is outside those
method bytes. The gates neither return unknown game results nor write observation
data into the guest stack. Post-callback continuation inputs are synthetic test
states, explicitly separate from actual GTA execution. Undefined auxiliary flags
after logical instructions are not asserted.

Evidence is under `Reports/local/jsnow-gta-intake-20261109/`:

- `virtual-dispatch-target-investigation-v1.json`: initial boundary analysis.
- `gta-virtual-method-code-v1/code-provenance.json`: original bytes, live pointer
  cell and exact added root.
- `virtual-method-qualified-v1/receipt.json`: checks, commands and artifact hashes.
- `virtual-method-startup-runtime-header-binding-v1.json`: qualification headers
  match the frozen runtime headers, including the address-space helper.

## Original-entry replay and remaining requirements

`Scripts/replay_jsnow_virtual_method_startup.py` builds into fresh
`gta-virtual-method-startup-v1`. It reuses unchanged objects only after source
and object hashes match; the frozen backend and original observer are unchanged.
It restarts original entry without restoring guest checkpoints or skipping
original instructions. Limits remain 18 billion native-budget units, a
1,485-second observation wall bound, a 1,500-second process deadline and
2 million follow-up units. The 900-second host build timeout is separate.
It compares all 29,244 earlier handled API records without treating clocks or
opaque encoded pointers as fixed constants.

The replay completed in 802.573816 seconds after a 231.574662-second host link.
It entered the original method and reached its first child call at
`0x1412e19ab`, targeting `0x1412e5508`, with status `JN_PREPARED_CONTROL`.
The totals are 14,502,895,628 native-budget units and 29,247 API dispatches:
exactly 17 additional units and no additional API calls. All 29,244 handled
records compare. No interpreter, truncated trace or wall-limit stop occurred.
Increasing counters or moving addresses alone do not establish correctness.

`virtual-method-transition-qualified-v1` independently checks this observed
prefix: all 16 registers, unchanged XMM, five exact stack writes and other
overlapping stack bytes. The new unknown child call has not pushed a frame.
The captured 1,024-byte child object is unchanged. Nine altered-state controls
reject. The positive-count branch flags are consistent with the observed path;
the parent's count and child-pointer cells were not separately captured.
Exact parity of the uncaptured count or validity of every unobserved read is
not claimed. This is bounded state agreement, not a whole-Windows oracle.

The independent review also found omissions in the first fixture's coverage.
`virtual-method-return-qualified-v1` closes them at sanitized O1/O3:

- 672 Intel cases check all defined flags, including AF after CMP/ADD.
- 256 owned post-second-callback continuations execute the original full
  epilogue/RET and compare registers, flags and complete stack bytes.
- 224 owned guest-TLS cases check every architectural field, complete stack,
  unchanged data and full DWORD flags, including upper-byte-only nonzero values.

These are additional, partly overlapping oracle sets, not a count of unique
gameplay scenarios. The original v1 sources and receipts remain unchanged.
The supplemental header copies the verified v1 helper prefix before its main;
no warnings are disabled and C structure padding is excluded from comparisons.

## Actual range-query requirement and next continuation

The first child's `+0x100` pointer is captured at `0x141b4b2e0` and targets
`0x1412e5508`. Its entire 37-byte/12-instruction body matches the terminal
capture and both copies of page `0x1412e5000`. It reads a base at child offset
`+8`, forms `base+16`, and checks the request against that lower limit and
the upper limit `base+[child+0x118]` using unsigned 64-bit comparisons.
The additions wrap exactly as x64 LEA/ADD do. It does not call another function.

The captured query is `0x3000010540`, base is `0x3000000010`, and extent is
`0x1d1ffff0`. The independent interval model predicts true for
`[0x3000000020, 0x301d200000)`. That is a prediction from saved data, not yet
an actual GTA return value. Conditional on it, the parent delegates to the
same child's captured `+0x50` target, `0x1412e1bb4`.

`gta-virtual-range-code-v1` adds those two exact roots and 37 paired original
bytes. It preserves all 275 earlier group files, earlier operation semantics,
runtime and native limits. It has 124,050 operations, 437 captured windows and
276 groups. The conditional callback retains its original guarded instructions
and explicit unsupported dependencies; no fixed result replaces it.

`virtual-range-qualified-v1` checks the reached predicate at sanitized O1/O3:
4,096 original Intel/independent-model cases, including actual captured values,
unsigned wrap and boundary cases, and 11 rejected access/code/budget cases.
Lower-bound failures also succeed with a deliberately short object view,
checking that the upper-limit field is not read on that path. All 124,065
routing probes and the new ARM64 group compilation pass. The 233 other newly
prepared operations have guard/routing checks, not an independent full-function
game-behavior oracle for the conditional callback.

Fresh `gta-virtual-range-startup-v1` completed under the original limits and
frozen runtime. It passed the previous range/delegation frontier and reached
`0x140d9f92c`, with status `JN_PREPARED_CODE_CHANGED`. Native-budget units total
14,502,914,221 and API dispatches total 29,588: 18,593 more units and 341 more
calls. All 29,244 earlier handled records compare. The new trace has 29,585
handled records, with no interpreter, truncation or wall stop. Native execution
took 728.214063 seconds after a 201.116444-second host link; these times are
Mac observations, not FPS or a controlled performance comparison.

`virtual-range-api-tail-qualified-v1` checks the additional API arguments,
results and relevant memory outputs against the actual process allocation,
pointer-encoding and critical-section history: 55 balanced lock pairs,
92 encode/decode pairs, 46 heap-size queries and one critical-section
initialization. Nine corrupted-record controls reject. No new API was added.
The native allocator callback's page/header/descriptor inputs were not captured
as a complete independent before/after witness. Its entire behavior or whole
Windows equivalence is not established by the valid API tail alone.

The next stop is an original object initializer. Its live first bytes begin
`48 8b c4 48 89 58 10 56`, match both copies of page `0x140d9f000`, and differ
from the old explicit coverage-stop byte `aa`. Investigation must establish its
data writes and two direct helpers before preparing it. Original code, assets,
memory permissions and stale-code checks are preserved. The lane is released;
no iPhone operation or playable package is ready.

New evidence in the same directory:

- `virtual-method-return-qualified-v1/receipt.json`.
- `virtual-method-transition-qualified-v1/receipt.json`.
- `virtual-range-investigation-v1.json`.
- `gta-virtual-range-code-v1/receipt.json`.
- `virtual-range-qualified-v1/receipt.json`.
- `virtual-range-startup-runtime-header-binding-v1.json`.
- `gta-virtual-range-startup-v1/receipt.json`.
- `virtual-range-api-tail-qualified-v1/receipt.json`.

The next requirement is the reached initializer at `0x140d9f92c` and its actual
dependencies. Qualify the original behavior independently; retain explicit
unsupported stops. Full initialization, resource/file/module and
graphics composition, the first original Mac scene, private Telegram package,
iPhone gameplay and the requested performance/thermal qualification remain
separate gates. No USB connection is needed for this Mac investigation.

## Initializer follow-up: evidence captured, exact conversion qualified

`gta-initializer-dependencies-startup-v1` completed a same-stop original-entry
capture. Its five paired ranges match; all 29,585 prior handled records and
terminal registers/flags/XMM compare. Instruction/API counts and the stopped
address are unchanged. It is evidence acquisition, not further startup progress.

`packed-int-float-qualified-v2` independently qualifies exact `0f5bc0` through
Intel execution, the generated guarded core and separate ARM64 compilation.
Original GTA preparation has not yet admitted that instruction or the newly
captured helper. The latter's 39-byte body exposes another conditional call
and an uncaptured decision cell; those actual answers remain unknown.
The precise next dependencies and completed/pending checklist are in
[the initializer report](JSNOW-STARTUP-INITIALIZER.md).

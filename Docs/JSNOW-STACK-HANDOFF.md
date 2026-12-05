# Original GTA stack handoff — 27 November

The registry continuation completed: the original program passed both optional
registry lookups, then stopped at another block whose current bytes had not been
prepared. Think of this as translating the next eight lines of a book. It does
not mean the whole game is translated or playable.

Evidence below is under `Reports/local/jsnow-gta-intake-20261109/`.

## Completed registry result

`gta-registry-open-startup-v1/receipt.json` records 14,504,410,181 native-budget
units, zero interpreted instructions, 33,449 API dispatches and 33,446 handled
records. The gain over the initializer observation is 11,557 units and 24
dispatches. There are 25 newly handled records because one previously attempted
registry call is now handled. Native observation took 710.959423 seconds.

Both actual `RegOpenKeyExW` calls return error 2 for an absent key in the explicit
empty, sealed virtual registry. No installed SDK or publisher/license data is
invented. `registry-progress-audit-v1.json` independently checks those two
records and the other 23 new records; eight altered controls are rejected.
All 33,421 earlier API records and 37 common snapshots compare, with only four
exact own-run clock-output words explaining three differing snapshots.
The trace does not capture the registry output writes or inline key contents at
these calls; the bridge fixtures, not an empty trace window, test those writes.

The new original boundary is `CODE_CHANGED` at `0x140a61df8`.

## What the stopped block does

The paired stopped-page capture contains all eight instructions / 41 bytes.
They put callback address `0x14199fde0` in RCX, undo 40 bytes of stack space,
restore the saved RBP, and jump through a stack slot to `0x1417f80e0`.
The latter helper already has prepared coverage. The valid caller return token
is at the original RSP+40 (`0x141804ff4`), not the value at the original RSP.
No callee return or callback result is invented by the qualification fixtures.

Read-only helper inspection finds 80 guarded operations in
`0x1417f7fd4–0x1417f80f6`: lock, decode list pointers, query allocation size,
optionally grow, append encoded callback, advance encoded end and unlock.
The wrapper maps its result to the registration status. Earlier actual trace
calls 33,439–33,445 already use this path: begin `0x72007160`, advanced end
`0x72009460`, allocation size `0x3000`. If that state is unchanged, this
registration fits without growing the allocation. This is a conditional
prediction, not a substitute for the active original observation.

The callback itself jumps to `0x14392cb2b`, an explicit missing-code-window
stop. Registration stores the callback; it does not invoke it. Therefore that
deferred target is not assumed to be the next actual startup stop. Captured
table slots `0x1419b65d0–0x1419b6608` contain eight further prepared registration
stubs; the next distinct initializer at `0x1419645c4` also has prepared coverage.
Static coverage alone does not establish their execution or correct outcomes.

Existing LEA, ADD, MOV, memory XCHG and indirect-JMP emitters support this block.
`observed-stack-handoff-plan-v1` adds its already captured 4 KiB page: 504 windows,
1,665,893 captured bytes, unchanged 8,093 roots and unchanged preparation limits.
`gta-observed-stack-handoff-code-v1` has 126,678 operations: nine additions and
one repaired coverage placeholder. A prior supported JMP at RVA `0xa61c1a`
also gains an explicit exact-original-byte guard; its semantics are unchanged.
The separate `observed-stack-handoff-candidate-audit-v2.json` verifies this
restricted difference, all ten explicit scope stops and earlier semantics.

## Independent checks

`observed-stack-handoff-checked-v3` compares the eight original generated bodies
against Intel execution: 4,097 cases and 29 rejections at each O1/O3, with
ASan/UBSan. General/vector registers, defined flags, floating-point control and
the full fixture stack are compared. Native instruction accounting and JSNOW's
per-block completion marker are checked separately from Intel machine state.
Budget, execute permission, changed bytes, stack access, indirect read and target
rejections remain explicit. The real original destination is not executed in
these owned fixtures.

The preserved failed v1 fixture had an invalid host-pointer expression, corrected
in the fixture. The v2/diagnostic fixtures incorrectly treated JSNOW's completion
marker as Intel architectural state; their expectation was corrected. No game,
runtime, emitter, permission or stale-code behavior was changed for these fixes.

`observed-stack-handoff-structure-v1` checks 126,693 routes / 303 groups per
optimization level and compiles the three changed/new groups for ARM64 iOS.
These are structural and compile checks, not a linked phone game or FPS proof.

## Original-entry observation

`gta-stack-handoff-startup-v1` completed with the unchanged qualified
`registry-runtime-v2`, exact original input and live-byte guards. It reuses
unchanged objects and rebuilds only the changed dispatcher/groups. Bounds remain
18 billion native-budget units, 1,485 native seconds, 1,500 process seconds and
four million post-anchor instructions. There is no checkpoint skip or limit
increase.

The actual result is 14,504,431,230 native-budget units / 33,773 API dispatches /
33,770 handled records: **+21,049 units / +324 dispatches**. Native observation
took 635.315830 seconds. All 33,446 earlier handled records compare. The 37
common snapshots have 34 byte-identical states; four exact own-run QPC output
words explain the remaining three. `stack-handoff-api-tail-audited-v1.json`
independently checks all 324 new records and rejects five altered controls:
48 enters, 48 leaves, 90 pointer decodes, 90 encodes, 45 heap-size queries, two
lock initializations and one real performance-counter query. No new API
response is invented. The paired post-stop reader closes unchanged after two
requests, charging 16,384 bytes, without resuming the guest.

The next actual stop is `CODE_CHANGED` at `0x1417fa0c0`. Its first 25
instructions / 115 bytes classify a floating input, widen it and branch to
separate math paths. The current captured input is float bits `0x3db2b8c3`
(`0.0872664675116539`); a paired captured literal is the exact double `0.5`.
Existing emitters support that prefix. `observed-float-prefix-plan-v1` retains
the same 504 windows and adds 976 actually captured bytes.
`gta-observed-float-prefix-code-v1` adds 102 operations, retaining prior supported
semantics, guards, roots and ten explicit scope stops; 4,292 static slots remain.
The independent candidate audit admits no whole-routine equivalence.

`observed-float-prefix-checked-v1` compares the exact 25 generated instructions
against Intel: 10,233 cases / 109 rejections per O1/O3 with ASan/UBSan. All three
real branch exits are gated in owned fixture pages; the unknown math tails do
not execute in those checks. The cases cover both signs, exponent/fraction
classes, the actual recorded input, the pi/4 threshold, guards, budgets,
permissions and rejected FP modes/denormals. GPR/XMM, defined flags, stack and
MXCSR are compared; JSNOW's block-completion marker is checked separately.
The original snapshot does not expose MXCSR: its default masked mode is a
declared fixture assumption, not captured original-state evidence. Unsupported
modes remain explicit runtime stops. An early checker preflight wrongly expected
a control tag on the JMP descriptor; it was corrected to inspect its actual
opcode/successor, without changing the program or runtime. The preflight record
is preserved.

`observed-float-prefix-structure-v1` checks 126,795 routes / 304 groups per
optimization level and compiles the two changed/new groups for ARM64.
`float-prefix-retained-self-comparison-v1.json` checks all 33,770 existing API
records against the new candidate before another original run; it is a
self-comparison, not a Windows oracle. `gta-float-prefix-startup-v1` completes
with the unchanged runtime and bounds: 14,504,446,430 native-budget units,
34,046 API dispatches and 34,043 handled records. The gain is 15,200 units /
273 dispatches; observation takes 731.129348 seconds. All 33,770 prior handled
records compare. Of 37 common snapshots, 34 are byte-identical; four exact
own-run QPC output words explain the other three. This passes the reached
floating prefix in original startup, not every input or the whole math library.

The new actual stop is `CODE_CHANGED` at `0x140954514`. Its paired current body
has 24 instructions / 83 bytes. It requests 72 bytes through the original
allocator dispatcher at `0x140001000`; it does not call a replacement malloc.
The already prepared dispatcher supplies alignment 16 and uses the original
TLS allocator's vtable. The not-yet-executed request's allocator/result is not
independently observed at this stop. With the actual incoming RDX/R8 both zero,
a non-null return would put two self-links in its first 16 bytes. A null return
would eventually attempt address 8, not gracefully return an allocation error.
The caller's valid return is at current RSP (`0x1408fafcb`); the captured stack
window begins 64 bytes below RSP. Existing emitters support all 24 instructions.
Exact preparation and independently checked, gated caller behavior are next;
the unknown allocator outcome must not be invented.

`observed-allocation-caller-plan-v1` adds exactly one paired 4 KiB page,
retaining 505 windows / 1,670,965 bytes and the same roots and limits.
`gta-observed-allocation-caller-code-v1` adds 46 operations and repairs two
coverage placeholders; prior supported semantics and all ten explicit scope
stops remain unchanged. Its independent audit finds no runtime/emitter change.
`observed-allocation-caller-structure-v1` checks 126,841 routes / 305 groups
at O1/O3 and compiles both changed/new groups for ARM64.

`observed-allocation-caller-checked-v1` compares eight prefix instructions and
sixteen separately entered suffix instructions against Intel. At each O1/O3,
4,097 prefix cases, 8,193 declared-suffix cases and 95 rejections pass under
ASan/UBSan. The allocator is fenced off; suffix inputs declare owned allocation
outcomes, not GTA's unknown allocator return. Registers, defined flags, stack
and object memory compare. Both null-result cases reject the access at address
8; the 56 bytes beyond the two links remain unchanged. No whole-allocator or
gameplay equivalence is claimed. Captured MXCSR remains unavailable.

The typed retained-prefix reader passes four regressions and compares all
34,043 existing records against this candidate without a guest rerun. Peer
review finds a structural-checker input-binding omission. The separate
`observed-allocation-caller-bindings-v1.json` receipt verifies 392 input hashes
and immediate parent links, rejecting 12 altered bindings. The new observer
requires this proof and verifies its input hashes. No sealed prior proof was
edited or rebuild repeated. `gta-allocation-caller-startup-v1` is the next
original-entry build/observation with the unchanged runtime and limits; its
result is pending. All 34,043 earlier handled records must compare. Linking completes in 105.964945 seconds,
reusing 304 translation objects and compiling only three. Original execution is
finished. The original-entry observation completes in 617.633988 seconds:
14,504,482,583 native-budget units / 34,795 API dispatches / 34,792 handled
records, a gain of 36,153 units / 749 dispatches. All 34,043 earlier records
compare. Of 37 shared snapshots, 34 are byte-identical; four exact own-run
clock-output words explain the other three. GTA proceeds beyond the caller
and later initializer work without an allocation-response substitution.

The new actual boundary is `UNSUPPORTED` (status 9) at `0x14196a14d`, exact
bytes `0f5bc0`: CVTDQ2PS XMM0,XMM0. Its four integer inputs are `0x6d18,0,0,0`.
The unchanged integer-only conversion emitter already has Intel/control/guard
qualification at an earlier original site, but admission is restricted to that
site. The smallest next change is to admit this exact reached encoding at this
one additional address, with current-byte guards and the same MXCSR subset.
The six following instructions use existing scalar arithmetic/store/return
handlers. Four current paired data pages were acquired without resuming GTA;
whole seven-instruction math behavior is not independently qualified yet.

The 749 new API records include a third semaphore, two real millisecond-clock
queries, QPC and a GetLastError/FlsGetValue/SetLastError sequence. An exact
independent audit now passes (`allocation-caller-api-tail-audited-v1.json`),
rejecting 50 corrupted/incomplete controls. Its retained reader compares all
34,792 records and passes four regressions. A preflight initially assumed the
caller return was at RSP; the actual seven-instruction suffix restores 40
bytes first. Only that planner assumption was corrected; its failed source and
receipt are preserved. The revised plan adds no captured bytes, roots or
limits. No real GTA frame, complete initialization, graphics or phone milestone
follows.

The first generic tail audit fails closed on the newly encountered semaphore-A
variant; `float-prefix-api-tail-audited-v1.json` preserves that failure. The
actual row is the second successful semaphore creation in retained history,
with `(NULL, 0, 32767, NULL)`. The separate
`float-prefix-api-tail-audited-v2.json` audit now checks all 273 new records
using the qualified four-argument contract and actual creation history. All
33,770 prior records compare; 28 altered/incomplete controls are rejected.
Unused semaphore stack values are explicitly not treated as API arguments.
This is API-contract evidence, not whole-Windows or gameplay equivalence.

During the original run the Mac reported CPU speed limiting. A temporary,
same-user animated-wallpaper pause was automatically reversed after the owned
process exited; `float-prefix-host-load-intervention-v1/receipt.json` records
`restored=true`. The later speed-limit observation is not isolated causal
evidence and says nothing about iPhone thermal performance. No execution bound,
guest instruction or runtime was changed for the intervention.

The next delivery gates remain completed initialization, original file/provider
and graphics bindings, a first original interactive scene, private Telegram
playable publication and signed HALLOW delivery. GTA phone gameplay, max settings,
120 FPS, <=10% phone work and five-hour low-heat stability remain unqualified.
The iPhone is not needed for this Mac preparation step.

## Parallel input-validation correction

The root registry path validator now explicitly bounds each admitted ASCII
component to 255 characters. This conservative subset follows Microsoft's
[RegistryKey validation](https://github.com/dotnet/runtime/blob/main/src/libraries/Microsoft.Win32.Registry/src/Microsoft/Win32/RegistryKey.cs).
The ambiguous absolute-path wording in the
[registry limits page](https://learn.microsoft.com/en-us/windows/win32/sysinfo/registry-element-size-limits)
is not treated as proof of Windows total-path equivalence. Value-name
backslashes remain data. Added fixtures cover 255/256, nested/relative paths
and unchanged output on unsupported input. `registry-component-boundary-checked-v1`
passes 418 checks per O1/O3 with ASan/UBSan and ARM64 compilation.
`registry-win32-root-integration-v1` passes the SDK/guest-ABI/ownership/rejection
checks against the freshly staged root runtime and compiles for ARM64.
The GTA experiment keeps its unchanged, separately qualified frozen
registry implementation, whose empty snapshot is unaffected by this limit.

The main `PreparedWin32.c` is now byte-identical to the qualified frozen v2
source: its semaphore-A, multimedia-clock, modern default critical-section and
growable private critical-metadata changes are no longer absent from root.
Default/spin fixtures now check 65th-lock success instead of the obsolete
fixed-capacity failure. Invalid input, ownership, memory canaries, legacy limits
and injected allocation failure remain covered. `win32-root-feature-integration-v1`
passes 20 owned-fixture executions across O1/O3 under ASan/UBSan, including the
separate-object lifecycle, and compiles root PE/Win32 for ARM64. It reuses sealed
owned fixture inputs, not historical runtime objects. This is main-source
integration evidence, not a signed HALLOW build, original GTA phone execution
or graphics/performance qualification.


## Reached packed conversion — same emitter, one additional address

`observed-packed-conversion-plan-v1` retains all 505 windows / 1,670,965 bytes,
roots and limits; it adds no captured bytes. `gta-observed-packed-site-code-v1`
adds the six following instructions and replaces only the reached conversion's
unsupported admission at `0x14196a14d`. The old qualified site remains admitted.
The candidate audit verifies unchanged prior supported semantics, guards and
ten inherited stops. Scope expansion is explicitly recorded; the emitter and
runtime implementations are unchanged.

`observed-packed-site-checked-v1` passes 32,768 Intel states and eight control
rejections per O1/O3, including the captured operand under all 64 sticky-flag
combinations. A staged test copy replaces one random vector with this operand
and changes only the two instruction-address seeds; the root fixture is not
edited. Eight outside addresses and 76 other encodings remain rejected; five
prior forms are unchanged. This binds the exact generated current guard/body
to the unchanged qualified emitter and inherited real-core checks. It is not
a fresh current-site core session or independent whole-tail qualification.
The original MXCSR control word remains unobserved; default masked control is
an explicit fixture assumption, with other modes still rejected.

`observed-packed-site-structure-v1` checks 126,847 routes / 306 groups per
O1/O3 and compiles the changed/new two groups for ARM64. The separate
`observed-packed-site-bindings-v1.json` checks 393 input hashes and rejects
12 altered bindings. All 34,792 retained records self-compare against the new
candidate without a guest rerun. `gta-packed-site-startup-v1` is the next
unchanged-runtime original-entry build/observation. Linking completes in
106.888856 seconds with 305 objects reused and three rebuilt; original execution
is running. Its result is pending. No complete initialization, graphics, GTA frame, phone gameplay, 120 FPS,
<=10% work or five-hour heat milestone is established by these checks.

## Completed first packed-site continuation

`gta-packed-site-startup-v1/receipt.json` completes in 639.911126566 seconds:
14,504,482,642 native-budget units, 34,798 dispatches, 34,795 handled records.
The gain is 59 units and three calls (GetLastError, FlsGetValue, SetLastError).
All 34,792 earlier records and 37 shared snapshots compare, with only four
exact own-run QPC words. The next UNSUPPORTED is `0x14196a0a1`, also exact
CVTDQ2PS XMM0,XMM0. Current XMM0 is integer lanes 0x3af6,0,0,0; original MXCSR
is still unobserved. Its seven-instruction/40-byte tail uses the same three
constants, stores to `0x141dd9098`, then returns through RSP+40.

The existing captured production graph contains four exact matching sites. Two
are supported; the remaining two are guarded unsupported stops at the current
address and `0x1407d2dbe`. They are being prepared together without changing
the qualified emitter. The second is not proven executed. No unknown encoding,
new entry root, skipped guest prefix, stale-code permission or raised bound is
admitted. The prior observation-start paragraph is historical; this completed
receipt supersedes its pending status. No first GTA scene or phone qualification
is established.

## Remaining exact-site batch and next original observation

`observed-packed-sites-plan-v1` keeps 505 windows / 1,670,965 captured bytes,
8,093 roots, and adds no captured bytes. `gta-observed-packed-sites-code-v1`
contains 126,850 operations (+18), 4,222 below the unchanged ceiling. Existing
groups 94 and 297 change and group 306 is appended. Both prior supported
conversion sites and ten explicit scope stops remain intact. The independent
candidate audit permits only the two exact, previously guarded unsupported
conversion admissions plus their captured successors. Whole tails remain open.

`observed-packed-sites-checked-v1` checks all four exact generated instruction
bodies and guards. Each new PC passes 32,768 Intel cases/eight control
rejections per O1/O3, with all six sticky flags exercised. The actual stopped
operand is injected at the reached PC; use at the other site is explicitly an
owned test input, not an observed future operand. Other 76 encodings and 17
outside addresses retain old behavior; 14 damaged generated bodies are rejected.
The existing actual-core stale/permission/control/quota proof is retained by
exact hashes; no fresh whole-tail/session result is invented.

`observed-packed-sites-structure-v1` checks 126,865 routes/307 groups per level
and compiles three changed/new ARM64 groups. `observed-packed-sites-bindings-v1.json`
checks 397 source/input hashes and 12 corrupt controls. The new three FLS/error
records pass `packed-site-api-tail-audited-v1.json` with 36 altered controls
rejected, including saved-error restoration; four regressions pass in
`packed-sites-retained-checked-v1`. The retained reader covers all 34,795 records.

`gta-packed-sites-startup-v1` is the next sole original-entry observation. It
uses the same frozen runtime, original input, every guest instruction, guards
and 18-billion/1,485-native-second/1,500-process-second/4-million-followup bounds.
Its result is pending. No complete GTA initialization, graphics or game frame,
playable Telegram publication or requested phone qualification is established.

## Combined conversion observation completed

`gta-packed-sites-startup-v1/receipt.json` completes in 615.379400039 seconds,
+86,900 native-budget units / 102 API dispatches. Totals are 14,504,569,542 /
34,900 / 34,897 handled records; all 34,795 prior records and 37 snapshots
compare with only four exact own-run QPC words. Reused objects:305; rebuilt:4;
link:115.982755 seconds. The admitted conversion is passed. Its next UNSUPPORTED
is `0x1417fa18b`, exact `66 0f e6 c2` (CVTTPD2DQ XMM0,XMM2). Captured XMM2
contains 0x3ff8000007784b2d / zero, i.e. 1.5000000278275352 / +0. Original
MXCSR remains unobserved. The following `f3 0f e6 d0` at `0x1417fa197` is a
second new form, CVTDQ2PD XMM2,XMM0. Only these two forms lack existing emission
in the captured 42-instruction/189-byte prefix. New bounded implementation and
Intel proof are in preparation; no whole range-reduction/trig function is claimed.

`packed-sites-api-tail-audited-v1.json` checks the 102 new known API calls
(16 enter/leave critical pairs, 28 pointer encode/decode pairs, 14 HeapSize),
compares all prior history and rejects 39 corrupt controls. This is typed API
evidence, not a full Windows/game oracle. All startup/graphics/gameplay/phone
and requested performance/thermal milestones stay separate and unachieved.

## Exact paired double/integer conversion admission

`packed-double-int-qualified-v1/receipt.json` qualifies the two exact captured
forms against raw Intel instructions at O1/O3: 262,144 double-to-integer cases,
65,536 integer-to-double cases, 1,024 control rejections, all 64 initial sticky
flag combinations and binary64 exponent fields. The real frozen core runs ten
cases per build, including stale/non-executable instruction guards, unsupported
controls and budget failures. ARM64 compilation passes; no phone run follows.
The new helper uses integer bit operations, not the older scalar conversion
helper. Truncation precedes the signed range decision, valid negative fractional
edge cases stay valid, and exceptional lanes follow the independently checked
masked-default behavior. Original MXCSR is unobserved; other controls stop.

`observed-double-conversion-plan-v1` retains 505 windows / 1,670,965 bytes and
8,093 roots, adds zero captured bytes, and does not infer a caller return.
`gta-observed-double-conversion-code-v1` contains 126,899 operations (+49), with
4,173 static slots left. Only `0x1417fa18b` and `0x1417fa197` admit the new
forms. Prior bodies, guards, runtime and ten scope stops remain unchanged.
The first site was reached; the second is captured but not yet observed.
The independent candidate audit binds both exact generated bodies and rejects
12 damaged bodies. `observed-double-conversion-structure-v1` checks 126,914
routes / 308 groups per O1/O3 and two ARM64 groups. Its separate binding proof
checks 399 source/evidence inputs and rejects 12 altered bindings.

`gta-double-conversion-startup-v1` is the sole new original-entry observation.
It retains the same frozen runtime and 18-billion / 1,485-native-second /
1,500-process-second / 4-million-followup limits. Its result is pending. No
complete startup, math-routine equivalence, original scene or phone/performance
result is established by the component and structural qualifications.

### Independent known older scalar issue

Source review identifies a separate problem in `jn_fp_to_int` in root
`jsnow/Windows/PreparedFloatingPoint.h` and the frozen runtime: it compares the
untruncated input against the negative integer limit. A binary64 input such as
-2147483648.5 should truncate to valid INT32_MIN with precision status, while
the old implementation selects the invalid-result status. This is not evidence
that GTA has reached that input. The new packed helper does not reuse that
path. A future fix needs its own direct Intel regression, rejected-mode/state
checks, versioned runtime and retained-prefix comparison; no sealed runtime
or original asset has been changed for this observation. Existing scalar NaN,
infinity and denormal inputs remain declared unsupported cases.

## Paired conversions passed in original startup; captured memory-unpack batch

`gta-double-conversion-startup-v1/receipt.json` completes in 801.870685147
seconds, with 14,504,569,598 native-budget units / 34,900 dispatches / 34,897
handled records. Gain: 56 units and zero API calls. All 34,897 prior records
and 37 shared snapshots compare, allowing only the same four individually
recorded own-run QPC words. Objects: 307 reused / three rebuilt; link took
189.861376 seconds. The two new conversions are passed and execution reaches
the caller at `0x14196aa2f`, now UNSUPPORTED for `0f14154ab50800`. This is
bounded original continuation, not independent equivalence of the whole math
function or completed startup/gameplay.

The actual following capture has 134 instructions / 581 bytes ending at RET.
Three exact RIP-relative UNPCKLPS XMM2,m128 forms occur at `0x14196aa2f`,
`0x14196aa57`, `0x14196aa82`; all reference `0x1419f5f80`. Only the first is
proven reached. Preparation is batching these identical effects, with distinct
exact instruction guards and no new roots or permissions. The standalone proof
requires aligned, fully readable m128; it does not emulate a Windows exception
for unaligned input or claim a minimal eight-byte hardware fetch. Whole caller
behavior remains unqualified. No original scene or final phone goal is done.

## 27 November — memory-unpack continuation, production read/save qualification

The original-entry result `gta-unpack-memory-startup-v1/receipt.json` completes
at 14,504,586,437 native-budget units / 34,980 dispatches / 34,977 handled
records, +16,839 / +80 from the double-conversion result. Observation is
634.912338895 seconds; host link is 139.079079635 seconds, with 308 reused and
three rebuilt translation objects. The prior 34,897-event history and 37 shared
snapshots compare, allowing only four exact own-run QPC output words.

The 80-event tail contains eleven critical-section/DecodePointer/HeapSize/
EncodePointer cycles and one final GetLastError/FlsGetValue/SetLastError triplet.
`unpack-memory-api-tail-audited-v1.json` validates its order, effective arguments,
results, imported dispatch targets and retained FLS/error state; it rejects 59
tail and six retained-prefix corrupted controls. Full-helper retention now ends
at 34,977 records. This remains a bounded JSNOW observation, not a whole Windows
behavior oracle or completed game initialization.

Next actual stop: `0x14096240f`, `f77b24`, IDIV DWORD `[RBX+36]`. RAX low word is
`0x5f0c`, EDX low is zero, RBX is `0x14261a1f0`, so the divisor address is
`0x14261a214`. Its current four bytes were NOT captured; an empty paired read
is not evidence of zero. The 31-instruction / 112-byte caller ends in RET and
contains later `0f5bc9` / `0f5bc0` candidates at `0x140962454` / `0x140962457`,
neither proven executed. `observed-signed-div-memory-plan-v1` adds no captured
bytes or roots. Independent exact-form proofs are required before admission.

Production source improvements are independently checked in:

- `Reports/local/hallow-catalog-download-lease-20261127/checked-v1/receipt.json`:
  41 owned contract cases, ASan host execution and ARM64 iOS module build.
  Shared FIFO protects catalog paths across clients and aliased file IDs;
  manual/legacy model download paths remain outside its ownership guarantee.
- `Reports/local/hallow-save-continuation-20261127/checked-v1/receipt.json`:
  18 successful / 14 rejected cases, ASan host execution and iOS module build.
  Checks include stale/no-checkpoint clouds, configuration-only progress,
  pending A versus same-size changed B, durable acknowledged parent recovery,
  cancellation/account/quiescence failures and callback errors.

The UIKit continuation hook is source-bound, not built in these module proofs.
Neither fix supplies the missing prepared-native GTA file/session adapter.
Mac preparation V2 remains an owned-fixture experiment: import-mode and compile
failures are retained in checked-v1/v2 and cannot admit GTA or native artifacts.
No original GTA frame, complete initialization/graphics, playable GTA package,
phone GTA, 120 FPS, <=10% phone work or five-hour thermal result is established.

## 27 November — signed division continuation and strict evidence policy

The completed original-entry run `gta-signed-div-memory-startup-v1` reports
14,504,616,837 native-budget units / 35,423 dispatches / 35,420 handled
records, +30,400 / +443 in 695.665399030 seconds. Its retained 34,977-record
comparison and 37 shared snapshots pass, with only four exact own-run QPC
words. The next CODE_CHANGED `0x140a4aea0` is an old missing-window placeholder,
not a refreshed supported instruction. Per-site hit counts for both earlier
conversions were not captured; whole-caller equivalence remains unqualified.

The 443 new records pass `signed-div-memory-api-tail-audited-v1.json` with
75 tail/history and six retained-prefix rejected mutations. All API contracts
are already implemented, including the one own-run QPC word. The scalar plan
passes: 23 instructions / 81 bytes, one new paired page / 4,096 bytes, unchanged
roots/caps/seven emitter scopes/ten deliberate stops. Both branch paths and
object accesses through exclusive offset +0x4c are retained. Candidate generation
is pending; original byte guards and checked reads/writes remain mandatory.

`hallow-gameplay-evidence-20261127/strict-v2` passes 21 owned groups under ASan
and optimization. Its alternative model counts actual supplied distinct
intervals and requires >=99% within 1/120 second, with exact/nextUp boundaries
and an uneven-average counterexample. It is not integrated into production
and does not measure game FPS, chip usage or heat. Earlier V1 evidence and
current unsigned-app inputs remain preserved. All five final areas remain open.

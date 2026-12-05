# Original GTA 16-byte object initializer

19 November 2026. This work follows PDF pages 6/9: prepare native JSNOW code,
then run the original first scene on the Mac before publishing a playable private
Telegram package. It has not produced GTA gameplay.

## What was reached

The completed `gta-leap-year-startup-v2` restarted the original executable and
compared all 31,921 earlier handled API records. It reached 14,504,110,152 native
budget units, 32,509 dispatches and 32,506 handled records, stopping with
CODE_CHANGED at `0x140813d5c`. The 585 new records have a separate audited receipt;
its one HeapReAlloc is checked through observable allocation history, not through
uncaptured payload bytes. No game assets or original executable were patched.

The next captured function is 26 bytes and seven instructions. It writes a pointer
at object offset 0, DWORD zero at offset 8 and DWORD eight at offset 12, then
returns the object pointer. The actual object at `0x142564400` was zero-filled.
The actual caller return token is `0x14095c796`; the retained guarded CALL is at
`0x14095c791`. Its exact C++ type and the pointed-to data's meaning are not known.
Calling this a particular game subsystem would exceed the evidence.

In simple terms, this function fills three boxes in a small record and hands the
record back. The next replay checks whether GTA can continue after that step.
This is a startup dependency, not a displayed game frame.

## What changed and what was checked

`object16-investigation-v1.json` binds matching paired code/object snapshots,
the caller and register/stack evidence. The retained original mapped operation
contains only the old one-byte unsupported prefix; it is not a captured old
26-byte body. The full current 26 bytes are independently retained unpatched.

`gta-object16-code-v1` admits this captured function with existing emitters:
124,992 operations, 459 code windows and 1,513,532 captured code bytes. Existing
entry roots and earlier blocks remain; group 44 changes at the old stop, and new
group 290 holds the six added operations. No API shim, instruction semantics,
permissions or stale-code checks changed.

`object16-qualified-v1` passed at ASan/UBSan O1 and O3:

- 8,193 return cases per build compare the unpatched original instructions
  running on Intel with translated registers, flags, XMM/MXCSR, memory and
  canaries. Only the architecturally undefined AF flag is excluded. The fixture
  requests an exact owned mapping without overwriting another mapping; failure
  to obtain it would be an explicit oracle failure.
- 52 rejection cases per build cover code changes, execute permissions, budgets,
  invalid/short output ranges, partial-store effects, bad returns and wraparound.
- 125,007 routing cases cover all 291 groups using owned routing stubs. These
  stubs and the instruction fixture are not fresh full-runtime qualification.
- Changed group 44 and new group 290 compile for ARM64 iOS. Compilation is not
  deployment, signing, a phone run or a performance result.

Actual MXCSR was not captured; independent fixture variants do not fill that gap.
No speculative game/API implementation was added.

## Original-entry result and recording gap

`gta-object16-startup-v1` finishes guest execution at CODE_CHANGED
`0x140746c34`, with 14,504,281,463 native-budget units and 32,922 dispatches.
It adds 171,311 units and 413 dispatches to calendar v2, with no interpreter,
trace-freeze manipulation or wall-limit stop. The link takes 442.383377 seconds;
guest observation takes 1,112.984460 seconds. Shared-host timings are not FPS.

The recorder saturates at 32,768 API records, and the strict driver rejects this
capture as INCOMPLETE. All first 32,506 earlier records remain available; a
separate prefix-only comparison now checks all 32,506 earlier records using the
retained contracts and rejects ten altered controls. Only 262 following records were
retained. Missing records are not reconstructed, and the full new tail is not
audited. The readonly post-stop reads close with unchanged CPU state and no
execution resume. The failed receipt and all raw output remain unchanged.

The next paired body is 108 bytes / 28 instructions. It walks a stored pointer
array, invokes two retained direct callees and resets global state. Its actual
pointer, WORD count and flag are zero. This supports an empty-path interpretation,
not an exact game-subsystem name or proof that the general array/allocator paths
are correct. No branch, call or comparison was skipped.

`object16-trace-capacity-qualified-v1` derives 40,960 recording slots from the
actual compiled 32,768-record header. Sanitized O1/O3 checks actually record every
slot, test both exhaustion boundaries and preserve existing observer behavior.
The larger recorder uses 62,259,264 bytes. This fixes observation capacity, not
game execution. The failed capture remains INCOMPLETE. Runtime behavior, original-entry execution,
18-billion-unit ceiling, four-million follow-up policy, 1,485-second native wall
limit, 1,500-second process deadline and 900-second host-build deadline remain.
The 64 MiB main observation limit remains fail-closed; fitting all future record
payloads is not established. `gta-object16-startup-v2` is the fresh retry using
the qualified recorder and unchanged game code. Before launch, review caught a
header-search precedence error: the older runtime staging header would reject
the existing four-million follow-up allowance. The retry checks that both recorder
users resolve the new header and that the qualified staging header is selected.
Its completed capture and full tail audit are recorded below; this recording
repair is not further game execution or a gameplay result.

The immediate-parent cache reuses only hash/options/header/asset-matched objects.
Historical compiler/SDK binary identities remain unknown. Readonly post-stop
requests cannot resume execution or mutate guest memory.

## Completed recorder retry and full API-tail audit

`gta-object16-startup-v2` completes at the same `0x140746c34` boundary and
14,504,281,463 native-budget units / 32,922 dispatches as v1. It retains all
32,919 handled API records without truncation, interpreter work or a wall stop.
The host link takes 321.937980 seconds and guest observation 856.209058 seconds;
these shared-host timings are not FPS or a controlled speed comparison.
All 32,506 earlier handled records compare. This retry repairs the evidence gap;
it does not execute further than the already observed v1 stop.

`object16-api-tail-qualified-v1.json` audits all 413 new records against the
retained contracts: 58 enters, 58 leaves, 80 encodes, 80 decodes, 40 heap-size
queries and 97 spin-count critical-section initializations. All recorded locks
are unheld at the final stop. Twenty-eight changed controls are rejected. The
262 retained v1-tail records compare in an explicit prefix-only projection;
v1 remains INCOMPLETE and its uncaptured values/count are not reconstructed.
This is not an independent Windows oracle or actual heap-payload qualification.

The next actual 108-byte pointer-array reset is documented separately in
[the scoped investigation and checklist](JSNOW-POINTER-ARRAY-RESET.md). Its first
preparation ran out of disk space and remains INCOMPLETE. Only its failed,
regenerable monolithic generated C file was retired with a hash/reproduction
notice. Thirty-two evidence text files were transparently compressed with
unchanged SHA-256, recovering 1,302,081,536 physical-file-block bytes. A fresh
preparation is running in `gta-pointer-array-reset-code-v2`; it has not passed
native qualification or run in original startup yet.

## Why original-entry runs are expensive

The counter records completed prepared guest operations, normally one per x64
instruction, not host hardware instructions or rendered frames. Host dispatch,
permission checks, byte guards and backend work take extra time outside that count.
The completed calendar run reaches rewritten entry `0x14382abbb` at
14,500,559,494 units; 3,550,658 further units precede its stop. Eighteen of 25
widely spaced earlier snapshots are in the same rewrite arithmetic region.
These are instruction-counter observations, not wall-time percentages or proof
of complete Windows-equivalent startup. The broader purpose of that image
rewriting is not established. See [phase evidence](JSNOW-STARTUP-PHASE.md) and
[the independent-oracle limits](JSNOW-STARTUP-STREAM.md).

The retained profile suggests checking current-thread stack arena lookup as a
possible future optimization. Its speed effect has not been measured; the current
replay leaves that lookup unchanged. No loop was skipped or budget raised.

## Bounded larger-batch plan

`captured-frontier-plan-v1/receipt.json` seals a separate windows-only plan:
485 windows / 1,648,563 bytes, including 135,031 newly covered bytes, with no
new roots. It checks 123,275 existing expected-byte guards and 122,410 supported
intersections, with matching overlaps and no guard cut. Seven existing graph
frontiers have paired captured executable-section bytes. The runtime must still
check current execute permission; readable snapshots do not grant it.

Twenty-five data-only rejection controls cover conflicting/unmatched captures,
non-executable/out-of-image candidates, missing or split guards, invented bytes,
root changes and cap changes. The first fixed-input pass rejected an incorrect
sorted-input assumption in the new planner; validation now sorts a copy and keeps
the retained append-ordered file unchanged. That pass created no output directory
and performed no game decoding or execution.

The plan has not run the production decoder or produced game C code. Graph growth
is unknown; only 6,080 operations remain below the unchanged 131,072-operation
static cap. Future preparation must recompute the original graph using the exact
production path, preserve every earlier supported operation and special-emitter
scope, retain explicit unsupported stops and qualify new bodies/routing before
an original-entry replay. A previous informal graph diagnostic used an incorrect
original-address set and establishes no preparation or runtime failure.

This plan is intended to reduce tiny preparation/replay cycles. It is not evidence
that all covered functions will run or that the next game stop is resolved.

## Remaining scene and product gates

The current startup host has no GTA archive-backed file provider connected.
The current D3D11 display adapter does not yet consume the qualified indexed
vertex path or bind actual GTA materials/resources, and fixture shader compilation
is not a completed baked-phone-shader path. HALLOW's prepared-title registry has
not qualified GTA. Signed, iOS-safe delivery of newly prepared code to an
installed app also remains unresolved; ARM64 object compilation does not grant
code-delivery permission. See [the code-version and delivery limits](JSNOW-CODE-VERSIONS.md).
These are concrete dependencies beyond the current stop.

The two-hour requested gameplay deadline was missed. Complete initialization,
graphics initialization, interactive GTA, extended gameplay, phone deployment,
120 FPS, at most 10% phone workload and five-hour thermal stability remain
separate, unverified milestones. No phone connection is needed for this run.

Evidence lives under `Reports/local/jsnow-gta-intake-20261109/`. Run commands:

```sh
python3 Scripts/check_jsnow_object16.py --output Reports/local/jsnow-gta-intake-20261109/object16-qualified-NEXT
python3 Scripts/replay_jsnow_object16_v2.py --output Reports/local/jsnow-gta-intake-20261109/gta-object16-startup-NEXT
```

The replay is bound to the qualified v1 receipt; use a new reviewed driver if the
qualification version or sources change. Preserve old receipts and failed runs.

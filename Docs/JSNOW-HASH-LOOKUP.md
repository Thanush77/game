# Original GTA: the reached lookup division

19 November 2026. This is original-game startup work under the Invention Plan's
pages 6/9. It has produced no GTA frame, playable scene or phone performance result.

## Completed release-wrapper continuation

`Reports/local/jsnow-gta-intake-20261109/gta-conditional-unlock-startup-v1/receipt.json`
completed with the real retained backend and unchanged execution limits:

- 14,504,089,181 native-budget units, zero interpreted instructions.
- 31,876 API dispatches and 31,873 handled records; all 31,871 earlier handled
  records compare using the retained validators.
- The two new actual calls release the outer critical section and later enter
  it again. `conditional-unlock-api-tail-qualified-v1.json` independently checks
  their known contracts/import bindings and rejects five altered controls.
- It advances by 116 budget units and two API dispatches. Native execution takes
  667.696972 seconds and linking 222.750660 seconds on this Mac. These are startup
  timings, not game FPS or a controlled benchmark against the previous run.
- The next stop is **UNSUPPORTED (9)** at `0x141303b04`, not a changed-code stop,
  timeout, completed initialization or failed game.

In simple language: GTA has released its table lock, acquired it again for a
lookup, and reached the small division that chooses a bucket in that table.
The bucket division exists in JSNOW but had not been enabled at this address.

The new handled records retain these actual values (additional register
arguments in the raw trace are not additional parameters to these calls):

| Record | Actual caller | Call / first argument | Observed RAX before → after | Last error before → after |
|---|---|---|---|---|
| 31,872 | `0x1412e7fa2` | LeaveCriticalSection / `0x142c52928` | `0x3000008220` → same | 0 → 0 |
| 31,873 | `0x1412e5612` | EnterCriticalSection / `0x142c52928` | `0x80950108` → same | 0 → 0 |

These are void APIs; unchanged RAX is not a fabricated success code. The
post-stop copy also contains the actual `y` string at R15 (`0x141a2bbb4`), with
nearby `x`, `z`, `area` and `street` strings. This helps identify the table-input
context but does not establish a rendered world or prove what every key means.

## Actual evidence and smallest change

`hash-lookup-division-investigation-v1.json` binds the completed receipt, prepared
manifest, original executable, decoder, paired current bytes and final CPU state.
The actual bytes are `f7f1` (bare unsigned `DIV ECX`), matching the retained guarded
operation. At the stop EDX is zero, EAX is 2,157,248,776 and ECX is 11. The expected
quotient is 196,113,525 and remainder 1. The surrounding captured instructions
index a table using that remainder. Table heap contents were not acquired here;
this is not a Windows oracle for the whole lookup or the game's state.

The already checked `Scripts/jsnow_unsigned_div32.py` emitter is admitted at this
one additional address. No new instruction semantics, game-memory patch, code
window, API success stub, interpreter, permission bypass or runtime code generation
is introduced. Divide-by-zero/overflow still stop explicitly before mutation;
guest divide-exception delivery remains unsupported. Arithmetic flags are
architecturally undefined for DIV and retain the existing implementation policy.

`gta-hash-lookup-code-v2` retains all earlier entry roots and 457 captured code
windows (1,513,413 bytes). It changes the earlier unsupported dispatch at this
site and discovers 13 subsequent instructions, for 124,955 prepared operations.
Earlier generated native block functions are retained byte-for-byte; group 55
and one appended group change the dispatch coverage. The entire game is not
therefore prepared or proven correct.

`hash-lookup-qualified-v1` passes at sanitized O1/O3:

- 8,237 unsigned-division cases against Intel and 32 explicit fault rejections
  per optimization, using the emitted production form.
- Rejection at the adjacent unadmitted address; exact emission matches both
  the captured operation and the prepared manifest.
- 124,970 real dispatch-routing probes across 289 groups per optimization.
- Compilation of both changed groups for ARM64 iOS; this is compilation only.

`captured-lookup-div-qualified-v1` additionally compares the exact captured GPR,
XMM and integer-flag input against Intel at sanitized O1/O3, each with four
independently varied fixture MXCSR values. The real MXCSR was not captured and
is not invented. The expected quotient/remainder and unchanged remaining CPU
state match. This is still an instruction oracle, not a whole-game result.

An independent read-only review verifies the captured bytes/snapshot, all 346
artifacts in the preparation/qualification receipts, 87,803 unchanged earlier
scalar bodies, the 13 added operations and routing for all 124,955 targets.
There remain 1,433 explicit unsupported boundaries; they are not all known to
execute. The whole lookup continuation lacks an independent Windows oracle.

Two inherited preparation-receipt labels are inaccurate: `executionWindowsChanged`
is recorded as true despite identical windows, and `replacedLiveChangedCodeStops`
names a site whose prior stop is UNSUPPORTED. The sealed
`hash-lookup-preparation-metadata-erratum-v1` retains the producer bytes and
original receipt/manifest hashes and records the corrected meaning, without
rewriting evidence. These labels do not alter generated code or the live run.

A further read-only review finds no other unsupported operation in this manifest
matching the proven bare DIV ECX/EBP forms. All three decoded matching sites are
already admitted. Raw matching byte pairs elsewhere are not instruction-boundary
evidence and are not added as execution roots. One static unsupported DWORD
memory-DIV form is outside this proof and is not known to be reached next.
Broadening admission now would therefore not remove another current blocker.

`gta-hash-lookup-startup-v1` is the next original-entry build/run. It must compare
all 31,873 prior handled records with the same real backend, indexed runtime,
original entry, live guards and 18-billion/four-million follow-up/1,485-second
native/1,500-second process limits. The run completed with all 31,873 earlier
handled records compared, adding 2,000 native-budget units and 48 API dispatches.
The independent new-tail audit passes. The next actual CODE_CHANGED stop is
`0x14062ed04`, a captured calendar leaf. See [the new boundary](JSNOW-LEAP-YEAR.md).
No original instructions were skipped or guest checkpoint restored. Linking took
233.462567 seconds and native execution 874.669910 seconds; no game frame exists.

## Source delivery and disk recovery

The central preparation manifest and three native builder source lists now
include `PreparedTargetMembership.h` and the core's local include files. An
initial dependency-closure check found an older omission,
`PreparedBoolEnumeration.inc`; that failed receipt remains. The corrected
`runtime-source-intake-qualified-v2` verifies the local include closure, the three
builder lists, an actual owned-PE manifest and compilation from only the frozen
sources. Removing the membership header causes the expected compiler rejection;
restoring it allows compilation. This protects runtime delivery and provenance,
not gameplay.

The first lookup preparation ran out of disk space before writing its generated
program; `gta-hash-lookup-code-v1` is retained as failed. Nine older incomplete
attempts' generated executables and the deliberately interrupted slow insertion
attempt's generated executable were retired, with hashes/byte counts and notices
beside their unchanged receipts. Sources, input files, objects, raw observations
and account/game data remain. Old whole-artifact checks require rebuilding those
retired executables; they are not silently reported as passing. The fresh v2
preparation and the new original-entry run use retained qualified inputs.

## Delivery status

The creator's two-hour gameplay attempt began about 06:51 UTC. At 08:50 UTC,
three actual startup continuations have completed during the attempt, and the
next understood compatibility fix is entering its original-entry run. **Playable
GTA has not been delivered in that window.** No completion percentage or gameplay
date follows from the instruction counts.

Remaining gates stay separate: complete initialization; graphics initialization;
a controllable original first scene through the prepared code on the Mac; private
playable package delivery through Telegram; HALLOW/iPhone gameplay; sustained
gameplay; and measured graphics quality,120 FPS,≤10% whole-phone workload,
battery and five-hour thermal qualification. No phone connection is needed for
the current startup investigation.

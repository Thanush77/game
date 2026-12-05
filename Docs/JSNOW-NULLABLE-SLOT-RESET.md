# Original GTA nullable-slot reset

19 November 2026. This work follows PDF pages 6/9: one-time preparation on the
Mac, an original first scene through baked code, then private Telegram delivery
to the embedded HALLOW runtime. It is a startup dependency. It has produced no
GTA frame or phone gameplay and does not establish the performance targets.
Original executable, assets, accounts and saves remain unchanged.

## What the original code is doing

The completed owner-buffer retry stops at `0x1407d5080`. The paired original
routine occupies 77 bytes and 23 instructions, with matching original function
metadata ending at `0x1407d50cd`. The captured object is at `0x1425bbb88`; its
32 captured bytes are zero, including the pointer at offset eight. The original
caller and actual stack return token `0x1407d313b` are retained.

The routine tests that pointer. When nonzero, it marks a byte in the pointed-to
object, calls the original helper at `0x14001e60c`, and clears the pointer after
the call. When zero, those four instructions are skipped. Both returning paths
clear the leading word and restore saved registers. The exact GTA subsystem is
not identified by these local effects.

In simple terms, GTA checks whether a box contains another box. This captured
box is empty, so GTA skips the work for a full box and resets its label. JSNOW
must follow that actual branch instead of inventing what the full-box helper does.

## Evidence and correction

Evidence is under `Reports/local/jsnow-gta-intake-20261109/`.

- `nullable-slot-reset-investigation-v1.json` binds paired current bytes, the
  original input, decoder/emitter sources, final registers, object/stack memory,
  caller and original function metadata. Five malformed-evidence controls reject.
- Its initial estimate of 20 instructions on the NULL path was incorrect.
  `nullable-slot-path-inventory-v2.json` preserves and binds v1, walks the exact
  original successors, and records 19 instructions. The second branch skips the
  post-call pointer store too. Two malformed path controls reject. This corrects
  an inventory, not the original game, runtime or observed execution count.
- `gta-nullable-slot-reset-code-v1` prepares all 23 exact instructions with existing
  emitters. It has 125,094 operations, 464 windows and 1,513,963 captured bytes.
  Only old group 43 changes; 22 new operations occupy group 293. Prior supported
  instruction bodies, group membership, roots, scalar projections, original input,
  runtime, byte guards and permission checks remain intact.
- The conditional helper stays unchanged and explicitly unsupported. Preparing
  the caller does not qualify or replace the helper's unknown behavior.

## Independent checks

`nullable-slot-reset-qualified-v1/receipt.json` passes under both O1 and O3 with
ASan/UBSan and compiler warnings treated as errors. Each build checks:

- 8,193 complete NULL-path returns against the unpatched original Intel bytes
  and a separately written arithmetic/memory model, including the captured seed.
- 64 nonnull prefix handoffs against Intel, including the marker store, argument
  registers, CALL return token and stack. A nonreturning owned capture gate stops
  before the unavailable helper. It supplies no helper result and never resumes
  that path. The original 77-byte main routine is never patched.
- 99 rejected code, execute-permission, memory-range, stack, return-token and
  instruction-budget cases, checking completed prefix effects as well as stops.
- One isolated post-call QWORD store, without claiming callee completion.
- 125,109 routing cases across 294 groups through the actual generated entry
  dispatcher with owned group stubs.

Changed groups 43/293 also compile for ARM64 iOS. That is partial compilation,
not signed code delivery, phone installation, a full Windows oracle or gameplay.
Memory, stack and guard hooks in these isolated functional checks are explicitly
owned scaffolding; they do not newly qualify the entire runtime. Actual MXCSR was
not captured and is varied independently. Full return flags include AF; undefined
AF after TEST/XOR is masked only at intermediate observations.

## Original-entry replay

The first replay build was deliberately interrupted before guest execution after
review found inherited metadata from the parent's sealed-binary retry. It would
have described a fresh build as reused. Its INCOMPLETE receipt, generated artifacts
and exact source remain preserved. No original game result is inferred from it.
`nullable-slot-replay-preflight-aborted-v1/receipt.json` records the correction;
a concurrently started v2 preflight was also interrupted before output creation.
Only the first driver had started a compiler; there were no overlapping builds.

The corrected `Scripts/replay_jsnow_nullable_slot_reset_v2.py` completes in
`gta-nullable-slot-reset-startup-v2`. The fresh host link takes 476.816228 seconds;
original-entry execution takes 958.236458 seconds. It reaches CODE_CHANGED at
`0x1407d5bdc`, with 14,504,291,852 native-budget units and 33,106 API dispatches.
This adds 410 native-budget units and zero API calls. All 33,103 earlier handled
API records compare, including the independently audited owner-buffer tail.
There is no interpreter, trace truncation or wall-limit stop. The post-stop reader
closes without resuming the guest or changing its CPU result/snapshot.

The recording driver excludes inherited build-reuse flags and records the fresh
successful build explicitly. All original execution limits remain unchanged.
No checkpoint, skipped guest instructions, fixture gate or unknown-callee model
is used in GTA.

`nullable-slot-reset-progress-comparison-v1.json` reports all differences instead
of masking them: 37 earlier checkpoints are shared, of which 34 snapshots are
byte-identical. All common registers, flags, vectors and image probes agree.
The remaining four changed stack words across three samples are exact recorded
QueryPerformanceCounter outputs at the same addresses in their own run: call 29
at `0x7000ffc0`, and call 29,610 at `0x7000ff78`.
`nullable-slot-reset-snapshot-differences-qualified-v1.json` checks those specific
relationships and rejects eight altered controls. It does not prove every
intervening write or infer the lifetime of a retired stack frame. Original raw
observations remain unchanged. Final snapshots are at different program points;
they are reported separately and are not required to match.

The next paired routine selects a type and calls an allocator/initializer. The
actual selector is zero; that path requests 232 bytes, then calls
`0x1407d2e50` if allocation succeeds. The allocator's existing guarded thunk is
retained. The actual allocation has not happened in the stopped run. Investigation
of the initializer's scalar-float helpers and callback closure is in progress.

## Remaining milestones

- [x] Inspect actual paired original code, inputs, caller and helper boundary.
- [x] Correct the static branch inventory while preserving earlier evidence.
- [x] Prepare the smallest reached body using existing semantics.
- [x] Qualify successful paths, explicit rejects, dispatcher and ARM64 compilation.
- [x] Complete fresh original-entry replay and compare every earlier API record.
- [ ] Inspect the next actual compatibility requirement, including any new API tail.
- [ ] Complete title initialization, original graphics and a real first scene.
- [ ] Bind the original archive/resources, shaders/materials and legal signed code.
- [ ] Publish the qualified private package through Telegram and play it in HALLOW.
- [ ] Qualify requested graphics/FPS, total phone workload, battery and five-hour heat.

The game's first scene, complete asset/code bake and legal signed delivery remain
real product gates. The current startup consumer has an empty file catalog and
no CreateFile/ReadFile/GetFileSizeEx/SetFilePointerEx dispatch. A catalog alone is
insufficient: original file requests need correct typed handles and independently
checked service behavior plus an account/content-bound provider. None of those
missing paths is claimed implemented by this pointer-reset work.

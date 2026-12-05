# Original GTA virtual owner setter

19 November 2026. This is a startup dependency of the PDF pages 6/9 original
first-scene bake. There is no original GTA frame, playable package, phone GTA or
requested performance/thermal qualification. Original executable/assets and
account/save data are unchanged.

The completed type-zero factory replay returns object `0x3000003900` through the
real retained allocator/initializer path. Its caller reads vtable `0x141a4a380`
and stops at CONTROL before CALL `[R8+8]` at `0x1407d30e8`. The captured slot at
`0x141a4a388` contains `0x1407d575c`. RCX is the object; RDX is owner
`0x1425bbb70`. This is observed original startup state, not a made-up allocation.
The full heap payload was not captured.

`owner-link-investigation-v1.json`, under
`Reports/local/jsnow-gta-intake-20261109/`, binds the completed capture, two-record
API audit, shared-snapshot proof, original input, caller, vtable, registers and
read-only reader closure. The indirect call has not pushed its return yet.
The expected return site `0x1407d30ec` is already a permitted original return.

The target has no original unwind entry. Its complete seven-byte leaf extent is
established from exact current bytes through RET, not guessed from metadata:

```
48 89 51 08    mov [rcx+8], rdx
b0 01          mov al, 1
c3             ret
```

In simple terms, the object saves who owns it, reports success in the low byte,
and returns. Its upper RAX bits and all flags must stay unchanged. Returning a
64-bit integer one would be wrong for these original instructions.

`gta-owner-link-code-v1` adds exactly this window, three instructions and one
observed indirect entry. It has 125,269 operations, 468 windows and 1,514,478
captured bytes. Roots increase from 8,092 to 8,093, within the existing limit.
All old instruction bodies and groups remain byte-identical; group 295 is new.
Return-site policy, runtime, emitter semantics and safety limits are unchanged.

Normal production discovery still runs before scope restriction. The separate
inherited-scope helper reestablishes the ten sealed unprepared-callee stops only
when all their decoded bytes, guards and metadata match. It grants no new callee
behavior. Three altered inherited-scope controls reject missing or changed nodes.
The original partial-scope helper and prior qualification sources remain intact.

`owner-link-qualified-v1/receipt.json` passes sanitized O1/O3. Per build it checks
16,385 exact Intel setter cases, including the captured register seed, arbitrary
stored pointer bits, unaligned output positions and eight MXCSR variants. All
34 memory/stack/code/execute-permission/budget/return rejections pass. The oracle
checks the complete eight-byte store, neighboring bytes, only-AL update, all
flags, registers/vectors and host-environment preservation. These hooks are
owned scaffolding, not a new full-core or Windows qualification.

Routing checks cover 125,284 cases across 296 groups. The new group compiles for
ARM64 iOS; that is compilation only. The single entry's admission is bound to
the actual captured vtable/caller. No other entry or unqualified callback gains
behavior, and no guard or return check is bypassed.

`Scripts/replay_jsnow_owner_link.py` builds and runs fresh original entry in
`gta-owner-link-startup-v1`. It is required to compare all 33,105 earlier handled
records, including the two factory lock records, under unchanged global/follow-up
and wall/process limits. No guest checkpoint, skipped original instruction,
fixture contract or patched original file is used.

The attempt finishes INCOMPLETE at the existing 1,485-second wall bound, before
the established startup anchor and before reaching this setter. Its stop is
status 5 at `0x1431ff65b`, with 10,298,315,776 native-budget units and 25 API
records. No interpreter or recorder truncation occurs. Parent execution and
reader closure take 1,493.035627 seconds; host linking took 670.280799 seconds.
The post-stop reader closes unchanged with zero requests and no resumption.
The driver's wall-limit rejection is retained; it is not rewritten as a pass.

`Scripts/reconcile_jsnow_owner_link_wall_bound.py` writes
`owner-link-wall-bound-prefix-comparison-v1.json`. Its 25 retained API records
and 26 shared snapshots are byte-identical to the completed type-factory run.
Altered API-result and snapshot-register controls reject. No differences are
masked. This is partial-prefix repeatability, not a Windows oracle, complete
33,105-record comparison, new owner-setter execution or new startup progress.
The successful full-run comparison scripts have not been run against this
incomplete attempt.

The active and completed host-observation JSON files retain power/resource
observations. The active sample records battery power and swap use; macOS
subsequently reports 2% and still discharging. They do not prove one exclusive
cause of the slower execution. Preserve the sealed binary, original incomplete
receipt and qualification. Retry original entry without relinking when charger
power and host resources are available, keeping the same bounds and requiring
the full prior-record comparison before reporting continuation.

In simple terms, the new small piece passed its separate instruction checks,
but that first run ran out of time before getting to it. The earlier
type-factory result was the last verified boundary until the retry below.

20 November, 02:33 UTC: charger power is confirmed. After byte-preserving
compression of older diagnostics, `Scripts/retry_jsnow_owner_link_sealed.py`
starts `gta-owner-link-startup-retry-v1` from original entry with the exact saved
binary. No compilation or linking occurs. The execution/reader/comparison tail
is byte-identical to the original driver, including wall-limit rejection and
all 33,105 prior-record comparisons.

The retry completes at 02:49:46 UTC: 14,504,387,046 native-budget units,
33,409 API dispatches and 33,406 handled records. All 33,105 prior records
compare. The advance is 94,792 native-budget units / 301 API dispatches,
with no interpreter, recorder truncation or wall stop. Original execution and
reader closure take 961.973176 seconds. The next stop is CODE_CHANGED at
`0x1413a8e68`, whose current six-byte body clears a qword and returns.
Original files/assets, permissions, stale-code checks and limits are unchanged.

`owner-link-retry-progress-comparison-v1.json` retains raw differences and
compares 37 common samples with only exact clock-output differences justified.
`owner-link-api-tail-qualified-v1.json` checks the 301 new handled records:
92 EnterCriticalSection, 92 LeaveCriticalSection, 46 DecodePointer,
46 EncodePointer, 23 HeapSize, one QueryPerformanceCounter and one
InitializeCriticalSectionAndSpinCount. Five altered controls reject.
This is bounded original startup continuation, not a full Windows behavior
oracle, completed initialization or a GTA frame. The reader closes unchanged
after one paired 4 KiB code read, with no resumed guest execution.

- [x] Inspect exact reached call, object/vtable/slot and current leaf bytes.
- [x] Prepare just the observed root and body, preserving old scope stops.
- [x] Qualify Intel behavior, rejections, root scope, routing and ARM64 compilation.
- [x] Preserve the bounded incomplete attempt and compare its available prefix.
- [x] Complete original-entry replay through the setter and inspect the next actual boundary.
- [ ] Complete title initialization, original graphics and the first original scene.
- [ ] Qualify private package publication and signed HALLOW iPhone gameplay.
- [ ] Measure requested quality/FPS, all phone work, battery and five-hour heat.

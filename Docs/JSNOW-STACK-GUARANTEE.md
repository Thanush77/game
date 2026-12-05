# GTA startup: stack-guarantee query and the next execution requirement

Latest continuation, 6 November: [serialized write-fence qualification and actual next callback-release request](JSNOW-WRITE-BUFFERS.md).
The current original-entry replay resolves FlushProcessWriteBuffers and stops at
GetProcAddress(FreeLibraryWhenCallbackReturns),`0x141816c2a`:14,500,575,529 native
budget /0 interpreted,49 attempts /48 handled,16,035 post-rewrite. The fence body
has not executed in GTA. Original prefix/assets/guards/limits are unchanged.
Next is real callback-instance/module-release lifetime, not an empty export.
The iPhone is already wired over USB; installed HALLOW's cached GTA Telegram
catalog contains199files/202parts,48,861,697,255declared bytes. Catalog read only:
no full game download, cloud integrity check, app install/launch or data change.
No GTA frame, phone gameplay,120FPS or long-session heat qualification. Earlier
source-bound sections below retain their historical results.

Latest continuation: [never-bound wait lifecycle and actual memory-barrier request](JSNOW-THREADPOOL-WAIT.md).
Real wait records retain callback/context and support NULL cancellation, empty
callback wait and close; all binding/timeouts remain unsupported. Actual original
GTA resolves3 wait exports, then requests FlushProcessWriteBuffers at
`0x141816c0c`:14,500,575,524 native-budget /0 interpreted,48 attempts /47 handled,
16,030 post-rewrite. No wait body or worker executed in GTA. Same original prefix,
assets, guards and limits; no game frame or phone/FPS/heat result. Connected
paired iPhone detected read-only; no app installed/launched. Earlier source-bound
results below retain their own boundaries and evidence.

Latest continuation: [never-armed timer lifecycle and next wait request](JSNOW-THREADPOOL-TIMER.md).
Real timer records retain callback/context and support unset query, cancellation,
empty wait and close; deadlines remain unsupported. Actual original GTA resolves
four timer exports, then requests CreateThreadpoolWait at `0x141816bb2`:
14,500,575,509 native-budget /0 interpreted,45 attempts /44 handled,
16,015 post-rewrite. No timer body or worker executed in GTA. Same original
prefix/assets/guards/limits; no game frame, phone run or FPS/heat qualification.
Earlier results below retain their own source/evidence boundaries.

6 November 2026. Original-game compatibility work on the Mac, using its CPU.
The selected product remains native JSNOW with Telegram storage and the existing
install/connect/upload/preparation/Play/save flow. No iPhone deployment or GTA
gameplay is established by this work.

## What was investigated

The previous actual original replay, `gta-startup-semaphore-v1`, ended at
`0x141816b1c`: `GetProcAddress(kernel32, "SetThreadStackGuarantee")`.
This was a request for a function address, not an invocation of that function.
The complete captured name is at `0x141ba9a20`, 24 bytes including its NUL.
The trace contains 40 attempts /39 handled services, zero interpreted
instructions and 14,500,575,484 native budget counts. The last unhandled lookup
preserves RAX and LastError. It does not indicate a wait, a timer firing, or a
completed game initialization.

The current preparation is `gta-reentry-code-version-v11`. It is separate from
the historical 64-million-count observation named `gta-startup-v11`. Neither
receipt is edited or relabeled as this continuation's execution evidence.

In simple terms, GTA is filling in its list of Windows services. Finding one
service's address does not prove that the game has used that service yet.

The core was inspected before changing the backend. Its current stack is a
fixed, committed 64 KiB arena. TIB stack bounds, query/protection state, checked
push/pop/call/return, callback frames and failure reporting describe that actual
arena. It has no stack growth, guard-page overflow dispatch or qualified SEH.
The original PE header requests 1 MiB reserve /4 KiB initial commit; the current
prototype does not implement that Windows reservation/growth model. This change
does not resize the stack or relabel committed memory as an emergency reserve.

The [Microsoft contract](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-setthreadstackguarantee)
distinguishes a zero-size query from reserving emergency exception space.
Wine's independently authored [conformance test](https://github.com/wine-mirror/wine/blob/723d1bf5132768276cea9bc35ab59c83557bb5fb/dlls/kernel32/tests/thread.c)
asserts zero for the initial query, then checks increases and previous values.
Its source/revision/hash and the read-only PE observations are retained in
`stack-guarantee-reference-v1`. That source was consulted for behavior; no
Windows reference execution was performed and no Wine implementation was copied.

## Smallest justified change

`PreparedWin32.c` implements the **zero-size query only**, for the sole serialized
thread before any explicit emergency reservation has been established:

- Read exactly four bytes through checked guest memory.
- For input zero, require a writable four-byte output, return current explicit
  reservation zero and TRUE, preserving LastError and neighboring bytes.
- Stop for every nonzero request before changing the input/output, RAX or
  LastError. No resource failure or success is invented to steer original code.
- Invalid, incomplete and read-only buffers stop explicitly. A null pointer
  is not confused with a valid pointer containing zero.

There is no new reservation state because the runtime cannot create one yet.
The zero result reports the initial explicit-reservation state, not the total
stack size or an SEH promise. Positive-size support, fiber switching and overflow
recovery remain unimplemented. Registering a query-capable export must not be
reported as completing the whole Windows function.
The rejected inputs are explicit prototype stops, not claims about Windows's
return/error behavior for invalid pointers or reservation failures.

The owned kernel32 module now has 38 entries; the appended native entry is
`0x76001250`. Existing entries retain their addresses. Checked native dispatch
executes compiled runtime code; this creates no JIT, kernel extension, host
pointer export, guest executable patch or permission/byte-guard exception.
The optimized replay requires the source/artifact-bound query/rejection receipt
when accepting a module with this entry.

## Independent checks

Evidence root is `ROOT/Reports/local/jsnow-m6-20261105/`.

`stack-guarantee-v2/receipt.json` contains seven PE/backend cases, two sessions
each. A source-built Windows PE obtains the registered entry dynamically and calls
it; the valid case also exercises its direct import. A valid session completes
62 native instructions /11 API calls,
zero interpreted. The same PE stops on the prior backend's missing lookup.
Other cases reject positive requests, null/read-only/overflow pointers and a
positive request through the imported path. No rejected case reaches its
post-call ExitProcess sentinel. The dynamic-only rejected-mode PEs omit the
stack-guarantee import and still resolve its registered entry before the explicit
body rejection.

A real-core-context test performs 26 backend calls across two fresh sessions.
It exercises direct import and native entry, repeated initial-zero queries,
unaligned four-byte output crossing a page, neighbor canaries, preserved
LastError/RAX/input on rejection, sizes 1/200/5000/65536/UINT32_MAX, partial
stack-tail output, immutable image output, and a readable range whose second
page is read-only. Removing and restoring that page's write permission confirms
that the query obeys the actual core page model. Stack query/protection/TIB
bounds remain unchanged; no overflow is simulated or claimed.

ASan/UBSan and warnings as errors are enabled. `stack-guarantee-v1` preserves
the first failed test: the test treated the core protection API's zero error
code as a Boolean failure. Only the assertions were corrected; the runtime
protection contract was retained. v2 is a fresh directory.

Current-source regression receipts: `builtin-module-v5`, `fls-v5`,
`critical-ex-v5`, `semaphore-v2`, `startup-services-v12`, `process-heap-v9`,
`pointer-encoding-v7`, `code-versions-v13` and `entry-homes-v10`.
The module qualification includes ARM64 iOS compilation of the backend.
The core, preparation, observer-v7-module and independent stack-prefix reference
are unchanged. Compilation is not signing, installation or a phone game run.

## Fresh original replay

The actual `gta-startup-stack-guarantee-v1/receipt.json` now records:

| Observation | Prior semaphore replay | New query-capable replay |
|---|---|---|
| Native instruction budget count | 14,500,575,484 | 14,500,575,489 |
| Interpreted instructions | 0 | 0 |
| Attempted /handled services | 40 /39 | 41 /40 |
| Post-rewrite budget count | 15,990 | 15,995 |
| Final PC | `0x141816b1c` | `0x141816b3a` |
| Final request | SetThreadStackGuarantee lookup | CreateThreadpoolTimer lookup |
| Final runtime status | UNSUPPORTED9 | UNSUPPORTED9 |

Call40, still `GetProcAddress`, actually returns `0x76001250` for
SetThreadStackGuarantee and preserves LastError0. The result assessor parses the
independently qualified module image and matches that address to its export.
Call41 requests `CreateThreadpoolTimer`: RCX=`0x76000000`, RDX=`0x141ba9a38`,
R8=R9=0. The exact captured ASCII string is 22 bytes including NUL. Its unhandled
lookup preserves RAX=`0x853b2f19e00d` and LastError0; no fabricated absence,
callable timer or successful creation is returned.

The four intervening guarded original instructions prepare the next name,
encode the returned address, restore the module argument and store the encoded
address. This short segment is straight-line setup, not a timer wait or game
loop. The five-count delta includes the budget-accounting behavior around failed
and handled calls; it is not five independently retired hardware instructions.
GTA has not invoked the new stack query or the semaphore/FLS/lock bodies in
this observed trace. Obtaining their addresses remains separate from using them.

Final state: RCX/RBX=`0x76000000`, RDX=`0x141ba9a38`, RSP=`0x7000ff38`, RDI=1,
other non-RAX registers zero and flags=`0x202`. The readable stack window is
264 bytes at `0x7000fef8`; the RDX image probe contains the timer name. The
previous semaphore-encoded value within this same run is `0x853b2f19e05d`;
its XOR difference from the new encoded value is `0x50`, matching the two
returned export addresses' difference. The new low byte has odd parity, which
agrees with the recorded XOR flags. These are local state-consistency checks,
not an independent x64 execution or whole-Windows oracle. The new store's
individual output bytes are not separately captured by this observer.

The same original rewrite entry is reached at 14,500,559,494. All41 earlier
baseline states/API comparisons and the meaningful first-write comparison pass.
Original executable, prepared binary assets, version guards and memory checks
are unchanged. No checkpoint is restored and no original operation is skipped.
The established diagnostic18-billion/1500-second bounds and100,000 followup
allowance remain unchanged; the normal64-million/45-second limits also remain.
New replay wall time is 680.871s, versus
739.853s previously. Conditions were uncontrolled;
this is not a speed improvement, frame rate or game-performance measurement.

`stack-guarantee-result-v1` checks archived/current source and artifact hashes,
raw result, limits, prefix comparisons, complete observed names, the prior39
call control path, new lookup and parsed module return. Its `actual-api-trace.tsv`
lists all41 captured attempts with register arguments, returns, errors and
available input/output bytes. Arguments beyond the fourth are not captured by
the current observer. Full representative snapshots remain in the raw replay.

Final inventory: `Reports/local/jsnow-m6-20261105/owned-startup-stack-guarantee-evidence-v1.json`. Ten prior canonical documents and the failed first
query test are preserved with their own sources. This is one additional original
service lookup passed and an understood query-only implementation, not completed
startup or proof that a timer callback or game frame executed.

## Ranked remaining requirements

1. **The actually reached timer export.** The fresh original replay confirms
   `GetProcAddress(CreateThreadpoolTimer)` at `0x141816b3a`. Callback, context
   and environment arguments for a real creator invocation remain unobserved. A timer must retain
   an actual callback/context, schedule due work, handle cancellation/wait and
   close safely. A nonzero dummy object would not provide those behaviors.
2. **Observe any newly invoked native entry completely.** The current observer
   names imported calls, but not dynamically resolved native entries. It records
   only the four register arguments. Before qualifying a body in the original
   trace, add a checked read-only symbol resolver and bounded stack-argument/
   relevant-output capture, with forwarding/rejection/truncation regression
   checks. Do not call an unnamed request understood.
3. **Positive stack guarantee, if reached.** Establish the actual requested
   size first. Implement a real stack reservation/guard/overflow-dispatch model
   before accepting it. Independently test page rounding, monotonic guarantee,
   prior-value output, failure atomicity, per-thread state and actual handler
   space/recovery. The present query does not solve these requirements.
4. **Continue original imports/modules/instructions and graphics as reached.**
   The 47 static unsupported nodes in this partial preparation are not 47 proven
   executed failures or a complete discovery of the game. Preserve explicit
   stops and original behavior; do not raise budgets merely to show more counts.

The threadpool candidate requires a different execution model from the existing
synchronous callback helper. That helper borrows the current CPU/stack/TEB and
returns to the same thread. Windows timer callbacks run on worker threads.
Calling a timer callback directly on the main guest thread would hide thread
identity, TLS/FLS, stack and ordering differences.

A sound next design separates shared process image/page/heap/module ownership
from worker CPU, stack, TEB, thread ID and local state, then defines checked
prepared-code callback entry/return and timer queue lifecycle. Independent
fixtures must verify correct callback identity/arguments, shared data with
isolated thread state, due/periodic work, cancellation versus already-running
work, wait/close order, stale/foreign objects and cancellation/budget propagation.
Unknown environment structures, unavailable callback code and unsupported
blocking behavior remain stops. This is required design/qualification work,
not an implemented scheduler or evidence that GTA needs a particular timer mode.

Microsoft specifies [timer creation](https://learn.microsoft.com/en-us/windows/win32/api/threadpoolapiset/nf-threadpoolapiset-createthreadpooltimer),
[arming/cancellation](https://learn.microsoft.com/en-us/windows/win32/api/threadpoolapiset/nf-threadpoolapiset-setthreadpooltimer),
[waiting for callbacks](https://learn.microsoft.com/en-us/windows/win32/api/threadpoolapiset/nf-threadpoolapiset-waitforthreadpooltimercallbacks)
and [closing](https://learn.microsoft.com/en-us/windows/win32/api/threadpoolapiset/nf-threadpoolapiset-closethreadpooltimer).
These describe required behavior, not measured JSNOW timer support.

The known indirect-native diagnostic limitation remains: a rejected handler is
classified ABI4 while an unsupported imported service is UNSUPPORTED9. Both
stop without a fabricated return; the classification should be corrected in a
separate core-qualified change, with successful dispatch, rejected handler and
invalid return-address cases kept distinct.

## Milestones

| Milestone | Evidence in this continuation |
|---|---|
| Partial original startup execution | Fresh original replay and comparison verified |
| Complete game initialization | Unverified |
| Graphics initialization | Unverified |
| Interactive GTA gameplay | Unverified |
| Stable extended gameplay | Unverified |
| GTA iPhone deployment | Unverified |
| FPS/max settings/battery/long-session heat | Unverified |

No game/account/save/upload data was removed. No phone, Telegram account, paid
resource, DRM/security workaround or product Play qualification was used here.
The title remains gated until actual playable native execution is qualified.

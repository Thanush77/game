# GTA startup: never-armed threadpool timer lifecycle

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

6 November 2026. Native JSNOW compatibility work on the Mac's CPU. Telegram is
storage; the existing install/connect/upload/preparation/Play/save flow remains
the product target. This work does not demonstrate GTA gameplay on the iPhone.

## Reached requirement and implementation decision

`gta-startup-stack-guarantee-v1` actually ended at `0x141816b3a`, requesting
`GetProcAddress(kernel32, "CreateThreadpoolTimer")`. The exact name at
`0x141ba9a38` is 22 bytes including NUL. That replay handled40 of41 requests,
with14,500,575,489 native budget counts, zero interpreted and15,995 post-rewrite.
It looked up services; it did not create or arm a timer.

Microsoft separates [creating a timer](https://learn.microsoft.com/en-us/windows/win32/api/threadpoolapiset/nf-threadpoolapiset-createthreadpooltimer)
from [setting a deadline](https://learn.microsoft.com/en-us/windows/win32/api/threadpoolapiset/nf-threadpoolapiset-setthreadpooltimer).
This gives a correct bounded first step: retain a real unarmed object and its
callback, and implement the lifecycle while no callback has ever been queued.
Accepting a deadline would need actual worker execution and remains unsupported.

In simple language: GTA asks for an alarm-clock service. JSNOW can now create
an unused alarm and clean it up correctly. It cannot yet make that alarm ring
on a separate worker thread. Finding the service in startup is also different
from GTA actually using it.

The current callback helper, CPU, stack, TEB and thread-local state were inspected
first. Existing queued callbacks execute synchronously on the current guest
thread. That helper was not relabeled as a Windows timer worker. No core,
prepared-code ABI, original instruction, memory guard or stack limit changed.

## Supported subset

Five coherent services are registered in the owned kernel32 module:

| Service | Implemented behavior | Explicit remaining boundary |
|---|---|---|
| CreateThreadpoolTimer | Allocate one of32 owned records; retain exact guest callback and context | Custom environment, unmapped/non-executable main-image callback address |
| SetThreadpoolTimer | NULL deadline with DWORD period/window0, on a never-armed live object | Every non-NULL deadline, even FILETIME zero; nonzero cancellation fields |
| WaitForThreadpoolTimerCallbacks | Return for a live object with no queued/running callbacks | Any future queued/running callback requires real scheduling/wait behavior |
| CloseThreadpoolTimer | Retire the unarmed object and its association immediately | Any future asynchronous release requires callback-lifetime accounting |
| IsThreadpoolTimerSet | FALSE for a live never-armed object | No armed state or timed callback execution implemented |

The factory accepts NULL environment only. It retains an executable mapped
guest-image address, not a host pointer. It does not assert that all callback
instructions are translated, that the address is a valid function boundary or
that code is ready for iOS delivery. Exact code/entry/worker validation must
precede future execution. User context is retained as opaque64-bit guest bits
and is not dereferenced. Closing an object with no work discards no pending call.

Opaque object identities are canonical guest numeric addresses in a dedicated
64GiB namespace beginning `0x750000000000`; that namespace is not a physical
allocation or a guest-readable TP_TIMER structure. State belongs to the backend,
with32 live records. A monotonic atomic DWORD-range identity allocator is shared
by backends and never recycles identities. Its maximum4,294,967,295 identity
bound and32-record capacity are prototype limits, not Windows limits. Exhaustion
returns NULL/error8. Image/namespace overlap stops before allocation.

Live-object lookup and the existing immutable process binding reject stale,
interior, foreign and wrong-object-kind identities. `CloseHandle` does not close
a TP_TIMER. Unknown objects stop rather than receiving a fabricated Windows
invalid-pointer outcome. Querying/reading an opaque object's undocumented
internal memory layout remains unsupported; no layout is invented.

Successful creation/operations preserve LastError. The VOID services leave RAX
unchanged in this model; that is not a Windows promise about a void return's
register value. Cancel/wait/close do not silently ignore queued work: no supported
path can queue any. Every deadline stops before changing the object or input.
The rejected modes are prototype stops, not claimed Windows errors for those
inputs. Empty wait/cancel behavior must be extended when scheduling is added.

The module now has43 entries, with new addresses `0x76001260` through
`0x760012a0`; all prior entries retain their addresses. Its checked native-entry
dispatch is compiled C, with no new JIT, downloaded native code, kernel driver
or permission exception. The replay driver requires a source/artifact-bound
timer-lifecycle qualification when admitting this module.

## Independent component evidence

Evidence root: `ROOT/Reports/local/jsnow-m6-20261105/`.

`threadpool-timer-v3/receipt.json` records11 PE/backend cases, two sessions each.
The valid SDK-built Windows program calls all five services through dynamic
exports and direct imports, verifies no callback runs, fills the32-record
capacity, observes actual allocation failure and closes the live objects.
Each successful session executes1600 native instructions /153 API calls,
zero interpreted. The identical PE reproduces the prior backend's unresolved
creator lookup. Other cases stop on an immediate deadline, initialized custom
environment, NULL/outside callback, stale object, duplicate close, CloseHandle
misuse, nonzero cancellation parameters and an imported deadline request.
No rejected case reaches its post-call ExitProcess sentinel.

Two real-core sessions make193 backend calls, checking actual callback/context
retention, LastError and rejection atomicity, mapped executable callback bounds,
page-protection changes, record exhaustion/reuse, stale/foreign objects and the
distinction from kernel handles. Private assertions include the exact production
source; no product inspection API or exposed host context was added for tests.
The callback association and live objects are retained after rejected deadlines.

Four host test threads allocate4096 distinct identities through the actual
atomic allocator. This checks allocator uniqueness, **not guest worker execution**.
The test then injects the identity counter at its ceiling, allocates the last
identity and verifies saturation without wrapping/reviving old objects. This
fault injection is confined to the owned unit binary; no GTA checkpoint or
execution state is supplied. A second real-core binary maps its owned fixture
at the namespace and verifies two explicit overlap rejections with no mutation.

ASan/UBSan and warnings as errors are enabled. `threadpool-timer-v1` preserves
the initial linker failure: a fixture's automatic aggregate initializer emitted
an unresolved memset in its no-CRT PE build. Static zero-initialized data and the
SDK environment initializer corrected the fixture, not the runtime. v2 passed;
v3 adds the address-space collision regression, with its own source/archive.

Reference material is retained in `threadpool-timer-reference-v1`. Microsoft's
[set-state query](https://learn.microsoft.com/en-us/windows/win32/api/threadpoolapiset/nf-threadpoolapiset-isthreadpooltimerset),
[empty/outstanding callback wait](https://learn.microsoft.com/en-us/windows/win32/api/threadpoolapiset/nf-threadpoolapiset-waitforthreadpooltimercallbacks)
and [close lifecycle](https://learn.microsoft.com/en-us/windows/win32/api/threadpoolapiset/nf-threadpoolapiset-closethreadpooltimer)
specify the contracts. Wine's independently authored native Tp conformance test
checks initial unset state; it is separate from this owned Win32 test and no
Windows reference execution or Wine implementation copy is claimed.

## Original replay and current regressions

Current-source regressions passed: `builtin-module-v6`, `fls-v6`,
`critical-ex-v6`, `semaphore-v3`, `startup-services-v13`, `process-heap-v10`,
`pointer-encoding-v8`, `code-versions-v14`, `entry-homes-v11` and
`stack-guarantee-v3`. The43-entry module/native-entry metadata and ARM64 backend
compilation pass. The core, code-version preparation, observer-v7-module and
independent stack-prefix reference are unchanged. No app was installed/launched.

Actual `gta-startup-threadpool-timer-v1` from original executable entry:

| Observation | Previous query-capable replay | New timer-capable replay |
|---|---|---|
| Native instruction budget count | 14,500,575,489 | 14,500,575,509 |
| Interpreted instructions | 0 | 0 |
| Attempted /handled services | 41 /40 | 45 /44 |
| Post-rewrite budget count | 15,995 | 16,015 |
| Final PC | `0x141816b3a` | `0x141816bb2` |
| Final request | CreateThreadpoolTimer lookup | CreateThreadpoolWait lookup |
| Final runtime status | UNSUPPORTED9 | UNSUPPORTED9 |

The four actual successful new `GetProcAddress` calls are:

| Requested export | Original call PC | Actual returned entry |
|---|---|---|
| CreateThreadpoolTimer | `0x141816b3a` | `0x76001260` |
| SetThreadpoolTimer | `0x141816b58` | `0x76001270` |
| WaitForThreadpoolTimerCallbacks | `0x141816b76` | `0x76001280` |
| CloseThreadpoolTimer | `0x141816b94` | `0x76001290` |

Each address matches its export parsed from the independently qualified module.
Each call preserves LastError0. `IsThreadpoolTimerSet` is independently checked
by the owned fixtures but is not requested by GTA in this trace. No timer,
worker, stack-query, semaphore, FLS or lock-Ex body is invoked here. The observed
progress is four additional service addresses found in original startup, not
four callbacks, a scheduler or completed game initialization.

Call45 now requests `CreateThreadpoolWait`, at `0x141816bb2`: module
RCX=`0x76000000`, name RDX=`0x141ba9aa0`, R8=R9=0. The captured ASCII name is21
bytes including NUL. Its unhandled lookup preserves RAX=`0x23cb10923a7f`
and LastError0, rather than returning a fake callable service or false absence.
There is no evidence yet of a wait object's callback, context, environment,
underlying handle or timeout arguments; these are lookup arguments only.

Final representative state: RCX/RBX=`0x76000000`, RDX=`0x141ba9aa0`,
RSP=`0x7000ff38`, RDI=1, remaining non-RAX registers0, flags=`0x202`. A264-byte
readable stack window starts at `0x7000fef8`; the RDX image probe contains the
next requested name. The short new segment is straight-line service setup:
name preparation, pointer encoding, module argument and encoded-pointer store
between lookup calls. Its encoded values are consistent with one per-process
XOR cookie across the four additions, and the final defined XOR flags match
RAX's sign/zero/parity. These are local arithmetic consistency checks, not an
independent CPU execution or Windows API/startup oracle. The stored global
pointer cells are not individually captured by this observer.

The same original rewrite entry14,500,559,494, all41 prior baseline comparisons
and meaningful first-write state are retained. Original game hash, binary assets,
version/memory guards,18-billion/1500-second diagnostic limits,100,000 followup
allowance and normal64-million/45-second limits are unchanged. No checkpoint,
skipped operation, code patch or protection workaround was used. The20-count
delta is native budget accounting, including attempted-call accounting; it is
not an independent measurement of retired processor instructions.

New replay wall time is 653.260s versus
680.871s in the preceding replay. Conditions were uncontrolled;
these are not FPS, gameplay latency or a measured speed improvement.

`threadpool-timer-result-v1` checks current/archived sources, artifacts, raw
result, prefix/caps, complete names, the preceding40-call control path and each
new return against the parsed module. `actual-api-trace.tsv` lists all45
attempts, available input/output bytes and four register arguments. Relevant
stack arguments/native-entry names still need the observer improvement below.
Final inventory: `Reports/local/jsnow-m6-20261105/owned-startup-threadpool-timer-evidence-v1.json`. Eleven earlier canonical documents, the initial
failed build, v2 and v3 proofs retain their distinct sources and results.

A fresh component check can be reproduced with:

```sh
python3 Scripts/check_jsnow_threadpool_timer.py \
  --decoder Reports/local/jsnow-m6-20261105/gta-startup-stack-v1/decode-pe \
  --prior-run Reports/local/jsnow-m6-20261105/gta-startup-stack-guarantee-v1 \
  --output Reports/local/jsnow-m6-20261105/threadpool-timer-FRESH
```

## Next implementation boundaries

1. The actual next request is `CreateThreadpoolWait`. Qualify a coherent wait
   object/callback/context/cleanup model before registering it. Binding a real
   waitable handle and handling signal/timeout callbacks requires additional
   ownership, queue and worker semantics; actual GTA inputs are not yet known.
   Add no speculative API catalogue, fake successful object or missing-feature
   fallback. Keep original bytes, guards and caps intact.
2. Before qualifying any actual native-entry body invocation, extend the
   read-only observer to resolve its name and capture relevant arguments/output.
   Current observation names imported calls and captures only four register
   arguments. Unnamed calls and missing stack arguments need investigation.
3. For deadlines/active waits: separate shared process memory, page state,
   heap/module/object ownership from worker CPU, stack, TEB, thread identity and
   local state. Establish exact prepared-code callback entry/return and
   cancellation, pending/running accounting, wait/close and budget/cancel
   propagation. Do not run worker callbacks on the main guest thread and call
   them equivalent. Actual GTA creator/deadline/environment arguments remain
   unknown until observed; no particular timer usage is assumed.
4. Preserve other known boundaries: positive emergency-stack reservation/SEH,
   the indirect rejected-handler diagnostic classification, actual reached
   modules/instructions/graphics and a signed iOS-safe title delivery path.

The new timer lifecycle does not complete scheduling, original game
initialization, graphics, interactive gameplay, sustained play, iPhone
deployment, max settings/120FPS or battery/thermal qualification. These remain
separate evidence gates; title Play stays gated until real execution qualifies.

Microsoft specifies [wait creation](https://learn.microsoft.com/en-us/windows/win32/api/threadpoolapiset/nf-threadpoolapiset-createthreadpoolwait)
and [binding a waitable handle and timeout](https://learn.microsoft.com/en-us/windows/win32/api/threadpoolapiset/nf-threadpoolapiset-setthreadpoolwait).
Those contracts guide the next independent fixtures; they do not establish
JSNOW wait-object or worker support. A changing PC and more lookups alone do
not establish that the rest of startup will complete.

| Milestone | Current evidence |
|---|---|
| Partial original startup execution | New original replay and comparison verified |
| Complete game initialization | Unverified |
| Graphics initialization | Unverified |
| Interactive GTA gameplay | Unverified |
| Stable extended gameplay | Unverified |
| GTA iPhone deployment | Unverified |
| Max settings/FPS/battery/long-session heat | Unverified |

No phone, Telegram/account, paid resource or cleanup action occurred. Original
game/account/upload/save data and the intended product flow are preserved.

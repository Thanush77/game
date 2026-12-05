# GTA startup: never-bound threadpool wait lifecycle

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

6 November 2026. Native JSNOW compatibility work on the Mac's CPU. Telegram
remains storage; install/connect/upload/preparation/Play/save remains the product
flow. This continuation does not demonstrate GTA gameplay on the iPhone.

## Reached requirement and implementation

The prior original-entry replay, `gta-startup-threadpool-timer-v1`, stopped at
`0x141816bb2`: GetProcAddress(kernel32, "CreateThreadpoolWait"). The complete
21-byte name including NUL was captured at `0x141ba9aa0`. These were lookup
arguments; no GTA callback, underlying wait handle or timeout had been observed.

Microsoft separates [creating a wait object](https://learn.microsoft.com/en-us/windows/win32/api/threadpoolapiset/nf-threadpoolapiset-createthreadpoolwait)
from [binding its handle and timeout](https://learn.microsoft.com/en-us/windows/win32/api/threadpoolapiset/nf-threadpoolapiset-setthreadpoolwait).
The implemented first step retains a real object and its callback/context while
it has never been bound. Binding a handle requires subscription, signal/timeout
handling and execution on a worker thread; those operations still stop.

In simple language: a game can create a watchman and give it instructions.
JSNOW now keeps those instructions safely and can dismiss an unused watchman.
It cannot yet put that watchman to work or run its callback on another thread.
Looking up the service is also different from the game actually using it.

| Service | Qualified subset | Explicit remaining boundary |
|---|---|---|
| CreateThreadpoolWait | Retain callback and context in an owned, never-bound object | Non-NULL environment or callback outside currently executable main-image memory |
| SetThreadpoolWait | NULL handle and NULL timeout, with no work ever queued | Every non-NULL handle or timeout, including an already-signaled semaphore |
| WaitForThreadpoolWaitCallbacks | Return for a live object with zero queued/running callbacks | Outstanding work requires actual wait/cancel accounting and workers |
| CloseThreadpoolWait | Immediately retire a live object with no outstanding work | Asynchronous release after actual callbacks is not implemented |

The factory accepts the default NULL environment. Context is retained as opaque
64-bit guest data without dereferencing it. Callback validation checks the
mapped main-image section and current committed execute permission; it does not
prove a function boundary, translated callback coverage or signed iOS delivery.
NULL, unmapped, out-of-image and non-executable callback addresses stop.

Each backend has32 live records. Opaque identities use a separate64GiB numeric
namespace beginning `0x740000000000`, distinct from timer and kernel-handle
identities. This is not an allocated64GiB memory region or an invented Windows
TP_WAIT layout. A shared atomic counter issues nonreused DWORD-range identities
at16-byte spacing and saturates after4,294,967,295 identities. Capacity/identity
exhaustion returns NULL/error8; these are prototype limits, not Windows limits.
Image/namespace overlap stops before allocation. The immutable process binding
and exact active-record lookup reject stale/interior/foreign/wrong-kind objects.
CloseHandle and CloseThreadpoolTimer cannot close a wait object.

Successful operations preserve LastError. The VOID services preserve RAX in this
model; no Windows guarantee about a void return register is asserted. The empty
callback wait is valid because no supported operation can queue a callback.
Non-NULL timeout with NULL handle is conservatively unsupported rather than
claiming undocumented ignored-input behavior. Rejections leave the retained
association, existing objects, semaphore count, timeout bytes, RAX and LastError
unchanged. These stops are JSNOW limitations, not invented Windows error results.

The module now has47 entries. Wait entries43–46 have addresses
`0x760012b0`, `0x760012c0`, `0x760012d0`, `0x760012e0`; all older entries retain
their addresses. The existing callback-address helper is shared by timers and
waits and now explicitly rejects NULL. No core/header/preparation/guard ABI or
original game file byte changed. The replay driver requires a source/artifact-bound
wait-lifecycle receipt before admitting the47-entry module.

Microsoft also specifies [outstanding callback waits](https://learn.microsoft.com/en-us/windows/win32/api/threadpoolapiset/nf-threadpoolapiset-waitforthreadpoolwaitcallbacks)
and [object release](https://learn.microsoft.com/en-us/windows/win32/api/threadpoolapiset/nf-threadpoolapiset-closethreadpoolwait).
The references define contracts; there has been no independent Windows execution
oracle for these owned tests. Downloaded references and hashes are retained in
`threadpool-wait-reference-v1` under the evidence root below.

## Component and regression evidence

Evidence root: `ROOT/Reports/local/jsnow-m6-20261105/`.

`threadpool-wait-v2/receipt.json`:12 PE/backend cases, two sessions each. The
Windows SDK-built valid fixture invokes all four services through dynamic
entries and imports, verifies no callback runs, exhausts the32-record capacity,
and closes its objects. Each valid session executes1316 native instructions /
116 API calls /0 interpreted. The identical PE reproduces the previous backend's
unhandled creator lookup. Other cases reject binding an actual signaled semaphore,
custom environment, NULL/outside callback, stale object, duplicate close,
CloseHandle misuse, timeout with NULL handle, imported binding and timer-as-wait.
No rejected case reaches the post-call ExitProcess sentinel.

Two real-core sessions make227 backend calls. Private assertions include the
exact production source, without exposing host context or adding a product
inspection API. They check callback/context retention, execute-page changes,
LastError, rejection atomicity, record exhaustion/reuse, distinct live objects,
unmapped opaque object bytes and stale/interior/foreign/wrong-kind identities.
Rejecting a real signaled semaphore binding leaves its count1 intact. A separate
binary verifies image/namespace collision rejection in two sessions/two calls.

Four host test threads allocate4096 distinct identities using the actual atomic
allocator. This tests allocator uniqueness, not guest worker support. An
owned-unit-only counter-ceiling injection verifies the last identity and
saturating exhaustion without reviving retired objects. No original GTA state
or checkpoint is injected.

The initial `threadpool-wait-v1` attempt retains a failed test assertion: its
manual six-argument semaphore call had no reserved guest call-frame space.
The test now explicitly reserves that frame within the owned test stack and
restores RSP after the call. No runtime permission or stack bound was relaxed.
ASan/UBSan and warnings as errors are enabled.

Current-source regressions pass: `threadpool-timer-v4`, `builtin-module-v7`,
`fls-v7`, `critical-ex-v7`, `semaphore-v4`, `startup-services-v14`,
`process-heap-v11`, `pointer-encoding-v9`, `code-versions-v15`, `entry-homes-v12`
and `stack-guarantee-v4`. The47-entry module passes the independent LLVM PE
reader and ARM64 iOS backend compilation. The core, observer-v7-module,
independent stack-prefix reference and v11 preparation are unchanged.

Reproduce the component check into a fresh directory:

```sh
python3 Scripts/check_jsnow_threadpool_wait.py \
  --decoder Reports/local/jsnow-m6-20261105/gta-startup-stack-v1/decode-pe \
  --prior-run Reports/local/jsnow-m6-20261105/gta-startup-threadpool-timer-v1 \
  --output Reports/local/jsnow-m6-20261105/threadpool-wait-FRESH
```

## Original replay

`gta-startup-threadpool-wait-v1/receipt.json` records the actual original-entry
replay, not a checkpoint. `threadpool-wait-result-v1/receipt.json` independently
checks the archived/current sources, artifacts, raw result, original executable,
prior control path, limits and actual returns against the parsed qualified module.

| Observation | Prior timer-capable replay | New wait-capable replay |
|---|---|---|
| Native instruction budget count | 14,500,575,509 | 14,500,575,524 |
| Interpreted instructions | 0 | 0 |
| Attempted /handled services | 45 /44 | 48 /47 |
| Post-rewrite budget count | 16,015 | 16,030 |
| Final PC | `0x141816bb2` | `0x141816c0c` |
| Final request | CreateThreadpoolWait lookup | FlushProcessWriteBuffers lookup |
| Runtime status | UNSUPPORTED9 | UNSUPPORTED9 |

The three newly successful actual lookups are:

| Requested export | Original call PC | Actual returned entry |
|---|---|---|
| CreateThreadpoolWait | `0x141816bb2` | `0x760012b0` |
| SetThreadpoolWait | `0x141816bd0` | `0x760012c0` |
| CloseThreadpoolWait | `0x141816bee` | `0x760012e0` |

Each return matches its export in the independently parsed47-entry module and
preserves LastError0. WaitForThreadpoolWaitCallbacks is component-qualified but
is not requested in this GTA trace. No wait/timer/stack-query/semaphore/FLS/lock-Ex
body is invoked by GTA here. This is genuine progress in original startup's
service-address setup, not a running wait, worker or completed initialization.

Call48 now requests FlushProcessWriteBuffers: RCX=`0x76000000`,
RDX=`0x141ba9ae8`, R8=R9=0. Its complete name is25bytes including NUL. The
unhandled lookup preserves RAX=`0x113e87281945` and LastError0. No fake callable
export or false missing-feature result is returned. These are lookup arguments;
there is no actual invocation of the zero-argument barrier API in this trace.

Final representative registers: RAX=`0x113e87281945`, RCX/RBX=`0x76000000`,
RDX=`0x141ba9ae8`, RSP=`0x7000ff38`, RDI=1, other general registers0,
flags=`0x202`; all captured XMM lanes are zero. The264-byte stack window starts
at `0x7000fef8`, and the RDX32-byte image probe contains the new requested name.
The watch at `0x14382abbb` retains the same32-byte original rewrite-entry code.
The complete raw stack bytes and48-call argument/result/LastError table are
retained in the receipt and `threadpool-wait-result-v1/actual-api-trace.tsv`.
Only four register arguments are captured by the current observer; stack slots
are not silently presented as known fifth/sixth API arguments.

The new segment is straight-line address setup between three GetProcAddress
calls: prepare the next name, XOR-encode the returned pointer, set the module
argument and store the encoded pointer. There is no observed repeating loop or
wait in this short addition. Encoded values share one per-process XOR cookie,
and the final defined XOR flags match the recorded RAX sign/zero/parity. This
is a local arithmetic consistency check, not an independent x64/Windows startup
oracle. The stored global pointer cells are not individually captured, and the
trace alone does not establish correctness of the whole remaining game.

The exact original rewrite entry14,500,559,494, all41 baseline comparisons and
meaningful first-write state match. Original executable/assets, v11 manifest,
byte/page guards,18-billion/1500-second diagnostic ceiling,100,000 followup and
normal64-million/45-second limits are unchanged. The manifest still contains
2920 instruction/stop nodes,42 exact code windows and47 static unsupported nodes;
static stops are not all proven executed. There is no new instruction-coverage
stop in this short addition: the actual stop is the unimplemented export lookup.
No checkpoint, skipped operation, game patch or permission workaround was used.
The15-count delta is native budget accounting, not retired hardware instructions
or a game-performance measurement.

Baseline elapsed2.673s; first-write64.339s; reentry727.746s, compared with
653.260s in the prior replay. Conditions are uncontrolled; neither the difference
nor these times establish FPS, gameplay latency, thermal behavior or a speedup.

Final inventory:
`Reports/local/jsnow-m6-20261105/owned-startup-threadpool-wait-evidence-v1.json`.
Twelve previous canonical documents, the failed first test and both wait proof
source versions remain preserved. All actual body/worker/init/graphics/gameplay/
phone/FPS/long-session flags remain false.

Read-only device discovery sees the connected, paired iPhone17ProMax.
`threadpool-wait-device-discovery-v1.json` retains that observation. No app was
installed/launched, and no account, game, upload or save data was changed.

## Remaining evidence gates

1. Actual next: FlushProcessWriteBuffers at `0x141816c0c`. Windows specifies
   [visibility of writes across the process's executing processors](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-flushprocesswritebuffers).
   JSNOW currently exposes no implementation. Establish and independently qualify
   the smallest barrier for the current single serialized guest-thread model,
   preserving registers/LastError/memory and generating the required CPU/compiler
   fence. A no-op is not a general process-wide barrier. Any future concurrent
   guest workers need a real cross-worker visibility protocol and tests. Do not
   expose that wider contract based only on one calling-thread fence. Keep
   original game bytes, guards and safety limits unchanged.
2. Before qualifying an actual dynamically resolved native-entry body, extend
   the read-only observer to resolve its name and capture relevant stack
   arguments/output. It currently captures import names and four register
   arguments; an unnamed body or missing arguments requires investigation.
3. Active waits/timers need shared process memory and ownership separated from
   worker CPU, stack, TEB, identity and thread-local state; prepared callback
   entry/return; signal/deadline queueing; cancellation and close lifetime.
   Same-thread synchronous callbacks do not implement a Windows worker pool.
4. Positive emergency-stack reservation/SEH, remaining imports/modules/
   instructions/graphics, the indirect-rejection diagnostic classification and
   a signed iOS-safe title-code delivery path remain separate requirements.

| Milestone | Current evidence |
|---|---|
| Partial original startup | Three further original lookups pass; next FlushProcessWriteBuffers request captured |
| Complete game initialization | Unverified |
| Graphics initialization / GTA game frame | Unverified |
| Interactive GTA gameplay | Unverified |
| Stable extended gameplay | Unverified |
| iPhone GTA deployment | Unverified; device discovery and ARM64 compilation only |
| Max settings /120FPS /battery /long-session heat | Unverified |

The HALLOW title Play gate remains closed until actual title execution qualifies.

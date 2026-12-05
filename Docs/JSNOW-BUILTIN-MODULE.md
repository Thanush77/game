# GTA startup: owned kernel32, FLS exports and lock initialization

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

Latest continuation: [stack-guarantee query and actual timer request](JSNOW-STACK-GUARANTEE.md).
The zero-size query is qualified; nonzero emergency reservations remain explicit
stops. Original GTA resolves its address, then requests CreateThreadpoolTimer at
`0x141816b3a`: 14,500,575,489 native-budget /0 interpreted,
41 attempts /40 handled, 15,995 post-rewrite. The function body is not
invoked in GTA. Same original prefix/assets/guards/limits; no frame or phone/FPS/
heat result. Timer worker/callback lifecycle is the next actual requirement.
Earlier observations below retain their original boundaries and sources.

Latest continuation: [real bounded semaphore objects](JSNOW-SEMAPHORE.md).
CreateSemaphoreExW now has owned count/access/wait/release/close state, qualified
in SDK-built programs and real-core checks before export registration. The module
now has 37 entries. The 32-entry original observations below are preserved with
their own sources; they do not become semaphore execution evidence retroactively.
The new original replay passes the semaphore lookup: 40 attempts /39 handled,
14,500,575,484 native-budget count, next GetProcAddress(SetThreadStackGuarantee)
at `0x141816b1c`. Finding the creator is not actual semaphore creation or gameplay.

6 November 2026. Native JSNOW compatibility work, continuing
[the observed library request](JSNOW-MODULE-LOOKUP.md). Telegram remains storage.
The install → connect Telegram once → upload/preparation → Play → synced saves
product flow remains the target.

In simple language: GTA asks Windows for a directory of useful tools. JSNOW now
provides a readable directory, and GTA successfully finds four storage tools in
it. It now also finds the tool that creates a lock. We have separately checked
a limited implementation of that lock; GTA has found its address but has not
called it in this trace. Its next request creates a semaphore, another kind of
synchronization object. This is startup progress, not a playable GTA scene.

## Actual original-game comparison

Evidence root: `ROOT/Reports/local/jsnow-m6-20261105/`. Every replay starts at
the original executable entry, without a restored checkpoint or skipped checks.

| Replay | Native instruction-budget count | Attempted / handled services | Actual boundary |
|---|---:|---:|---|
| `gta-startup-module-request-v1` | 14,500,575,450 | 33 / 32 | Diagnostic barrier deliberately withholds GetModuleHandleW(kernel32.dll) |
| `gta-startup-builtin-module-v1` | 14,500,575,454 | 34 / 33 | Module lookup passes; GetProcAddress(FlsAlloc) is unsupported |
| `gta-startup-fls-v1` | 14,500,575,474 | 38 / 37 | Four FLS exports resolve; GetProcAddress(InitializeCriticalSectionEx) is unsupported |
| `gta-startup-critical-ex-v1` | 14,500,575,479 | 39 / 38 | Lock export resolves; GetProcAddress(CreateSemaphoreExW) is unsupported |

All four use v11 preparation, zero interpreted instructions, the unchanged
original rewrite-entry counter **14,500,559,494**, the same 41 baseline states/API
comparison and the meaningful original first-write check. The FLS replay takes
**770.325004172 seconds**, versus 719.358301027 for the first builtin run. Its
post-rewrite count is **15,980**, 20 more than the first builtin run. The latest
lock-export replay takes **718.342514016 seconds**, with a post-rewrite count of
**15,985**, five more than the FLS run. No game frame was produced; these elapsed
times are not a frame rate or a controlled runtime-speed comparison.

Actual latest calls, with all names captured completely from guest memory:

| Call | Original instruction | Request | Actual result |
|---|---|---|---|
| 33 | `0x141816a55` | GetModuleHandleW(kernel32.dll) | `0x76000000` |
| 34 | `0x141816a68` | GetProcAddress(FlsAlloc) | `0x760011b0` |
| 35 | `0x141816a86` | GetProcAddress(FlsFree) | `0x760011c0` |
| 36 | `0x141816aa4` | GetProcAddress(FlsGetValue) | `0x760011d0` |
| 37 | `0x141816ac2` | GetProcAddress(FlsSetValue) | `0x760011e0` |
| 38 | `0x141816ae0` | GetProcAddress(InitializeCriticalSectionEx) | `0x760011f0` |
| 39 | `0x141816afe` | GetProcAddress(CreateSemaphoreExW) | Explicit unsupported stop, status 9 |

The latest final name is 19 ASCII bytes including NUL at `0x141ba9a08`,
`43726561746553656d6170686f726545785700`. Rejection preserves RAX
`0x768a38833e9b` and LastError 0; RSP is `0x7000ff38`, flags
`0x202`. The complete 16-register and 264-byte readable stack snapshot is in
`critical-ex-result-v1/receipt.json`, alongside exact name bytes and API arguments.
Encoded pointer values can vary with each process secret; that variation alone
is not a translation fault. These snapshots do not establish complete Windows
startup equivalence.

`fls-result-v1` verifies sealed sources, artifacts, raw output, original executable,
unchanged preparation/limits/prefix and all four returned addresses against the
independently parsed qualified module export table. **GTA has looked up these
functions; it has not yet called the FLS APIs themselves in this trace.**
No game initialization, graphics, gameplay or phone result follows from lookup.

`critical-ex-result-v1` performs the corresponding source/artifact/raw comparison
for the latest replay, checks the earlier API control path and verifies the actual
lock-export address against the independently parsed 32-entry module. The latest
replay uses the current qualified backend. No unnamed native service or actual
FLS/lock invocation is present in this trace. This latest assessment does not add
an independent local x64 execution comparison; the older four-operation comparison
below retains its narrower scope.

## Implemented module model

The first actual replay is `gta-startup-builtin-module-v1/receipt.json`.
GTA successfully obtains `0x76000000` from GetModuleHandleW at `0x141816a55`:
the same exact kernel32.dll argument previously withheld is now handled. It
then calls GetProcAddress at `0x141816a68` with actual ASCII argument **FlsAlloc**
at `0x141ba99b0`. This unknown export stops explicitly, preserving RAX/LastError.
Native-budget counter14,500,575,454 /0interpreted,34attempts /33handled services,
15,960post-rewrite. Full original replay719.358301027seconds; same original
rewrite entry14,500,559,494,41baseline states and first-write checks.

`builtin-module-result-v1/receipt.json` checks its archived sources/artifacts,
raw result, original binary/preparation, prior request and current module proof.
Four local x64 operations after the handled module return independently match
all16GPRs/flags and the next CALL's eight stack bytes in Unicorn. This comparison
conditions on the actual component-qualified module API result and ordinary
frame removal; it is not independent Windows API/full-startup execution.

The first module implementation had 27 exports. The FLS addition raised it to 31;
the FLS replay retains that backend. The lock addition raises the current source
to 32, retaining earlier entry RVAs. The latest original replay uses this current
32-entry backend and resolves the lock export. Lookup still does not prove
invocation of the lock body.

`PreparedWin32.c/.h` provides an original JSNOW builtin at guest address
`0x76000000`, occupying 12 KiB. It has an immutable PE32+ image view with DOS/PE
headers, two sections, an export directory, sorted name pointers, ordinal
indexes and currently 32 native-entry addresses. These are JSNOW's own metadata and
implementations, not a copied Microsoft DLL or a general-purpose DLL loader.

The guest can read the headers and export table. The header and export pages
are readonly; native-entry pages are described as execute/read. VirtualQuery
reports the actual builtin allocation and MEM_IMAGE regions. Module writes are
rejected. VirtualProtect changes to this immutable backend-owned image remain
unsupported (error 50), with no changed old-protection output or hidden mutation.
The module layout rejects an overlapping original executable image.

Native-entry addresses identify existing compiled C services, reached through
the core's checked backend call ABI. The guest image contains INT3 markers at
these addresses, not generated native machine code. An address inside a marker
or in a metadata page is not an accepted call target. JSNOW does not decode and
silently ignore INT3 instructions: the registered address is a native service
boundary, analogous to the existing import gates. Original game instructions
continue to use their exact-byte and execute-permission checks.

Each Win32 backend owns its image backing and binds to one guest process.
Separate sessions have separate host backing; invoking a bound backend with
another process's CPU is rejected. Guest virtual base values may coincide
between processes, as ordinary process-local addresses do. No host pointer is
returned as a module handle or function address.

GetModuleHandleW now returns this registered module for simple ASCII
`kernel32.dll` names, with case-independent comparison and the default `.dll`
extension. NULL retains the original executable handle. Full paths, trailing
dots and Unicode normalization remain explicit unsupported requests. Other
imported libraries are not assumed loaded merely because they appear in an IAT.
An unregistered simple module name returns NULL/error 126.

GetProcAddress resolves exact export names from the builtin's explicit service
table and returns the corresponding mapped native-entry RVA. The application
does not need an IAT entry for that function. Unknown/unimplemented Windows
exports, wrong-case requests, original-EXE exports, ordinals, forwarded/data
exports and invalid handles/pointers remain explicit unsupported stops. An
unimplemented import does not create an export. An unknown Windows feature is
not reported missing merely to force the original program's fallback path.

This is a qualified **bounded builtin/module model**, not complete Windows DLL
loading, API-set resolution, reference counting, DLL initialization/unload,
Windows-version ordinal assignments, exception/unwind behavior or PEB loader
lists. The entries mirror backend registrations; the module checks
do not certify every possible argument or Windows behavior of every service.
For example, existing TLS behavior still needs actual slot/state/lifecycle work
before claiming general TLS compatibility. No broad Windows compatibility claim
follows from export metadata alone.

The old unproven GetSystemTimePreciseAsFileTime alias is not in this builtin.
GetSystemTimeAsFileTime and the existing QPC/QPF services remain available.
The older broad Win32-services fixture that requires that alias is not a current
qualification of precise-time support; a precise-time request now stops rather
than claiming an unmeasured precision guarantee.

Microsoft defines [module identity and name handling](https://learn.microsoft.com/en-us/windows/win32/api/libloaderapi/nf-libloaderapi-getmodulehandlew),
[export lookup](https://learn.microsoft.com/en-us/windows/win32/api/libloaderapi/nf-libloaderapi-getprocaddress)
and [PE metadata](https://learn.microsoft.com/en-us/windows/win32/debug/pe-format).
These references guide the bounded implementation; they are not game results.

## Independent component evidence

Evidence root: `ROOT/Reports/local/jsnow-m6-20261105/`.

`builtin-module-v1/receipt.json` records the first27-export backend in13 PE/backend cases, each in two
sessions, under ASan/UBSan and warnings as errors. An SDK-built Windows program
reads the actual DOS/PE/export structures, verifies all 27 named addresses
against GetProcAddress and calls GetSystemInfo through its returned address.
Another PE contains no GetSystemInfo import and still calls it successfully.
Identical PE bytes on the prior backend reproduce an inaccessible fake module
handle and the unsupported outside-IAT lookup respectively.

Rejected cases cover an unimplemented imported function, an unknown Windows
feature, wrong case, ordinal requests, unreadable names, interior handles and
module writes. Supported failure cases retain the documented module-not-found
result and the explicit protection-change rejection. The successful native
entry call fills real SYSTEM_INFO output and preserves LastError.

A separate two-session real-core/router harness performs 24 backend calls.
Every one of the 12,288 module bytes rejects guest writes. Module bounds and
accepted native-entry boundaries are checked. It also checks unqualified name
modes, unknown-export preservation of RAX/LastError, separate image backing and
rejected cross-process backend invocation. The module memory range works
through the existing backend router.

The harness dumps the image as `kernel32-jsnow.dll`. LLVM's independent PE reader
parses its headers, sections and 27 exports; the Windows SDK fixture independently
checks field layout and lookup consistency through translated instructions.
These are not an independent Windows loader/admission or whole-program oracle.

The first 27-entry proof and subsequent 31-entry proof remain unchanged. The
current 32-entry module is checked in `builtin-module-v3`, including independent
PE reading and ARM64 iOS backend compilation. Current runtime regression receipts
are listed below. ARM64 compilation is not installation or a GTA phone run.

## Bounded FLS implementation after the actual request

The actual requested export is FlsAlloc. Microsoft describes FLS as per-fiber
storage; with no fiber switching, it behaves as current-thread storage. JSNOW
has one serialized guest thread. The new subset allocates127process-owned slots
(index0reserved), initializes values toNULL, stores/retrieves full64-bit guest
values, frees/reuses slots and returns FLS_OUT_OF_INDEXES/error8on exhaustion.
Exhaustion preserves allocated values; DWORD index arguments use their low32bits.
FlsGetValue clears LastError on supported success; supported allocation/set/free
preserve it. No host memory pointer is exposed or dereferenced by value storage.

**Only NULL cleanup callbacks are supported.** A non-NULL FlsAlloc callback
stops without allocating, changing RAX or LastError. Thread/fiber switching and
callback cleanup at free/deletion/thread exit are not silently omitted behind a
successful allocation. Unallocated/stale/out-of-prototype-range indexes also
stop explicitly; these are checked prototype rejections, not claims about all
Windows versions' invalid-index results. Current thread/fiber-creation APIs
remain unsupported. This subset is not general FLS lifecycle compatibility.

`fls-v2/receipt.json`, refreshed against current sources in `fls-v3`: seven
PE/backend cases /14 sessions plus a 541-call real-core
two-session check under ASan/UBSan. The valid SDK PE executes117,322native steps /
271APIs /0interpreted, verifies actual pointed-to data reads/writes, full-width
values, NULL,127slots, resource exhaustion, free/reuse and zero initialization.
The identical PE stops at FlsAlloc on the archived prior backend. Unsupported
callback, stale get, invalid index, reserved index and double free stop before
subsequent output. Direct checks cover DWORD upper bits, error preservation and
separate values/rejected cross-process backend use.

`fls-v1` retains the initial failed fixture attempt: its borrowed100,000-step
owned-test harness bound was too small for the exhaustive uniqueness loop.
`PreparedFlsPEChecks.c` gives only this owned fixture a2million-step/120second
process bound. No GTA or product execution ceiling was changed. The lane guard
also rejected an attempted second module build while FLS qualification still
occupied the lane; that build did not start or create an output directory.

`builtin-module-v2` records the 31-export module checks; its independently
parsed table and owned Windows PE agree. Its unknown-feature case uses a distinct
unsupported name, since FlsAlloc is now a real registered subset. Earlier receipts
and their original fixture bytes are preserved.

Contracts: [FlsAlloc](https://learn.microsoft.com/en-us/windows/win32/api/fibersapi/nf-fibersapi-flsalloc),
[FlsFree](https://learn.microsoft.com/en-us/windows/win32/api/fibersapi/nf-fibersapi-flsfree),
[FlsGetValue](https://learn.microsoft.com/en-us/windows/win32/api/fibersapi/nf-fibersapi-flsgetvalue),
[FlsSetValue](https://learn.microsoft.com/en-us/windows/win32/api/fibersapi/nf-fibersapi-flssetvalue)
and [no-switching thread behavior](https://learn.microsoft.com/en-us/windows/win32/procthread/fibers).
Wine's [authored Windows behavior tests](https://github.com/wine-mirror/wine/blob/master/dlls/kernel32/tests/fiber.c)
support the clear-on-get/preserve-on-set observations and reserved-zero policy.
No Wine implementation was copied, and these references do not turn our fixture
checks into an independent Windows run.

## Smallest next implementation: InitializeCriticalSectionEx

The preceding actual GTA boundary named this export. Windows uses it to create a
recursive lock; returning TRUE without allocating and maintaining lock state
would not implement it. The current source now registers a real native entry at
`0x760011f0`. A fresh original replay now actually obtains that address at call 38.

The implemented subset accepts **CRITICAL_SECTION_NO_DEBUG_INFO only**
(`0x01000000`, checked against the Windows SDK). JSNOW currently describes one
virtual processor, so effective spin count is zero. It allocates one of the
existing 32 lock records and initializes a real writable 40-byte guest object:
unlocked state, no owner, zero recursion and spin count. The owned no-debug model
uses the all-ones DebugInfo marker. Enter/Leave maintain recursive ownership by
the immutable guest thread ID. Delete releases the record; reinitialization
after deletion works. This does not implement contention or general Windows
internal debug lists.

Actual record exhaustion returns FALSE/error 8 without changing the new object
or existing locks. Supported initialization preserves LastError. Flags 0
(debug-enabled behavior), unknown flags, null/unwritable objects, live-object
reinitialization and ownership misuse stop explicitly. We do not know which
flags or object GTA will pass: its observed call is an export lookup, not lock
initialization. If GTA asks for debug state, that lifecycle must be implemented
and qualified before accepting it.

`critical-ex-v3/receipt.json` records eight PE/backend cases in 16 sessions under
ASan/UBSan and warnings as errors. The valid SDK PE actually calls the returned
entry, checks lock fields, recursive ownership, capacity failure with untouched
canary bytes, deletion and reuse: 2,076 native steps /81 APIs per session. The
identical PE reproduces the missing export on the prior backend. Rejection cases
stop before subsequent output.

The failed `critical-ex-v1` and `-v2` attempts are preserved. They exposed a
pre-existing diagnostic distinction: rejected indirect native service calls are
classified ABI (4), while rejected imported services are UNSUPPORTED (9). Both
stop without executing subsequent guest code. The final test explicitly expects
the existing distinction; **the core diagnostic classification was not fixed**.
An ABI status here does not independently prove a malformed guest call. Correcting
that classification needs its own core regression checks and fresh prefix proof.

The contract is Microsoft's [InitializeCriticalSectionEx documentation](https://learn.microsoft.com/en-us/windows/win32/api/synchapi/nf-synchapi-initializecriticalsectionex).
The SDK and owned fixtures specify and exercise this subset; they are not an
independent Windows lock implementation or original-game behavior oracle.

Current source qualification receipts: `builtin-module-v3`, `fls-v3`,
`critical-ex-v3`, `startup-services-v10`, `process-heap-v7`, `pointer-encoding-v5`,
`code-versions-v11` and `entry-homes-v8`. The unchanged observer remains bound to
`startup-observer-v7-module`. Older actual replays retain their archived source
and qualification identities; refreshing component checks does not rerun GTA.

## Execution and evidence discipline

The full original replay uses the same v11 prepared instructions and original
binary assets. Eight unchanged translation objects are reused only after their
recorded hashes, dependency sources, compiler flags, manifest and prior fixture
qualifications match. The prior completed build seals its own objects; no
unrecorded cache file is admitted. The current runtime/observer is freshly linked
and checked. The original executable is neither patched nor replaced.

The replay driver requires the source/artifact-bound builtin-module receipt and
adds the module's memory range to its copied diagnostic router. It does not use
the former stop-before-named-module policy for this qualified model. Original
code guards, memory permissions, prefix comparisons and safety ceilings remain.
It now accepts source/artifact-bound FLS and CriticalSectionEx checks, keeping
newly implemented services tied to their independent success/rejection evidence.

Normal limits remain 64 million instructions/45 seconds; the earlier measured
diagnostic remains bounded at 18 billion/1,500 seconds. Instruction-budget
counters include charged failing attempts, not hardware-retired instruction
counts. API attempts and handled services must also be counted separately.

The iPhone 17 Pro Max was reported available and paired by Xcode's device tool.
`iphone-discovery-v1` also records wired pairing/developer mode; that later query
reports no connected development tunnel/DDI. These are discovery observations
only. No app was installed/launched and this GTA build has not run on the phone.

## Ranked remaining requirements

1. **Implement a coherent bounded semaphore object model.** The actual next
   request is now CreateSemaphoreExW at `0x141816afe`. Returning a pointer to an
   unimplemented creator or pretending Windows lacks this export would invent
   behavior. Before registering it, independently qualify real object/handle
   state and its supported lifecycle, as described below.
2. **Implement FLS cleanup/thread/fiber lifetime if actually reached.** Four
   lookups now pass; non-NULL callbacks remain unsupported. Callback invocation
   and teardown need checked guest-call scheduling, real state and independent
   lifecycle fixtures, not discarded callbacks or a forced fallback.
3. **Follow actual next imports/instructions/modules.** v11 has 2,920 prepared
   instruction/stop nodes and 47 static unsupported nodes; these are bounded
   discovery, not 47 proven executed blockers or full-program coverage. No next
   missing opcode beyond this lookup is established by the current trace.
4. **Separate rejected-service reporting from a true call-ABI failure.** Preserve
   stopping behavior and add direct/indirect core regressions before changing it.
   This is a diagnostic limitation, not evidence of complete Windows semantics.
5. **Complete real initialization, graphics and interactive gameplay**, then
   extended gameplay, signed iPhone delivery and FPS/battery/thermal qualification.
   These remain separate unachieved milestones; Play stays gated for this title.

No remaining item has a success probability or FPS promise inferred from these
startup counters. The current-source lock export has now been replayed in GTA;
its actual lock-initialization arguments are still unobserved. The semaphore
request is a lookup too, not evidence of particular semaphore counts or flags.

### What the next semaphore requirement entails

GTA is still collecting Windows function addresses. The latest trace establishes
the exact export name, not the later object's creation arguments or wait pattern.
JSNOW currently has no coherent semaphore handle/count/wait/release/close model,
so the lookup remains an explicit unsupported stop. There is no established
absent-feature result that could justify returning NULL/error 127.

A smallest useful first subset would implement process-owned **unnamed**
semaphores with checked initial/maximum counts, reserved flags and access rights;
decode the fifth and sixth Win64 arguments from the checked stack; retain actual
count/maximum/handle state; support qualified release, immediate waits and close;
and reject unsupported security, naming/sharing, scheduling or alertable modes.
Do not claim a signaled wait when count is zero, discard a timed wait, invent a
successful release or recycle a stale handle into a live object.

Before returning an export address, an SDK-built owned PE should exercise create,
positive/empty immediate wait, release/previous-count output, over-release
atomicity, close and object exhaustion. Add invalid-count/access/flag, unreadable
stack, unwritable-output, stale/interior/foreign-handle and separate-session
rejections. Assert no state mutation on rejected operations. Test the identical
PE against the archived missing implementation. Only then replay the original
game and record actual arguments; blocked waits may require a real guest scheduler.
Named objects and cross-process sharing require a separate namespace/lifetime model.

This is the next implementation design, **not code or qualified support delivered
by this continuation**. Relevant contracts are Microsoft's
[CreateSemaphoreExW](https://learn.microsoft.com/en-us/windows/win32/api/synchapi/nf-synchapi-createsemaphoreexw),
[ReleaseSemaphore](https://learn.microsoft.com/en-us/windows/win32/api/synchapi/nf-synchapi-releasesemaphore)
and [CloseHandle](https://learn.microsoft.com/en-us/windows/win32/api/handleapi/nf-handleapi-closehandle).
The existing no-debug lock and NULL-callback FLS subsets remain deliberately
bounded until actual calls establish what further behavior GTA needs.

## Reproduce the focused module check

Use ROOT and a fresh output directory:

```sh
python3 Scripts/check_jsnow_builtin_module.py \
  --decoder Reports/local/jsnow-m6-20261105/gta-startup-stack-v1/decode-pe \
  --prior-run Reports/local/jsnow-m6-20261105/module-exports-v1 \
  --output Reports/local/jsnow-m6-20261105/builtin-module-NEXT
```

Focused FLS and lock checks, also with fresh directories:

```sh
python3 Scripts/check_jsnow_fls.py \
  --decoder Reports/local/jsnow-m6-20261105/gta-startup-stack-v1/decode-pe \
  --prior-run Reports/local/jsnow-m6-20261105/gta-startup-builtin-module-v1 \
  --output Reports/local/jsnow-m6-20261105/fls-NEXT

python3 Scripts/check_jsnow_critical_ex.py \
  --decoder Reports/local/jsnow-m6-20261105/gta-startup-stack-v1/decode-pe \
  --prior-run Reports/local/jsnow-m6-20261105/gta-startup-fls-v1 \
  --output Reports/local/jsnow-m6-20261105/critical-ex-NEXT
```

For a subsequent original replay, use the sole build/execution lane and
`Scripts/check_jsnow_owned_startup_optimized.py`. Keep v11 preparation, the original
v16 observation, corrected-stack baseline/reference, original first-write and
phase/function fixtures. Supply the current source-bound module/FLS/lock,
service/heap/pointer/code/home and observer receipts. Reuse only the sealed
translation objects from `gta-startup-module-request-v1` with its own receipt;
freshly link the current runtime. Retain the measured timing justification from
`gta-startup-code-version-v5`, its v6 preparation manifest, 1,500-second diagnostic
deadline and 100,000 post-entry observation allowance. The total instruction cap
remains 18 billion. Do not enable the old named-module admission barrier for this
qualified module or silently relax an artifact/source mismatch.

Final ledger: `owned-startup-builtin-module-evidence-v1.json`. It distinguishes
archived actual replay sources from current component-qualified sources and
retains the earlier failed attempts. It does not certify a full Windows loader,
whole-program CPU equivalence or game performance.

The original product flow and game/account/upload/save data are preserved. No
Telegram/account, paid-resource or cleanup action occurred. Eight preceding
canonical documents are preserved in `startup-builtin-module-documentation-before-v1`.

# GTA startup: the actual Windows library request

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

Latest continuation: [semaphore state and the new stack-guarantee boundary](JSNOW-SEMAPHORE.md).
Original GTA now passes that export lookup, 40 attempts /39 handled; next actual
GetProcAddress(SetThreadStackGuarantee), `0x141816b1c`. Function bodies remain
component-qualified, not invoked in this trace; no game initialization/frame claim.

Earlier continuation: [owned kernel32, FLS exports and lock initialization](JSNOW-BUILTIN-MODULE.md).
The earlier diagnostic barrier below has now been passed by the qualified
builtin model. Original GTA obtains kernel32.dll and all four FLS addresses;
the no-debug lock export now resolves too. The latest actual stop is
GetProcAddress(CreateSemaphoreExW), 39 attempts /38 handled. Storage/lock bodies
are component-qualified but not yet invoked in GTA. This earlier report retains its original withheld-service result
and conservative-export evidence.

6 November 2026. This continues [the process-heap investigation](JSNOW-PROCESS-HEAP.md).
It is native compatibility work on the Mac, with Telegram retained as storage.
The original install → connect Telegram once → upload/preparation → Play →
synced saves product flow remains the target.

In simple language: GTA has reached the Windows library directory. We now know
which library it asks for: **kernel32.dll**. A directory entry must lead to a
working function. The old lookup could give a useless address, or say a real
function was missing merely because the game had not imported it beforehand.
Those two incorrect answers are now replaced by explicit unsupported stops.
Building and qualifying the actual library/export model is the next requirement.

## What actually ran

Evidence root: `ROOT/Reports/local/jsnow-m6-20261105/`.

`gta-startup-module-request-v1/receipt.json` executes the original executable
from its entry, using preparation `gta-reentry-code-version-v11`. It passes the
previous unprepared-code stop at `0x141816a48`. Its next observed import is:

| Field | Actual observation |
|---|---|
| Call | 33, `kernel32!GetModuleHandleW` |
| Original instruction | `0x141816a55` |
| RCX, library-name argument | `0x141ba9990` |
| Exact terminated UTF-16LE argument | `kernel32.dll`, 26 bytes including NUL |
| Name bytes | `6b00650072006e0065006c00330032002e0064006c006c000000` |
| Service invocation | Deliberately withheld by the diagnostic admission barrier |
| Completed prior service calls | 32 |
| Attempted imports | 33 |
| Native instruction-budget counter | 14,500,575,450 |
| Interpreted instructions | 0 |
| Original rewrite-entry counter | 14,500,559,494, unchanged |
| Counter after rewrite entry | 15,956 |
| Final native PC/status | `0x141816a55`, UNSUPPORTED (9) |
| RSP / flags | `0x7000ff38` / `0x202` |
| Replay elapsed time | 669.282913717 seconds |

The final status is an **intentional diagnostic barrier**, not evidence that
Windows lacks GetModuleHandleW, nor that JSNOW successfully handled it here.
RAX and LastError are unchanged at the withheld invocation. Its generated CALL
has placed return address `0x141816a5b` on the guest stack. No GetProcAddress
request has yet been executed in this recorded original-game path.

The 64-million baseline retains all 41 captured states and the original 25-call
API trace. The first-write check retains the meaningful corrected-stack state
and exact original changed bytes. Baseline elapsed time is 2.772023140 seconds;
first-write elapsed time is 62.380682705 seconds. These are startup diagnostics,
not gameplay FPS or a controlled comparison with the previous preparation.

Normal limits remain 64 million/45 seconds. The previously justified diagnostic
limits remain 18 billion/1,500 seconds, with the existing internal deadline.
No cap was raised for this continuation. Original game/asset bytes, permissions,
exact-code guards, checksum work and explicit failure reporting remain intact.
There was no checkpoint restore, injected state in the real run or skipped
original instruction sequence. ARM64 evidence is partial compilation only.

## Independent local execution comparison

`module-request-assessment-v1/receipt.json` verifies the original executable,
archived sources, raw result, binary/artifact identities and preparation. It
compares the reached boundary with `gta-startup-pointer-encoding-v1`.

Unicorn independently executes the four captured x64 operations: PUSH RBX,
SUB RSP, LEA RCX and the indirect CALL. All 16 final general registers, flags
and both new eight-byte stack writes match JSNOW. This check starts from the
prior captured state, with RAX conditioned on this run's preceding EncodePointer
result: pointer secrets intentionally differ between processes. It does not
compare unrelated clock-dependent stack cells across processes, execute the
Windows API, or act as a Windows-loader/full-startup oracle.

**The native counter advances by three, although four local x64 operations
are observed.** The old unprepared-code placeholder already charged one budget
unit before its guard failed. These counters include charged failing attempts;
they must not be described as hardware-retired instruction counts. This
distinction prevents a counter increase from being mistaken for semantic proof.

## Read-only arguments and the explicit barrier

`PreparedStartupObserver.c/.h` records bounded raw UTF-16LE module names and
ASCII export names. Null module pointers and ordinal export requests have
separate flags. Inaccessible, overflowed, partial and unterminated strings stay
explicit; no guessed name is substituted. Reads use the existing guest-memory
checks and never change guest pages or permissions.

`--stop-before-named-module` is an opt-in diagnostic policy. It records a named
GetModuleHandleW request, marks `invocationWithheld`, preserves register/error
values and stops before forwarding it. It is not product library support.
The barrier remains enforced when the trace buffer is full. Normal observation
continues forwarding exact backend results, including rejected requests.

`startup-observer-v6-module` retains the initial successful qualification.
Current `startup-observer-v7-module` additionally checks trace-exhaustion safety.
ASan/UBSan and warnings as errors cover forwarding, rejection, readonly state,
UTF-16/ASCII serialization, null/ordinal/invalid/partial/truncated input and the
withheld-call policy. The actual JSON output is parsed and checked as well.

## Reproduced lookup defects and the smallest correction

`module-import-audit-v1/receipt.json` drives the real core and the unchanged
pre-correction backend. It observes:

1. An imported `CreateSemaphoreExW` receives a nonzero function gate even though
   the backend refuses that gate. Advertising its address does not implement it.
2. `GetSystemInfo`, absent from the owned fixture's import list, is reported as
   missing (NULL/error 127). Import absence does not establish export absence.
3. The documented default `.dll` extension is not appended for `kernel32`.
4. The named-library token has no mapped DLL image. It is an import-list shim,
   not a qualified loaded-image/export-directory model.

The audit separately retains a callable implemented imported function and
explicit rejection of invalid handles, ordinals and unreadable pointers. It
does not claim to be an independent Windows execution oracle.

`PreparedWin32.c` now returns a function gate only when its backend actually
accepts that target. If an export cannot be established from the available
metadata, it stops explicitly instead of manufacturing ERROR_PROC_NOT_FOUND.
The rejected lookup preserves RAX and LastError. Supported imported implemented
functions retain their existing behavior. This correction **does not implement
a complete export directory or a DLL loader**, repair extension handling, or
make unsupported functions available.

`module-exports-v1/receipt.json` qualifies 14 old/current PE/backend cases,
each in two sessions, under ASan/UBSan. Identical SDK-built PE bytes reproduce
the old false address/false absence and stop explicitly with the new backend.
The supported lookup executes the actual returned GetCurrentProcessId function.
Case-unestablished, ordinal, unreadable-name and invalid-handle cases retain
explicit stops. The direct core audit also verifies unchanged RAX/LastError on
new conservative rejections. These are component results, not GTA gameplay.

The original replay and independent local assessment above **precede** this
GetProcAddress correction. Their archived backend/driver sources remain intact.
The correction is separately qualified; it has not been executed by GTA in
this evidence. Do not silently label the old replay as a run of the new backend.

Microsoft specifies [loaded-module identity, default extensions and naming](https://learn.microsoft.com/en-us/windows/win32/api/libloaderapi/nf-libloaderapi-getmodulehandlew),
and [export names, case and ordinals](https://learn.microsoft.com/en-us/windows/win32/api/libloaderapi/nf-libloaderapi-getprocaddress).
It also documents [GetSystemInfo as a Kernel32 export](https://learn.microsoft.com/en-us/windows/win32/api/sysinfoapi/nf-sysinfoapi-getsysteminfo).
These contracts guide implementation; they do not qualify the original game.

Current-source regression receipts after the correction are `startup-services-v7`
(seven cases/14 sessions), `process-heap-v4` (11 cases/22 sessions and the 1,103-call
core check), `pointer-encoding-v2` (old rejection/current success in two sessions
each), `code-versions-v8` (ten PE cases, four malformed-window rejections and
legacy guards), and `entry-homes-v5` (old fault, valid homes and above-stack
rejection). They retain clock/identity, heap/CRT, pointer, permissions, exact-code
and ABI behavior under ASan/UBSan. The current backend also compiles for ARM64
iOS; this remains compilation evidence, not an installed GTA app.

## Ranked next requirements

| Priority | What GTA needs / current gap | Smallest justified implementation and independent check |
|---|---|---|
| 1 — actual request | A valid loaded `kernel32.dll` module identity; the current named-module token is unqualified | Define a process-owned builtin/module registry backed by real implementations and explicit module metadata. Qualify NULL/main-image identity, case/default-extension/path handling, lifetime and unreadable names. Keep unsupported image/header access explicit; do not call an import-list token a complete Windows DLL |
| 2 — next prepared operations, not executed requests | Lookup of actual exports independently of the importing executable's IAT | Add explicit export metadata and callable dispatch for implemented targets. Qualify an implemented export absent from the IAT, known missing versus unknown/unimplemented exports, exact case, ordinal/data/forwarder behavior or explicit unsupported stops. Use owned source-built modules/PEs; retain the two conservative rejection regressions |
| 3 — candidate functions, not proven requests | The prepared CRT resolver references FlsAlloc/FlsFree/FlsGetValue/FlsSetValue and other optional Windows functions | Capture actual export-name arguments before choosing further services. A static lookup is not proof a function will be called. Implement storage/callback/lifecycle behavior only as reached; never return invented pointers or force a missing-feature fallback |
| 4 — reached later | Further original code, imports, memory/thread resources and graphics are still unqualified | Continue exact live-byte preparation and independently checked runtime behavior at each real boundary. Do not replay the same artificial stop merely to accumulate counters |
| 5 — separate product work | Signed new-title delivery, complete game/graphics initialization and phone qualification remain open | Keep HALLOW Play gated for this original title. Qualify real input/game state/save behavior, then extended phone performance/battery/thermal results |

The current module/export model is the reason to retain the diagnostic barrier.
Removing it merely to let the old shim answer would not establish correctness.
The original experiment has produced a real argument and a verified local
transition, plus a separately tested correction to two wrong lookup outcomes.
It has **not** demonstrated completed startup or another working Windows service.

## Reproduce the focused work

Use ROOT and fresh output directories. These checks do not need the phone.

```sh
python3 Scripts/check_jsnow_startup_observer.py \
  --output Reports/local/jsnow-m6-20261105/startup-observer-NEXT

python3 Scripts/check_jsnow_module_exports.py \
  --decoder Reports/local/jsnow-m6-20261105/gta-startup-stack-v1/decode-pe \
  --prior-run Reports/local/jsnow-m6-20261105/gta-startup-module-request-v1 \
  --output Reports/local/jsnow-m6-20261105/module-exports-NEXT
```

The original replay's exact command/configuration and immutable compiled sources
are recorded in `gta-startup-module-request-v1/receipt.json`. Its preparation is
v11, with all 42 windows/23,445 candidate bytes retained and exact live guards.
The current replay driver accepts source/artifact-bound module-export checks;
retain `--stop-before-named-module` until the module model itself is qualified.

The local assessment is source-bound to the **pre-correction** actual replay.
Its successful receipt and archived script are retained; its current-source
check intentionally refuses to relabel a replay after its sources change.

## Milestones

| Milestone | Verified state |
|---|---|
| Startup execution | Partial; actual kernel32 name captured before withheld service |
| Complete game initialization | Not verified |
| Graphics initialization | Not verified |
| Actual interactive GTA gameplay | Not verified |
| Stable extended gameplay | Not verified |
| iPhone deployment of this GTA build | Not deployed; partial ARM64 compilation only |
| FPS, battery and long-session heat | Not qualified |

Original executable SHA-256 remains
`e5db0e8a1f8f6d743c09fcf95973197b9b49645dfd95b4ed15d8c7a7ba9de3f7`.
No phone, Telegram/account, paid-resource or cleanup action occurred.
Seven previous canonical documents are preserved in
`startup-module-lookup-documentation-before-v1`. The final source/artifact ledger
is `owned-startup-module-lookup-evidence-v1.json` under the evidence root.

# JSNOW: Windows thread storage on real guest workers

Subsequent continuation: [fixed-base shared-process EXE/DLL execution](JSNOW-MULTI-IMAGE.md).
Current-source thread and isolated-DLL regressions pass. A new original64m
prefix comparison is identical; no further GTA startup, automatic DLL loader,
notifications, selective unload or gameplay is established. The results below
retain their original source versions.

Subsequent continuation: [isolated DLL-image component](JSNOW-LIBRARY-IMAGE.md).
Current-source thread-service regression and original64m prefix comparison pass;
the source-bound results below retain their original versions. No same-process
DLL loader, thread notifications, guest callback-release API or GTA gameplay
is established by that continuation.

6 November 2026. The serialized worker path can now call a restricted set of
Windows services. Process-wide slot allocation and per-thread values replace
the old single-thread FLS array and constant-zero TLS getter. Three actual
prepared Windows workers call imported and native-entry services, retain separate
values and return through the core. This is compatibility infrastructure for
the pending GTA callback/module work; it does not demonstrate GTA gameplay.

Execution in this continuation uses the Mac's physical CPU. The updated core,
backend and actual prepared Windows fixture also compile into an ARM64 iOS
archive. No phone install/launch, account/game/upload/save/cache mutation or live
Telegram action occurred. Telegram remains permanent storage; only necessary
local state is the target, and cache migration remains pending.

## Storage and ownership

Microsoft's [TlsAlloc contract](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-tlsalloc)
describes process indexes with separate initially-zero slots for each thread.
[TlsGetValue](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-tlsgetvalue)
reads the calling thread's value and clears its LastError on success.
[FlsFree](https://learn.microsoft.com/en-us/windows/win32/api/fibersapi/nf-fibersapi-flsfree)
releases an index process-wide and can invoke registered cleanup callbacks.
This implementation supports no fiber switching and only NULL FLS callbacks;
non-NULL callbacks remain explicit unsupported before success is reported.

`PreparedWin32.c` keeps process-wide allocation bits and four rows keyed by
immutable runtime thread IDs. Each row contains separate dynamic TLS and FLS
values. The prototype supports 128 allocated TLS indexes including zero, and
127 FLS indexes with FLS zero reserved. These are bounded JSNOW capacities,
not a claim about Windows's maximum capacity. Static image TLS remains a
separate core mechanism from these dynamically allocated API slots.

TlsAlloc/TlsFree/TlsSetValue are now implemented and appended to the builtin
table at `0x76001300`, `0x76001310`, `0x76001320`; the previous 48 addresses
remain stable. TlsGetValue now reads actual allocated state instead of returning
zero for every in-range index. Unallocated, freed, out-of-bound and unsupported
inputs stop explicitly; this is prototype policy, not an invented Windows
invalid-input result. Index arguments use the low DWORD of the Win64 register.

Free/reallocation clears the corresponding slot in every retained row. Cleanup
and row reuse cannot revive a previous worker's values. Worker context teardown
scrubs its row while leaving process-wide indexes available to other threads.
Pointer values are opaque application bits: slot cleanup does not free the
memory they address. This agrees with the relevant
[TlsFree ownership rule](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-tlsfree).

Rows are ordinary native bookkeeping, not exposed Windows TEB/FLS layouts.
The main row is released when its process backend is destroyed. Worker rows
are reserved before admission and released at checked context teardown; no
Windows thread-exit callback or destructor timing is established by this path.

## Restricted backend connection

`JNPreparedWorkerServices` is a trusted native descriptor. It supplies a backend,
declared memory ranges and reserve/release hooks under the process execution
lease. Its native context must match the parent's backend context. The core
checks range arithmetic, overlap with the image and all worker stack/TEB regions,
and overlap between declared ranges. It enforces those ranges before delegating
unknown memory accesses. Hook failure is reported without publishing or discarding
a worker incorrectly. These hooks do not execute guest DLL/TLS notifications.

`jn_prepared_win32_worker_services` supplies exactly 12 callable services:

- TlsAlloc, TlsFree, TlsGetValue and TlsSetValue.
- FlsAlloc, FlsFree, FlsGetValue and FlsSetValue, with NULL cleanup callbacks.
- GetCurrentProcessId, GetCurrentThreadId, GetLastError and FlushProcessWriteBuffers.

Full Win32/GDI sharing stays rejected by ordinary worker creation. The explicit
opt-in path does not admit CRT, graphics, arbitrary clock calls, DLL loading or
threadpool calls. Images requiring TLS callbacks remain rejected. Direct backend
context matching is established; propagation through router/observer wrappers
is not implemented. The backend owner must outlive every process session.
No CreateThread or FreeLibraryWhenCallbackReturns export was added.

## Verification

`thread-services-v2/receipt.json` retains exact source snapshots, SDK-built PE
fixtures, preparation manifests, commands, binaries and raw outputs. O1 and O3
ASan/UBSan/Werror runs verify actual imported and native-entry TLS/FLS execution
by three workers, shared indexes and distinct values, per-thread LastError/IDs,
process-wide free/reuse, row teardown/reuse, capacity exhaustion, application
payload preservation and explicit unsupported behavior.

Three source-built rejection variants stop before ready/return: a non-NULL FLS
cleanup callback, a clock call excluded from the restricted worker backend, and
an unallocated TLS index. Private owned-test probes also reject foreign backends,
invalid ranges and reserve/release hook failures. A restricted range test blocks
the builtin-image read even though the underlying provider could serve it.
No production guard or rejected service is bypassed to make the fixture pass.

The native getter ABI probe deliberately supplies upper register bits and checks
DWORD truncation. Direct backend probes save and restore the owned live fixture
CPU before resuming its real prepared code. Provider-failure injection and hook
restoration are confined to the owned test. No independent Windows execution
oracle or original game behavior is established by those probes.

Existing FLS lifecycle/exhaustion/foreign checks, five memory-protection cases
and the two-session serialized fence/host-handoff checks pass with current sources.
Their legacy scope labels are not claims that all worker backends are qualified.
The first qualification attempt passed both valid builds but its rejection
harness had an unused variable under Werror; v2 fixes only that fixture scope,
retaining v1's sources, successful outputs and failed compile log.

`thread-services-module-v1/receipt.json` qualifies the mapped builtin module:
51 entries are independently parsed by LLVM's PE reader; all previous addresses
remain stable. Thirteen SDK/backend cases retain mapped/read-only/protection,
lookup, unsupported-feature and outside-IAT behavior. Three new TLS entries have
real callable state, independently exercised by the worker and direct checks.

`thread-services-startup-prefix-v1/receipt.json` rebuilds the sealed v11 prepared
GTA translation units and compares the archived pre-change core **and Win32
backend** against current sources. Both restart at original entry under
ASan/UBSan with the same 64-million budget and 45-second process deadline.
Both execute 64,000,000 native-budget instructions, zero interpreted, 25 API calls
and stop at resume `0x143509914`. Every recorded result, API argument/return and
all 41 representative register/memory snapshots match exactly; no fields were
projected or normalized. Recorded durations of about 15.9/15.7 seconds are not
an FPS or controlled speedup claim.

This bounded prefix does not invoke the new services in GTA or replay the deep
14,500,575,529-instruction run. The last deep source-bound observation remains
native-observer-v2: GetProcAddress(FreeLibraryWhenCallbackReturns),
`0x141816c2a`, 49 attempts/48 handled. No new original startup advancement,
callback-release export or game frame is claimed. Current-source admission proofs
must be regenerated before a later deep replay; do not copy old fingerprints.

Reproduce on the sole build lane in a fresh directory:

```sh
python3 Scripts/check_jsnow_thread_services.py \
  --decoder Reports/local/jsnow-m6-20261105/gta-startup-v16-scan-continuation/decode-pe \
  --output Reports/local/jsnow-m6-20261105/thread-services-FRESH
```

## Next requirements

1. Implement required thread/DLL/TLS notifications, non-NULL FLS cleanup and
   correct CRT/other backend thread state before widening worker admission.
2. Provide admitted process-owned DLL images, dependencies, exports, attach,
   detach and actual unmap. The internal lifetime registry is not a loader.
3. Provide typed threadpool callback instances, queue/cancel/join/finalization;
   connect actual worker and loader events to PreparedModuleLifetime.
4. Qualify FreeLibraryWhenCallbackReturns before registering its export, then
   continue original initialization, graphics and interactive gameplay.
5. Qualify signed iPhone execution, performance, battery and long-session heat;
   complete the minimal-local-storage and product-flow integration.

N4 remains open. GTA complete initialization, graphics/frame, interactive or
extended gameplay, iPhone title deployment and max-settings/120 FPS/long-session
heat targets are unverified. Nothing in this report marks those milestones done.
Final evidence inventory: `Reports/local/jsnow-m6-20261105/thread-services-evidence-v1.json`.

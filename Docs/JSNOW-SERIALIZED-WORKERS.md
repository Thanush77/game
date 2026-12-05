# JSNOW: real guest workers with shared process memory

Subsequent continuation: [isolated DLL-image component](JSNOW-LIBRARY-IMAGE.md).
Current-source thread-service regression and original64m prefix comparison pass;
the source-bound results below retain their original versions. No same-process
DLL loader, thread notifications, guest callback-release API or GTA gameplay
is established by that continuation.

Subsequent continuation: [restricted TLS/FLS worker services](JSNOW-THREAD-SERVICES.md).
Ordinary full-backend sharing still rejects; an explicit bounded service path
now exists. The worker-v6 results below retain their earlier source version.

6 November 2026. The native core now executes an owned Windows x64 function in
separate worker contexts. Three workers update the same mapped data, retain
their own stacks and thread identities across execution slices, and return
without terminating the process. This advances the worker foundation needed
by the pending GTA callback-release service.

This work runs on the Mac's physical CPU. The core and prepared worker program
also compile into an ARM64 iOS static archive. No iPhone build was installed or
launched. Telegram remains the permanent game/engine/save store; the product's
install/connect/upload/preparation/Play/save flow remains the target. Minimizing
necessary local data and migrating the large caches remain unfinished.

## What changed

`PreparedPE.c/.h` now separates shared process ownership from individual execution
contexts. Shared image bytes, dirty-byte tracking and page protections survive
until the last context is released. One acquire/release execution lease covers
the entire process, including step, inspection, worker creation and teardown.
Workers run serially; the change does not qualify simultaneous guest execution.

The internal `jn_prepared_worker_create` API admits up to three workers alongside
the main context. Each gets separate GPR/vector/FP state, a 64 KiB guest stack,
TEB storage, LastError location, static TLS backing, callback frames, cancellation
and execution results. Stack/TEB regions have distinct guest addresses, and other
threads of the same process can access those regions through checked memory.
Another process cannot. Worker IDs come from the existing saturating identity
allocator; they do not wrap or derive from writable guest TEB fields.

The entry uses four integer/pointer argument registers and a real return slot
plus the 32-byte caller home area. This follows the relevant
[Windows x64 calling convention](https://learn.microsoft.com/en-us/cpp/build/x64-calling-convention?view=msvc-170).
It is an internal entry contract, not a new CreateThread or threadpool export.
Normal guarded return sets `worker_returned`, independently of `exited`.
Repeated steps after return cannot execute the body again. Process exit marks
all remaining contexts exited; cancellation remains explicit per context.

The checked `jn_prepared_session_release` rejects active process execution and
unfinished, uncancelled workers. Root-context release does not discard an image
still owned by workers. A dispatcher must retain pointer ownership, use the
checked teardown and establish completion/cancellation before releasing workers.
The legacy void destroy wrapper cannot report BUSY and does not free busy state.
No automatic join, forced guest termination or callback cleanup is implied.

Static TLS is initialized from the current mapped template, with zeroed trailing
storage and a separate TLS vector per thread. Existing Win32/GDI backends and
images with TLS callbacks are rejected for this worker path. These backends
still have single-thread state, and required notifications must not be skipped.
Microsoft's [DLL entry-point contract](https://learn.microsoft.com/en-us/windows/win32/dlls/dynamic-link-library-entry-point-function)
describes thread attach/detach notifications. The current rejection is a boundary,
not an implementation of those notifications.

## Direct execution evidence

`Reports/local/jsnow-m6-20261105/workers-v6/receipt.json` retains sources,
commands, raw outputs and artifact hashes. The fixture is built from original
owned C using the Windows SDK toolchain, prepared by the existing translator,
and executed by the production core under ASan/UBSan and warnings as errors.
Both O1 and O3 host builds qualify these cases:

| Case | Directly observed result |
|---|---|
| Ordinary x64 worker function | Three independent workers increment shared state, retain arguments/locals and return |
| SDK-built static TLS image | Guest code reads its own initialized TLS; root TLS mutations do not bleed into workers; zero tail is preserved |
| SDK-built TLS-callback image | Worker creation rejects before creating or executing a worker |
| Memory and code safety | Shared permissions apply across siblings; NX, changed instruction bytes, unknown targets and cancellation stop explicitly |
| Ownership | Image survives root release; capacity exhaustion preserves existing workers; unfinished release rejects |
| Process execution lease | Four competing operations reject while the actual process lease is held in the owned host fixture |
| Identity ceiling | Final DWORD thread ID is issued once; exhaustion does not wrap or install a partial worker |
| Process exit | All contexts stop with the process exit code; a normal worker return leaves the process alive |

The lease test explicitly holds the real process lease from owned test code and
attempts operations from another host thread. It does not claim two guest CPUs
ran concurrently. Private identity-ceiling injection is confined to the final
owned test and is never applied to game state.

The existing five memory-protection cases and two-session process-fence checks
also pass with the new core. The latter exercises actual host-thread handoff,
preserved registers/flags/LastError and rejected concurrent steps. Its current
Win32 backend remains single-threaded. The source fixture's unscheduled root
contains an explicit unsupported PAUSE stop; that stop is retained, not ignored.

Earlier attempts are preserved: v1 used an export directory outside the current
prepared subset; v2 lacked the required import directory. The owned fixture was
rebuilt with ordinary symbols and a real supported import. v3 qualified the
ordinary worker. v4's added TLS driver used the wrong manifest field name;
v5 corrects it and qualifies all three image variants. v6 additionally checks
unfinished-worker teardown and identity exhaustion. No original game was patched
and no compiler or admission guard was relaxed to admit these fixtures.

## Original startup comparison

`worker-startup-prefix-v1/receipt.json` compares the archived pre-worker core
with the current core using the same sealed v11 prepared GTA image and newly
compiled translation units. Both runs restart at the original entry under
ASan/UBSan, a 64-million native-budget ceiling and a 45-second process deadline.
Neither run restores a checkpoint or skips original instructions.

Both execute 64,000,000 native-budget instructions, zero interpreted, and 25 API
calls; both resume at `0x143509914` at the budget boundary. All recorded JSON
fields match exactly, including the 41 representative register/memory snapshots
and full recorded API arguments/results. No fields were dropped or normalized.
Elapsed runs of about 18.1 and 15.4 seconds are execution receipts, not a controlled
speedup or FPS benchmark. Reused prepared assets and binary hashes were checked;
all generated translation units were recompiled for this comparison.

This is a bounded regression of the original startup prefix. It does not
replay the prior 14,500,575,529-instruction deep trace, exercise a worker in GTA,
or establish Windows-equivalent behavior for every executed instruction.
The last deep source-bound result remains the archived native-observer-v2
GetProcAddress(FreeLibraryWhenCallbackReturns) boundary at `0x141816c2a`,
49 attempts/48 handled. No new export or further original startup is claimed.

## Remaining integration

1. Make the Windows backend's TLS/FLS and other mutable state correctly scoped
   for workers. Implement required DLL/TLS thread notifications and cleanup.
   Existing imported APIs cannot simply be shared unchanged across these workers.
2. Provide process-owned admitted DLL mappings, dependencies, exports, entry/
   attach completion and actual detach/unmap. The current PE subset still rejects
   ordinary export directories; the internal lifetime registry is not a loader.
3. Provide a real threadpool queue, cancellation/join/finalization and typed
   callback instances. Connect actual callback entry/return and actual loader
   operations to PreparedModuleLifetime, then qualify the Win32 adapter.
4. Register FreeLibraryWhenCallbackReturns only when its callable behavior is
   established. The last deep GTA trace requests the name; its body arguments
   have not been observed. Do not add an empty cleanup or a made-up export.
5. Continue original initialization through graphics and real gameplay, followed
   by signed iPhone deployment and FPS/battery/extended-play thermal qualification.

N4 remains open. No complete GTA initialization, graphics frame, interactive or
extended GTA gameplay, iPhone title run or max-settings/120 FPS/long-session heat
qualification is established. Threadpool, dynamic DLL loading and lifetime
integration remain incomplete. ARM64 compilation is not deployment evidence.
Phone/account/game/upload/save data was not changed.

Final evidence inventory:
`Reports/local/jsnow-m6-20261105/worker-evidence-v1.json`.

# GTA startup: a write fence for the serialized guest process

Follow-up: [native-call and stack observation](JSNOW-NATIVE-CALL-OBSERVATION.md)
preserves the original callback-release lookup boundary and adds argument
evidence. The write-fence runtime behavior below is unchanged.

6 November 2026. Native JSNOW compatibility work on the Mac's CPU. Telegram is
storage; the install/connect/upload/preparation/Play/save product flow remains.
This continuation does not demonstrate GTA gameplay or performance on iPhone.

## Actual requirement and bounded implementation

The prior actual original-entry replay, `gta-startup-threadpool-wait-v1`, stopped
at `0x141816c0c`: GetProcAddress(kernel32, "FlushProcessWriteBuffers"). The complete
25-byte name including NUL was captured at `0x141ba9ae8`. These were lookup
arguments. The zero-argument fence function itself had not been invoked by GTA.

Windows specifies [visibility of writes across a process's executing processors](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-flushprocesswritebuffers).
A successful empty function would not establish that behavior for multiple
concurrent writers. The current core has one guest process/thread per session,
one CPU/stack/TEB, private image/stack/thread storage and a serialized backend.
Session stepping and inspection use an acquire/release execution-ownership flag;
a simultaneous second step is rejected. Host threads may hand execution over,
but they do not become concurrent guest workers. The Win32 backend rejects
another guest process's context. GetSystemInfo reports one virtual processor.

For this bounded model, the new handler issues
`atomic_thread_fence(memory_order_seq_cst)` on the active executor and returns
through the existing checked ABI. There is no second executing guest writer to
rendezvous with. The core ownership protocol orders handoffs between host
executors. This is a compiler/CPU memory fence, not a host-wide interprocessor
interrupt implementation. Concurrent guest workers or unsynchronized external
access to guest memory require a wider visibility protocol before qualification.
The implementation must be revisited when the single-thread model changes.

In simple language: the game asks for a stop line that keeps memory work in
order. JSNOW now puts in that stop line for its one game worker. It does not
create extra processors or turn this into a many-worker game engine.

The [C11 draft, section7.17.4](https://www.open-std.org/jtc1/sc22/wg14/www/docs/n1570.pdf)
and [LLVM's atomic instruction guide](https://releases.llvm.org/20.1.0/docs/Atomics.html)
specify the compiler ordering primitives. A fence alone is not a substitute for
cross-thread synchronization or a general Windows process-wide IPI. The scope
argument here depends on the inspected single serialized guest model, not a
claim that an isolated fence solves concurrent Windows memory semantics.

The API preserves the modeled guest registers, flags, memory bytes and LastError.
Preserving volatile/VOID return registers is JSNOW behavior, not a Windows promise
about their values. The API has no pointer arguments and does not dereference
the caller's unused argument registers. It does not flush files/network/GPU work,
publish new native code, flush an instruction cache, alter guest permissions,
accept stale prepared code or change cancellation/budget handling.

Export47 is `0x760012f0`; the owned module now has48 exports, with all previous
addresses unchanged. The replay driver requires a current source/artifact-bound
write-fence qualification before admitting this entry. No core/header/compiler/
preparation/observer/guard ABI, original executable or game asset was changed.

## Independent component evidence

Evidence root: `ROOT/Reports/local/jsnow-m6-20261105/`.

`write-buffer-v1/receipt.json` qualifies the exact production backend:

- Four PE/backend cases, two sessions each. An SDK-built Windows fixture calls
  the dynamically resolved and imported function, preserves checked data and
  LastError, and exits normally:177 native instructions/9 API calls/0 interpreted.
  The same PE on the prior backend stops at the previously missing lookup.
  A second imported-only fixture completes at27 native/4 API/0 interpreted;
  its identical prior-backend case stops on the missing import. Prior rejected
  cases cannot reach their post-call success/output sentinel.
- Two real-core sessions make26 backend calls. They preserve all modeled CPU
  fields, LastError and checked image/stack/actual process-heap data patterns,
  retain non-writable code permissions, and reject unknown/interior entries and
  a foreign process/backend association without mutation.
- Two controlled host-thread handoffs retain the same guest CPU, process/thread
  identities and memory. Four concurrent step/inspection attempts are rejected
  while execution ownership is held. These host test threads do not implement
  guest workers or validate Windows IPI semantics. Condition variables and joins
  coordinate the test; handoff visibility is not an isolated empirical proof of
  the fence or of the C memory model.
- Separately, the exact production backend is compiled at O1 and O3. Each
  retained LLVM IR contains one `fence seq_cst`; the actual Intel assembly has
  one `mfence`, and ARM64 iOS assembly has one `dmb ish`. This rules out compiling
  the new operation to an empty success path at those configurations. It is
  compilation evidence, not an iPhone run or multiprocessor Windows oracle.

ASan/UBSan and warnings as errors are enabled for the component programs.
Primary reference downloads and hashes are retained in `write-buffer-reference-v1`.
The first preflight held compilation until an unrelated Xcode build finished.
The component qualification then passed. A second Runner build later held the
remaining regression suite before FLS compilation. The creator explicitly
approved stopping that build and prioritizing HALLOW. Only verified instances of that same Runner
build received SIGTERM; its remaining compiler children finished, then the
checks resumed. No unrelated source/data was changed. The held command log,
preflight record, verified stop record and separate resume script/logs remain
preserved. A held preflight is not a failing FLS fixture.

Reproduce with a fresh output directory:

```sh
python3 Scripts/check_jsnow_write_buffer.py \
  --decoder Reports/local/jsnow-m6-20261105/gta-startup-stack-v1/decode-pe \
  --prior-run Reports/local/jsnow-m6-20261105/gta-startup-threadpool-wait-v1 \
  --output Reports/local/jsnow-m6-20261105/write-buffer-FRESH
```

## Regression and original replay

Current-source regressions passed: `threadpool-wait-v3`, `threadpool-timer-v5`,
`builtin-module-v8`, `fls-v8`, `critical-ex-v8`, `semaphore-v5`,
`startup-services-v15`, `process-heap-v12`, `pointer-encoding-v10`,
`code-versions-v16`, `entry-homes-v13` and `stack-guarantee-v5`. The48-entry
module/native-entry metadata, independent LLVM PE inspection and ARM64 backend
compilation pass. Core, observer-v7-module, independent stack-prefix reference
and v11 preparation remain unchanged.

The completed replay is `gta-startup-write-buffer-v1/receipt.json`; its independent
assessment is `write-buffer-result-v1/receipt.json`, with all49 attempted calls
in `actual-api-trace.tsv`. Every one of15 handled export lookups matches the
independently parsed qualified module, including the newly returned address
`0x760012f0`. The original executable SHA-256 remains
`e5db0e8a1f8f6d743c09fcf95973197b9b49645dfd95b4ed15d8c7a7ba9de3f7`.

| Observation | Prior wait replay | Current write-fence replay |
|---|---|---|
| Native instruction-budget counter |14,500,575,524|14,500,575,529|
| Interpreted instructions |0|0|
| API attempts / handled services |48 /47|49 /48|
| Post-rewrite counter |16,030|16,035|
| Final PC |`0x141816c0c`|`0x141816c2a`|
| Final missing export |FlushProcessWriteBuffers|FreeLibraryWhenCallbackReturns|
| Reentry elapsed seconds |727.746|655.732|

These counters are the existing budget accounting, not a retired-instruction or
FPS measurement. The five-count increment reaches one additional lookup. The
wall-time difference is uncontrolled and establishes no speedup. All41 baseline
state/API comparisons and the corrected meaningful first-write state match.
The original rewrite-entry counter14,500,559,494, preparation, original assets,
code/page guards and limits are unchanged: normal64million/45seconds,
diagnostic18billion/1500seconds outer deadline and100,000 followup instructions.
Execution begins at the original entry; no guest checkpoint, skipped original
instruction or patched executable is used.

Call48 at`0x141816c0c` passes kernel32`0x76000000`, name`0x141ba9ae8`,
R8=R9=0 to GetProcAddress and receives`0x760012f0`; LastError stays0.
Call49 at`0x141816c2a` passes the same module, name`0x141ba9b08`, R8=R9=0.
The complete31-byte name including NUL is FreeLibraryWhenCallbackReturns.
It stops explicitly with UNSUPPORTED9; RAX remains`0x9a4645715969` and
LastError stays0. This is the lookup's argument set, not the callback-release
function's actual arguments. Neither the new fence body nor any wait/timer
callback body executes in this original-game trace.

Final RSP is`0x7000ff38`, flags`0x206`, and the264-byte stack sample at
`0x7000fef8` is readable. The next name remains readable in the final image
probe. The32-byte watched code at`0x14382abbb` is unchanged. Full registers,
XMM fields, stack bytes and image probes remain in the raw receipt. Four local
neighboring lookup-result/encoded-pointer comparisons and defined XOR flags
are consistent; this is not an independent x64/Windows or whole-CPU oracle.
Changing PCs, counters and readable state alone do not prove complete startup.

## Phone and Telegram library check

The creator clarified that the game lives in Telegram, not in a full PC install.
Read-only device discovery confirms the paired iPhone17ProMax uses a wired USB
transport. HALLOW is already installed: bundle`local.PCGameRuntime`, version16,
build20261102092528. No app reinstall, signing change or launch was performed.

The existing app-container GTA catalog was copied read-only to a private local
evidence directory. `write-buffer-phone-library-v1/summary.json` records199files,
202parts and48,861,697,255declared bytes. Paths and file indexes are unique,
part offsets/sizes cover each file, and cached message references are present.
The private manifest is mode0600 in a0700 directory; account/message references
are not printed. This checks the cached catalog, not current cloud availability
or full game-content integrity: Telegram documents were not re-fetched, and no
full game was downloaded. Uploads, login, saves and app data are preserved.

The Mac replay uses only the previously saved original startup executable for
compatibility diagnosis. It neither requires a full installed PC game nor runs
GTA from the phone's Telegram library. USB/library readiness and game-runtime
readiness remain separate. No phone GTA run or phone performance result occurred.

## Remaining evidence gates

1. The actual next requirement is
   [FreeLibraryWhenCallbackReturns](https://learn.microsoft.com/en-us/windows/win32/api/threadpoolapiset/nf-threadpoolapiset-freelibrarywhencallbackreturns).
   It schedules a DLL release after the current worker callback returns.
   [FreeLibrary](https://learn.microsoft.com/en-us/windows/win32/api/libloaderapi/nf-libloaderapi-freelibrary)
   requires real module reference accounting and unload/detach when appropriate.
   JSNOW currently has no qualified callback-instance/worker lifecycle or dynamic
   DLL release accounting. An empty success handler would discard that work.
   The smallest correct next unit is callback-instance ownership with deferred
   module releases and exact-once callback completion. Test valid completion,
   wrong/stale/foreign instances, module ownership/refcounts, pending callback
   lifetime and actual unload boundaries independently before publishing the
   export. Actual GTA callback/module arguments have not yet been observed.
2. Before qualifying any actual dynamically resolved native-entry body, extend
   the read-only observer's name and relevant argument/output capture. The
   current observer records import names and four register arguments; missing
   native names and fifth/sixth argument slots cannot be silently inferred.
3. Active waits/timers and callback completion need real worker/process ownership,
   separate CPU/stack/TEB/local state, queue/signal/deadline/cancel accounting and
   callback/module lifetimes. A synchronous main-thread helper does not establish
   those semantics. Any concurrent guest writer also changes this fence's scope.
4. Positive emergency-stack reserve/SEH, remaining reached imports/modules/
   instructions/graphics, the known indirect-rejection diagnostic classification
   and a signed iOS-safe title-code delivery path remain separate requirements.

| Milestone | Evidence |
|---|---|
| Partial original startup | Same original prefix; one additional qualified lookup; explicit next missing export |
| Complete game initialization | Unverified |
| GTA graphics initialization / game frame | Unverified |
| Interactive GTA gameplay | Unverified |
| Stable extended gameplay | Unverified |
| iPhone GTA deployment | Unverified |
| Max settings /120FPS /battery /long-session heat | Unverified |

Title Play remains gated until actual title execution qualifies. The component
checks are separate from the read-only phone catalog check above. No app install,
launch, paid resource, game/upload/save cleanup or phone performance measurement
occurred. The user-approved stops of the specific interfering Runner build are
recorded separately; no unrelated source or user data was removed.

The final source/artifact/document inventory is
`owned-startup-write-buffer-evidence-v1.json`. Thirteen previous canonical
documents and the earlier ledger remain preserved. Complete initialization,
graphics, gameplay, extended play and iPhone/FPS/thermal gates remain open.

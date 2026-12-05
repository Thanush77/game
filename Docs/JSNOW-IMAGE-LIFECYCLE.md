# JSNOW: linked-image initialization and thread storage

7 November 2026. Mac-side continuation toward the owned GTA startup requirement.
This work does not use the iPhone. Static TLS and borrowed module lookup have
qualified source-bound results. Trusted detach/unmap integration also qualifies
for the owned prelinked set. No GTA initialization, frame, gameplay or performance
is claimed.

The creator asked to finish useful work before asking for another USB session.
The ordered work is in [the pre-device checklist](JSNOW-PRE-DEVICE-CHECKLIST.md).
The selected product remains native JSNOW and Telegram permanent storage, with
only necessary local state. Account, game, pending upload and save data stay intact.

## Why this is needed

The last deep original startup requests FreeLibraryWhenCallbackReturns. That
operation needs real worker completion and real module lifetime, including DLL
cleanup before freeing memory. The previous shared-process mapper could call
owned DLL entries only when the fixture explicitly did so. It also rejected
primary-image TLS when adding another image; the original GTA primary image has
a 2,194-byte TLS template. Those are concrete integration gaps.

In simple language: loading a library needs an actual welcome call, a private
drawer of values for each thread, and an actual goodbye call before putting the
library away. Returning success without doing those things would hide a bug.

## Implemented loader and storage behavior

`PreparedImageLifecycle.inc`, included by the production PreparedPE core, adds
an opt-in automatic lifecycle for an already supplied, fixed-base linked DLL set.
Dependency order is computed before any entry executes. Initialization runs on
the real calling guest thread. A rejected attach runs actual rollback callbacks
before unmapping; the EXE is never allowed to run after failed initialization.

Worker admission and return schedule DLL/TLS thread notifications using their
own CPU/stack/TEB state. Notifications remain serialized across execution slices.
ExitProcess runs real process-detach calls; it does not invent thread-detach
calls for other terminated or never-started workers. Guest permissions, original
byte guards, checked return sites and explicit unsupported stops remain active.

Static TLS uses a bounded 64 KiB per-thread pool, primary index zero and separate
auxiliary indexes. Immutable descriptor version 2 binds template, size, zero
tail, alignment, index and callback list to the input image. Threads copy the
template into independent aligned blocks, not the parent's changed values.
Guest changes to the TLS directory/index/callback list are explicitly rejected
before stale cached callbacks could run. Template access obeys guest permissions.

The linked-image constructor defers primary TLS callbacks until dependencies
initialize. The existing constructor retains its earlier immediate primary TLS
path. A return-frame mismatch in that legacy path was found: setup reserved the
required 32-byte Win64 home area, but return checks/restoration expected the old
stack top. The checks now match the real frame. A raw primary entry return while
other guest threads remain live stops unsupported; it must not be confused with
a CRT call to ExitProcess and silently kill those threads.

This remains a bounded prelinked set, not general LoadLibrary/FreeLibrary,
runtime image admission, relocation, dependency cycles,
SEH, arbitrary TLS-table mutation or a qualified threadpool implementation.

## Evidence and investigation history

- `Reports/local/jsnow-m6-20261107/lifecycle-v1/receipt.json`: the earlier
  dynamic-TLS implementation qualifies real attach/dependency/rollback and
  worker/process notification execution at O1/O3 with ASan/UBSan and Werror;
  actual core/backend/fixture compilation for ARM64 is separate evidence.
- `static-tls-v1/receipt.json`: retained failed attempt. Dynamic cases passed;
  the first malformed callback-count probe found a real ASan bounds error in
  new metadata validation. Actual table length is now checked before indexing
  the compiler's callback array. Neither the test nor the sanitizer was disabled.
- `static-tls-v2/receipt.json`: 16 O1/O3 sanitizer/Werror runs pass: dynamic and
  static success/rollback, raw last-thread return, rejection with a live worker,
  and both legacy return paths. Aligned independent template/zero-tail blocks,
  real callback counts/order, rejected descriptor/live-table mutations and
  inaccessible templates qualify. Core/backend/actual static fixture ARM64
  archive is compilation evidence only. Sources are sealed before the later
  namespace and unload changes; this receipt is not silently relabeled current.
- `namespace-v1/receipt.json`: real Windows GetModuleHandleW/GetProcAddress
  lookup of the admitted DLL set, actual indirect function call, named/numeric
  exports and data addresses pass at O1/O3 sanitizer/Werror. Case-sensitive
  missing export and missing module errors come only from complete admitted
  auxiliary metadata. Unknown builtin features still stop unsupported. Live
  header/export/string/table mutation, invalid handles/ordinals, forwarders,
  holes and uninitialized lookup remain stops. ARM64 compilation only.
- `lifecycle-namespace-startup-prefix-v1/receipt.json`: archived static-TLS core
  and namespace core each execute 64,000,000 native/0 interpreted instructions,
  25 APIs and all 41 identical recorded states/results, resume `0x143509914`.
  The current raw JSON also equals the prior pre-lifecycle multi-image trace;
  all three observer source files are identical. Bounds remain 64m/45 seconds.
  The original linked-image path was not exercised by GTA, the deep lookup
  boundary was not replayed and no further startup is claimed. These results
  precede the current unload change and retain their exact source identities.

Lifecycle semantics were checked against Microsoft's
[DllMain contract](https://learn.microsoft.com/en-us/windows/win32/dlls/dllmain),
[TLS guidance](https://learn.microsoft.com/en-us/windows/win32/dlls/using-thread-local-storage-in-a-dynamic-link-library)
and [process termination rules](https://learn.microsoft.com/en-us/windows/win32/procthread/terminating-a-process).
TLS callback ordering was also studied in Wine and ReactOS's independent loader
implementations; no code was copied. Owned fixtures and source review are not
an independent execution comparison with Windows or a whole-title oracle.

## Trusted detach/unmap integration

The native owner presents a real last-reference ticket to the core through
checked hooks. A request cannot proceed through a mapped DLL dependency, active
notification, suspended target instruction or target-valued active stack word.
The active-stack scan is conservative and can reject ordinary data that looks
like an address. It is not complete pointer-escape analysis: the trusted owner
still must obey module reference ownership and avoid future use after unload.

Accepted requests schedule real TLS/DllMain process detach with reserved NULL
on the caller's guest thread. The owner acknowledges detach only after return;
then the core frees the mapping/page/guard/binding data and per-thread module TLS
blocks before acknowledging unmap. A failing hook stops without repeating guest
cleanup or reporting release completion. Root IAT addresses may remain dangling;
their later use must stop before entering freed code, not be treated as success.

This is a trusted native interface, not guest FreeLibrary or threadpool dispatch.
The owned fixture connects the production core to PreparedModuleLifetime and
retains actual dependency references. General namespace/reference acquisition,
runtime additions, process-abort registry disposal and typed callback lifecycle
remain integration requirements before advertising the pending Windows export.

`unload-v1/receipt.json` passes dynamic and static-TLS O1/O3 ASan/UBSan/Werror
builds. Each runs normal unload, an actual later dangling-IAT call, and failures
of each acknowledgment. It binds real attached images to the existing lifetime
registry, retains an actual DLL dependency, checks acquired/borrowed references,
rejects stale tickets and pending workers/stack references before detach, and
observes the real mapping still present after detach and absent before unmap
acknowledgment. Static module TLS slots clear on removal; retained modules still
receive the correct later notifications. No DLL is detached a second time during
normal process exit. Actual code/core/backend/lifetime ARM64 compilation is separate.

Failed acknowledgments leave their exact detach/unmap ticket phase outstanding;
stepping again does not re-run guest cleanup. Cancellation frees the actual
process mappings. The owned fault harness then verifies the registry's ordinary
destructor refuses pending state and discards only its private fault fixture.
This is not a production abort-disposal implementation, a fake acknowledgment,
callback exception handling or permission to report a failed release as complete.

## Typed callback return and the actual Windows release entry

A native dispatcher can now create a bounded Windows SDK TP_SIMPLE_CALLBACK
on a real serialized guest worker. Its opaque instance is activated only when
the actual guarded callback entry executes. Callback RET reaches a checked
return gate; it does not prematurely terminate the worker. The dispatcher
completes the lifetime record, runs any required real DLL detach/unmap on that
same worker, and then explicitly finishes the thread. Repeated idle stepping
does not execute more guest instructions. These native owner operations do not
implement guest TrySubmitThreadpoolCallback, environments, cleanup groups or a
general scheduler.

FreeLibraryWhenCallbackReturns now has a real callable backend entry at
0x76001330, ordinal52. It validates the active typed instance and reserves a
real acquired module reference through the owner. A wrong instance, unknown
module, repeated request or unsupported context remains an explicit stop.
The preceding51 export names, ordinals and addresses are unchanged. Borrowed
GetModuleHandle results do not magically become releasable references.

`simple-callback-v1/receipt.json` retains a compile failure caused by a fixture
helper-name collision. v2 fixes that name and qualifies the private adapter.
`callback-export-v1/receipt.json` retains a Python export-reader naming error.
The corrected public proof is `callback-export-v2/receipt.json`: dynamic/static
TLS O1/O3 ASan/UBSan/Werror runs use the normal Win32 backend, both a real SDK
import call and a GetProcAddress-resolved call. An actual wrong-instance guest
call stops without reserving a reference or returning normally. NX/cancellation,
stale/foreign instances, no-release callbacks, actual cleanup order and busy
worker release are checked. LLVM independently reads the emitted kernel PE
and confirms all52 entries and the unchanged earlier51. The actual callback,
core, backend and lifetime code also compile into an ARM64 archive; no signed
app or phone run is claimed.

`callback-startup-prefix-v1/receipt.json` compares the pre-callback core/backend
with the current public backend:64m native/0 interpreted instructions,25APIs,
all41 full recorded states/results identical, resume0x143509914. These remain
64m/45s runs. `callback-code-guards-v1/receipt.json` qualifies ten exact-byte
execution/rejection cases and four malformed-window rejections on current
sources, with the original initial image preserved and legacy memory guards.

## Next real dependencies

The fresh original-code preparation in `gta-callback-code-version-v1` preserves
all2,920 original instruction records, code-window bytes/provenance and initial
binary assets. The bounded current-source investigation is running separately
from the historical optimized driver; the latter's old source-admission rules
are unchanged. It requires current callback, guard and original-prefix receipts,
repeats the original native function cases, and compares complete recorded
64m/first-write states before the existing18b/1500s investigation profile.
It restarts from the original entry, does not restore a guest checkpoint, and
does not patch the original or substitute modeled bytes into live memory.

The completed `gta-callback-startup-v1` run now resolves the real callback-release
entry and reaches GetCurrentProcessorNumber at0x141816c48:14,500,575,534native,
50attempts/49handled,0interpreted. GTA has not invoked the release body. Full64m
and first-write states match exactly; all34 pre-final deep samples match.
`callback-original-transition-v2.json` explains the differing real clock inputs,
pointer-secret outputs and derived cookie/lookup encodings by checked original
arithmetic. Every other first48 API field matches. An initial analysis assumed
the XOR immediately followed each call; the actual code sometimes puts a LEA
first. The corrected analysis checks the full straight-line gap, including its
exact guards/successors, without changing runtime code or omitting differences.

`processor-number-v2` independently qualifies the newly reached processor query
as0 for the existing serialized guest CPU, through SDK imports and named/native
calls on main/three workers, with state preservation and rejected foreign/invalid
calls. Its first fixture incorrectly expected builtin ordinal lookup support;
v1 retains that unsupported stop. v2 keeps the rejection, explicitly probes it,
and uses the supported named/native paths. LLVM confirms newordinal53/RVA0x1340
and all prior52 export names/ordinals/RVAs. ARM64 compilation only. The completed
original replay gta-processor-startup-v2 passes that lookup, returning0x76001340,
and stops at GetLogicalProcessorInformation (0x141816c66):14,500,575,539native,
51attempts/50handled,16,045post-rewrite. This is one resolved export, not an actual
processor-query body invocation. processor-original-transition-v1 preserves and
checks captured clock-derived differences separately. The prior exact guard evidence
is historical for the backend and current for the unchanged guard core/compiler;
the new diagnostic checks the exact three-edit backend delta and re-runs actual
current optimized guards/functions plus full64m/first-write comparisons.

The first processor replay hit its CLOCK_MONOTONIC wall limit during a recorded
clamshell-sleep interruption, before reentry, at6,907,260,928native/25APIs. It
does not pass a new compatibility boundary. The preserved receipt's derived
post-entry count was wrong because targetInstructions was zero; the explicit
partial-run assessment corrects that value to null without rewriting raw
evidence. The driver now classifies this case separately and produces no
post-entry count. Installed clock documentation explains why native wall elapsed
includes sleep while Python's mach_absolute_time elapsed does not. The new v2
retry retains18b/1500s and uses a temporary idle-sleep assertion, not changed
system power settings or permission to keep running through a closed lid.

The next topology query now qualifies in processor-topology-v1: one virtual
core/node/package, three32byte SDK records,96byte size-query/copyout and all
short capacities, checked invalid/read-only/alias/foreign failure paths,
preserved state and prior53 unchanged exports. O1/O3 ASan/UBSan/Werror and
ARM64 compilation pass; no physical cache or speed claim. The actual original
topology replay completed under the same caps:14,500,575,544native/0interpreted,
52attempts/51handled,16,050post-rewrite. The topology lookup returns0x76001350;
next actual lookup is CreateSymbolicLinkW at0x141816c84. No processor body ran.
It reused eight hash-verified unchanged native translation objects; no guest
checkpoint or skipped execution. All34 pre-final deep samples and complete
64m/first-write states agree; topology-original-transition-v1 independently
checks the captured clock-derived differences. See
[the next shared-state requirement](JSNOW-PROCESSOR-QUERIES.md) before adding
another export. A real filesystem/link lifecycle is not yet connected to this
backend; no empty entry or fabricated error was registered to pass lookup.

Inspect the next actual original boundary before implementing more APIs.
General runtime module admission/reference ownership, production cancellation
disposal and guest threadpool scheduling remain incomplete. Continue reached
original initialization/graphics requirements before a meaningful signed
iPhone test; do not use owned callback qualification as title qualification.

Startup, full initialization, graphics, interactive gameplay, sustained gameplay,
iPhone deployment and FPS/battery/long-session heat remain distinct milestones.

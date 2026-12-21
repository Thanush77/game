# Original GTA startup through native JSNOW

**12 December — filename-mode services qualified on owned inputs only.**

Added real process-wide AreFileApisANSI/SetFileApisToANSI/SetFileApisToOEM state,
shared by registered worker services. O1/O3 sanitizer and builtin-module
regressions pass; ARM64 iOS compilation is separate evidence. ASCII-only
filename restrictions remain. No original-game or original-library replay,
phone operation or protection bypass occurred. The prior actual dependency
stop is therefore unchanged as an observation; generic service qualification
does not prove startup passed it. The original EXE recovery experiment remains
parked. [Full scope and receipt](JSNOW-FILE-API-MODE-20261212.md).

**12 December — original dependency code advances under an owned diagnostic root.**

The three unchanged DLLs now map/link together and enter normal initialization
in dependency order. Added guarded observed roots for data-only relocated
images, the reached XGETBV query, two explicit API-set host mappings with real
reference accounting, and the reached checked memory-indirect tail jump.
The reached GetCommandLineW and exact inactive-MPX F2 JAE/JNE/RET encodings
also pass independent checks. The reached localization alias, RDX atomic add,
empty SList header, wide module path and exact mapped-kernel32 load are now
qualified. Original-library observations advance from 173 units / 4 API
attempts to 18,457 / 153. The latter reconciles 150 backend records (149 handled)
plus three built-in GetStdHandle calls, without overflow. The latest stop is
GetProcAddress for AreFileApisANSI at `0x19001ea60`; it is not a completed
initializer or game run.
Source-bound prefix comparisons preserve earlier defined API arguments.

This is Mac execution of original libraries inside a tiny owned process,
not a replay of GTA's main entry. The main GTA stop remains the original
BinkStartAsyncThread call at `0x140dbb7a2`; dependency initialization is still
incomplete. No GTA frame, phone gameplay, 120-FPS/≤10% workload or five-hour
thermal qualification follows. Full investigation, exact receipts, retained
failed harness attempts, API arguments and next requirements:
[dependency startup report](JSNOW-DEPENDENCY-STARTUP-20261212.md).
Earlier dated entries below remain history.

**12 December — parallel audit finds a separate retained original-output route.**

The prepared AOT renderer remains a small triangle/Pong subset, without GTA's
general graphics, input/audio and public threading coverage. Startup fixes do
not by themselves close that gap. A separate preserved HALLOW executable still
contains the checked Blink interpreter, AMD64 Wine loader/session scheduler
and DXMT/native Metal. Its predecessor's November phone run produced original
GTA child intro/loading output; it did not establish a controllable world.
The qualified graphics-continuation successor was installed but never run.
This is a stronger immediate diagnostic candidate, not a newly playable game.
The old native Wine/FEX launch entrypoints are absent; do not confuse that
missing route with the intact checked interpreter route.

The original native identity is absent from the currently installed app list,
and its preserved development profile expired in November. Two official
renewal attempts report No Accounts/no matching profile even after the creator
reports sign-in. A separately signed diagnostic copy under an unused valid
test identity is being prepared; it keeps executable sections/resources and
the current HALLOW app intact, but lacks the old increased-memory entitlement.
Its separate account/container may require normal Telegram sign-in. No session
database/key is migrated. Fresh phone execution, inputs, graphics rejections
and memory behavior remain to be observed. Evidence and exact differences:
`Reports/local/jsnow-native-recovery-20261212/`.

**11 December — actual-gameplay request; no new native execution claimed.**

The creator explicitly stops scenery work. The original PC runtime still stops
at `bink2w64.dll!BinkStartAsyncThread`, caller `0x140dbb7a2`; it has not completed
GTA initialization or produced a game frame. The prepared-world route separately
lacks GTA's actual behavior provider. Neither route currently supplies playable
GTA V. A scene viewer or generic rules program does not close that gap.

Rebuilt the missing Bink generated sources using the restored, hash-checked
decoder and current compiler in a fresh private directory. All 30,362 historical
operation descriptions match, with no additions; the same 135 static unsupported
stops remain. These are preparation counts, not executed instructions or proof
that every static stop is reached. No guest execution budget changed.

Before compilation, the proposed existing single-library probe was found to lack
the actual `launc.dll!launc` and `asiloader.dll!asiloader` dependency mappings and
initialization. The normal linker resolves the complete mapped graph atomically;
the diagnostic resolver does not supply these non-Windows libraries. Do not run
Bink in invented initialized state or skip those dependencies. Historical
three-library preparation does not establish successful initialization. Public
CreateThread, suspend/resume, thread handles and blocking waits also remain
unimplemented; internal worker stacks and CreateSemaphoreA are not substitutes.

Evidence is `Reports/local/jsnow-bink-initializer-20261211/`: preparation receipt,
preflight receipt and the failed diagnostic harness attempt before compilation.
The initial in-memory operation comparison used integer versus serialized string
keys; the corrected serialized comparison shows zero changed/added operations.
The harness also initially treated the aggregate generated-source digest as a
per-file map; it never reached compilation. Per-unit/header hashes now verify.
No new original DLL/GTA execution, gameplay, graphics, phone installation or
120-FPS/low-workload/five-hour result follows from this investigation.

**10 December — bounded auxiliary-image FLS registration.**

The prior auxiliary-library observation reached a non-null FLS cleanup
address in a mapped DLL. The primary-only registration subset now accepts an
address in a mapped auxiliary image only when the address belongs to one of
its original executable sections and its current page remains executable.
It retains that address; it does not execute the callback. The existing
primary exit guard still stops before cleanup with a nonzero FLS value.
For safety, while this guard is installed, unloading any auxiliary image
returns BUSY before detach, even after the slot is freed. Worker/fiber
creation is still excluded from this profile. These are conservative limits,
not general Windows FLS or callback-lifetime semantics.

An owned, attached DLL fixture exercises registration and rejection of data,
unmapped and non-executable addresses, the unload guard, and the nonzero-value
exit stop. Existing unload checks and the new case passed at O1/O3, with and
without static TLS, under ASan/UBSan. Current PE and Win32 sources separately
compile for ARM64 iOS. Receipt:
`Reports/local/jsnow-library-fls-20261210/receipt.json`. The initial test
failed at the missing registration as expected before implementation. This
does not establish that the original DLL or GTA passes its next boundary;
no original game, GTA frame, phone gameplay or performance run occurred.
The broader delivery plan is [here](JSNOW-GTA-EXECUTION-PLAN-20261210.md).
The earlier original-library build's generated `PreparedEntry.c`, decoder and
Blink archive had been removed. The pinned Blink source was restored and a new
decoder rebuilt. The specific library's17 generated units, instruction count
and unsupported stops match the historical preparation exactly, although the
decoder binary hash differs. This is not a general decoder equivalence claim.

The new `Scripts/resume_jsnow_library_observation.py` checks source and generated
hashes before making a fresh diagnostic build. With the explicit primary FLS
profile, the unchanged library's `FlsAlloc` is handled, and execution reaches
`GetCommandLineA` at `0x1800036db`, which stops because this owned diagnostic
does not configure a command line. It records975 native units /64 API attempts,
versus730 /56 at the prior stop. This shows progress in a separate library under
an owned root, not completed loader initialization or original GTA startup.
Reports: `Reports/local/jsnow-library-fls-20261210/decoder-restoration.json`
and `original-observation-v1/receipt.json` in the same folder.

**10 December — source-bound library continuation.** The unchanged auxiliary
DLL was then observed in a separate owned diagnostic root with an explicitly
selected command line, locale, module path and previously checked Mac CPUID
profile. These choices are not GTA or iPhone environment measurements. An
observed-target preparation tool admits original bytes only after checking the
source, parent manifest and observation; it checks that previous prepared
operations remain unchanged, except for a reached uncovered-code placeholder.
For one measured static-capacity boundary the preparation limit was raised
from 8,192 to 10,240; the runtime limit stayed one million units and ten seconds.
Observation v13 reached another unprepared indirect target at `0x180001040`,
with 22,122 native units and 325 API attempts, and reports loader initialization
incomplete. `original-indirect-v10/observed-root-proof.json` and
`original-observation-v13/receipt.json` contain the evidence under
`Reports/local/jsnow-library-fls-20261210/`. A mismatched parent/observation was
rejected before creating output. This is progress in a library diagnostic,
not proof that GTA startup, graphics, gameplay or phone performance advanced.
The next major GTA dependency remains real worker/thread and synchronization
semantics for the observed Bink call; these are not implemented by the probe.

**1 December — exact missing-export lookup correction and fresh DLL boundary.**

The creator requests new ideas, keeping HALLOW and Telegram. The separate video
experiment ends; [the revised delivery plan](JSNOW-FEASIBILITY-AND-DELIVERY-PLAN.md)
evaluates a complete matched compatibility core instead of assuming that the
partial runtime already supplies arbitrary PC-game execution. No app backend
has been replaced by that source review.

New evidence under `Reports/local/jsnow-gta-intake-20261109/`:

| Observation | Native units / API attempts | Boundary in original asiloader.dll, in an owned root |
|---|---:|---|
| `original-asiloader-observation-v3` | 308 / 40 | GetProcAddress("GetFileInformationByHandleExW"), `0x1800095fa` |
| `original-asiloader-observation-v4` | 343 / 42 | InitializeCriticalSectionEx, `0x1800091d8`, with the legacy diagnostic profile |
| `original-asiloader-observation-v5` | 730 / 56 | FlsAlloc(non-NULL callback `0x180008c9c`), `0x180009160`, with the explicit modern lock profile |

The two literal probes `GetFileInformationByHandleExW` and
`SetFileInformationByHandleW` are present in the unchanged DLL. The documented
file-information APIs take handles and use the unsuffixed names. Both canonical
names occur in the independently inspected SDK import library and Wine export
specification; their W aliases do not. JSNOW now returns NULL and
ERROR_PROC_NOT_FOUND for just these two exact probes. The canonical but still
unimplemented functions, wrong spelling/case, other unknown names, ordinals and
invalid pointers remain explicit stops. This is not a successful file operation
or a blanket "optional function missing" policy.

`absent-file-exports-qualified-v1/receipt.json` retains an SDK-built Windows
fixture, actual O1/O3 ASan/UBSan execution, unchanged-register/flag checks, seven
unsupported-name controls, invalid-handle/name/LastError-memory rejections and
separate ARM64 compilation. Microsoft Windows itself was not executed as an
independent oracle. Actual original v4 resolves both probes to NULL, following
the original program's own path without a file/code patch or relaxed guard.
References: Microsoft's [file-information API](https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-getfileinformationbyhandleex),
[set-file-information API](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-setfileinformationbyhandle)
and [GetProcAddress failure contract](https://learn.microsoft.com/en-us/windows/win32/api/libloaderapi/nf-libloaderapi-getprocaddress).

V4's lock call requests spin 4000 and flags 0. The original-DLL diagnostic had
not selected the already implemented modern lock profile used by the current
GTA harness. A new explicit `--modern-critical-profile` option selects that
existing behavior only for the diagnostic; default behavior is unchanged.
V5 records this choice and passes the reached lock calls. It stops at a genuine
remaining restriction: the auxiliary DLL supplies its own non-NULL FLS cleanup
callback. Current primary-only callback registration is restricted to the root
image, and cleanup/multithread teardown are not implemented. Correct DLL callback
ownership, unload protection and teardown ordering are required; do not simply
drop the callback or return an allocated index as if cleanup were supported.
No further FLS implementation is claimed in this observation.

The fresh connected-phone read is in
`Reports/local/hallow-gameplay-restart-20261201/phone-intake-v1/`: HALLOW version
17.0/build20261128063639 is installed; its local Telegram manifest declares
199 files/202 parts/48,861,697,255 bytes. These are logical catalog sizes, not
allocated-phone-space measurements or a new cloud-integrity check. The newly
copied phone-local asiloader.dll matches the observed input, 145,936 bytes.
No account/session secret is needed or copied. No app install or game launch,
new live Telegram request, original game/DLL patch or save change occurred.

These are original **library initialization observations in an owned process**,
not a new original GTA entry run or passed BinkStartAsyncThread call. Every row
still has incomplete loader initialization and no game frame. Limits remain
one million native units/ten seconds for this diagnostic. GTA startup, complete
initialization, graphics, interactive gameplay, extended play, phone deployment
and performance/thermal qualification remain distinct open gates.

**1 December — sized worker stacks for the reached Bink thread requirement.**

The original Bink wrapper requests96KiB of initial stack and CREATE_SUSPENDED;
the original EXE declares a1MiB default reserve. The internal worker foundation
now has an explicit reserve/commit profile, admitting page-aligned4KiB..1MiB
reservations and positive committed bytes no larger than the reserve. A1MiB
reserve/96KiB top commit is qualified through actual prepared owned Windows
code. Reserved pages reject reads/writes and mixed committed/reserved protection
changes reject atomically. TEB StackBase/StackLimit describe the actual profile.

The opt-in stacks occupy disjoint slots with inaccessible gaps. Compiler image
admission, worker-service ranges and backend routes reject this reserved
namespace. Existing root/legacy worker addresses and64KiB defaults are retained.
The core now uses each context's actual stack extent for memory queries,
permissions, callbacks, returns and live-stack references during DLL unload.
The reservation is host-backed memory plus guest page state, not invented RAM,
processing power or a phone utilization result.

An owned Windows function really subtracts80KiB from RSP, writes/reads its guest
stack, restores RSP and returns normally on the adequate new profile. The same
access stops on an isolated64KiB profile. The first negative control used the
historical adjacent legacy stacks and unexpectedly did not stop: that address
falls inside the parent's stack. The initial failed assertion is retained in
v1. The opt-in layout adds gaps; the legacy layout is not retroactively claimed
to implement Windows guard pages. Arbitrary cross-thread memory accesses remain
process-owned memory, not a per-thread security boundary.

Current evidence under `Reports/local/jsnow-gta-intake-20261109/`:

- `bink-worker-stack-qualified-v2/receipt.json`, SHA-256
  `38697a74d9f19275bff47003abc72fbb1c9a5d26e5cd762784689c5ed9ee0c3b`:
  real prepared large-stack code, reserve/commit boundaries, size rejection,
  cross-process isolation, legacy coexistence, permissions, lifetime, stale-code
  and execution-lease controls at O1/O3 with ASan/UBSan. Three owned image
  placements reject the reserved namespace. Memory, write-buffer and backend
  routing regressions pass. Separate ARM64 compilation passes.
- `bink-sized-stack-services-v1/receipt.json`, SHA-256
  `0860b61a092c3ee14d83507038933ca1919985c2b973cd93b273943d70716da6`:
  an actual sized worker calls the restricted thread/TLS/FLS services alongside
  legacy siblings, including thread teardown, invalid ranges and rejected
  services; O1/O3 ASan/UBSan and ARM64 compilation pass.
- `bink-sized-stack-unload-v1/receipt.json`, SHA-256
  `164f1eb0a6b0679e9c2b5a89881f347b09bfc5aa8604d504f111dff655f9e7ce`:
  real owned DLL/TLS notifications, return, detach/unmap and lifetime controls
  pass at O1/O3 with dynamic/static TLS variants. An explicitly arranged owned
  suspended-worker state retains a DLL return reference80KiB below the stack
  top; unload rejects it before detach. This arranged inspection is not original
  game execution. ARM64 compilation passes.

Aggregate: `middleware-bink-sized-stack-evidence-v1.json`. Prior original-game
and original-Bink receipts remain bound to their historical compiled sources;
this change does not claim a new original-library/game run. No instruction
ceiling or original file is changed. Public CreateThread, thread handles/access,
suspend/resume counts, scheduler/blocking waits, guard exceptions/automatic stack
growth and required semaphore/timer contracts still need correct implementation.
In particular, the actual static semaphore import is CreateSemaphoreA; the
existing CreateSemaphoreExW service is not an interchangeable signature.

The creator's new AI permission is recorded in
[the month review and preparation-time AI experiment](JSNOW-FEASIBILITY-AND-DELIVERY-PLAN.md).
It is a proposal to search for correct, cheaper original work, not a trained
model that simulates all AAA games. All AI/JSNOW phone work must count toward
the requested budget. The original GTA stop remains BinkStartAsyncThread;
complete initialization, a GTA frame, gameplay, phone deployment,120FPS,
below10% CPU and six-hour heat qualification are still unestablished.

**1 December — original Bink atomic requirement, environment query and DLL compiler fix.**

The original normal worker-creation path now has a native translation for
`LOCK XADD dword [RIP+disp32],EBX` at RVA `0x4d3b4`. It performs a sequentially
consistent atomic add, returns the old dword with the upper32 bits of RBX cleared,
and updates arithmetic flags. Only the canonical dword/EBX/RIP form is added.
Read/write permissions, object bounds, aligned private memory and identical
read/write views are required before mutation; other forms and external memory
remain explicit stops. The older `[RCX],EAX` lowering is unchanged.

Independent Intel execution supplies 512 boundary/pseudorandom vectors. Each
O1/O3 ASan/UBSan run matches 2,048 CPU/memory cases, rejects 11 memory cases,
and passes a real owned Windows executable through the guarded runtime.
Read-only/no-access operands, stale instruction bytes and removed execute
permissions stop before modification. Twenty-two encoding/metadata controls
reject. ARM64 compilation passes, without phone execution. Receipt:
`bink-rip-xadd-qualified-v1/receipt.json`, SHA-256
`516226920155cd5b1e75e03aab55d2f12a5180e3e7230cdc270efaf3a04e8b44`.

`GetEnvironmentVariableA`, statically called at RVA `0x4d305`, now queries the
explicit guest environment under the configured ANSI1252 profile. It supports
bounded ASCII names/nonempty values, case-insensitive lookup, DWORD buffer
sizes, required-size results, NUL termination, aliased input/output, and missing
variable error203. Successful/sizing queries preserve LastError. Unknown
environment/encoding, empty/non-ASCII values and invalid accessed pointers stop
explicitly; the Mac environment is never substituted. The actual source name
is `RAD_NO_SET_THREAD_NAMES`; this implementation does **not** set it for GTA.
The return rules follow Microsoft's
[GetEnvironmentVariableA contract](https://learn.microsoft.com/en-us/windows/win32/api/processenv/nf-processenv-getenvironmentvariablea).

`bink-environment-query-qualified-v2/receipt.json` (SHA-256
`2d45bb34a49a5c87cb7e682cb075b33a83595dbfceb1d2e03bb9621fe6d67f40`)
passes an owned SDK executable and 12 direct result/15 rejection cases at
O1/O3 with ASan/UBSan. The prior UTF-16 snapshot module also passes five SDK,
22 configuration and 16 direct cases per build. Its empty/Unicode environment
storage support is retained; the new narrow query does not pretend to support
those values. ARM64 core/backend/prepared compilation passes. These are runtime
fixtures on Mac, not an independent Windows game oracle.

Combining the instruction with the original DLL exposed missing generated
declarations for the auxiliary image base/size. The compiler now declares its
own immutable image bounds in each namespaced translation unit. Current owned
DLL tests actually execute RIP-relative atomic updates in both loaded libraries
at O1/O3 and compile for ARM64. The earlier failed test queried an export after
process exit; its observation was moved before exit, with post-exit data read
separately. Runtime exit/lookup checks were retained. Evidence:
`selected-export-roots-qualified-v4/receipt.json`, SHA-256
`2679a4e5e83de0df9d6845c6770a2f4b95099a748b81bc7d5560dd3bcb78ab9e`.

Fresh original preparation/compilation is in
`middleware-bink-reached-export-v6/receipt.json`, SHA-256
`ad768b374b76e8697d92bc4d79dc7e7ca7ddbf9a8573a8df3ed7c2d28305a53c`.
Exactly one previously prepared operation changes from unsupported to the
qualified atomic lowering; every other previous operation is identical. It
adds 103 instructions, including the source's `timeBeginPeriod` and `ResumeThread`
calls. The graph totals 30,362 instructions and 135 static unsupported stops.
All 61 units compile for Mac and ARM64 at O0; this remains compilation only.
The atomic proof's original non-namespaced owned executable emits byte-identical
C with the current compiler. Updated Win32 and namespace-test sources are
separately qualified; historical receipts retain their actual source versions.
The failed v5 original compilation and v3 namespace diagnostic are preserved.

The next normal-thread contract is larger than mapping a function name:
the original wrapper passes `CREATE_SUSPENDED`, an actual worker entry and
`0x18000` (96KiB) as its stack-size argument. The present internal worker model
has 64KiB stacks and is explicitly not public CreateThread. The original EXE's
PE header requests a 1MiB stack reserve/4KiB default commit. Correct thread
allocation, suspend/resume counts, handles/access/lifetime, DLL/TLS notification
ordering, scheduling and real semaphore waits must precede reporting a successful
public thread creation. Preserve explicit unsupported behavior meanwhile.
`timeBeginPeriod` also needs its actual platform/timer contract; do not replace
it with an unconditional successful return. Actual dependency initialization
and other reached imports still require original observations.

The original files and all guest execution limits remain unchanged. No new GTA
or original-DLL execution, complete initialization, frame, gameplay, phone run,
FPS/CPU or sustained-heat result occurred. This is justified compatibility
implementation and wider checked code coverage. All five delivery areas and
the six-hour phone qualification remain open; the last actual GTA stop is still
the external Bink call, not the newly prepared static suffix.

**1 December — the reached original Bink export is prepared and compiled.**

The exact current Telegram Bink file now has a checked preparation route for
`BinkStartAsyncThread` (RVA `0x22890`) alongside its entry/TLS graph. The new
`selected_export_roots` option accepts exact original code-export names only,
under the explicit namespaced partial-DLL profile. Missing, data and forwarded
exports reject. No code windows, substituted bytes, extra runtime permissions,
unknown-instruction fallbacks or unselected export admission are introduced.
Default metadata/entry-only preparation retains its previous behavior.

Owned Windows DLLs initialize and call their selected exports at O1/O3 with
ASan/UBSan; unselected code rejects by both name and ordinal. A selected INT3
remains an explicit unsupported stop. Thirty-six malformed/out-of-profile
requests reject, and independent ARM64 compilation passes. Evidence:
`selected-export-roots-qualified-v1/receipt.json`, SHA-256
`c495ccf731c216f6a4079aeb113663c4cf0399548df9ed0cc1c7a7cd5608097e`.

The original Bink graph retains all 5,107 previous instruction descriptions and
adds 25,152, totaling 30,259 with **134 explicit static stops** (120 added).
Its 61 translation units compile separately for Mac and ARM64 iOS. This is
O0 **compilation only**, not original DLL execution, initialization, linking,
Windows-equivalence validation or an optimized deployment. It contains 49 added
static imported-call sites, not 49 observed calls. The normal worker-creation
branch includes these concrete requirements:

- Semaphore creation at RVA `0x230ae` and real handle lifetime/wait behavior.
- Environment lookup at `0x4d305`, then `CreateThread` at `0x4d359` with the
  source's `CREATE_SUSPENDED` flag and its original worker wrapper.
- Thread identity/access/priority behavior through `OpenThread` and
  `SetThreadPriority`, not invented handles or success-only responses.
- The exact `LOCK XADD [RIP+disp32],EBX` at `0x4d3b4`, currently an explicit
  stop. Instructions following it, including the source's ResumeThread call,
  are not admitted by this path. Windows requires a suspended thread to remain
  stopped until resumed, and distinguishes its suspend count from its handle;
  see [CreateThread](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-createthread)
  and [ResumeThread](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-resumethread).

These are static requirements, not proof that this initialized library would
take every listed branch. Existing internal serialized workers explicitly do
not implement the public CreateThread/handle/suspension contract. Auxiliary
import resolution and original dependency initialization remain prerequisites
to an honest dynamic observation. Do not run the export against invented DLL
state or return a successful thread result without a real worker lifecycle.

`middleware-bink-reached-export-v4/receipt.json`, SHA-256
`04a28490eba4fb18f56ddc3eea5dcc87f5eab23d80a80972d84df681e4d5ebd8`,
binds both archives, all current sources, the prior entry graph, unchanged
Telegram input and the actual GTA caller. The 8,192/16,384 offline discovery
rejections are retained in v1/v2; they justify 32,768 static discovery under the
existing hard bound. **Guest execution limits are unchanged.** The v3 O1 build
was deliberately stopped after 11 units to avoid optimizing an unlinked library;
its interruption receipt remains. The v4 compile-only check does not replace
the owned O1/O3 semantic tests. Every current source/artifact binding matches.

This closes the missing-export preparation/compilation step. It does not pass
the original game call: GTA's last actual execution boundary remains
`BinkStartAsyncThread` at `0x140dbb7a2`. No original game/DLL file was changed,
no new GTA execution or phone operation occurred, and no GTA frame, interactive
play, 120 FPS, below10% phone CPU or six-hour thermal qualification is claimed.
The four ranked requirements below remain applicable, with export compilation
now supplied rather than merely entry-only generated source.

**30 November — required DLL metadata and checked offline placement advance.**

All ten Invention PDF pages and the five-area delivery checklist were rechecked.
The path remains one-time Mac preparation, private Telegram storage and signed
native JSNOW in HALLOW. The PDF's 40 rendered plus 80 generated frames is a
proposed 120-presented-FPS design, not measured GTA cadence. Every phone compute
cost counts. The first original Mac scene still precedes playable publication.

Three concrete preparation/loader requirements are now implemented separately:

- Version 2 x64 unwind **structural metadata** is retained under an explicit
  small-DLL/partial profile. No unwind-opcode or exception execution is supplied.
- The requested loaded filename can differ from the original export-directory
  name. `asiloader.dll` can retain its original internal `export.dll` name and
  bytes while using the requested name for module lookup. Microsoft's
  [LoadLibrary contract](https://learn.microsoft.com/en-us/windows/win32/api/libloaderapi/nf-libloaderapi-loadlibraryw)
  distinguishes these names. Unicode case-folding exceptions are rejected to
  match the runtime's ASCII namespace; no file is renamed internally or patched.
- launc's three newer XFG pointer-cell fields are preserved with their original
  fallback code targets. Its XFG-enabled flag is unset. The separate opt-in
  still rejects XFG-enabled/unsupported guard modes and metadata aliases; it
  supplies no host hook, successful guard stub or XFG security implementation.
  The field layout follows the [Windows SDK structure](https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-image_load_config_directory64).

The same-preferred-base collision has a new bounded offline route. Descriptor 3
and a separate map API preserve the v1/v2 ABI/defaults. Only complete registered
DIR64 cells in readable, nonexecuting data may change in a separate prepared
image; raw files and preferred-base headers remain unchanged. Initial scope is
small DLLs without TLS or delay imports. The runtime reconstructs the preferred
image from the original file, checks every original relocation and before/after
value, excludes loader metadata including IAT terminators/xdata/export strings,
and compares the entire prepared image before publishing any mapping. Unsupported
placement or corrupted data rejects atomically. Code/execute/budget guards stay
intact. Bink remains at its preferred base; this subset does not relocate Bink.

Owned evidence under `Reports/local/jsnow-gta-intake-20261109/`:

| Evidence | Result and limit |
|---|---|
| `v2-unwind-metadata-qualified-v3` | 23 checks / 48 rejected controls; structural metadata only |
| `xfg-fallback-metadata-qualified-v1` | 23 checks / 101 rejected controls; original fallback data only |
| `data-relocations-qualified-v1` | 25 checks / 86 rejected controls; independent byte-level relocation oracle |
| `relocated-image-namespace-qualified-v2` | Real owned same-preferred-base DLL initialization, positive/negative placement, pointer calls, module/export lookup, corruption/allocation-failure atomicity and stale-byte rejection at O1/O3 with ASan/UBSan; ARM64 compilation |

The first relocated namespace run, v1, failed because its owned root still
expected the old leaf address. That failed receipt is preserved. The fixture
now explicitly receives its expected assigned address; no original game or
runtime error path was patched to make it pass. The v2 receipt SHA-256 is
`421ac803fe90d1d0e69bab3e2e47d04d4aa2c842c6e5439324b07dfd24d8c232`.

`middleware-placement-inspection-v1/receipt.json` parses all three exact recovered
DLLs and binds Bink to the successful current Telegram intake. SHA-256:
`d474e405bab6b51cacc3ea3e0ce64c03e90284993a7945632cd3b71065424091`.
launc has two V2 records and 2,429 data relocation cells; asiloader has 977.
Their checked offline views use `0x190000000` and `0x1a0000000`, respectively,
while Bink stays at `0x180000000`. VA-bearing metadata is reparsed from each
same relocated view; original import/export RVAs and files remain unchanged.
These views are not original-DLL initialization, source authenticity, a full
game package or a GTA scene. Earlier metadata-only rejections below are history.

Actual offline entry/TLS preparation now produces these bounded native-C graphs:

| Original DLL | Instructions | Explicit static stops | Prepared placement |
|---|---:|---:|---|
| Bink | 5,107 | 14 | Preferred base, descriptor 2 |
| asiloader | 7,945 | 19 | `0x1a0000000`, descriptor 3 |
| launc | 14,382 | 76 | `0x190000000`, descriptor 3 |

`middleware-entries-partial-v1/receipt.json`, SHA-256
`79fe0a9d388e24c20a805b45a5f1fefcab5534f62141f83d93538a8f0b8c16ad`,
retains the initial launc static-cap rejection at 8,192. Only that DLL's **offline
static discovery** cap was then set to 16,384 (within the existing 65,536 hard
maximum), with the exact prior rejection/input/decoder binding recorded in
`middleware-launc-entry-partial-v2/receipt.json`, SHA-256
`968bb4690fd00c48bf686a8c135859900237de31c99b5a5d5a273486e05072cc`.
No game instruction ceiling, process deadline, code window or guest permission
changed. These are generated sources, not compiled/linked original libraries.
BinkStartAsyncThread remains outside the entry-only graph. Static stops include
fail-fast/trap paths and instructions that might never execute; their count is
not a count of observed startup failures. Original fallback/security instructions
must retain their effects or explicit stops, never become successful no-ops.

The current legacy fixed-base/name path also passes O1/O3 and ARM64 compilation
after the shared runtime change (`loaded-module-identity-qualified-v3`, SHA-256
`5c4370ef40d91b55ccdda2ad91834ff7d3bb7574f9298d782b494b7be5dd4839`).

`middleware-service-gap-audit-v1/receipt.json`, SHA-256
`46cd2f6a98e08d4c4b350ef3bae7ccbf710b875e4ad9d8383b5200b5fcfb8881`,
lists 98/71/39 import **slots** unresolved by the current eager image-link
resolver in Bink/launc/asiloader. This source audit distinguishes already named
kernel entries and the two supplied original code exports. It is not a dynamic
call trace, a count of distinct APIs, or proof of those APIs' Windows semantics.
Some backend services exist under another dispatch path but are not exposed by
this resolver. Do not fabricate bindings/returns, drop required libraries or
implement every listed symbol speculatively to obtain a successful link.

Current ranked blockers:

1. Qualify original auxiliary entry/export coverage and an honest import
   resolution/dispatch path. Existing sources must not execute past unknown
   instructions, unknown imports, stale bytes or unmodeled security behavior.
   Use original entry observations to select actual next requirements; the
   static work list alone does not establish which branch Windows takes.
2. Link and initialize the actual supplied libraries in dependency order, then
   prepare and invoke the actual reached Bink export with an established contract.
3. Re-run original GTA with the retained execution bounds and phase-aware API/
   memory/register comparisons; then complete initialization and the first scene.
4. Finish native Telegram file operations, graphics/audio/control interfaces,
   qualified playable package/Play/save delivery and direct phone measurements.

The original game execution boundary remains `BinkStartAsyncThread` at
`0x140dbb7a2`; it has not been rerun merely to repeat startup counters. Actual
required DLL entry/export bodies, imports and initialization still need
qualification. No GTA frame, interactive game, phone GTA, 120 FPS, <=10% phone
workload or five-hour thermal result is added by this loader work.

**30 November — developer trust resolved; current Telegram Bink identity verified.**

After the creator completes on-phone developer trust/verification, the same
signed HALLOW build launches and finishes the read-only middleware intake.
`middleware-live-v3/receipt.json` (SHA-256
`f3d651c95bfdad56762723225b26f24aeb24d67c1ba76dc6ee268f81b12f13fd`)
recovers the current account's 453,136-byte bink2w64.dll, SHA-256
`328e09236da2d97c93841962258380953c0090f3caa642005af191bdcb123b68`.
All 202 metadata parts resolve without injected replies or sendMessage. The
current DLL matches the previously inspected and entry-only prepared input;
`current-telegram-middleware-binding-v1/receipt.json` seals the reuse (SHA-256
`df5463c009f1efdd96df952aaa90f675cdcfb75016edf8fa23b25c7b12a4848a`).
This comparison needs no original startup replay. It does not recheck today's
cloud executable, establish publisher authenticity or qualify Bink initialization.

HALLOW is restored to normal launch without recovery arguments and its running
process is verified in `developer-trust-resolved-v1/receipt.json` (SHA-256
`2ba0387af4a57d241cb52a17ac474be53028480f08af599623a565377b2f8361`).
The app and game/account data were not deleted. No new build or protection bypass
was required. Earlier launch failures below are history. The next engine work
remains dependency metadata/loaded identity, qualified placement/relocations and
original library initialization. The game boundary and all gameplay/phone targets
are unchanged; fresh input recovery is not GTA execution.

**30 November — renewed signing and current phone middleware intake.**

The creator completed Xcode sign-in and connected the unlocked iPhone. Official
profile renewal succeeds in `middleware-signed-v2/receipt.json` (SHA-256
`6fbb3f6efac2a180c78b6f3a5bac629f6d0c331ae904dda7e7fab776a0cc3412`),
valid until 7 December at 05:15:25 UTC. HALLOW installs under its existing
`local.PCGameRuntime` identity. Both fresh live-intake attempts stop at iOS launch
security denial before any Telegram request. Local strict codesign verification,
profile/device/entitlement checks pass and Developer Mode is enabled; the exact
cause of the phone's refusal is not proven. Creator-side developer-app
trust/verification is pending, not an engine or signature bypass.
`middleware-launch-diagnosis-v1/receipt.json` seals these checks (SHA-256
`5c6a26f71264e13b67bf6997db14fe309828c4b7654c96c29982d1551db0c553`).
The earlier failed live-v1 receipt incorrectly reports `phoneUsed=false` because
that flag was assigned after launch. It remains unchanged as history; the host
script now records successful device access and installation before launch,
and the real live-v2 failure correctly records both.

The paired official device connection can still copy selected existing app
files without launching HALLOW. `middleware-phone-local-v1/receipt.json`
(SHA-256 `c772179eb6acd332e07ac587b5f07d8ad2e6ef8e048201fb9133104a379811af`)
binds the current local GTA5.exe to the unchanged observed caller
`e5db0e8a1f8f6d743c09fcf95973197b9b49645dfd95b4ed15d8c7a7ba9de3f7`.
The same folder's bink2w64.dll is 453,136 bytes, SHA-256
`328e09236da2d97c93841962258380953c0090f3caa642005af191bdcb123b68`,
matching the historical local DLL. This establishes current **phone-local**
input identity, not fresh Telegram content identity, publisher authenticity,
whole-install completeness or legitimate provenance of every supplied library.
No game or DLL code was executed and no source game bytes were modified.

`middleware-current-inspection-v1/receipt.json` verifies that the actual Bink
exports all 23 names requested by this caller, including BinkStartAsyncThread
at RVA `0x22890`. Its static dependencies include launc.dll and asiloader.dll;
their exact current phone bytes and PE metadata are retained in
`middleware-dependencies-phone-v1`. They must not be silently removed or skipped.
The existing offline parser rejects directory 13: one RVA-based delay descriptor
for mss64.dll with 19 named imports. The delay IAT holds original thunk pointers;
the module-handle cell lies in mapped virtual zero-fill. All seven static IATs
are in writable, non-executable sections, so no executable-IAT exception is
justified. Miles is absent from both the current local listing and legacy
catalog; a delay-loaded dependency is not an eager startup requirement merely
because its name appears. Preserve the original helper behavior and explicit
unsupported stops. Microsoft's [PE format](https://learn.microsoft.com/en-us/windows/win32/debug/pe-format#delay-load-import-tables-image-only)
describes these tables; it does not validate this title's execution.

The implemented change adds separate, strict, opt-in metadata profiles for delay
imports and chained x64 unwind records. Defaults still reject these bounded-DLL
extensions. Preparation requires explicit partial mode, backend imports and export
metadata; the small image/function limits, runtime, page/byte guards and ordinary
import bindings remain unchanged. Delay IATs and helper pointers stay original;
there is no eager Miles binding or exception dispatcher. The new chained profile
also enforces depth 32 when a previously visited suffix is reused. Existing large-
image behavior remains unchanged. This is structural preservation, not validation
of every unwind operation or Windows exception semantics. Microsoft's
[x64 unwind documentation](https://learn.microsoft.com/en-us/cpp/build/exception-handling-x64)
describes chained records; no exception execution is claimed here.

`delay-import-metadata-qualified-v3/receipt.json` passes 43 owned checks and 129
rejected controls, including full mapped-image equality, virtual zero-fill,
opaque bound pointers, RX metadata exclusion, aliases, exact function/descriptor/
symbol/depth bounds and a cached-suffix depth control. SHA-256:
`1e8f45457af0752d7be6b9b272dc63bbba82522d46ca46875fc4c1eda0151e82`.
`delay-import-preparation-qualified-v2/receipt.json` uses the real decoder and
compiles two owned fixtures for ARM64 (SHA-256
`0f6a6e14cdda3dde045f0270b718f3d70a076d02c8cedeb22fa8eb74aba715cd`).
The RET fixture prepares; the delayed-IAT tail remains a guarded UNSUPPORTED stop,
not an eager service call. No generated fixture code ran. Its earlier v1 compile
failed on an unused optional separate_view helper in a minimal program; the
emitter now marks it unused like adjacent helpers, without suppressing warnings.
All earlier receipts and the initially failed real-DLL parser attempt remain.

`middleware-delay-inspection-v3/receipt.json` now parses the actual phone Bink
metadata: 142 static imports, 809 runtime-function entries, 598 structurally visited
unwind records/326 chained records, 19 delayed names and 25 protected data ranges.
SHA-256 `452d9ff9076280c462819c36921d099677f6da76fc359ba923e007ea8ec21110`.
The supplied launc.dll still stops on two version 2 unwind records; they must not
be treated as version 1 or discarded. Current primary LLVM code documents a
[version 2 epilog format](https://www.llvm.org/doxygen/MCWin64EH_8cpp_source.html),
so this rejection alone does not prove a malformed DLL. Its exact records need a
separate understood metadata profile. asiloader.dll parses with a **code** export,
not a data export, at RVA 0x25050; the internal export-directory name is export.dll.
That string must not be assumed to be its requested loaded identity asiloader.dll.

`middleware-bink-entry-partial-v1/receipt.json` then prepares 5,107 instructions
from the actual Bink entry/TLS graph under the existing 8,192 static limit,
retaining 14 explicit static unsupported stops. SHA-256:
`592b45e92492c1ede223756582c2d5cd550202d5db2f52b7a5eacb4672160aa4`.
This is generated C only, not compiled/linked original-library execution.
BinkStartAsyncThread's export is not included in this entry-only graph. Prefetch,
locked operations, MOVNTI, DIV and RET-immediate forms occur among the static
stops; none is claimed to have executed or to be the next dynamic instruction.
No original GTA startup rerun or execution-ceiling increase was used.

Earlier same-day ranked requirements (superseded by the current section above):

1. **Resolved later on 30 November:** creator trust/verification, normal HALLOW
   launch and current account-backed Bink intake. See the current receipt above.
2. Establish complete supplied-library metadata/identity and initialization
   requirements, including launc's version 2 records and asiloader's requested name.
3. Qualify auxiliary image placement/relocations. All three supplied DLLs prefer
   0x180000000; the current fixed-base mapper correctly rejects overlapping images.
   Do not patch files, drop dependencies or relax that check to make linking pass.
4. Prepare/qualify actual required entry/export bodies and Windows services, then
   link and initialize dependencies in the correct order. The partial static
   stops are a work list, not evidence of reached execution or all missing work.
5. Only after these prerequisites, rerun the original entry with unchanged limits
   and phase-aware comparisons. Then continue original initialization/graphics,
   real scene, private package delivery, phone gameplay and final measurements.

These are dependencies of original auxiliary-image initialization. They do not
complete Bink loading, pass the reached game call, or produce a GTA frame.
The original startup boundary remains the 28 November Bink call below. All
initialization, graphics, gameplay, iPhone GTA, 120 FPS, <=10% whole-phone work
and five-hour thermal milestones remain unverified. The PDF's Mac first-scene
gate still precedes a playable private package upload.

**Previous entry, 28 November, 06:37 UTC — original startup reaches the Bink library.**

The completed `gta-vtable-object-startup-v1/receipt.json` advances 275,154
native-budget units and 844 dispatch attempts beyond the scalar-object run:
14,505,003,984 units / 37,566 attempts / 37,562 handled records. Original-entry
execution plus final reads took 737.4128704880131 seconds. All 36,719 prior
handled records compare; 37 shared snapshots have the same four exact own-run
QPC explanations. One paired read range charges 8,192 bytes and closes unchanged
without resuming execution. Receipt SHA-256:
`fa1d441d0c5779800bac8ee7feb8e10d4302090306ed9e05615f01495addd601`.

The eight-instruction object routine is passed. The next stop is a genuinely
unimplemented import, `bink2w64.dll!BinkStartAsyncThread`, at `0x140dbb7a2`.
The six original call bytes are `ff157c95b100`; actual RCX=1 / RDX=0. The final
failed dispatch is separate from the 843 new handled API records. Those records
use existing lock/pointer/heap-size contracts and include four fresh critical
sections. Their independent audit now passes in
`vtable-object-api-tail-audited-v1.json` (SHA-256
`90956e53f44fe18dea4b206e6a4a16d512fe3e2525aed8f590ef9f5985f41d7b`),
with 59 tail, 5 retained-history, 4 boundary and 17 context corruptions rejected.
Bink's signature
and return behavior have not been established, and no successful result is faked.

The ordinary prepared auxiliary-image mechanism exists but this consumer has no
Bink image installed. Correct next work is exact private DLL intake, metadata and
dependency inspection, then qualified linking/initialization of its original code.
The current catalog lists bink2w64.dll / 453,136 bytes; legacy local copies do not
establish current Telegram content identity. HALLOW's developer-only read-only
recovery selection compiles in `middleware-app-v1`; official signing in fresh
`middleware-signed-v1` fails because Xcode reports No Accounts / missing saved
credentials. No profile exists in either official cache. Creator sign-in and
the unavailable phone connection are needed; do not retry unchanged account
state. The build preserves account rights by requiring the existing identity;
it does not publish a package or enable GTA Play. Complete initialization, graphics, an
original GTA frame, phone gameplay and all final workload/thermal targets remain
unverified. The PDF's original first-scene gate still precedes playable delivery.

Next requirements, in dependency order:

1. Recover the exact current bink2w64.dll through the existing account. Bind its
   actual size/hash to the private catalog, preserving the original bytes. Old
   local metadata is diagnostic context only. The older local DLL is 453,136
   bytes / SHA-256 `328e09236da2d97c93841962258380953c0090f3caa642005af191bdcb123b68`;
   it imports launc.dll/asiloader.dll and has a delay-import directory, which the
   current prepared parser rejects. This does not establish today's file or its
   authenticity. The sealed read-only inspection is
   `historical-bink-metadata-v1/receipt.json`; no code was executed.
2. Inspect the current DLL's imports, exports, TLS, entry point, delay imports and
   exact Windows dependencies. Do not discard an unsupported directory or loader
   dependency to make preparation appear successful. Microsoft describes
   [PE metadata](https://learn.microsoft.com/en-us/windows/win32/debug/pe-format)
   and [delay loading](https://learn.microsoft.com/en-us/cpp/build/reference/linker-support-for-delay-loaded-dlls).
3. Connect original prepared auxiliary code through the existing
   create-for-images/map/link/initialize path, with independently checked guest
   call/return and initialization semantics. The current consumer uses plain
   session_create. The linker resolves all 445 root imports and all supplied DLL
   imports atomically; the existing Win32 resolver accepts only kernel32.dll.
   Supplying a Bink descriptor alone cannot finish this graph. Unknown imports
   must remain explicit failures rather than success-only replacements.
4. Version cross-image observation before comparing runs. The current observer
   identifies main-image synthetic import tokens; linked service addresses and
   auxiliary import IDs need manifest-bound identities. DLL initialization may
   add earlier calls; guest Bink calls do not increment backend API counts.
   Preserve a phase-aware comparison rather than asserting unchanged indices.
5. Implement only the next independently understood Windows dependency actually
   needed by admitted original code. Qualify owned DLL fixtures for real export
   calls, initialization order, unknown imports/exports, atomic link rejection,
   permissions and stale-code rejection before another original-entry run.

These are compatibility dependencies of the original first scene, not completed
gameplay. Bink's actual worker-thread behavior and later requirements remain
unknown. Execution ceilings are unchanged; raising them does not solve linkage.

After the creator repairs Xcode sign-in, use fresh signing/recovery outputs.
These are internal developer commands, not extra customer workflow steps:

```sh
python3 -B Scripts/sign_hallow_prepared.py \
  --build Reports/local/jsnow-gta-intake-20261109/middleware-app-v1 \
  --reference-config Reports/local/jsnow-gta-intake-20261109/signed-v1/receipt.json \
  --output Reports/local/jsnow-gta-intake-20261109/middleware-signed-v2

python3 -B Scripts/recover_jsnow_gta_bake_input.py \
  --build Reports/local/jsnow-gta-intake-20261109/middleware-signed-v2 \
  --compiled-build Reports/local/jsnow-gta-intake-20261109/middleware-app-v1 \
  --manifest Reports/local/hallow-mission-20261023/gta-manifest-private.json \
  --middleware \
  --output Reports/local/jsnow-gta-intake-20261109/middleware-live-v1
```

The first command requires unchanged compiled inputs and the existing account
identity. The second requires the creator's connected, unlocked iPhone, preserves
its app data, and performs only actual read-only Telegram recovery. Neither
command runs GTA. Preserve the failed signed-v1 output rather than overwriting it.

**Previous completed run, 28 November, 05:54 UTC — scalar-object routine passed.**

The completed `gta-scalar-object-startup-v2/receipt.json` advances 13,428
native-budget units / 139 API dispatches beyond the previous routine, totaling
14,504,728,830 units / 36,722 dispatches / 36,719 handled records. Execution
and final diagnostic reads took 629.6359377399785 seconds. All 36,580 previous
handled records compare; 37 shared snapshots retain four exact own-run QPC
explanations. Two paired read ranges charge 16,384 bytes and close with CPU,
result and snapshot unchanged, without guest resumption. Receipt SHA-256:
`6c28e4c1d59383c5c8db5b0236511cd77f542200e8f7a2b4f6fe24e4d643bfe6`.

The next CODE_CHANGED stop is `0x140bc48a0`, an old unsupported missing-window
placeholder. Paired current bytes contain an eight-instruction / 26-byte object
initializer using existing LEA/MOV/XOR/RET semantics. Its captured saved return
matches the existing guarded CALL. Preserve all earlier windows, metadata,
permissions and code guards while preparing it. The 139 new handled calls use
existing lock/pointer/heap-size contracts; their independent audit is required
before the next original observation. No original game file, runtime limit or
instruction effect was changed. The earlier scalar-object v1 attempt remains
INCOMPLETE after Mac sleep; v2 is the completed observation.

This is initialization progress, with no complete GTA initialization, graphics,
game frame, interactive GTA or phone gameplay. The PDF's first-scene gate still
precedes playable Telegram delivery. Native/presented FPS, whole-app CPU/GPU/
Neural Engine use, battery and five-hour thermals remain unqualified.

**Previous completed run, 28 November, 04:18 UTC — square-root boundary passed.**

The sealed `gta-sqrt-body-startup-v1/receipt.json` reaches a later initializer
at `0x1406a8048`: 14,504,715,402 native-budget units / 36,583 API dispatches /
36,580 handled records, advancing 14,628 units and 154 dispatches. Original-entry
execution plus diagnostic reads took 709.758273096988 seconds. All 36,426 prior
handled records compare; 37 shared snapshots retain the same four exact own-run
QPC explanations. One paired terminal range charges 8,192 bytes and closes with
CPU/result/snapshot unchanged and no guest resumption. Receipt SHA-256:
`872ce443fdadcfcef288f767e272a0fd30852f2be3c02c5cde2437d5d3d6ac38`.

The previous SQRTPS stop is passed in original startup, with the exact qualified
helper enforcing its supported input/control subset. No per-instruction actual
MXCSR observation or whole-function Windows oracle is added. The next
CODE_CHANGED stop is an old missing-window placeholder, not modified previously
supported code: paired current bytes contain 78 instructions / 360 bytes ending
in RET, starting with scalar floating-point stores. No existing captured window
covers this location. Next is complete, guarded preparation of this reached
routine, retaining earlier supported code and checking the actual new API tail.
No runtime limit, original file, permission or stale-code guard was relaxed.

This advances actual initialization; it does not demonstrate completed startup,
graphics initialization, a game frame or interactive GTA. All five delivery
areas below remain open. The first-scene Mac test, private Telegram delivery,
signed HALLOW deployment and actual 120 FPS / <=10% whole-app workload /
five-hour thermal qualification remain required.

**Previous cross-window observation — historical result:**
`gta-cross-window-body-startup-v2/receipt.json` passes the previous
`0x140aa2ffb` boundary and stops at unsupported SQRTPS (`0f51c8`) at
`0x14196c448`. Totals are 14,504,700,774 native-budget units / 36,429 API
dispatches / 36,426 handled records: +21,379 units and +27 dispatches.
Execution and diagnostic reads took 811.2964057140052 seconds. All 36,399
previous handled records compare; 37 shared snapshots compare, with four exact
own-run QPC words explaining the three differing snapshots. The terminal reader
closes after three paired ranges / 24,576 charged bytes without CPU/result/
snapshot changes or guest resumption. Receipt SHA-256:
`4b66a7b1610443b65dbe9afd5cb1a66a34c21ff9c64cddbd4b6be3a58ca565eb`.

The prepared suffix adds 23 operation locations, completes the seven-byte LEA,
and retains 512 windows / 1,695,541 captured bytes. Ordinary captured CALL
handling adds exactly two return continuations; the historically qualified
source-local RET policy stays separately bound and unchanged. Earlier supported
bodies, four original guard representations, eight extension descriptors,
runtime, original entry and execution limits are preserved. No game patch,
checkpoint, instruction skip, interpreter or blanket return relaxation was used.

Next is the reached packed square root, with captured XMM0 containing
`58.86000061035156,+0,+0,+0`. Actual MXCSR was not recorded; EFLAGS is not a
substitute. The complete four-instruction / 20-byte suffix and multiplier
`-2.0f` are already captured. A new exact-form integer square-root implementation
is qualified for positive finite normals and signed zeros under checked default
masked controls. Candidate integration and original admission remain pending;
unsupported input/control modes must stop before publishing partial effects.
The new 27-call tail audit passes existing contracts, with 54 tail/history/
import/guard, six retained-prefix and 11 context corruptions rejected. Audit:
`ec4caa97a223cadd3ac2839838916449ceaa6a1fafd0c0ed25f113c10c30afa3`.
This is genuine bounded startup progress, not completed initialization or a
per-instruction Windows oracle.

The exact SQRTPS implementation now passes its independent qualification in
`packed-sqrt-qualified-v1/receipt.json` (SHA-256
`485947fb1c18076da34c1048003498c8b6d63ae3623de02d0605290e16c13b22`).
Each O1/O3 build matches 262,144 physical Intel vectors, preserves all prior
sticky combinations and signed zeros, and rejects 3,584 unsupported inputs/
controls atomically. Ten real-core cases check result/accounting, stale code,
execute permission, controls, bad final lanes and zero budget. ARM64 generated
code compiles; it was not deployed or run on the phone. Only the exact captured
XMM1/XMM0 register form is admitted, not other SQRTPS forms or exceptional
Windows-result behavior. The frozen runtime is unchanged. Candidate integration
and the original run remain pending; these fixture results do not prove GTA
has passed its square-root boundary.

No original GTA frame, complete initialization, graphics, interactive gameplay,
phone GTA, 120 FPS, <=10% whole-app workload or five-hour thermal qualification
exists. The PDF path remains one-time Mac preparation, private Telegram delivery
and signed JSNOW inside HALLOW; every iPhone CPU/GPU/Neural Engine cost counts.
All five delivery areas remain incomplete. Earlier entries below are history.

**Previous completed run, 27 November, 16:19 UTC:** the qualified stack-transfer
candidate passes the former `0x140cf50bc` boundary in
`gta-stack-transfer-startup-v1`. It advances 16,790 native-budget units and
804 API dispatches, totaling 14,504,679,395 units / 36,402 dispatches /
36,399 handled records in 639.355578363 seconds. All 35,595 earlier handled
records and 37 shared snapshots compare; four exact own-run QPC words explain
three differing snapshots. Original entry/bytes, frozen runtime, guards and
execution limits remain unchanged. No checkpoint or original-code skip was used.

The actual next stop is UNSUPPORTED9 at `0x140aa2ffb`. Its old captured
window ends after five bytes of a seven-byte LEA; paired current bytes complete
`488d058ee0fe00`. The recorded suffix has 24 instructions / 86 bytes.
A future preparation must protect the full seven-byte span when packing windows,
or it will reproduce the same truncation. It must also derive the two genuine
new CALL continuations `0x140aa301c` / `0x140aa3031`, retaining the old catalog
and the separately qualified source-local RET policy. No blanket return-policy
relaxation is authorized. With other windows fixed, packing this adjacent span
has an analytical lower bound of 512 total windows; packing has not run.
The conditional cleanup callee remains unadmitted, and the prepared fill helper
has a large-size MOVNTI path that remains unsupported/unobserved.

The new 804-record API tail passes its independent root audit: 54
tail/history/import/guard corruptions and six retained-prefix corruptions reject.
It uses existing pointer, heap-size and lock contracts: 104 seven-call cycles,
three Enter/Leave pairs on an earlier initialized lock, then ten cycles.
No new API behavior is added. Audit SHA-256:
`08afae6175e8647c400f92375c4e796f2f6b6e96f18926263e7ab5d074db6ee5`.
See `post-stack-transfer-window-investigation-v1/receipt.json` in the GTA
intake reports (SHA-256 `5ed103fbba1c6374dcf66c5f59a91ec5335d24e1523c02544fed979408f6cd2d`).
This is startup progress, without a per-instruction hit trace or whole-Windows
oracle. Complete initialization, graphics, an original GTA frame, interactive
gameplay, iPhone deployment and final FPS/workload/thermal qualification remain
unverified. All five delivery areas remain incomplete; the two-hour target
was missed. Earlier dated entries below are history.

**Previous completed run, 27 November, 15:34 UTC:** the captured object constructor
and helper now pass in `gta-object-constructor-startup-v4`. The original-entry
observation advances 3,664 native-budget units and 136 API dispatches, totaling
14,504,662,605 units / 35,598 dispatches / 35,595 handled records in
694.8851443859749 seconds. All 35,459 earlier records and 37 shared snapshots
compare; four exact own-run QPC words explain three differing snapshots.
Original entry, bytes, runtime, guards and limits remain unchanged.

The actual next stop is missing code at `0x140cf50bc`: paired bytes decode to
`XCHG [RSP],RBP; RET`. Given the captured state, the expected return destination
is an existing guarded function outside the current CALL-return catalog.
This transfer is predicted, not observed. Admit neither a guessed target nor
a blanket return-policy relaxation. The typed 136-call tail audit passes its
60 tail/history/import/guard rejections and six retained-prefix controls.
These calls need no new API behavior; the next requirement is control flow.
See `post-constructor-stack-transfer-investigation-v1/receipt.json` in the GTA
intake reports. No GTA frame, complete initialization, phone run or final
FPS/workload/thermal result exists. All five delivery areas remain unfinished;
the two-hour target was missed. The earlier dated entries below are history.

**27 November, 15:58 UTC — owned stack-transfer requirement qualified:**
`declared-ret-transfer-qualified-v1/receipt.json` passes O1/O3 ordinary/extended
core programs (54 cases each), 4,096 exact Intel stub cases per variant and
33 damaged-binding rejections. The Intel oracle independently observes RBP,
stack/RSP delta, arithmetic flags and an owned landing; full CPU/XMM/stack
preservation is checked against owned core state. Both variants compile for
ARM64 iOS, without installation or device execution.

The offline adapter admits only RET source `0x140cf50c0` and the existing
prepared destination `0x1417f80e0`, read from the actual stack. Ordinary return
sites/gates, memory access, source guards, and target checks after the pop remain
enforced. The frozen runtime and global return catalog are unchanged.
`stack-transfer-pipeline-v1.json` is running the fresh preparation/audit/original
observation sequence. This owned proof does not establish that the original
transfer has executed, that startup completes, or that GTA gameplay is ready.

**Previous, 27 November, 14:51 UTC:** `gta-array-compactor-startup-v1`
completes a bounded original-entry observation with +1,862 native-budget units
and seven API dispatches: totals 14,504,658,941 units / 35,462 dispatches /
35,459 handled records. Execution plus its diagnostic reader took
814.115457838052 seconds. All 35,452 preceding handled records and 37 shared
snapshots compare; four exact own-run QPC words explain three differing
snapshots. Original entry, runtime, permissions, byte guards and execution limits
are unchanged. No guest checkpoint, original instruction skip or game patch was used.

The next CODE_CHANGED boundary is `0x140a52450`, an unsupported one-byte
missing-window placeholder (`56`), not changed previously supported code.
Paired current bytes contain a 30-instruction / 104-byte object constructor
and its 38-instruction / 137-byte immediate helper at `0x140a53224`.
Both pages are already captured. The saved return matches the previously guarded
call at `0x1405c5edd`. Current RCX is `0x14267ee20`, DL is one, and the observed
object fields predict some conditional branches being skipped. That prediction
is not evidence that either new body executed. Conditional deeper-code and
floating-point constant evidence remains missing; no bytes or results are guessed.

The completed compactor batch added 16 operations, preserving all seven
instruction scopes, ten deliberate stops and earlier supported bodies. Its
candidate audit rejected 116 damaged-body controls; routing, two ARM64 group
compilations and 423-input bindings preceded the original observation.
The seven new handled calls use existing lock, pointer and heap-size APIs.
Their separate typed-tail audit passes all seven records and rejects 40
tail/history/import/guard corruptions plus six retained-prefix corruptions.
No new contracts or runtime behavior were added. Individual instruction hits and whole-function Windows
equivalence remain unproven.

A five-second early-startup host sample identifies byte/permission guards,
memory access and budget accounting as important sampled costs. It is not a
phone, whole-run or gameplay profile, and no optimization speedup is claimed.
An exact sealed-baseline validation cache passes 43 owned controls (42 rejects)
and six public-proof rejection controls; it remains unintegrated and cannot
validate new execution by itself. Production catalog/save checks and an unsigned
HALLOW build also pass, but provide no GTA adapter, native file provider or phone run.

All five major areas remain incomplete: complete original initialization;
Telegram-backed native game files/assets; real graphics/audio/interactive GTA;
qualified playable package/automatic Play/save integration; actual phone
120 FPS / <=10% workload / five-hour thermal qualification. The two-hour
completion target was not met. No original GTA game frame, phone GTA or live
Telegram action is claimed. Earlier entries below are history.


**Current, 21 November:** the completed owner-setter retry's boundary is
CODE_CHANGED `0x1413a8e68`. The interrupted single-leaf replay remains preserved.
The repaired cumulative batch v3 is generated with 52 replaced coverage stops,
unchanged prior supported instruction descriptions/guards and ten explicit scope
stops. Fourteen split instructions pass independent Intel state/memory checks;
cumulative routing and ARM64 compilation pass, with unchanged objects reused.
The combined original run completes with +4 guest units / zero new API calls,
all 33,406 prior records compared, and next CODE_CHANGED `0x1407e196c`.
Its twenty-field clear is now prepared and checked against Intel; the following
original observation is pending. Whole other routine behavior remains open;
these experiments cannot enable playable publication. See
[the reconciled result, reuse audit and delivery checklist](JSNOW-GTA-PREPARATION.md).
Earlier pending paragraphs below are dated history. No original GTA frame,
complete initialization/graphics, playable GTA package, iPhone GTA or requested
FPS/workload/thermal result has been established.

**20 November, 02:33 UTC — charger verified; sealed original-entry owner-setter retry running without a build.**

The Mac is on AC. Transparent compression of 23 older diagnostic executables
preserves their paths, SHA-256 hashes and permissions; the current owner-link
and type-factory binaries are excluded. Free-space observations improve from
219,246,592 to 1,552,171,008 bytes (other filesystem writes can affect this delta).
See `diagnostic-compaction-20261120-v1/receipt.json` in the GTA intake reports.

`gta-owner-link-startup-retry-v1` runs the exact sealed first-attempt binary.
No compiler/linker runs, no checkpoint or guest instruction is skipped, and the
execution/reader/comparison/finalization code is unchanged. It must pass the
same 33,105-record comparison and original bounds before continuation is claimed.
The current result is pending; no GTA scene, phone gameplay or requested
performance/thermal target has been verified.

**19 November, 16:37 UTC — owner-setter replay stopped at the existing wall bound; no new original continuation verified.**

`gta-owner-link-startup-v1` preserves an INCOMPLETE attempt. The original-entry
run stops at `0x1431ff65b` with 10,298,315,776 native-budget units, 25 API records,
and its 1,485-second wall bound reached before the established startup anchor.
Parent execution/reader closure takes 1,493.035627 seconds; host linking took
670.280799 seconds. No interpreter or API trace truncation occurs. The bounded
reader closes unchanged with zero requests and no guest resumption.

The retained prefix has 25 byte-identical API records and 26 byte-identical
shared snapshots against the completed type-factory run. This is prefix-only
repeatability: the new owner setter was not reached, all 33,105 prior records
were not compared, and its effect in original startup remains unverified.
The independently qualified setter and sealed binary remain available; no old
receipt, guard, runtime behavior, original bytes or safety limit was changed.

Host observations record battery power, low charge and swap use; they do not
prove a sole causal bottleneck. macOS subsequently reports 2% and still
discharging. Another heavy run needs charger power and available host resources,
then an original-entry retry of the sealed binary under the same limits.
The main delivery checklist is reconciled with completed receipts. Original
initialization, graphics, GTA scene, playable package, phone GTA and requested
FPS/workload/five-hour thermal qualification remain open. See
[the scoped owner-setter report](JSNOW-OWNER-LINK.md).

**19 November, 16:01 UTC — real type-zero object initialized; observed virtual owner setter qualified and replaying.**

The type-factory original run completes with +402 native-budget units / two API
dispatches and all 33,103 earlier records compared. The retained real allocator
returns `0x3000003900`; the original chain returns to a vtable call. Its two new
lock records pass the retained audit with five altered controls rejected.
All 37 shared checkpoints agree outside specifically checked QPC stack outputs;
eight altered snapshot controls reject. No interpreter, truncation or wall stop
occurs. The next CONTROL is caller `0x1407d30e8` → `0x1407d575c`.

The observed seven-byte target stores the owner and sets only AL. Preparation
adds one bound indirect entry / three operations, preserving every old group and
ten inherited scope stops. Sanitized O1/O3 pass 16,385 raw Intel cases and 34
rejections; 125,284 routes / 296 groups and ARM64 compilation also pass.
`gta-owner-link-startup-v1` is the fresh original-entry build/run, comparing all
33,105 prior records with unchanged bounds. Its outcome is pending.

No initialized title, graphics, GTA frame, playable package, phone GTA or requested
FPS/workload/thermal result is established. See
[the scoped owner-setter evidence](JSNOW-OWNER-LINK.md).

**19 November, 15:35 UTC — selected type-zero compound chain independently qualified; fresh original replay launched.**

`type-factory-qualified-v4` passes sanitized O1/O3: 2,049 original Intel compound
cases, 128 fixture allocation failures, 576 allocation handoffs, 256 invalid
selector returns and 504 isolated rejections per build. Routing covers 125,281
cases / 295 groups; changed groups compile for ARM64. Allocation is an explicit
fixture contract only. The original run uses the retained real allocator.

The failed copied-path preflight, invalid-path 27→26 inventory correction and
shared-page teardown failure are retained with their exact sources. The final
fixes affect the tests/recording only. Game, runtime and instruction semantics
remain unchanged. `gta-type-factory-startup-v1` is the sole fresh build/run,
with original entry, all 33,103 earlier records and unchanged limits. Its outcome
is pending. No initialized game, GTA frame, playable package, phone GTA or requested
performance/thermal result exists. See [scope, checks and remaining gates](JSNOW-TYPE-FACTORY.md).

**19 November, 15:29 UTC — original nullable-slot continuation completed; type-zero factory chain being qualified.**

`gta-nullable-slot-reset-startup-v2` completes at CODE_CHANGED `0x1407d5bdc`,
adding 410 native-budget units / zero API calls. It compares all 33,103 prior
handled records. Original entry, limits and guards remain unchanged; no interpreter,
truncation or wall stop occurs. Host link takes 476.816228 seconds and original
execution 958.236458 seconds. All 37 shared snapshots have matching registers,
flags, vectors and image probes. Four changed stack words across three samples
match the exact recorded QPC outputs at their own addresses; eight altered
controls reject. The raw comparison and original observations are retained.

The reached selector is zero. Its paired factory/constructor/argument-wrapper/
scalar initializer span 591 bytes and 163 instructions. Five scalar literals
remain uncaptured dynamic reads; no values are invented. The initializer clears
eight records fitting the 232-byte request. Other type constructors and conditional
callbacks remain unqualified. Existing floating-point restrictions remain stops.

Preparation v1 rejected an already captured constructor window before generation;
the overlap is byte-identical. v2 reuses it, adds three windows / 508 bytes, and
retains only the old graph, selected chain and ten explicit unprepared-callee stops
after normal production discovery. The 224 pruned new operations are outside this
scope. No prior supported body, runtime or emitter semantics change. The preparation
has 125,266 operations, 467 windows and 1,514,471 captured bytes; only old group 43
changes, with new group 294. Independent compound Intel/rejection/routing checks
are pending. A copied checker-parent path error was caught before native compilation
and retained; the corrected checker is running.

No complete initialization, graphics, GTA frame, playable package, phone GTA or
requested FPS/workload/thermal result is established. See
[the completed continuation](JSNOW-NULLABLE-SLOT-RESET.md).

**19 November, 14:36 UTC — nullable-slot original code prepared and independently qualified; corrected replay started.**

The 77-byte body uses existing emitters: 125,094 operations / 464 windows /
1,513,963 captured bytes, only old group 43 changed and new group 293 added.
Sanitized O1/O3 checks pass 8,193 raw Intel NULL-path returns, 64 nonnull Intel
handoffs, 99 rejected controls, one isolated post-call store and 125,109 routing
cases. Changed groups compile for ARM64; no unknown helper result is supplied.
The corrected NULL path has 19 instructions, with earlier count evidence retained.

An inherited build-reuse metadata error was caught before guest execution. The
first build and an overlapping preflight were interrupted and retained; only one
compiler had started. Fresh `gta-nullable-slot-reset-startup-v2` uses the corrected
recording driver, original entry, unchanged limits and all 33,103 earlier API
records. Its outcome is pending. There is no completed initialization, GTA frame,
playable package, phone GTA or requested FPS/workload/thermal result. See
[the scoped investigation and checks](JSNOW-NULLABLE-SLOT-RESET.md).

**19 November, 14:31 UTC — owner-buffer original replay completed; next nullable-slot boundary inspected.**

The sealed-binary retry completes at CODE_CHANGED `0x1407d5080`, with
14,504,291,442 native-budget units, 33,106 API dispatches and 33,103 handled
records. All 32,919 earlier records compare; its additional 184 records pass the
existing typed-contract audit with 24 altered controls rejected. No interpreter,
trace truncation or wall-limit stop occurs. Native observation takes 677.789482
seconds. The interrupted first attempt remains preserved.

The next paired routine is 77 bytes / 23 instructions. The captured pointer at
object + 8 is NULL. Its actual branch path has 19 instructions, skips the unknown
callee and the post-call pointer store, then clears the object's leading word.
The earlier forensic count of 20 is retained and explicitly corrected by
`nullable-slot-path-inventory-v2.json`; no code or evidence is rewritten to hide
that inventory error. Existing emitters can prepare the exact body. Independent
Intel/rejection/routing checks and a fresh original-entry comparison are next.

This is original startup progress only. No complete initialization, graphics,
GTA frame, playable package, phone GTA, requested FPS/workload or five-hour
thermal result exists. See [the scoped owner-buffer evidence](JSNOW-OWNER-BUFFERS-RESET.md).

**19 November, 14:05 UTC — lid-close sleep interrupted owner-buffer replay; sealed-binary retry launched.**

The first owner-buffer replay remains INCOMPLETE: wall observation stops after
7,313,153,024 native-budget units / 25 API dispatches, before the prior completed
startup anchor or any new prepared routine. It is no new compatibility or game
progress. The native binary and independent qualification remain intact.

`owner-buffers-host-sleep-v1.json` retains the power-log evidence: clamshell sleep
at 18:24:32 IST, later maintenance sleep and lid-open wake at 19:27:58 IST.
The 327.767379-second recorded monotonic interval is not CPU time or the entire
UTC elapsed interval. No limit or stop result is revised to hide the interruption.

`gta-owner-buffers-reset-startup-retry-v1` restarts original entry with the exact
SHA-verified existing binary, compiled sources and inputs. No compilation,
checkpoint restoration, skipped instructions, new API behavior or increased
limits occur. Its outcome is pending. No GTA frame, playable package, phone GTA,
requested FPS/workload or long-session thermal result is established.
See [the scoped checks and remaining gates](JSNOW-OWNER-BUFFERS-RESET.md).


**19 November, 12:44 UTC — owner-buffer caller/helpers prepared and independently checked; original replay launched.**

Paired current code covers the 176-byte caller and two 70-byte helpers. Existing
emitters prepare 54 selected instructions / 53 additions; all prior supported
bodies, roots, byte/permission guards, API behavior and runtime remain intact.
The uncaptured MOVSS literal stays a dynamic guest-memory read. The old fill
retains its unsupported MOVNTI instruction.

Native qualification v2 passes at sanitized O1/O3, including the two raw helper
Intel checks, explicitly scoped caller-contract checks, rejection controls,
routing and partial ARM64 compilation. The initial test-wrapper failure and exact
sources remain preserved; only same-group fixture interception was corrected.
No test callee replacement is linked into GTA. `gta-owner-buffers-reset-startup-v1`
is the new original-entry replay; its outcome is pending. No game frame,
initialization completion, playable package, phone GTA or requested performance/
thermal result exists. See [scope, evidence and remaining gates](JSNOW-OWNER-BUFFERS-RESET.md).


**19 November, 12:19 UTC — original pointer-array reset passed; owner-buffer initialization boundary reached.**

`gta-pointer-array-reset-startup-v1` completes at CODE_CHANGED `0x140777bd4`:
14,504,281,489 native-budget units, 32,922 dispatches and 32,919 retained handled
API records. All prior records compare; the new continuation adds 26 units and
no API calls. There is no interpreter, trace truncation or wall-limit stop.
Native observation takes 842.140179 seconds. Ten read-only requests close
without changing the result/snapshot or resuming the guest. Original inputs,
byte/permission guards and limits remain intact.

The next paired 176-byte routine clears owner fields and invokes original
buffer/helper operations. Those helpers and the exact subsystem are not inferred
from the local stores. A scoped investigation is in progress before any new
preparation. The separate [preparation-speed design](JSNOW-LIVE-PREPARATION-DESIGN.md)
is proposed only; no live module loading or batch execution is implemented.
No completed initialization, graphics, GTA frame, playable package, phone GTA or
requested FPS/workload/thermal result exists. The gameplay deadline was missed.
See [the scoped continuation evidence](JSNOW-POINTER-ARRAY-RESET.md).


**19 November, 12:04 UTC — complete Object16 trace audited; pointer-array continuation qualified and building.**

The40960-slot retry completes at the same actual startup stop with all32919
handled API records retained and all32506earlier records compared. Its413new
records pass the retained contract/import/state audit with28rejected controls;
all recorded locks are unheld at the stop. This repairs the evidence gap and does
not add execution beyond the truncated v1 boundary. v1 remains INCOMPLETE.

The reached108-byte/28-op pointer-array reset is prepared with existing emitters.
Only old group42changes;27new operations occupy new group291. Intel/null-path,
word-CMP flags,122rejections, routing and ARM64 compilation pass at sanitized
O1/O3. The nonnull allocator/TLS path and real-core scaffolding remain separate.
`gta-pointer-array-reset-startup-v1` is the fresh original-entry build/run, with
all32919prior records to compare and original limits unchanged. Its result is pending.

The initial pointer preparation failed ENOSPC. Its failed generated monolithic
C output was retired with a SHA/reproduction notice; the failed receipt/source
remain. Compression preserves32evidence-file hashes and reclaims1302081536
physical-file-block bytes; the fresh code-v2 preparation succeeds. No original
game/account/save data is removed. No initialized GTA, game frame, playable
package, phone GTA,120FPS,10%usage or five-hour thermal result is verified.
See [the scoped investigation and completion gates](JSNOW-POINTER-ARRAY-RESET.md).



**19 November, 11:26 UTC — earlier prefix compared; larger recorder qualified; fresh retry launched.**

`object16-prefix-reconciliation-v1.json` compares all 32,506 retained earlier
records and rejects ten altered controls. It does not repair the missing tail.
`object16-trace-capacity-qualified-v1` checks 40,960 real recording slots at
sanitized O1/O3, including exhaustion/rejection behavior. The larger recorder
occupies 62,259,264 bytes; the 64 MiB main JSON limit stays fail-closed.

`gta-object16-startup-v2` replays the same qualified game coverage from original
entry, with all guest limits unchanged. Review corrected header precedence before
launch and verifies the actual recorder/staging headers. The result is pending.
The older truncated run remains INCOMPLETE. No GTA frame, initialized game,
phone gameplay or requested FPS/workload/thermal result exists. See
[the scoped evidence and remaining scene gates](JSNOW-OBJECT16.md).



**19 November, 11:14 UTC — original initializer continuation captured; trace-capacity gap retained.**

`gta-object16-startup-v1` reaches CODE_CHANGED at `0x140746c34` after
14,504,281,463 native-budget units and 32,922 dispatches. It adds 171,311 units
and 413 dispatches; no interpreter or wall stop occurs. The run takes
1,112.984460 seconds after a 442.383377-second link. These are startup figures.
Its recorder saturates at 32,768 records, so the strict driver remains INCOMPLETE.
All earlier 32,506 records are present for a separately scoped comparison; the
missing tail is not reconstructed. A bounded recorder expansion is being qualified.

The new captured routine walks a pointer array and resets globals; its actual
array pointer/count/flag are zero. Its exact subsystem is unknown. The separate
485-window captured-frontier plan is sealed but has not decoded/generated or
executed expanded game code. The versioned preparer has been written/reviewed;
it is not yet run, and its two active layout helpers are now explicitly bound.
No initialization, graphics, GTA frame, playable package, phone GTA or requested
performance/thermal milestone is complete. See [the scope and evidence](JSNOW-OBJECT16.md).


**19 November, 10:37 UTC — object initializer qualified; original-entry replay started.**

The current 26-byte/seven-instruction initializer matches Intel in 8,193 cases
per sanitized O1/O3 build, with 52 rejection cases and 125,007 routing cases.
Changed groups 44/290 compile for ARM64; fixture scaffolding is not a new
full-runtime or phone qualification. `gta-object16-startup-v1` is the sole
build/run, retaining original entry and execution limits and comparing all
32,506 prior handled records. Its result is pending. See [the investigation,
checks and remaining original-scene gates](JSNOW-OBJECT16.md). No playable GTA,
phone performance or long-session thermal result is established.


**19 November, 10:25 UTC — calendar integration completed; next object initializer reached.**

The completed `gta-leap-year-startup-v2` compares all 31,921 earlier handled
records and advances by 18,971 native-budget units and 585 API dispatches.
Final count: 14,504,110,152 units, 32,509 dispatches and 32,506 handled records.
No interpreter, trace truncation or wall-limit stop occurs. The native run takes
1,131.807925 seconds under concurrent host load; this is not gameplay FPS.
The next actual stop is CODE_CHANGED at `0x140813d5c`.

The initial generic API audit correctly remains INCOMPLETE because its closed
model omitted HeapReAlloc. The separate `leap-year-api-tail-qualified-v2.json`
checks all 585 new records, rejects sixteen altered controls and admits unused
register/tick variation. Its one resize grows a known live block from 8 KiB to
12 KiB; arguments, lifetime, alignment, subsequent sizes and LastError compare.
No resize payload was captured: this audit does not qualify copied contents,
failure behavior or zero-extension in the actual game call.

`object16-investigation-v1.json` binds 26 paired captured bytes, seven decoded
instructions, the actual zero-filled 16-byte object, stack return and retained
guarded caller. The code writes a pointer, zero and eight into that object and
returns it. No new instruction semantics or API shim is needed. Preparation and
qualification are underway; the new initializer is not yet verified in startup.
No GTA frame, complete initialization, playable delivery, phone GTA or requested
performance/thermal result exists. See [the current report](JSNOW-LEAP-YEAR.md).


**19 November, 10:02 UTC — retry linked; original-entry execution active.**

`gta-leap-year-startup-v2` completes its host link in 400.668323 seconds and
starts original-entry guest execution. The prior attempt timed out at 900 seconds
before guest execution. Host conditions and build reuse changed, so this is not a
controlled speed comparison or an FPS result. Three units were built and 289
verified units reused. The link sample shows LLVM code generation, with a sampled
peak physical footprint of about 203 MB. The calendar integration result and
comparison of all 31,921 previous handled records remain pending. Original scene,
playable package, phone GTA and the requested performance/thermal outcomes are
still unverified. See [the current report](JSNOW-LEAP-YEAR.md).


**19 November, 09:53 UTC — corrected cache qualified; fresh calendar attempt launched.**

`immediate-parent-cache-qualified-v5` checks all 291 retained object owners and
requires only Entry/group40/new group289 to rebuild; 289 current units reuse
matching objects. It catches a real source-revert error in the older distant-
baseline policy and rejects 21 altered ancestry/options/header/ownership/input
controls. Historical O3 ThinLTO/non-LTO modes and assembly assets are checked;
historical compiler/SDK binary identities remain unknown. Large operation metadata
is deferred until result comparison; this has no measured speed result yet.

`gta-leap-year-startup-v2` is the fresh attempt under the same execution and build
limits, comparing all 31,921 prior handled records. Its result is pending; v1's
900-second link timeout remains recorded as INCOMPLETE with no guest execution.
No game frame, complete initialization, playable package or phone performance/
thermal result is verified. Transparent compression now preserves the hashes of
38 generated text files while reclaiming 3,615,096,832 physical bytes in total.
See [the active investigation and remaining scene gates](JSNOW-LEAP-YEAR.md).


**19 November, 09:39 UTC — calendar replay build timed out; no guest result.**

`gta-leap-year-startup-v1` hit the unchanged 900-second host-link deadline.
It remains INCOMPLETE with its sources, objects, logs and failure receipt retained;
no original-entry guest execution occurred in this attempt. The previous completed
lookup run remains the actual startup boundary. A versioned immediate-parent cache
fix is being qualified before retry: it corrects distant-baseline object selection
and defers the large comparison manifest until after execution. Review found an assembly-unit omission; cache checks then rejected a historical
compile-option mismatch and older receipt-schema differences. Those failed checks
are retained, not reported as passes. Phone/gameplay/FPS/heat
milestones remain unverified. No iPhone connection is needed for this build work.


**19 November, 09:22 UTC — lookup passed; original calendar leaf prepared and replay building.**

The completed lookup continuation compares all 31,873 prior handled records,
adds 2,000 native-budget units/48 dispatches and reaches CODE_CHANGED at
`0x14062ed04`. The new API tail passes the retained-contract/import audit.
The reached 93-byte, 32-instruction leaf tests leap years; actual input is 2000.
Its original instructions are prepared with existing emitters. Full Intel and
independent arithmetic comparisons pass for 69,651 inputs at each O1/O3, together
with all defined arithmetic flags, six rejection cases, real routing and ARM64
compilation. `gta-leap-year-startup-v1` is the sole original-entry build/run,
comparing all 31,921 earlier handled records under unchanged limits. Its result
is pending. Transparent compression recovers about 1.5 GB while preserving hashes.
The two-hour gameplay deadline was missed; no game frame, complete initialization,
playable package or requested phone FPS/workload/heat result is verified. See
[the current boundary and scope](JSNOW-LEAP-YEAR.md).


**19 November, 08:50 UTC — release passed; reached lookup division admitted, next original run building.**

The release continuation compares all 31,871 prior handled API records and adds
116 native-budget units/two dispatches. The two new lock calls pass the independent
contract/import audit. The next actual stop is UNSUPPORTED at `0x141303b04`:
a captured bare DIV ECX not yet admitted at that address. The existing checked
emitter is admitted there without new instruction semantics, code windows, APIs
or weakened guards. Its Intel/rejection/routing and ARM64 checks pass.
`gta-hash-lookup-startup-v1` is the sole original-entry build/run, with all 31,873
prior record comparisons and unchanged limits. Source-manifest include gaps were
fixed and independently checked. Disk-full preparation v1 is retained; only old
incomplete generated executables were retired with hashes/notices. The two-hour
attempt has not delivered playable GTA. No frame, initialization, playable upload,
phone run or requested FPS/workload/thermal outcome is established. See
[the current evidence and remaining gates](JSNOW-HASH-LOOKUP.md).


**19 November, 08:28 UTC — insertion passed; original lock-release continuation is building.**

The completed indexed run compares all 31,867 prior handled API records and
reaches `0x1412e7f98` after four newly audited calls. Its original release wrapper
is prepared/checked; the sole `gta-conditional-unlock-startup-v1` replay retains
the actual backend, indexed runtime, 31,871 earlier-record comparisons and
unchanged limits. See [the current investigation](JSNOW-CONDITIONAL-UNLOCK.md).
No GTA initialization/scene, playable delivery, phone play or requested
FPS/workload/five-hour heat result is established.

**19 November — conditional lock passed; insertion routines and faster target lookup are in the next original-entry run.**

`gta-conditional-lock-startup-v2` completed, comparing all 31,864 prior handled
records and adding three real backend calls. The next actual stop is
`0x1405e797c`. Captured insertion helpers are prepared with independently checked
DWORD division. A startup profile also identified linear target-table lookup
overhead; the qualified replacement retains unordered-table membership and all
memory/code/control guards. `gta-hash-insert-indexed-startup-v1` is now the sole
original-entry replay, with unchanged limits and all 31,867 earlier handled
records to compare. Its final result is pending. The slower insertion attempt
was deliberately interrupted and retained as incomplete. See
[the full current investigation](JSNOW-HASH-INSERT.md). Original initialization,
a game frame, playable delivery, iPhone play,120 FPS,≤10% usage and five-hour
thermal stability remain unverified.

**16 November — empty-format path passed; conditional lock is the next actual boundary.**

The completed original-entry run reaches `0x1412e5608` after passing the new
formatter path with real game helpers. All 31,684 prior handled records compare;
it adds 5,609 native-budget units and 180 API dispatches. The next six-instruction
wrapper conditionally enters a captured, earlier-initialized critical section.
Its 21 current bytes, actual caller/input/import binding are inspected and
qualified using existing emitters (256 Intel returns / 24 rejections at O1/O3).
The independent 180-record FLS/last-error audit passes with 23 corrupt controls
rejected. `gta-conditional-lock-startup-v1` is the new original-entry run,
comparing all 31,864 earlier handled records; its actual result is pending. See [the current report](JSNOW-CONDITIONAL-LOCK.md) and
[the completed formatter run](JSNOW-EMPTY-FORMAT.md). No GTA scene, playable
package, iPhone GTA, FPS/workload or five-hour thermal outcome is verified.


**16 November — word initializer passed in original startup; empty-format path reached.**

The fresh original-entry run completed: 14,504,082,960 native-budget units,
31,687 API dispatches and 31,684 handled trace records. All 31,267 earlier
handled records compare. The 417 new records pass the retained-contract/import
audit; raw checkpoint stack differences remain retained. The next actual
changed-code guard is `0x14180e830`, reached with an empty format string.
Its 246-byte, 65-instruction caller path is prepared; the existing real game
locale/errno/cookie callees stay unchanged, with explicit stops for other paths.
See [word-initializer evidence](JSNOW-WORD-INITIALIZER.md) and
[the current empty-format investigation](JSNOW-EMPTY-FORMAT.md).
This is additional startup compatibility coverage, without a GTA frame,
playable private package, iPhone GTA or FPS/workload/five-hour heat result.


**16 November — settings tail passed; startup still has not reached graphics.**

`gta-settings-tail-startup-v1` completed with unchanged limits. It passed the
repaired tail and stopped at the changed-code guard, `0x141636304`.
All 30,877 prior API records compare and the 390 new handled calls pass their
retained contract audit. The current five-instruction routine now has a bounded
current-code/caller binding and independent Intel qualification. Its exact
mutation writer remains unknown; the original image and constant byte/permission
guards are preserved. `gta-word-initializer-startup-v1` is the next fresh run,
under unchanged limits. [The word-initializer report](JSNOW-WORD-INITIALIZER.md)
records this work; [the settings-tail report](JSNOW-SETTINGS-TAIL.md) retains the
preceding result. Repeated startup runs do not
establish a completion percentage or a game frame. Graphics, interactive GTA,
private playable delivery, iPhone execution and performance/heat remain open.

**16 November — numeric routine passed in original startup; split instruction repaired.**

The original-entry numeric continuation completed and reached a new preparation
stop at `0x140505fff`. Its seven-byte instruction had been split after one byte
by a saved window boundary. Matching current bytes now extend that window through
the original 95-instruction tail; the full tail is independently qualified.
All 30,877 earlier API records compare in the completed run. The next fresh run
is `gta-settings-tail-startup-v1`, with unchanged limits. See
[the settings-tail report](JSNOW-SETTINGS-TAIL.md) for evidence and the current
boundary. Original graphics, an interactive GTA scene, playable delivery and
phone/FPS/workload/thermal milestones remain unverified.

**16 November — reached packed conversion implemented; original continuation running.**

The saved extended-constructor run was recovered without altering its interrupted
receipt or inventing an exit status/run time. It reached a new unsupported packed
conversion at `0x141959042`; all 30,563 earlier API records compare. The exact
conversion and byte shifts are now independently qualified, together with the
whole 721-byte original continuation and its captured inputs. The fresh original
entry run is `gta-numeric-fields-startup-v1`, with unchanged safety limits. Its
result is pending. Details and raw evidence are in
[the numeric-field report](JSNOW-NUMERIC-FIELDS.md). No GTA frame, playable package,
iPhone GTA, 120 FPS, <=10% usage or sustained-heat outcome is verified.

**15 November — header continuation completed; extended constructor qualified and building.**

`gta-header-initializer-startup-v1` advances the original entry by18,759
native-budget units and seven dispatches to14,503,889,323 /30,566 dispatches /
30,563 handled records. Link/run times are224.566615/789.091006 seconds. All
30,556 previous handled records compare. The next actual explicit coverage stop
is`0x1404f27d8`; no interpreter, truncated API trace or wall-limit stop occurred.
`header-initializer-api-tail-qualified-v1.json` checks the seven actual new calls
(one balanced lock pair, two each encode/decode and one heap size) against real
allocation/opaque-pointer history and import targets; five altered controls
reject. Common checkpoint IP/counts/registers/flags compare; vectors are captured
at four of37 common checkpoints and compare there. Raw stack differences remain
visible, not automatically declared equal. This is not a whole-Windows oracle.

The new read plan acquired six matched image pages, including the next caller's
RIP-relative literal page, without another input-only replay. Its final closure
records49,152 bytes charged, unchanged public state and no guest resumption.
`extended-header-investigation-v1.json` identifies a211-byte constructor that
calls the previously qualified header, three exact zero-count string paths,
a58-byte vector eraser and an8-byte helper's zero-input path. Its full2,912-byte
object is captured; its vector pointer/count are zero, and the literal source
is a captured NUL byte. Prior header literals are retained as labelled fixture
inputs, not passed off as current same-stop observations or future game values.

`gta-extended-header-code-v1` adds only277 original bytes:124,373 operations,
448 windows and1,511,968 admitted code bytes. Earlier helper semantics, roots,
runtime, guards and game/assets remain unchanged. The nonzero branch at
`0x1412f43b4` remains an explicit unqualified coverage stop. No successful game
callee response is supplied. Initial preflight incorrectly omitted the saved
post-stop spans; it rejected before creating output. Its source/diagnostic are
retained, and the corrected preflight uses those validated paired captures.

`extended-header-qualified-v2` passes O1/O3 ASan/UBSan Intel comparisons:
1,310 complete returns,168 bounded nonreturning handoffs and33 rejected checked
cases per optimization. The full owned object/gaps/registers/vectors/stack/
MXCSR/defined-flag observations compare; vector erasure includes empty and
varied populated ranges. All124,388 routing probes pass and affected groups
compile for ARM64 iOS. The v1 owned stale-code case used START+3, inside the
new five-byte first instruction; the test was corrected to START+5 without a
runtime change. Its failed receipt/source remain. Owned guard scaffolding is
not additional real-core lifecycle evidence.

`gta-extended-header-startup-v1` now owns the sole build/run lane. It restarts
original entry with no checkpoint restore/skipped original work, retains the
same four-million post-anchor /18-billion /1,485/1,500-second limits, and must
compare all30,563 established API records. The new result is pending. No complete
title initialization, graphics, GTA scene, playable package, iPhone GTA,120 FPS,
<=10% phone work or five-hour thermal outcome is verified. PDF pages6/9 and the
first-original-scene-before-playable-delivery gate remain active.

**15 November — header inputs acquired; original caller qualified; continuation building.**

The exact existing host completed `gta-header-dependencies-startup-v1` in
748.991785 seconds with no relink, coverage change, checkpoint restore or
skipped original work. All30,556 handled API records and final general/vector
registers/flags compare. Five paired read-only image pages match and the final
branch closes with public CPU/result/snapshot unchanged and no guest resumption.
This is same-stop evidence acquisition, not more startup progress. The saved
checkpoint comparison retains38 common observations; vectors are present at
five, including the final stop, and compare there. Stack differences remain
raw evidence rather than automatically excused equality.

`header-initializer-investigation-v2.json` captures the actual2,768-byte object,
DWORD0, two terminated strings of lengths11/8, and feature DWORD2. It corrects
an earlier implication: both original fill/copy helpers already have exact
prepared coverage. Only their403-byte /80-instruction caller at`0x14013c00c`
is missing. The new preparation adds79 operations and one window, preserving
all helper operations, prior supported semantics, execution roots, runtime and
guards:124,308 operations /445 windows /1,511,691 captured code bytes. No input
or successful helper response is invented.

`header-initializer-qualified-v1` passes sanitized O1/O3 checks against the
original Intel caller and existing helper paths:1,117 complete returns
(including the captured input object/strings),104 nonreturning handoffs and
30 checked rejection cases at each optimization. Full8KiB owned objects,
untouched gaps, registers, vectors, stack, MXCSR and defined flags compare;
undefined Intel flags use explicit path-specific masks. R9's exact source/
destination pointer difference is normalized for the relocated owned Intel
image. Owned guard scaffolding is not a new real-core lifecycle qualification.
All124,323 routing probes pass at each optimization; affected groups compile
for ARM64 iOS, without phone deployment.

`gta-header-initializer-startup-v1` owns the sole build/run lane. It adds only
the qualified original caller, reuses the existing helpers/backend and restarts
original entry under the unchanged four-million post-anchor and global
18-billion /1,485/1,500-second bounds. It must compare all30,556 established API
records. An extended local request planner now includes RIP-relative literal
inputs and direct tail targets from captured stopped code, retaining the same
image/byte/request limits and checked reader. The prior header example verifies
both formerly missing input pages are requested; seven corrupt range controls
and a mismatched code-pair control reject. These are acquisition candidates,
not proven executed references; the guest never resumes after diagnostics.

The new original-entry result is pending. Complete initialization, graphics,
interactive GTA scene, private playable Telegram delivery, iPhone GTA,120 FPS,
<=10% phone work and five-hour thermal qualification remain unverified. PDF
pages6/9 and the first-original-scene-before-delivery gate remain active.

**15 November — original record-array continuation passed; next header initializer reached.**

`gta-record-array-startup-v1` completed its original-entry run in801.072610 seconds after a287.416979-second host link. With the same four-million post-anchor allowance and global18-billion/1,485/1,500-second limits, it advanced94,161 native-budget units and593 API dispatches:14,503,870,564 units /30,559 dispatches /30,556 handled records. The next explicit live-code coverage stop is `0x14013c00c`. No interpreter, truncated trace, wall-limit stop or game exit occurred. All29,963 prior handled records compare. This advances guarded original startup coverage; it does not complete initialization or show a game frame.

`record-array-api-tail-qualified-v1.json` checks the593 new records against actual allocation/lock/pointer history:85 balanced lock pairs,168 encode and168 decode events,84 heap-size results and three spin-count initializations with their real arguments and captured40-byte outputs. Six altered-record controls reject. `record-array-checkpoint-comparison-v1.json` compares37 common checkpoints: IP/API counts/general registers/flags agree at all37; vectors were captured at only four and agree at all four, including the required14,503,283,610-unit checkpoint. Three captured stack views differ; those bytes remain raw evidence and are not automatically excused or claimed equal. This is a comparison between JSNOW runs, not an independent whole-program Windows oracle.

The final read-only branch acquired three matched title-image pages, charging24,576 bytes. It closed with the public CPU/result/snapshot unchanged and no guest resumption. `header-initializer-investigation-v1.json` records the next403-byte /80-instruction original caller. It sets literal header fields, fills six buffers through original helper `0x1417fa3d0`, and calls/tail-transfers to original bounded-copy helper `0x1417fa8d8`. Their code is captured, but the new caller/helper paths have not been admitted or qualified. No structure name, successful helper response or default input value is invented.

The current object's full2,768-byte extent is available in a matched same-stop page. The DWORD at `0x141f25b28` and bounded source strings at `0x1419c5720` / `0x1419c5730` remain unobserved. The current four-byte feature cell at `0x142f7660c` is2 in a single checked capture; it is not labelled a paired read or proof of subsequent helper execution. Continue actual input acquisition and exact caller/helper qualification before new coverage; the two missing data pages and ranked requirements are recorded in the investigation. The caller/string/error paths cannot be declared verified from the captured code alone.

All original game/asset hashes and frozen runtime semantics/guards remain unchanged. No new phone operation, GTA initialization, graphics, interactive scene, playable Telegram publication,120 FPS, <=10% phone work or five-hour thermal qualification occurred. PDF pages6/9 and the first-original-scene-before-playable-delivery gate remain active. The sole build/run lane is released; no iPhone connection is needed for this next Mac dependency investigation.

**15 November — original record-array routines qualified; fresh continuation building.**

`record-array-qualified-v1` passes sanitized O1/O3 comparisons against the exact original Intel bodies:512 complete-return cases and20 rejected checked cases per optimization. Full8KiB owned objects, untouched gaps, registers, vectors, defined flags, MXCSR and stack compare. The original first routine executes293 instructions; its wrapper including that routine executes311. All124,244 dispatch probes pass at both optimizations; the affected groups compile for ARM64 iOS. These are bounded compatibility checks, not game/phone results.

`gta-record-array-startup-v1` owns the sole build/run lane. It uses the identical qualified optional host/reader as the preceding successful run, adds only the two original bodies, restarts original entry and retains all runtime guards and native limits. The earlier29,963 handled API records must compare. There is no guessed helper return, new API behavior, altered executable/asset, restored checkpoint or skipped original instruction. The actual next result is pending. Initialization, graphics, original scene, playable Telegram delivery, iPhone gameplay and all FPS/workload/thermal gates remain unqualified. PDF pages6/9 still govern delivery.

**15 November — field-reset continuation passed; original32-record initializer reached.**

`gta-field-reset-startup-v1` completed in772.569937 seconds after a235.523966-second host link. It advanced63,224 native-budget units and56 API dispatches to14,503,776,403 units /29,966 dispatches /29,963 handled records. All29,907 prior handled records compare. The current explicit coverage stop is `0x14049e7d0`; there is no interpreter, API truncation, wall-limit stop or game exit. The read-only final branch captured two matched title-image pages, charged16,384 bytes, then closed with CPU/result/snapshot unchanged and no guest resumption.

`field-reset-api-tail-qualified-v1.json` independently checks the new56 records (eight balanced lock pairs,32 pointer events and eight heap-size results against allocation history); four corrupted-record controls reject. `record-array-investigation-v1.json` decodes the next56-byte /14-instruction routine and its79-byte /18-instruction direct wrapper. The first performs32 iterations at156-byte stride; both bodies use existing instruction lowerings and have no external helper/API call. Its maximum required object extent is5,001 bytes; the wrapper extends it to5,088. Only256 initial object bytes were captured: unobserved bytes are not assumed zero, and every runtime read/write must remain checked. The wrapper is captured/referenced but has not been shown to execute.

`gta-record-array-code-v1` adds only these two exact original bodies, replacing their two coverage placeholders and adding30 operations. The new snapshot has124,229 prepared operations and444 windows; old roots and runtime semantics remain unchanged. Independent Intel/state/gap/bounds qualification is underway; no original-entry run with this new coverage has happened yet. Duplicate generated C files were consolidated as byte-identical APFS clones to recover working space while retaining all paths/content. That bounded cleanup was stopped before its inventory target to prioritize the runtime build; its partial receipt and stop record are preserved. All initialization/graphics/scene/package/phone/performance/thermal milestones remain unqualified. PDF pages6/9 and the first-original-scene delivery gate remain active.

**15 November — reached field reset qualified; original-entry continuation running.**

`gta-field-reset-code-v1` admits only the matched original 252-byte / 65-instruction body at `0x14035d0c4`. The prior stale-byte coverage placeholder is replaced; 64 instructions are added. All other earlier operation semantics and 276 prior groups are preserved, one prior group changes and one new group is appended. No new execution root, emitter, API or runtime behavior is added. Both conditional unknown callees remain explicit coverage stops.

The actual input object has 256 zero bytes. Its six pointer conditions therefore predict skipped cleanup calls. The routine also copies a real stack dependency: bits `0x00000001` at entry-RSP minus44, not an invented zero or1.0. `field-reset-qualified-v1` passes original Intel comparisons at sanitized O1/O3: 256 full returns (83 instructions each), 1,536 bounded nonreturning helper handoffs,10 owned guard/access/budget rejection cases and all124,214 routing probes per optimization. The affected groups compile for ARM64; that is compilation, not a phone run. The initial preflight's incorrect assumption about cross-group call syntax was corrected in the test only; its diagnostic is preserved.

`initializer-followup-api-tail-qualified-v1` checks all253 new handled records and20 corrupted controls. `post-stop-reads-qualified-v1` checks119 real-core cases per optimization, including six real pipe/pump integrations; `post-stop-host-qualified-v2` additionally runs the actual optional host branch on the sealed small owned PE, preserves exact default output and verifies explicit read/EOF/state closure. Its reused Win32 backend is uninstrumented; rebuilt core/host/observer/owned code use ASan/UBSan. The v1 owned-host attempt correctly rejected a program/module-name mismatch before guest execution; that failed receipt is retained.

`gta-field-reset-startup-v1` now owns the sole build/run lane. It restarts original GTA entry without a checkpoint or skipped guest work, retaining the four-million post-anchor allowance and global18-billion/1,485/1,500-second bounds. Only the qualified field-reset coverage and optional read-only post-stop diagnostic branch are new. After the final stop, at most32 checked paired title-image reads may be requested within30 seconds; no guest execution resumes afterward. Read candidates are labelled, not claimed to have executed. The next original-entry result is pending. Complete initialization, graphics, first original GTA scene, playable Telegram delivery, iPhone gameplay and all phone/performance/thermal targets remain unqualified. PDF pages6/9 and the original-scene-before-delivery gate still apply.

**15 November — fixed iterator passed; next original routine reached.**

`gta-initializer-followup-v1` completed from original entry in 790.243248 seconds after a 236.076995-second diagnostic relink. It passed the prior fixed-loop budget boundary and stopped at an explicit live-code coverage guard, `JN_PREPARED_CODE_CHANGED` at `0x14035d0c4`: 14,503,713,179 native-budget units, 29,910 API dispatches and 29,907 handled records. This adds 429,569 units and 253 dispatches. All 29,654 prior handled records and the retained two-million CPU/register/flags/XMM checkpoint compare. Raw clock-derived stack equality is not claimed. No interpreter, truncated API trace, global-budget stop or wall-limit stop occurred.

The next original routine has readable matching paired code bytes in the terminal capture. Its arguments, caller, dependencies and the 253-record API tail are under independent investigation before admitting more original code. The frozen runtime, game/assets, stale-byte/permission guards, original-entry execution and global 18-billion/1,485/1,500-second limits remain unchanged. The sole build/run lane is released. This is startup compatibility progress; initialization, graphics, GTA gameplay, playable package delivery, phone execution and the 120 FPS / <=10% / five-hour thermal targets remain unqualified. PDF pages 6/9 and the first-original-scene delivery gate remain active.

**15 November — measured follow-up allowance qualified; diagnostic-only relink running.**

`initializer-iterator-budget-v1/analysis.json` independently derives the actual outer/inner loop state and 415,131 remaining instructions through its registration handoff; 21 corrupted-state controls reject. `initializer-followup-policy-qualified-v1` qualifies a four-million-unit post-anchor allowance with the real frozen core at sanitized O1/O3: old one/two-million checkpoints, exact new end, invalid-policy rejection and owned PE slice/register/memory comparison all pass. The original binary cannot accept this allowance: both its argv parser and host-stage policy cap it at two million. Only those diagnostic gates and retention of the old boundary as a checkpoint change; no frozen generic runtime, game instruction/object or asset changes.

`gta-initializer-followup-v1` owns the sole diagnostic relink/run lane. It reuses all translated objects and the backend, retains the 18-billion global ceiling and 1,485/1,500-second wall/process bounds, and restarts original entry without a restored checkpoint or skipped guest work. The new allowance includes bounded observation beyond the known loop; it does not promise initialization or gameplay. The prior two-million CPU checkpoint and all 29,654 established API records must compare. Raw clock-derived stack cells remain explicit evidence, not blanket equality. No phone operation or gameplay/FPS/thermal milestone is qualified.

**15 November — original initializer passed; fixed-loop observation budget diagnosed.**

`gta-initializer-startup-v1` completed from original entry in 890.373024 seconds after a 244.302183-second link. It advanced 369,389 native-budget units and 69 API dispatches: 14,503,283,610 units, 29,657 dispatches and 29,654 handled records. All earlier 29,585 records compare. No interpreter, truncated trace or wall stop occurred. The actual next stop is `JN_PREPARED_BUDGET` at supported `AND DWORD [RCX],0` (`83 21 00`), `0x1400fc480`; it is neither missing code nor an unimplemented API. Exactly 2,000,000 units have run after the recorded anchor.

The paired constructor capture matches the independent prediction throughout its written-field union and the first 144 captured bytes. Differences begin at offset +0x90, outside that union; no full-256-byte unchanged-object or historical write-order claim is made. Later CPU/XMM state is not compared directly with the transient constructor-return prediction. `initializer-api-tail-qualified-v1` independently checks all 69 new records: locks, encoded pointers, heap-size history and distinct monotonic/RAW clock contracts; 18 changed-record controls reject. Clock values are not a latency or FPS measurement.

The current loop counters establish 40,780 remaining five-instruction callbacks within a fixed iterator. A measured post-anchor observation extension is under review, retaining the same binary, original game, runtime, guards, 18-billion global ceiling and 1,485/1,500-second wall/process limits. This is bounded startup investigation, not completed initialization or gameplay. The next-64 static coverage plan includes conditional paths; a proven zero-store branch skips one apparent gap, so those gaps are not treated as actual reached blockers. No phone or first-scene/package/performance milestone has been qualified.

**15 November — four original initializer functions qualified; GTA replay running.**

The actual stop-time decision cell is zero, and all five paired dependency ranges match. The new preparation includes 330 original bytes / 85 instructions and the exact packed conversion. Sanitized O1/O3 Intel comparisons, rejection cases, dispatch routing and the two affected ARM64 compilation checks pass. Unknown nested behavior remains an explicit stop; no owned test return is substituted into GTA. `gta-initializer-startup-v1` now restarts original entry with unchanged runtime, game/assets, guards and native limits. The next actual boundary is pending. These checks do not establish gameplay or phone performance. PDF pages 6/9 and the first-original-scene package gate still apply. Current evidence and checklist: [initializer report](JSNOW-STARTUP-INITIALIZER.md).

**14 November — paired initializer capture completed; missing conversion qualified.**

`gta-initializer-dependencies-startup-v1` completed its original-entry capture:
all five paired ranges match. The same stop, 14,502,914,221 native-budget units,
29,588 API dispatches, 29,585 handled records and terminal registers/flags/XMM
compare. Host link/run times were 183.155960/720.559405 seconds. This adds live
evidence, not additional startup progress.

`packed-int-float-qualified-v2` qualifies exact `0f5bc0`: sanitized O1/O3 Intel
comparisons, preserved host/guest state, rejected control/encoding cases, five
real generated-core success/guard/budget cases per optimization and ARM64
compilation. It is not yet admitted to original GTA preparation or deployed.
The earlier tiny-owned-PE import-directory failure is preserved, not hidden.

`initializer-dependency-investigation-v1.json` records the now-readable 39-byte
shared helper and actual three scalar values. The next live dependencies are
the eight-byte decision cell `0x142c53a78`, conditional callee `0x1413772a8`
and input object `0x141fcf800`. Their current values/behavior are not known;
no guessed Boolean or successful stub was supplied. Continue their acquisition
and bounded qualification before enabling original helper coverage.

The sole build/run lane is released. Original game/assets, native limits and
the frozen runtime remain unchanged. No original GTA frame, game initialization,
phone gameplay, playable Telegram package, 120 FPS, <=10% phone-use or five-hour
thermal proof exists. PDF pages 6/9 and the first-original-scene gate remain.
Details and current checklist: [initializer report](JSNOW-STARTUP-INITIALIZER.md).

**14 November — next initializer dependencies identified; checked capture running.**

`range-next-initializer-investigation-v1.json` records the reached 137-byte /
34-instruction initializer at `0x140d9f92c`, and two paired original helper
bodies. Only the initializer was actually reached. The first helper needs
unsupported `CVTDQ2PS XMM0,XMM0` at `0x140da65bf`. Both helpers call
`0x14024dee0` with `RCX=0x141fcf800`; its bytes/behavior and three scalar inputs
were not captured. No unknown return is assumed.

`initializer-dependency-qualified-v2` qualifies ten checked post-stop reads
(16,408 bytes), unchanged core state and nine corrupt-record rejections at
sanitized O1/O3. The v1 test-only unused-function build failure is preserved.
`gta-initializer-dependencies-startup-v1` now owns the sole build/run lane,
restarting original entry with unchanged prepared objects/runtime/native limits.
It adds only paired read-only observations, so same-stop evidence is not claimed
as more execution. The exact packed-conversion implementation is written but
has not yet been qualified or admitted to original GTA preparation.

The next gates, source addresses and honest milestone checklist are in
[the initializer report](JSNOW-STARTUP-INITIALIZER.md). PDF pages 6/9 still govern
the first-original-scene and private playable-delivery gates. No GTA scene,
phone gameplay, 120 FPS, <=10% phone-use or five-hour thermal result is verified.
No iPhone connection is needed for this Mac investigation.

**14 November — range continuation completed; next original initializer reached.**

`gta-virtual-range-startup-v1` completed in 728.214063 seconds after a
201.116444-second host link. It passed the previous range/delegation frontier
and reached `JN_PREPARED_CODE_CHANGED` at `0x140d9f92c`. It recorded
14,502,914,221 native-budget units and 29,588 API dispatches: 18,593 additional
units and 341 calls. All 29,244 previous handled records compare; the trace now
contains 29,585 handled records. No interpreter, truncation or wall stop occurred.

The independent `virtual-range-api-tail-qualified-v1` checks the new tail:
55 balanced lock pairs, 92 encode/decode pairs, 46 heap-size results against
actual allocation history, and one critical-section initialization with its
real arguments/output. Nine altered-record controls reject. These validate the
API tail, not the entire allocator callback's unobserved page/header state or
whole-game Windows equivalence. No new API was implemented or faked.

The next initializer's live bytes are readable and match both copies of page
`0x140d9f000`. Its old prepared graph has an explicit coverage stop there.
Its data writes and two direct helpers are being investigated before another
preparation; merely increasing the execution limit would not fix this boundary.
Original game/assets, the frozen runtime and native limits remain unchanged.
The sole build/run lane is released. No first original scene, playable Telegram
package, iPhone GTA, 120 FPS, <=10% phone-use or five-hour thermal proof exists.
The next work still follows PDF pages 6/9 and the first-scene delivery gate.
Details: [virtual dispatch and actual continuation](JSNOW-VIRTUAL-DISPATCH.md).

**14 November — actual child-call state verified; range query qualified; continuation running.**

`gta-virtual-method-startup-v1` passed the earlier caller stop and entered
`0x1412e1978` through its first child call. In 802.573816 seconds it added
exactly 17 native-budget units and no API calls, reaching `0x1412e19ab` ->
`0x1412e5508`. All 29,244 prior handled API records compare. The separate
`virtual-method-transition-qualified-v1` checks all 16 registers, unchanged XMM,
five exact stack writes, unchanged overlapping other stack bytes and a matching
1,024-byte child-object capture; nine altered states reject. The parent's count
and child-pointer cells were not separately captured, and their reads are not
claimed independently verified. This is an entered method, not completed startup.

Additional `virtual-method-return-qualified-v1` covers 672 strict defined-flag
Intel cases, 256 owned post-callback full-return continuations and 224 full
owned TLS-state cases at O1/O3. These close the earlier return/AF/TLS-width test
coverage gaps without changing the runtime or inventing actual callback results.

The actual child target is a 12-instruction, 37-byte unsigned range predicate.
Its terminal bytes match both paired code-page copies. Current captured base,
extent and request predict true; only the next original run can establish its
actual result. `virtual-range-qualified-v1` compares 4,096 original Intel/model
cases and 11 rejected cases at O1/O3, all 124,065 routing probes and the new ARM64
group compile. `gta-virtual-range-code-v1` adds 37 matched bytes and two exact
roots: the reached predicate and the captured conditional `+0x50` callback.
The latter's original guarded body is prepared; it has no whole-function oracle.
All 275 earlier groups and runtime semantics remain unchanged.

`gta-virtual-range-startup-v1` now owns the sole build/run lane. It restarts the
original entry with unchanged native limits, no skipped instructions/checkpoint,
and the same frozen runtime. Its result is pending. No GTA frame, interactive
phone game, playable Telegram package, max-settings 120 FPS, <=10% phone use or
five-hour heat result has been produced. PDF pages 6/9 and the first-original-
scene-before-playable-delivery gate remain. Details and next requirements:
[original virtual-method investigation](JSNOW-VIRTUAL-DISPATCH.md).

**14 November — original virtual method qualified; original-entry replay running.**

`gta-virtual-method-code-v1` adds the exact reached `0x1412e1978` entry using
already admitted bytes. Its 46 instructions/162 bytes are now prepared; all
274 earlier groups, runtime semantics and captured-byte union remain unchanged.
The new graph has 123,805 operations and 275 stable groups. The complete terminal
capture also verifies the caller's eight-byte method pointer; the earlier note
about the smaller probe missing it is corrected below.

`virtual-method-qualified-v1` checks 1,184 bounded original Intel cases, 64 owned
guest-TLS cases and 18 rejection controls at sanitized O1 and O3. All 123,820
routing probes and the new ARM64 group compilation pass. The original method
bytes are unchanged. Owned observation gates stop at calls and never invent
unknown GTA callback/helper results. Post-callback states used by the tests are
owned inputs, not evidence of actual game responses or a complete game oracle.

`gta-virtual-method-startup-v1` now owns the sole build/run lane. It restarts the
original entry using the frozen runtime, unchanged harness and existing native
limits. Only the new entry/group and dispatch entry need compilation; previous
objects are reused with hashes checked. It will compare all 29,244 previous
handled API records. Its actual result is pending. No GTA frame, phone package,
120 FPS, <=10% phone-use or five-hour heat result is being claimed. PDF pages 6/9
and the first-original-scene-before-playable-Telegram-delivery gate still apply.
Details: [original virtual-method investigation](JSNOW-VIRTUAL-DISPATCH.md).

**14 November — reached routine passed; actual virtual-dispatch boundary investigated.**

`gta-object-page-startup-v1` completed original-entry continuation in
834.053386 seconds after a 246.280249-second host link. It passed the prior
`0x140333fd0` routine and recorded 14,502,895,611 native-budget units and
29,247 API dispatches: 18,322 additional units and 476 additional calls.
All 28,768 previous handled API records compare. The new tail is independently
checked against actual allocation/lock/pointer history: 77 balanced lock pairs,
128 pointer encode/decode pairs, 64 heap-size queries and two multimedia-clock
reads. Nine corrupted-record controls reject. Native bounds and the frozen
runtime are unchanged; no original game/asset was modified or checkpoint used.

The new status is `JN_PREPARED_CONTROL` (6), at caller `0x140001346`, targeting
`0x1412e1978`; this is not another stale-byte stop. The original `FF 50 50`
reads an eight-byte method pointer from `[RAX+0x50]`. Its emitted body uses an
eight-byte checked read. The runtime rejects a target absent from the prepared
entry graph before pushing a call frame. No import is missing and the trace is
not truncated; the process did not reach its wall limit.

`virtual-dispatch-target-investigation-v1.json` records the actual boundary.
The target's first 1,096 current terminal bytes match a previously admitted
capture window beginning at RVA `0x12e0dc0`. The target itself is absent from
prepared operations and roots. Bounded decoding finds 46 reachable instructions,
including a direct helper at `0x1412fecb4` and virtual calls through slots
`+0x100` and `+0x50`. It appears to walk/delegate requests to game objects; no
symbolic game-world purpose or callback result is inferred from that structure.
The current terminal target capture is one copy, compared with existing admitted
bytes; it is not described as a new paired capture. Correction after inspecting
the complete terminal capture: although the small final vtable probe has only
32 bytes, `terminalImageObservation.windows` also contains a 512-byte window at
`0x141b4b9f0`. Its `+0x50` cell at `0x141b4ba40` contains
`78 19 2e 41 01 00 00 00`, independently confirming target `0x1412e1978`.

Next requirements, in order:

1. Independently qualify this original method's branches, stack discipline and
   bounded callback handoffs, then admit its exact matched target as a new root.
   Keep unknown callees as explicit stops; never allow arbitrary guest targets.
2. Establish the direct helper's live bytes/prepared coverage and actual virtual
   callback targets/inputs as reached. The current evidence does not establish
   those callback results. Do not invent responses to make initialization pass.
3. Continue actual reached compatibility needs before the separate file/module/
   graphics integration and first-original-scene gate. The seven nearby RVA
   `0x338000` coverage candidates were not this run's actual next boundary.

A three-second, read-only Mac startup sample is saved separately. It identifies
code guards, stack handling and guest-memory lookup as optimization candidates;
no checks were removed and it is not a phone/FPS/power measurement.

This is genuine bounded startup compatibility progress, not completed game
initialization, graphics, interactive GTA, a playable Telegram package or iPhone
deployment. Max-settings 120 FPS, <=10% phone use and five-hour heat remain
unqualified. The cleanup is documented in `Docs/HALLOW-CLEANUP-20261114.md`.
PDF pages 6/9 still require the first original Mac scene before playable delivery.

**14 November — disk recovered; reached field routine qualified and original-entry replay started.**

The authorized cleanup raised available space from 0.38 GB to 2.85 GB during
new preparation/build work. It removed 2,249 unbound Python bytecode caches and
consolidated/compressed 705 generated files. Twenty-one bytecode files bound
into historical receipts were restored exactly and hash-checked. The overlapping
pass free-space totals are not additive. Games, assets, saves, Telegram sessions,
source, raw receipts and signed products remain. Details and receipts:
`Docs/HALLOW-CLEANUP-20261114.md`. The 60 GB request is a cleanup ceiling.

Fresh `gta-object-page-code-v2` succeeds: 123,759 operations, 436 windows and
274 stable groups. It replaces two original coverage stops within the matched
page and adds eight operations without new roots or changed original bytes.
`object-page-qualified-v1` checks the reached three-instruction/seven-byte routine
against Intel and an independent model (4,096 cases and 13 rejected cases at
sanitized O1/O3), all 123,774 dispatch probes and two separate ARM64 group compiles.
That scope does not independently qualify every newly admitted instruction body.

`gta-object-page-startup-v1` now owns the sole build/run lane. Three objects are
newly compiled; 273 are reused with content bindings. The original entry,
frozen runtime, permissions/byte guards and 18-billion/1,485-second/1,500-second/
two-million-follow-up bounds are unchanged. No checkpoint is restored. Its
actual execution outcome is pending. No GTA scene or playable phone package,
120 FPS, <=10% phone-use or sustained-heat result has been produced. PDF pages
6/9 and the original-scene-before-Telegram-publication gate remain in force.

**14 November — combined original-entry continuation finished; next original page under preparation.**

`gta-root-repaired-startup-v1` passed the qualified constructor/initializer repairs
and stopped at the next live-byte coverage boundary, `0x140333fd0`. It recorded
14,502,877,289 native-budget units and 28,771 API dispatches in 782.484229 seconds:
5,340 additional units and 185 additional calls. All 28,583 previous handled API
records compare. The new 185 records pass a separate allocation, pointer and lock
history audit in `root-repaired-api-tail-qualified-v2`; 13 corrupted records reject.
This is bounded startup progress, with no completed initialization or game frame.

The next original routine clears one four-byte object field and returns its
pointer (seven bytes, three instructions). The complete surrounding original
4 KiB page at `0x140333000` matches both copies in the latest capture and both in
the preceding byte-flags capture. Preparing that matched page should reduce
repeated single-entry coverage stops while retaining explicit unsupported paths.
Only the reached routine receives the independent Intel/owned-model comparison;
page admission alone is not Windows-equivalence qualification of every new body.

The first preparation attempt, `gta-object-page-code-v1`, ran out of disk while
writing its manifest. It remains failed evidence and must not be used. The
creator authorized cleanup of unwanted project material up to 60 GB. Regenerable
Python caches are removed and duplicate generated artifacts consolidated or
transparently compressed with hashes preserved. Game, account, save, source and
raw evidence contents are retained. A fresh v2 preparation follows space recovery.

Runtime semantics, original executable/assets, native execution bounds, original
entry and access/stale-code guards remain unchanged. PDF pages 6/9 and the full
pipeline checklist were rechecked. The first original Mac scene still precedes
playable Telegram delivery. GTA graphics/gameplay, iPhone execution, max-settings
120 FPS, <=10% device use and five-hour heat remain unverified; no USB GTA run is
ready. Substantial file/module/graphics integration remains after startup.

**14 November — parallel review found and prepared concrete startup/graphics dependencies.**

Three scoped agents reviewed the continuation, original constructor table and
first-scene path. Their work is now integrated under Codex's sole build/device
ownership. No new original-entry replay has completed since the byte-flag run.

- `captured-startup-qualified-v1` validates the broader candidate's source/capture
  provenance, both sanitized dispatch routes and 127 ARM64 group compiles. It
  retains 1,449 explicit unsupported operations and is not a whole-game oracle.
- The caller of the reached constructor invokes an additional original 153-byte
  companion at `0x140333f10`. Its 29 instructions plus the existing guarded
  32-byte helper pass 512 Intel/independent-model cases and 19 rejections at
  O1/O3 in `companion-object-qualified-v2`. The first fixture incorrectly expected
  its internal `completed` accounting field to stay zero; the final scalar block
  publishes one. The model now checks that actual contract without dropping
  the full CPU-state comparison. Original game/runtime code was unchanged.
- A supposedly uncaptured initializer at `0x1419ae000` is already present as an
  admitted 3,072-byte section-tail fragment in three retained captures. Three
  entry instructions were truncated by artificial preparation-window cuts.
  `gta-captured-root-repairs-code-v2` admits that one matched root and repairs
  exactly those three cuts: 123,751 operations, 437 windows, 273 groups. Its byte
  union is unchanged. A first global rewindow also changed unrelated boundary
  stops; that attempt is retained as failed and excluded. v2 isolates only the
  three complete instructions and preserves other boundaries. Independent
  Intel/model/routing checks are in progress before native replay.
- `original-indexed-input-qualified-v1` validates descriptors for 987 original
  bindings across 161 meshes, with 405 indexed decode cases and 36 rejection
  controls. All original bytes stay intact; actual index ordering is compared.
  It creates no GPU draw. Live ranges, instance state, shaders, constants,
  resource bindings and the native Metal consumer remain unresolved.

The independent first-scene review confirms substantial integration remains:
this GTA startup harness has no graphics/file-provider composition, and the
working Pong D3D path does not yet support GTA's indexed layouts/resources.
These component results do not make GTA gameplay ready or establish its FPS,
power or thermal behavior. PDF pages 6/9 and the original-scene gate remain.

**14 November — reached constructor checked; broader captured startup intake in qualification.**

The completed `gta-byte-flags-startup-v1` original-entry run passed the flag
setter and reached `0x140333e70` in 834.309075 seconds. It records
14,502,871,949 native-budget units, 28,586 API dispatches and 28,583 handled
records: 21,063 more units and 462 more calls. All 28,121 prior records compare.
The separate tail audit checks 66 balanced lock pairs, 132 pointer encode/decode
pairs and 66 heap-size results against actual allocation history; nine altered
records reject. No original GTA scene or graphics initialization was produced.

The reached address contains an original 159-byte object constructor. Its two
existing guarded helper bodies add 44 bytes; none is replaced with a stub.
`large-object-qualified-v1` compares 512 complete original Intel/owned-model
cases at sanitized O1/O3, including every object/stack byte, relative-address
handling, registers and flags; 19 access/code/budget cases reject. Routing and
partial ARM64 compilation pass. The first broad qualification preflight assumed
all old image instructions use captured-byte guards; original-image guards are
also valid. That checker assumption was corrected before any native continuation.
No runtime guard or original instruction was changed by that correction.

`gta-all-captured-initializers-code-v2` prepares 3,836 additional entries from
matching retained constructor-table/code captures. One uncaptured target remains
deferred, and three new entry decodes remain explicit unsupported stops. A first
preparer attempt retained an insufficient four-byte provenance prefix for four
cross-page instructions; v2 verifies the full instruction prefix across both
captured pages. The original bytes and decoder were not changed. The isolated
opt-in static preparation cap is 131,072; default and native bounds stay intact.

`gta-captured-startup-code-v1` combines those entries with the checked reached
constructor: 123,697 operations, 433 windows and 271 groups. Existing supported
semantics and source bodies stay intact; it retains explicit unsupported paths.
Its provenance/routing/ARM64 compilation checks are running in the sole build
lane. This preparation is not an execution result, a Windows-equivalence proof,
a completed GTA bake or a playable package. It is intended to reduce serial
single-entry preparation without inventing game behavior.

PDF pages 6/9 and the current pipeline checklist were rechecked. The first
original scene still precedes private playable Telegram delivery; GTA iPhone
play, 120 FPS, <=10% device use and five-hour heat remain unqualified. No phone
operation is ready. Completed generated sources were shared/compressed with
content hashes preserved to reclaim space; game/account data were untouched.

**14 November — object-reset wrapper passed; low-byte setter qualified.**

`gta-object-clear-startup-v1` reached `0x1412a94c0` in 716.613343 seconds with
14,502,850,886 native-budget units, 28,124 dispatches and 28,121 handled records.
It passed the checked object reset and advanced 9,903 units/266 calls. All
27,855 prior records compare. Its 38 lock enter/leave pairs, 76 pointer encode/
decode pairs and 38 heap-size queries pass the separate tail audit; nine
corrupted-evidence controls reject. No actual game frame was produced.

The next original routine contains seven instructions/25 bytes: clear/set
object flags, modify only R8B and store the original XMM1 low float bits. All
upper R8 bits and other XMM state remain intact. `byte-flags-qualified-v1`
compares 65,536 original Intel/owned-model cases at sanitized O1/O3, 14 rejected
access/code/budget cases, all 60,077 routes and a separate ARM64 group compile.
The logical operation's undefined AF is excluded from its flag assertion;
defined arithmetic flags and preserved control bits remain checked.

`gta-byte-flags-startup-v1` owns the sole build/run lane with unchanged original
entry, runtime, harness and native bounds. No guest checkpoint or skipped
original instruction is used. Its actual next stop is pending. First original
scene, playable Telegram package, GTA on iPhone, 120 FPS, <=10% device use and
five-hour heat remain unqualified. Pages 6/9 and the current checklist govern.

The read-only constructor coverage assessment finds 8,062 table slots (one
NULL), 4,224 prepared entry instructions and 3,837 missing entries. Of those,
3,836 target pages match two retained captures; one target page is missing.
These are code-coverage counts, not an overall game completion percentage.
No additional roots or compiler/native limits were changed by this inspection.


**14 November — six-record initializer passed; checked pointer cleanup qualified.**

`gta-six-record-startup-v1` passed the original six-record initializer and reached
`0x140396ef8` in 735.496468 seconds. It recorded 14,502,840,983 native-budget
units, 27,858 dispatches and 27,855 handled API records: 10,825 more units and
189 more calls, with all 27,666 earlier records compared. The new calls are 27
balanced lock enter/leave pairs, 54 pointer encode/decode pairs and 27 heap-size
queries. Their separate audit passes and rejects nine corrupted-evidence cases.

The reached wrapper and connected helper (107 bytes/33 instructions) inspect
object pointers, optionally mark a referenced object, and clear fields. Actual
pointer inputs are not all captured, so NULL is not assumed. The remaining
external cleanup callee retains a real explicit stop. `object-clear-qualified-v1`
checks 256 full original Intel/owned-model cases including pointer aliases,
32 bounded external handoffs, 16 rejected access/alignment/code/budget cases,
all 60,071 routes and separate ARM64 compilation at sanitized O1/O3. The final
aligned SIMD write still rejects unaligned destinations. No API result is faked.

`gta-object-clear-startup-v1` now owns the sole build/run lane. It reuses the
unchanged runtime/harness and original entry, bytes, access/code guards and native
limits, without a guest checkpoint. Actual continuation remains pending. This
is startup compatibility, not completed initialization, GTA graphics, a playable
Telegram package, GTA on iPhone or performance/thermal qualification. The PDF's
first original Mac scene is still required before prepared package publication.


**14 November — nine-record reset passed; next six-record routine qualified.**

The completed `gta-array-reset-startup-v1` original-entry run reached
14,502,830,158 native-budget units, 27,669 API dispatches and 27,666 handled
records in 759.057332 seconds. It passed the connected reset and continued by
737 units/14 calls. All 27,652 earlier records compare. The 14 new calls are
separately checked against real lock/pointer/allocation history; nine corrupted
evidence controls reject. No original executable, asset, runtime semantics,
permissions, stale-code guard or native execution bound was changed.

The next actual coverage stop is `0x14046d668`: a 64-byte/17-instruction routine
that initializes six records from a four-byte inherited stack value and clears
other fields. The value is read from the game's actual stack, never substituted
with zero or an invented default. `six-record-qualified-v1` compares 256 complete
cases against both original Intel instructions and an independent memory model
at sanitized O1/O3, including unusual float bit patterns, adjacent bytes,
register/XMM state and unchanged stack contents. Fourteen denied-access/code/
budget cases reject; all 60,039 routes and partial ARM64 compilation pass.

`gta-six-record-startup-v1` now owns the sole build/run lane and restarts original
entry using unchanged runtime, harness and native limits. It restores no guest
checkpoint and skips no original instruction. This remains startup work. Game
initialization, first original scene, private playable Telegram delivery, GTA on
iPhone, max-settings 120 FPS, <=10% whole-phone usage and five-hour heat are not
qualified. The user reconfirmed correctness and the complete experience take
priority over shortcuts. PDF pages 6/9 and the first-scene gate remain in force.


**Current readiness — GTA gameplay has not been delivered.**

The latest completed original-entry run is `gta-byte-flags-startup-v1`. It
passes the flag setter, compares all 28,121 earlier API records and adds 462
separately audited calls. It stops at `0x140333e70`. The reached and companion
constructors, captured initializer batch and narrow boundary repairs are now
qualified within their stated scopes. `gta-root-repaired-startup-v1` is building
and will restart original entry at unchanged native bounds; its result is pending.

This remains an unfinished compatibility prototype. Complete initialization,
GTA graphics, original interactive gameplay, a playable Telegram package and
GTA on iPhone remain unverified. Max-settings 120 FPS, <=10% whole-phone usage
and five-hour thermal stability have no supporting GTA result. Startup checks
establish neither an imminent release nor a delivery date. No USB GTA gameplay
test is ready. Older dated entries below are historical observations, not
current lane status.

**14 November — actual TLS routine passes; original flag helper qualified and replaying.**

`gta-tls-slot-startup-v1` finished in 702.459690 seconds with 14,502,798,197
native-budget units, 27,477 API dispatches and 27,474 handled records. It
advanced 33,334 units and 174 calls. All 27,300 earlier API records compare.
The real thread-local reads passed using existing guest state; no replacement
TLS value or new runtime API was supplied. Original entry, bytes, permissions,
stale-code checks and native bounds remain intact. This is startup progress,
not a scene, graphics initialization or GTA phone run.

`tls-slot-api-tail-qualified-v1` checks all 174 new calls: 36 balanced lock
enters/leaves, 40 pointer encodes/decodes, 20 heap-size results matching actual
allocation history, and two `timeGetTime` calls. The retained clock returns a
zero-extended DWORD, has no arguments/output buffer, and preserves the service's
last-error state. Six retained multimedia ticks are ordered with 32-bit wrap
allowed; equal ticks are valid. Thirteen corrupted-evidence cases reject, and
owned changed-secret/unused-input/valid-wrap cases pass. No new API is implemented.

The next actual coverage stop is `0x140efa30c`. Its complete ten original bytes
are three instructions: set EAX to `0x0000ff7e`, AND the word at object+98 with
AX, and return. Bits 0/7 are cleared; the rest of that 16-bit field is preserved.
The actual field is zero, so an unchanged field on this input would not itself
be an independent write witness. `gta-word-mask-code-v1` admits only those ten
paired bytes, retaining old supported bodies, assets, roots and runtime.

`word-mask-qualified-v3` passes at O1/O3 with ASan/UBSan: 256 complete original
Intel comparisons cover mask values, flags, unaligned fields, neighboring bytes,
registers and stack return; 12 invalid access/code/budget cases reject. All
59,924 routing checks and the separate partial ARM64 group compile pass.
The first two attempts retain fixture-only extraction/denial-model failures:
a tiny inline group had no helper-body marker, and the denial callback allowed
a writable pointer despite denied reads. Both fixture issues were corrected;
no runtime behavior or compiler warning was suppressed.

`gta-word-mask-startup-v1` now owns the sole lane and restarts original entry.
The combined comparator passes preflight against all 27,474 established records.
Native 18-billion-unit/1,485-second/1,500-second/two-million-follow-up bounds
remain unchanged. The 900-second allowance is compilation/linking only.
Its actual next stop is pending. No phone connection is needed for this stage.

Startup completion, first original scene, private playable Telegram package,
iPhone GTA, 120 FPS, <=10% whole-phone use and five-hour heat remain unqualified.
PDF pages 6/9 and the first-scene-before-upload gate still govern the work.


**14 November — original cleanup passes; TLS-slot routine qualified and replaying.**

`gta-cleanup-wrapper-startup-v1` finished in 1,409.056997 seconds, within the
unchanged native bounds. It reached 14,502,764,863 native-budget units, 27,303
API dispatches and 27,300 handled records: an increase of 4,769 units and 266
calls. All 27,034 earlier records compare. Original entry, executable/assets,
runtime, live-byte checks and safety limits remained intact. No interpreter,
checkpoint, skipped guest instruction or game frame was used/produced.

`cleanup-wrapper-api-tail-qualified-v1` checks all 266 new records: 40 balanced
lock enters/leaves, 74 pointer encodes/decodes, 37 heap-size queries matching the
actual allocation history, and one lock initialization with spin count 1,000.
Twelve altered-evidence cases reject, including lock bytes/result, pointer
encoding, heap size/flags and stack-slot addresses. No new API was implemented.

The next actual stop is `0x1402bad58`. Its paired 129 bytes contain 35
instructions: read the module TLS index at `0x142f75b60`, get the guest TLS
array through `GS:[0x58]`, read the module block's offset `0x190`, and process
three object slots. A NULL context clears a slot; a non-NULL context and slot
call the real `0x1412eb86c` fixup and add its result. The actual three slots at
`0x141fdc1b8` are zero, so successful TLS reads cannot reach that external call
on these inputs. Actual TLS index/array/block values were not captured; do not
assume them, inject replacements or suppress an access failure. The optional
fixup's live code is missing, so its explicit coverage stop remains intact.

`gta-tls-slot-code-v1` adds only the 129 paired bytes, preserving earlier
supported code/assets/runtime: 59,907 operations, 425 windows and 1,505,880
captured bytes. `tls-slot-qualified-v2` passes at O1/O3 with ASan/UBSan: 128
complete owned-model loop cases, 128 original Intel iteration-slice cases,
96 bounded non-NULL fixup handoffs and 15 access/code/budget rejection cases.
All 59,922 routing checks and the separate ARM64 group compilation pass.
The Intel oracle covers only the original 34-byte unsegmented iteration slice,
with a fixture return at its boundary; it is not a full-routine Intel/Windows
oracle. No host GS base or original game byte is changed. The v1 fixture's
unused dispatch label was removed with warnings still fatal; its failure remains.

`gta-tls-slot-startup-v1` owns the sole build/run lane and restarts original
entry using the same native bounds. Its comparison composes the established
27,034-record checks and the new 266-record audit. The cache selector now uses
the actual cleanup parent manifest. Only the compile/link timeout is 900 seconds,
justified by the prior 527.905455-second link and recorded active ThinLTO work;
the 18-billion-unit, 1,485-second native, 1,500-second process and two-million
follow-up limits are unchanged. The next actual result is pending.

Startup completion, first original scene, private playable Telegram delivery,
iPhone GTA, 120 FPS, <=10% whole-phone use and five-hour thermals remain open.
PDF pages 6/9 and first-scene-before-upload remain the path. USB is not needed yet.


**14 November — original reset verified; cleanup wrapper qualified, replay in progress.**

`gta-inactive-reset-startup-v1` finished in 632.221449 seconds with
14,502,760,094 native-budget units, 27,037 API dispatches and 27,034 handled
records. It advanced 45 units and no API calls. All 27,034 earlier API records
compare. Original entry, byte guards, runtime and execution limits stayed intact.
The next coverage stop is `0x14019f314`; no game frame was produced.

`inactive-reset-path-audit-v1.json` checks the exact 45-instruction path through
the reset, tail and retained callers against actual registers, flags, XMM state,
selected stack writes and 108 observed object bytes. Retained stack return tokens
establish both caller continuations. The observed NULL pointer and inactive tag
establish the two selected branches. The instruction count equals the measured
increase; the caller's two `0.5` values also match. Nine audit regressions pass,
including rejection of altered counts, state, code and return tokens. This is a
bounded consistency check, not a complete Windows oracle.

The reached 93-byte cleanup wrapper clears object and home-space fields,
conditionally calls `0x14056a3fc`, invokes the qualified reset and calls the
existing free routine. Its observed object has NULL pointers at offsets 0/80,
a zero optional index at 68 and tag `0xffffffff` at 52. Its precise game-specific
purpose remains unknown. The optional nonzero-index callee lacks a live code
capture; it retains an explicit stop, with no invented return.

`gta-cleanup-wrapper-code-v1` admits only those 93 matched original bytes:
59,873 operations, 424 windows and 1,505,751 captured bytes. Earlier supported
bodies, assets, runtime and entry roots remain intact. At each of O1/O3 with
ASan/UBSan, `cleanup-wrapper-qualified-v1` passes 128 complete NULL-branch cases
against original Intel instructions, 128 bounded handoff cases and 15 rejected
access/code/budget cases. The complete fixture includes the inherited reset/tail
and original NULL-free path. All 59,888 routing checks and the separate partial
ARM64 group compilation pass. Unknown callees are neither executed nor given
synthetic results. This qualification is not the actual GTA continuation.

`gta-cleanup-wrapper-startup-v1` owns the sole run lane. Its host link finished
in 527.905455 seconds, and original entry is running without a guest checkpoint
or changed native bounds. The next actual stop is pending. The separate
`cleanup-wrapper-cache-binding-v1.json` checks all 137 reused object inputs
against the actual parent sources/assets and object hashes. The inherited cache
selector rebuilt one unchanged group conservatively; no reused input mismatch
was found. Cache modes are mixed: 27 bitcode and 114 native objects in this link.
The recorded link sample shows ThinLTO optimization/code generation. Do not
change the sealed active script during this run.

Startup completion, the first original scene, private playable GTA delivery
through Telegram, iPhone GTA, 120 FPS, <=10% whole-phone usage and five-hour
thermal qualification remain open. PDF pages 6/9 and first-scene-before-upload
continue to govern this work. No iPhone connection is needed for this stage.

**14 November — inactive reset and tail qualified; original-entry replay building.**

`gta-inactive-reset-code-v1` has59,845operations/424windows/1,505,658captured
bytes, adding only the two paired spans(157bytes) at0x14019f374and0x14019f6e0.
Forty-three selected instructions cover the observed NULL/inactive path;
three new external placeholders remain explicit code-window stops. Existing
supported operations, scalar bodies, assets, entry roots and runtime stay intact.

`inactive-reset-qualified-v2` passes O1/O3 ASan/UBSan:128complete closed reset/
tail cases match exact original Intel instructions,48external handoffs keep real
arguments/return tokens without executing or returning from unknown callees,
and12invalid access/code/budget cases reject. All59,860dispatch checks and the
partial ARM64group compile pass. The earlier v1 fixture had a duplicate stack
callback and one unused handoff label; both were corrected with warnings still
fatal. Frozen runtime header identities match the qualification's headers.

`gta-inactive-reset-startup-v1` owns the sole build/run lane. Its comparison uses
the established27,027-record checks plus the separately qualified seven-call
registration tail, covering27,034records without loading the recursive history.
It restarts original entry, restores no guest checkpoint, reuses the qualified
backend and retains every native bound. An initial preflight caught the older
read-only capture proof's27,027-record scope being mislabeled27,034; that check
was corrected before creating output or compiling/running the game. The actual
next boundary is pending. No scene, playable GTA package, phone gameplay,120FPS,
10%phone-usage or sustained-heat milestone is complete.

**14 November — actual scalar routines pass; next original object reset identified.**

`gta-scalar-setting-startup-v1` completes in702.265477seconds with
14,502,760,049native-budget units/27,037dispatches/27,034handled records.
This advances165units/7dispatches from the previous original stop, with all
27,027earlier API records compared. `scalar-setting-api-tail-qualified-v1`
audits the seven new calls: one balanced lock enter/leave, two pointer decodes,
two encodes and one HeapSize matching the actual4KiB allocation history.
No new Windows API implementation, skipped instruction, restored checkpoint,
original-file patch or execution-limit change was used. The sole lane is released.

`scalar-setting-stop-inspection-v1.json` retains the next CODE_CHANGED boundary
at0x14019f374. Its paired code shows a97-byte reset that tail-jumps into a
60-byte helper at0x14019f6e0(43instructions across both). The current object at
0x141fde370has aNULLfirst pointer and tag0xffffffffat+52. On these actual inputs,
the code skips its external cleanup/conditional calls, fills sentinel fields
(including-10.0and-1.0bit patterns), sets the tag to-1and returns. Non-NULL/tag1
paths have real external callees; their return behavior is not established and
must remain bounded handoffs until qualified. This makes exact reset/tail
coverage the next justified implementation, with an independent Intel oracle
for closed paths and guard/access/unknown-target rejection checks.

The earlier read-only capture also has a separate full snapshot comparison:
37representative register/flag/XMM/IPstates compare;509readable windows match
exactly. Remaining changed words are tied to actual recorded clock outputs or
the original clock/ID/stack-derived cookie; no raw data was rewritten. This is
not a whole-Windows oracle or a game/performance result.

Original GTA startup is still incomplete. No original scene/frame, playable
GTA Telegram package, iPhone GTA,120FPS,<=10% phone usage or five-hour heat
qualification has been produced. PDF pages6/9 and the original first-scene
before private playable upload gate remain the selected path.

**14 November, 12:16 IST — original scalar-setting wrapper qualified; fresh continuation building.**

`gta-scalar-setting-code-v1` contains59,800operations/422windows/1,505,501captured
bytes. Only184newly selected live bytes are added: the112-byte wrapper and
72-byte scalar helper. Its conditional dispatch discovers41instructions from
an already admitted page; every byte also matches the new paired capture.
All previous supported operations/scalar bodies remain preserved; only the
reached guard at0x14019f2a4is replaced. No original file, runtime or entry root
changes. This preparation is not completed game initialization.

`scalar-setting-qualified-v3` covers87original instructions. O1/O3 ASan/UBSan
runs each pass64complete wrapper cases against exact original instruction
bytes in a relocated private Intel test image,8bounded indirect handoffs and
10explicit rejected cases. All59,815dispatch checks pass; ARM64group compilation
also passes. Ordinary tag-zero returns execute the actual conditional routine;
other targets remain handoffs and receive no invented return. The first two
qualification attempts retain their fixture-only missing-stack-callback and
pointer-arithmetic sanitizer failures. Those fixture errors were corrected;
compiler warnings and sanitizers remain enabled. The two included runtime
headers match the frozen replay runtime in a separate binding receipt.

`gta-scalar-setting-startup-v1` now owns the sole lane:3translation objects
rebuild,136reuse; the qualified non-LTO backend object is reused. The replay
starts original entry, restores no guest checkpoint and retains18billion-unit/
1485-second native/1500-second process/2million post-anchor limits. Its actual
next boundary is pending. PDF first-scene-before-private-upload and all later
GTA phone/120FPS/10%/five-hour-heat gates remain open.

**14 November — next dependency capture validated; scalar-setting coverage in preparation.**

`gta-object-dependencies-startup-v1` completed its original-entry execution in
693.252516seconds at the unchanged14,502,759,884-unit stop. All five ranges
have matching readable copies. `object-dependency-capture-validation-v1.json`
compares all27,027API records, with final registers/flags/XMM unchanged. This
adds observations, not execution coverage. The original raw receipt retains a
reporting `StopIteration`: its older recursive checker expected the reused
backend's historical compile command. That historical comparison attempt also
exceeded a sensible memory footprint on this8GB Mac and was stopped. The new
bounded comparator validates each actual record directly, allowing only checked
process pointer encodings, clocks and explicitly unused ABI fields;11regression
cases pass. No raw trace or old receipt was rewritten and no game replay was
needed to correct the reporting step.

The paired inputs are1.0and0.1and five zero-valued64-bit template words.
`object-dependency-investigation-v1.json` decodes the19-instruction first callee
and41-instruction conditional callee. The first compares/updates a scalar and
selects a shared minimum; the second may dispatch indirectly according to its
object tag. Their game-specific purpose is not established. The old decoder's
`allowed` flag is separate from current native-emitter support, so it cannot
by itself prove an unsupported instruction. Nine inspector regressions cover
calls, branches, loops, missing bytes and that distinction.

Next admit only the actual112-byte wrapper and72-byte scalar helper, qualify
finite-value calculations and original guard/access failures, then restart
original entry at the same bounds. NaN/denormal/nondefault-MXCSR cases retain
the existing explicit floating-point stops. No speculative API or callee return
is supplied. Original startup, first scene, playable Telegram delivery, iPhone
GTA,120FPS,<=10% phone usage and five-hour heat remain unqualified. PDF pages6/9
remain the selected native baked-package path; no USB connection is needed yet.

**14 November, 11:19 IST — real object-prefix handoff verified; next constructor dependencies remain unknown.**

`gta-object-reset-startup-v2-awake-retry` is sealed: **14,502,759,884native-budget
units /27,030API dispatches /27,027handled trace records**, with **all27,027prior
records compared**. It advances **12units /0dispatches** beyond the vector run,
in **890.105488seconds** of uninterrupted execution. It reuses the exact sealed
host binary; no rebuild, guest checkpoint, skipped instruction, original-file
patch or limit increase occurred. The earlier sleep-interrupted attempt remains
a separate wall-bound receipt and supplies no new-coverage claim.

Original GTA executes the109-byte routine's **first12instructions**, then reaches
its real nested call at **`0x14019f2a4`**. RCX=`0x141fe5cc8`(object+24),RDX=0,
RSP=`0x7000fed8`; nested return=`0x140433138`,saved RBX=`0x141fe5cb0`,outer return=
`0x14042e738`. These match the independent bounded-handoff test. The observed
256-byte object window is unchanged: the zeroed fields were already zero. That
is consistent with the prefix, not an independent write witness or completed
constructor. Its remaining17instructions have not run on this actual path.

The next paired112-byte wrapper decodes to27instructions. It loads one of two
scalar constants, calls`0x1401d45ac`, conditionally calls`0x1413047d0`according to
returned AL, and copies five64-bit template values into the object. Neither
callee is prepared. Only one live capture exists for the second; the first,
both scalar inputs and40-byte template are absent from the retained views.
No correct callee return or object behavior is established yet. No new Windows
API implementation is justified by this stop.

`object-reset-progress-boundary-investigation-v1.json` records the handoff,
matched bytes, decoded references, snapshot limits and ranked requirements.
`object-reset-next-dependency-plan-v1.json` specifies **five live ranges /two
copies each /16,480bytes**, with unchanged-CPU and matching-copy checks. This
capture plan is prepared; its collector is not yet implemented. Implementation
of unknown game behavior stops here until that evidence is obtained.

The read-only inspection commands pass on sealed results. Generated research
files were transparently compressed across382files, reducing their recorded
allocated blocks by549,634,048bytes; content SHA-256,modes and timestamps remain
unchanged. Observed free space afterward is3,414,233,088bytes(affected also by
system allocations). Original game and account files were not selected.

This is narrow, genuine original-startup coverage progress. Startup is incomplete;
complete initialization, graphics, original GTA frames, interactive or extended
play, playable Telegram delivery, iPhone deployment,120FPS,<=10% phone usage and
five-hour heat qualification remain open. PDF pages6/9 remain the governing
first-scene-before-upload path. No iPhone connection is needed for the next
read-only Mac dependency capture.

The next work is deliberately limited to these dependencies:

| Priority | Expected original behavior | Current JSNOW boundary | Smallest justified next step and independent check |
|---|---|---|---|
| 1 | Read original callee bytes and scalar/template data from the game image. | First callee and constants have no live capture; the second callee has a single copy. | Collect paired 4KiB pages at RVAs1d4000and1304000,4bytes each at19c4e98and19c4e78,and40bytes at2c528b0. Check exact ranges, differing-copy rejection, read/access failures and unchanged CPU/result/snapshots. |
| 2 | Select the original scalar input and make the first Win64 call; obey its actual AL result. | The112-byte wrapper is captured but unprepared, and the callee contract is unknown. | After intake, qualify literal guarded instruction bodies, both EDX input paths and the real first-call handoff with controlled data. Compare scalar bits, registers, flags, stack and rejected permissions/budgets independently. Do not invent the return value. |
| 3 | Execute both reached game callees and copy the original template values. | Neither callee is prepared or independently understood; no new import failure is observed. | Inspect their real control flow and inputs. Implement only understood reached instructions/services, test original closed paths or SDK/API contracts, then restart original entry and retain the whole prior prefix. |

In simple language: JSNOW can now read another small part of GTA's own program.
It reaches the next page and stops safely because the required functions and
values have not yet been checked. This is still the game's startup, not a game
world or a completed playable package. A changing address alone is not the proof;
the original bytes, independent instruction checks, exact call frame and preserved
API prefix support this limited result. They do not establish Windows equivalence
for the entire game.

Repeat the sealed audit into a fresh file:

```sh
python3 Scripts/inspect_jsnow_original_boundary_v9.py \
  --output Reports/local/jsnow-gta-intake-20261109/object-reset-investigation-NEXT.json
```

A fresh original-entry retry can reuse the existing qualified binary, with the
same limits, after the Mac is awake with its lid open:

```sh
python3 Scripts/retry_jsnow_object_reset.py \
  --output Reports/local/jsnow-gta-intake-20261109/gta-object-reset-startup-NEXT
```


**14 November, 10:51 IST — host sleep interrupts replay; reuse the sealed build.**

`gta-object-reset-startup-v1` did not reach the new routine. It stopped at its
unchanged wall limit during the earlier unpacking prefix:5,116,027,904budget units,
25handled API records, resume`0x1431ff6a2`. Those25records are literally equal to
the verified run's prefix. The Mac power log records sleep on battery, including
a1,224-second maintenance-sleep interval and a later LidOpen wake. The401.197260
Python-monotonic elapsed value is not a comparable uninterrupted startup timing.
`object-reset-host-sleep-v1.json` retains the power rows and prefix comparison.
No new object-reset execution or regression is claimed from this interrupted run.

`retry_jsnow_object_reset.py` verifies and reuses the sealed host binary, source,
backend object, prepared manifest and existing qualifications. The fresh retry
restarts original entry and restores no guest state, with no recompilation or
execution-limit changes. Its raw command list contains only the fresh execution;
a separate bound build-provenance file and disclosed comparison view retain the
previous compile commands as provenance, never as newly executed work.
`gta-object-reset-startup-v2-awake-retry` is pending. Keep the Mac lid open during
this run; an iPhone connection is still not required. No gameplay,120FPS,<=10%
phone-usage or long-session heat milestone has been achieved.


**14 November, 10:09 IST — object-reset coverage qualified; original-entry replay.**

`gta-object-reset-code-v2` adds only the paired109-byte routine, with29new
operation records,420windows/1,505,317captured bytes and136dispatch groups.
Original assets, earlier scalar bodies, roots, runtime and instruction semantics
stay unchanged. v1preserves a rejected old guard assertion; it is not a usable
preparation. `object-reset-qualified-v2` checks59,729routes and128closed-branch
Intel cases,32bounded real-callee handoffs and12rejected behavior cases at each
ofO1/O3 with ASan/UBSan. Ten altered-preparation controls are rejected, and ARM64
compilation passes. The first qualifier retained an explicit scope assertion
failure: its isolated wrapper needed an entry-stop label for the newly grouped
callee. The v2fixture supplies only that bounded stop. Actual prepared code still
retains its live guard/unsupported boundary; no callee is replaced or returned from.

`object-reset-api-tail-qualified-v1` checks the45new recorded calls and12altered
controls, retaining actual heap history, pointer encoding and ordered counters.
`gta-object-reset-startup-v1` now restarts original entry with this coverage. Its
comparison requires all27,027earlier recorded calls; that original replay is
still pending. The same18-billion/1485-second/1500-second limits, observer,
registry backend, separateO3backend object mode and byte permissions remain.
PDF pages6/9 were rechecked directly. This remains first-scene preparation,
with no original GTA frame, playable Telegram package, phone/FPS/thermal result.


**14 November, 09:59 IST — original GTA passes the vector stop; next object routine identified.**

`gta-unpack-high-startup-v1` is sealed: **14,502,759,872 native-budget units,
27,030 API dispatches and 27,027 handled trace records**, in **669.326685 seconds**
of native execution. Its comparison retains **all 26,982 prior API records**.
It advances 6,493 units and 45 dispatches beyond the prior registry run, with the
same runtime, original entry, observer, memory permissions, byte guards and
18-billion/1485-second/1500-second limits. The host link took 224.891434 seconds;
three translation objects were built and 134 reused. No new import failure,
truncated trace or execution-wall stop is reported.

The actual next stop is CODE_CHANGED10 at **`0x140433110`**. The old preparation
explicitly required a live code window there; original execution reaches paired,
identical captured bytes beginning `40534883ec20`, rather than its old placeholder.
The existing guarded call at `0x14042e733` targets this address, and the retained
stack return is exactly `0x14042e738`. This is a real next coverage requirement,
not a reason to disable stale-byte checks or patch the executable.

The exact 109-byte routine decodes to 29 instructions. It clears object fields
and sets sentinel values; the full object type is unknown. With observed DL=1,
it takes a conditional nested call from `0x140433133` to `0x14019f2a4`, passing
object+24 and zero as its first two arguments. That callee is not prepared and
its live bytes have not been independently captured. No implementation or
successful return will be invented for it. The new 45-call tail comprises six
each of lock-enter/leave/HeapSize, twelve each of EncodePointer/DecodePointer,
and three performance-counter calls; all are handled. Its independent signature
check precedes the next replay.

Next: admit only the paired routine bytes, preserve all earlier operation bodies
and original guards, qualify the closed DL=0 path against Intel and the actual
DL!=0 handoff, then restart original entry. Investigate the callee when actually
reached. The static matrix-store interpretation remains an inference, not a
rendering result. This is genuine narrow startup compatibility progress; complete
initialization, graphics, original GTA frames, playable Telegram delivery, phone
play, 120 FPS, <=10% phone usage and long-session heat remain unqualified.
No iPhone connection is needed for these preparation steps.


**14 November, 09:35 IST — reached vector instruction qualified; fresh GTA replay.**

The `UNPCKHPS xmm1,xmm3` stop now has an original offline implementation in
`Scripts/jsnow_unpack_high.py`. It interleaves the two high 32-bit lanes from
both registers through a temporary, including source/destination aliasing.
`unpack-high-qualified-v1` passes 5,120 state cases and 640 alias cases at each
of O1/O3 against Intel instructions, with ASan/UBSan, flag/MXCSR and unrelated
state preservation. All 64 unprefixed low-register forms qualify; memory,
extended-register and unsupported prefixes remain rejected or retain their
previous behavior. ARM64 compilation passes; this is not a phone run.

`gta-unpack-high-code-v2` replaces exactly one previously unsupported original
instruction and adds 38 captured successor instructions. It preserves 59,646
other operation records, 44,621 scalar bodies, 133 prior groups, original assets,
419 captured windows and all entry roots. The preparation qualifier checks
59,700 routes at O1/O3, retained core guards and ten altered-evidence rejections.
`unpack-high-api-tail-qualified-v1` checks the next 317 successful API records,
including the observed HeapReAlloc signature, returned range and allocation
history, with 13 altered-record rejections. It does not establish unobserved
copied memory contents or whole-Windows equivalence.

The first preparation attempt hit insufficient disk space and remains an
INCOMPLETE receipt. Only its zero-byte incomplete image was removed. Transparent
APFS compression then reclaimed 3,834,814,464 allocated bytes from generated code,
receipts, observations and binaries, with unchanged logical SHA-256 and modes;
original game/account data were preserved. Ledgers are in
`Reports/local/jsnow-storage-compression-20261113/unpack-high-space-recovery-v*.json`.
The fresh preparation completed without changing the implementation.

`gta-unpack-high-startup-v1` restarts original entry, retaining the qualified
registry backend and its separate O3 object mode. Only changed translation units
are rebuilt. The existing 18-billion budget, 1485-second native/1500-second
process limits, byte guards, guest permissions and observer remain unchanged.
Its comparison must retain all 26,982 earlier API records; its outcome is still
pending. PDF pages 6/9 and the full-pipeline checklist were rechecked.

This repairs an actual startup dependency toward the PDF's original first-scene
smoke gate. Game initialization, graphics, gameplay, private playable Telegram
package, iPhone deployment, 120 FPS, <=10% usage and five-hour heat qualification
remain unverified. No USB connection is required for this replay.


**14 November, 01:37 IST — GTA passes65thlock; next actual boundary is UNPCKHPS.**

`gta-critical-registry-startup-v2-separate-object` is sealed with the growable
registry: **14,502,753,379native-budget units /26,985API dispatches /26,982handled
records**, in **764.456443seconds**. All **26,665earlier successful records** compare,
and call26,666(the former65thlock failure) now returns1 with the actual40-byte
initialized object. It advances8,522units /316dispatches. This verifies the resource
repair against original GTA startup, beyond the standalone fixtures. The private
backend object compiled in14.985679seconds; the revised link completed in356.048604
seconds. All136prepared translation objects were reused. Original files, memory
permissions, stale-code checks, native limits and the read-only observer stay intact.

The next actual stop is **UNSUPPORTED9 at`0x141364ebb`**, original bytes`0f15cb`:
legacy `UNPCKHPS xmm1,xmm3`. The prepared manifest explicitly marks that instruction
unsupported, with the matching byte guard. No missing import/library or execution
wall/trace limit is reported; every recorded API before this stop is handled.
This instruction interleaves the high32-bit lanes of two vector registers; the
expected result uses original destination/source lanes2and3. It does not calculate
a frame or establish graphics initialization. Its semantics were checked against
[Intel's instruction reference](https://www.intel.com/content/dam/www/public/us/en/documents/manuals/64-ia-32-architectures-software-developer-vol-2b-manual.pdf).

The next narrow offline-emitter addition preserves all earlier instructions and
supports only unprefixed low-bank register forms. Memory/extended/prefixed forms
retain prior behavior or an explicit stop. Independent Intel bit-pattern/alias,
register/flag/MXCSR preservation, prefix rejection and ARM64 checks are running.
Only the actually reached address will be admitted in the next preparation.
The live code window is already captured; no guest byte or runtime API is patched.
PDF pages6/9 were rechecked before this change.

Startup remains incomplete. No original GTA frame, playable package, prepared
Telegram delivery, iPhone gameplay,120FPS,<=10% phone usage or five-hour thermal
qualification has been demonstrated. This remains work toward the first-scene
smoke gate; no iPhone connection is required for this instruction implementation.


**14 November, 01:08 IST — host ThinLTO timeout retained; qualified separate-object retry.**

The v1registry continuation did **not** execute GTA: the host link exceeded its
600-second build deadline. Its receipt remains INCOMPLETE, and its orphaned owned
linker was stopped. The Mac reported CPU speed limits22–38percent during this
period, while AC power stayed connected; it reported no thermal-warning level.
This is a host-build problem, not a GTA startup or phone thermal result. The brief
parent hold/resume is recorded separately; no native game process ran during it,
and neither the build deadline nor native limits were extended.

`critical-registry-object-qualified-v1` checks the unchanged candidate as a
separate O3 non-LTO backend object, with public interfaces and actual SDK-built
code. Its193-lock initialization/recursion/ownership/deletion lifecycle completes;
the default profile still rejects the unconfigured spin API, with zero interpreted
instructions. ASan/UBSan pass. The earlier O1/O3 growth/OOM/cleanup proof and ARM64
compilation remain valid; the new check specifically verifies separate-object ABI
and linkage. No runtime source or game behavior was changed for this build repair.

`gta-critical-registry-startup-v2-separate-object` is the fresh retry. It reuses
all136prepared objects, compiles only the changed backend separately atO3without
ThinLTO, and links the remaining inherited inputs normally. Exact backend object,
source and qualification hashes are bound. The existing600-second host-link,
18-billion native-budget /1485-second native /1500-second process bounds remain.
A disclosed earlier-runtime source-metadata view preserves the old comparison;
actual new guest state, API records and observations remain untouched.

The65thGTA initialization and all26,665earlier successful records still require
this actual replay/comparison. First GTA scene, private playable Telegram upload,
iPhone gameplay,120FPS,<=10% phone usage and five-hour qualification remain open.
PDF pages6/9 were rechecked before the retry; no phone connection is needed yet.


**14 November, 00:48 IST — registry growth qualifies; original GTA replay starting.**

`critical-registry-growth-design-v2` stages only the private critical-section
registry change on the exact frozen backend used by the previous GTA run.
The active repository backend is an earlier variant; the v1 preflight correctly
rejected that mismatch. v2 preserves the frozen timer, semaphore and modern-lock
extensions instead of silently dropping them. Active sources remain unchanged.
Its modern registry starts with64inline records, doubles checked host metadata
on demand, preserves records on allocation failure, reuses deleted entries and
frees expanded storage at destruction. Default32-slot behavior stays unchanged.

`critical-registry-growth-qualified-v1` passes O1/O3 ASan/UBSan with real
Windows-SDK-built imported/resolved fixtures. Each optimization reproduces the
old20-case/three-worker behavior, then passes24SDK cases through193initializations,
three growth/reuse/cleanup cases, three injected allocation/access-failure atomicity
cases, the unchanged32-slot default and two-session isolation. Ownership,
recursion, real read-only memory errors and unsupported contention remain checked.
The builtin export image is byte-identical. ARM64 backend compilation passes;
no actual Windows OS or iPhone was run for this proof.

`registry-capacity-api-tail-qualified-v1` validates the277additional successful
API records, including36heap sizes against actual allocation history, with eleven
altered-record rejections. The final65thinitialization remains explicitly failed
in the old receipt; it is not relabeled. The next comparison requires all26,665
successful earlier records to agree and requires that specific former failure to
produce its real initialized40-byte object and nonzero result.

`gta-critical-registry-startup-v1` restarts original entry with the qualified
candidate and unchanged prepared code, observer, guards and native bounds. The
compiled backend change is explicit. Earlier comparators receive a disclosed
source-metadata view only; actual guest state/API records are never rewritten.
The private growth source and its qualification are independently bound first.
Execution and the next real startup boundary remain pending. No GTA frame,
playable delivery, phone120FPS/<=10% usage or five-hour thermal result is claimed.


**14 November, 00:37 IST — helper passes; real64-entry lock-registry limit reached.**

`gta-indirect-helper-startup-v1` is sealed at14,502,744,857native-budget units /
26,669API dispatches /26,666trace records, in794.547495seconds. It advances7,172units
and278dispatches, comparing all26,388established records. The actual wrapper and
its byte-string-hash callee are passed by original execution. This is additional
startup progress, not graphics or completed initialization. The separate83-operation
callee graph/byte-hash analysis is static evidence, not an independent whole-function
Windows oracle; the256-byte lookup contents were not separately captured.

The next boundary is **MEMORY2 at`0x1412ddda5`**, target`0x141fcc138`, during
`InitializeCriticalSectionAndSpinCount`. The first64critical sections initialize;
the65thlive object is readable/writable, distinct, and remains unchanged when the
backend refuses it. Its final trace record is explicitly unhandled; no successful
API call or game completion is claimed for that failure. The backend has a fixed
64-entry modern registry. This is JSNOW's resource limit, not missing GTA code or
a Windows64-lock rule. Microsoft's API contract was checked directly:
[InitializeCriticalSectionAndSpinCount](https://learn.microsoft.com/en-us/windows/win32/api/synchapi/nf-synchapi-initializecriticalsectionandspincount).

The smallest general repair being prepared is a growable per-session metadata
registry with64inline entries, checked doubling when full, preserved live records,
deleted-slot reuse, and explicit allocation-failure stopping. The legacy32-entry
profile, single-virtual-processor spin behavior, ownership/recursion, guest40-byte
records and unsupported contention remain unchanged. The candidate is staged
separately; original game files and active runtime sources are untouched. It must
pass real backend/SDK regression, failure-atomicity, cleanup and ARM64 checks before
another original replay. Existing instruction/time bounds will remain unchanged.

No GTA first scene, playable upload, iPhone gameplay,120FPS,<=10% phone usage or
five-hour thermal result exists. The PDF and complete first-scene/package/phone
checklist remain in force. This next requirement needs no iPhone connection.


**14 November, 00:11 IST — exact indirect helper qualified; original replay starting.**

`gta-indirect-helper-code-v1` adds only the reached23-byte wrapper:
59,647 operations /134groups /419windows /1,505,208 captured bytes.
Seven new operations are appended; the existing1302154coverage placeholder is
replaced. No additional roots or speculative pages, runtime/API changes,
permission relaxations or game patches are introduced. Prior supported scalar
bodies and all other original group bodies are preserved.

`indirect-helper-qualified-v3` passes O1/O3 ASan/UBSan: each checks59,662
routes,64 original-Intel NULL-branch cases,32 bounded non-NULL handoffs and nine
access/stale/budget/unsupported rejections. Ten altered-model controls reject;
ARM64 compilation passes separately. The non-NULL checks stop at the real callee;
they do not replace or qualify that callee. The first qualifier exposed a missing
width assertion in its own mutation control. The second exposed an oracle setup
error: ADD RSP's parity flag depends on the stack address. v3 maps the owned guest
stack to the captured Intel entry address and retains the complete flag comparison;
no runtime behavior or flags were weakened. Failed attempts remain recorded.

`indirect-helper-api-tail-qualified-v1` audits all590new records:82heap-size
results match the actual earlier allocation/resize history, pointer encoding
relationships hold, critical-section events balance and both counters follow the
prior trace. Thirteen altered-record controls reject; independent owned secret,
clock-output and unused-register/stack variations remain acceptable. This checks
retained API models and signatures; it is not a whole-Windows/game oracle.

`gta-indirect-helper-startup-v1` restarts original entry, reuses the unchanged
post-stop observer and existing native bounds, and compares all26,388earlier
records. Its native execution and next boundary are pending. No GTA scene,
playable prepared-package upload, iPhone result,120FPS,<=10% usage or five-hour
thermal qualification has been achieved. PDF pages6/9 and the first-scene delivery
gate remain in force.


**14 November, 00:01 IST — next pool passes; indirect helper reached.**

`gta-next-pool-init-startup-v1` is sealed at **14,502,737,685 native-budget
units / 26,391 API dispatches / 26,388 handled records**, in **839.812091 seconds**.
It advances **67,919 units and 590 calls** beyond the preceding constructor run;
all **25,798** established records compare. The additional records comprise six
critical-section initializations, 86 enters, 86 leaves, 164 pointer decodes,
164 pointer encodes, 82 heap-size queries and two performance-counter reads.
These new records are being audited before the next replay; handled calls alone
are not an independent Windows oracle. Three translation objects were rebuilt
and132 reused; native limits, original bytes and runtime/API semantics stay exact.

The actual stop is **CODE_CHANGED10 at `0x141302154`**: a discovered target
still lacks its matching live code window. Two post-stop views agree on the
23-byte, eight-instruction null-checking wrapper. Its non-null branch zeros EDX
and calls already-prepared `0x1412f167c`; its null branch returns zero.
`next-pool-progress-boundary-investigation-v1.json` records the exact state.
The stack return is `0x14194ef81`, but the preceding direct CALL targets the
existing dispatcher `0x141304adc`, not this wrapper. The final registers agree
with that dispatcher's indexed jump at`0x141304aed`. Its selected table slot
`0x142c52950` was not independently captured; do not claim a full handoff oracle
or invent a direct CALL. Preparing the already observed stop needs no new root
or guessed target. Only the exact matched wrapper bytes are being admitted.

This is genuine additional startup coverage, **not completed GTA initialization,
a GTA frame, a playable package or an iPhone run**. The two-hour session window
elapsed without achieving delivery/gameplay. PDF pages6/9 and the current full
checklist were rechecked: the first original Mac scene is required before private
prepared-package upload.120FPS,<=10% phone usage and five-hour thermal targets
remain unverified. No phone connection is needed for this current code step.


**13 November, 23:27 IST — next reached pool prepared/qualified; original replay linking.**

`gta-next-pool-init-code-v1` contains59,640 operations /133 groups /418windows /
1,505,185 captured bytes:116 additional discovered instructions, with only the
actual old coverage stop at`0x1400deac8` replaced. No entry roots, original
bytes, runtime/API semantics or observation limits change. Earlier supported
scalar bodies and the remaining group ownership are preserved.

`next-pool-init-qualified-v1` passes O1/O3 ASan/UBSan: each runs59,655 route
cases,64 unchanged-Intel comparisons for the nine-instruction index loop,
nine rejected memory/execute/stale-code/budget cases and ten altered-model
controls. This is a closed-loop oracle with an owned Intel RET, not a whole
TLS/constructor/Windows oracle. Separate ARM64 compilation passes. The three
new critical-section records are qualified by the retained actual backend model
and ten altered-record controls in`next-pool-api-tail-qualified-v1`.

`gta-next-pool-init-startup-v1` is linking with three rebuilt and132reused
translation objects. It restarts original entry, preserves the qualified read-only
observer and runs the full inherited25,795-record comparison plus the three
new signature comparisons. All execution, original-game/graphics initialization,
playable delivery, iPhone and performance/thermal results remain pending this
run and their separate actual evidence. No first-scene smoke or prepared GTA
upload has happened. Mac charger/AC power remain observed; no phone work yet.


**13 November, 23:22 IST — captured constructor chain passes; next pool reached.**

`gta-code-band-startup-v1` reaches **14,502,669,766 native-budget units /
25,801 API dispatches / 25,798 handled records** in **823.933830 seconds**:
**+168,989 units / +3 calls** over the compact-pool boundary. All 25,795
previous records compare. The original constructor/callback coverage is passed,
not merely re-observed at the same stop. No instruction ceiling, deadline,
runtime API, guest byte, memory permission or stale-code check was relaxed.
Five translation objects were built and129 reused; link time275.751900seconds.
The isolated Intel oracle still covers the four-instruction callback, not the
whole constructor or a whole-Windows execution reference.

The three new calls25796–25798 are `InitializeCriticalSectionAndSpinCount`
at `0x1412ddda5`, with required arguments `(0x141f9a248,1000)`,
`(0x141fa6ec0,1000)` and `(0x141fb3b38,1000)`. Each returns1 and writes the
retained single-virtual-processor40-byte CS representation. Extra register/stack
captures are not arguments to this two-argument API. `next-pool-api-tail-qualified-v1`
checks those signatures, inputs/output bytes/error state and rejects ten changes;
this audit introduces no API implementation or success-only stub.

The next real stop is **CODE_CHANGED10 at `0x1400deac8`**, from original CALL
`0x1400fb54c` (`e87735feff`), with return `0x1400fb551`. Final RCX is
`0x141fb4380`, RSP `0x7000fee8`. Matching4KiB views contain a TLS-aware pool
initializer, an existing callback/record-helper call and a nine-instruction
256-entry index loop at`0x1400deb1c..0x1400deb41`. Its table starts at object+0xb022.
The static anticipation matched the actual reached boundary; it was not forced.
`code-band-progress-boundary-investigation-v1.json` retains exact state/calls.
Preparation of this matched band is running; subsequent code must pass independent
loop/guard checks and another original-entry replay before further progress claims.

**GTA initialization and the first original scene remain incomplete.** This is
Mac startup compatibility work, not a delivered GTA package or iPhone run.
Graphics/gameplay, Telegram prepared delivery,120FPS,<=10% phone hardware usage
and five-hour thermal qualification remain separate open milestones. The PDF's
first-scene smoke gate, original game behavior and product flow are preserved.


**13 November, 22:56 IST — paired constructor/dependency band prepared and qualified; fresh replay starting.**

`gta-code-band-capture-v1` reproduces exactly 14,502,500,777 native-budget
units / 25,798 API dispatches, stops again at `0x1400fa564`, and compares all
25,795 earlier handled records. Native elapsed time is 747.025559 seconds.
The read-only observer supplies 32 paired code pages and two paired dependency
pages, with full CPU/result/session state unchanged. This is explicitly an
observation-only result, with zero execution advance.

`gta-code-band-code-v1` admits the matched 24 forward pages, the two referenced
pages and one literal callback root at `0x4198`. The original reached routine
passes that callback in R9 to the already-prepared iterator at `0x1778`;
it also calls the original initializer at `0x14ea10`. Preparation now has
59,524 operations / 132 groups / 396 windows / 1,411,505 captured bytes.
All 44,396 earlier scalar bodies remain exact; only five old coverage stops
and groups 27, 28 and 130 change, with one appended group. Runtime/API/instruction
semantics and original bytes are unchanged. New code stays guarded normally.

`code-band-qualified-v2` passes O1/O3 ASan/UBSan: each runs 59,539 routing
cases, 64 unchanged-Intel comparisons for the complete four-instruction,
11-byte callback, and nine memory/execute/stale-code/budget rejection cases.
Ten altered-preparation controls reject; ARM64 compilation is separate evidence.
The callback clears its second dword, sets its first dword to -1, returns its
object pointer, and preserves the compared registers and defined flags.
The full nested constructor and its other callee are **not** a whole-function
Windows oracle. The v1 fixture's missing dispatch label is retained as a failed
attempt; v2 corrects that test-wrapper label without changing runtime or game code.
`gta-code-band-startup-v1` starts original entry under the existing bounds.
Its execution result is pending; no constructor-completion claim is made yet.

To avoid a disk-space failure, transparent filesystem compression reclaimed
1,969,516,544 physical bytes across older generated binaries, receipts/logs and
C sources. Every affected file retains its exact SHA-256, logical bytes and mode;
no game/account data or sealed evidence contents were deleted. Per-file proofs:
`Reports/local/jsnow-storage-compression-20261113/`.

The original Mac scene, private playable package, signed GTA adapter and iPhone
run remain required. No GTA gameplay, 120 FPS, <=10% phone usage or five-hour
thermal milestone has been reached. PDF pages 6/9 and the product flow remain
in force; this work uses the Mac for preparation/startup investigation.


**13 November, 21:42 IST — original record initializer passes; next pool helper reached.**

`gta-record-init-startup-v1` completes its native run in **682.242932 seconds**
at **14,502,500,744 native-budget units / 25,798 API dispatches / 25,795 handled
records**: **+91,211 units / +2 calls** over the preceding pool run. All **25,793**
earlier API records pass the retained comparison chain and its earlier checkpoint
checks. There is no interpreted execution, truncated trace or wall-limit stop.
The same original executable, compiled runtime, observer, guest permissions,
stale-code checks and 18b/1485s/1500s bounds remain in force. No guest checkpoint
was restored and no original instruction was skipped.

This is genuine passage beyond the original record initializer, followed by two
`InitializeCriticalSectionAndSpinCount` calls at `0x1412ddda5`. Their actual
required arguments are `(0x141f7f158, 1000)` and `(0x141f8d5d0, 1000)`; both return
1 and write the retained 40-byte critical-section representation. Extra captured
registers/stack slots are diagnostics, not additional inputs to this two-argument
API. No new API implementation or instruction semantic was introduced in this
record step. The isolated Intel oracle still covers the five-instruction slot
loop, not the entire game or a whole-Windows behavioral oracle.

The next actual stop is **CODE_CHANGED 10 at `0x1400debd0`**. The checked original
CALL at `0x1400fb528` (`e8a336feff`) targets that address and saves the observed
return `0x1400fb52d`. Final RCX is `0x141f8de18`, RSP `0x7000fee8`, flags514.
Two captured 4 KiB views agree, beginning `48895c2408488974241048897c24184156`.
The existing entry is an unprepared one-byte coverage stop; its guard prevents
using the old preparation. The captured function appears to be another pool
initializer with guest-TLS access, table writes and existing helper calls. That
interpretation is not a full independent oracle of its behavior.

Ranked next requirement: prepare and independently qualify this exact reached
helper while preserving overlapping captured bytes and earlier operations;
then replay original entry with unchanged limits. No new missing import or
unsupported instruction semantic is established by this stop. Additional
requirements must be determined from its actual continuation rather than guessed.
`record-boundary-investigation-v1.json` seals the final registers, stack, code
observations, call totals and receipts. The preparation, O1/O3 sanitizer/Intel
checks and original-entry run are under the existing GTA intake directory.

**Startup remains incomplete.** No complete game/graphics initialization,
original GTA frame, interactive GTA scene, phone deployment, 120 FPS,
≤10% whole-phone work or five-hour thermal qualification has been demonstrated.
The iPhone is not needed for this next code-preparation boundary. The PDF's
original-scene → private prepared delivery → real phone gameplay → measured
performance/thermals sequence and install/connect/upload/Play/save flow remain.


**13 November, 21:23 IST — reached record preparation qualified; original replay started.**

`record-init-qualified-v1` passes at O1 and O3 with ASan/UBSan: each runs
64 unchanged-Intel comparisons for the original five-instruction slot loop,
nine explicit rejection cases, all 59,252 dispatch cases across 130 groups,
and ten altered-preparation rejection controls. It covers slot counts 1/2/9/10,
unaligned objects, neighboring-byte preservation, exact registers/defined flags,
and rejected memory/code/execute/budget states. The Intel harness alone appends
an owned RET after the unchanged loop. It is not a whole-constructor/Windows
oracle; ARM64 compilation is separate evidence. No runtime semantics changed.
`gta-record-init-startup-v1` passes its sealed prerequisites, reuses 129
translation objects, builds three and links in 231.700750 seconds. Its fresh
original-entry execution is running. Earlier API comparisons, instruction ceilings,
wall limits, original bytes and stale-code/permission guards stay in force.
Startup continuation is pending, not a gameplay or phone-performance result.


**13 November, 21:20 IST — pool entry advances to its nested record initializer.**

The fresh original-entry pool replay ends in 947.704293 seconds at
14,502,409,533 native-budget units / 25,796 API dispatches: +123 units and
no new API calls. All 25,793 earlier handled records compare. It reaches
CODE_CHANGED 10 at `0x14014ea90`, called from `0x1400df1bf` with return
`0x1400df1c4` and object `0x141f71548`. This proves passage into the pool
constructor, not completion of its 256-record loop or the whole constructor.
The next actual requirement is preparation of the original nested initializer;
no missing API or new instruction semantics have yet been demonstrated here.

`pool-boundary-investigation-v1.json` binds the exact final registers, stack,
caller and two matching captured code views. `gta-record-init-code-v1` prepares
that matched 4 KiB page: 59,237 operations / 130 groups / 371 windows /
1,314,065 captured bytes. All 44,289 previous scalar bodies and 128 old groups
stay exact; only the reached placeholder and its containing group change.
The 158-byte routine clears fields and initializes ten eight-byte slots. Its
closed five-instruction slot loop is undergoing an independent unchanged-Intel
comparison with memory/permission/code/budget rejection checks. This is not
qualification of the whole constructor or a new game frame.

The Mac briefly reported 5% battery / 22% CPU speed during the preceding run;
AC power and full CPU speed are now observed. Raw receipt and host observations
are preserved in `pool-host-power-investigation-v1`. No execution deadline,
instruction ceiling, game asset or runtime guard was relaxed. No iPhone is
needed at this boundary. Original game/graphics initialization, an interactive
GTA scene, private prepared delivery, physical-phone gameplay, 120 FPS,
≤10% phone work and five-hour heat qualification all remain open.


**13 November, 20:15 IST — CreateSemaphoreA passed in the original game.**

The qualified candidate run reaches 14,502,406,831 native-budget units /
25,757 API dispatches in 726.726347 seconds (+346 / +16). All 25,737 earlier
API records compare. GTA creates its actual unnamed semaphore and continues,
then stops at the original field initializer `0x14025d298`.
Its matched original page and eight-instruction routine qualify against Intel,
memory/flag/guard cases and the full prepared dispatch. The prepared result
preserves 126 old groups and every old scalar body; ARM64 is compilation only.
The next original-entry replay is `gta-field-init-startup-v1`. See the current
process-heap report for receipts, exact scope and counter-output comparisons.
No original GTA scene or phone/performance milestone is complete.

**13 November, 19:50 IST — original object initializer passed.**

The restarted sealed binary reaches 14,502,406,485 native-budget units /
25,741 API dispatches in 677.654003 seconds, then stops at the actual missing
`CreateSemaphoreA` import, `0x1412e93bd`. Captured arguments request an unnamed
zero-count semaphore with maximum 32,767. The preceding initializer has passed;
this is still startup, with no original GTA frame.

`object-binary-reconciliation-v1` verifies the reused executable against its
original build and compares all 25,723 prior API records. The raw comparison's
missing-link-command failure is preserved; ten changed provenance cases reject.
The private semaphore candidate and its ABI, count/lifecycle, rejected behavior,
legacy and translated Windows-fixture checks pass under O1/O3 ASan/UBSan in
`semaphore-a-qualified-v3`. ARM64 is compilation only. The fresh original-entry
run is `gta-semaphore-a-startup-v1`; limits, observer, game bytes and translated
instructions are unchanged. See the current process-heap report for details.
All gameplay, phone performance and sustained-heat milestones remain unverified.

**Run-status update, 13 November, 19:20 IST:** the first object-initializer
replay stops at the existing wall limit before the old observation anchor:
8,495,405,056 native-budget units / 25 API calls. It does not reach or verify
the prepared initializer. The Mac power log records clamshell sleep at18:38:33,
maintenance sleep afterward, and lid-open wake at19:16:30. The Python elapsed
measurement is459.213826s; this must not be substituted for the native wall
clock. `object-host-sleep-investigation-v1` preserves the log and raw bindings.
The binary, harness, runtime and limits are unchanged. A fresh original-entry
run in `gta-object-init-startup-v2` now reuses the exact sealed binary without
rebuilding or restoring a guest checkpoint. Display/idle sleep assertions are
active while the Mac lid stays open. The iPhone is not needed for this run.
The earlier successful selector continuation remains the latest verified startup
progress. No GTA gameplay, phone performance or thermal milestone is completed.

**Latest, 13 November — original type selector passes; next object initializer prepared:**
The original-entry selector run completes in **699.950296 seconds**, at
**14,502,406,267 native-budget units / 25,726 API dispatches / 25,723 handled
records**: **+6,378 units / +139 calls**. All 25,584 earlier API records compare
by the qualified signatures, pointer relationships and earlier checkpoint.
No interpreter, truncated trace or wall stop occurs. GTA passes the original
type selector and several subsequent initializer paths, then reaches
**CODE_CHANGED 10 at `0x1412b2d18`**.

The failed raw comparison remains preserved. GTA now makes another real
`QueryPerformanceCounter` call (25694), after `QueryPerformanceFrequency` (25693).
The historical checkpoint checker incorrectly required one clock in the whole
future trace. A separate scoped proof compares only the 18,098 API records that
existed at the retained checkpoint; it still verifies the same eight saved
clock bytes and all other checkpoint state. Later calls remain in the raw trace.
The scoped helper rejects ten alterations; full reconciliation rejects ten
more and verifies the full established prefix. No game was rerun for this repair.
The reported 1,000,000,000 counter units/second describe the timer's unit, not
CPU/GPU speed or a gaming-performance result.

The new original caller at `0x140463df5` returns to `0x140463dfa` and passes
writable object address `0x141f6f940`. Two matched code views show a 30-byte,
eight-instruction initializer: install the original virtual-method pointer,
write `0xffff` to offsets 8 and 10, return the object's address. It uses existing
instruction support and checked memory access. Original assets remain intact.

Fresh matched-page preparation keeps all **44,134** prior scalar bodies and
125 prior groups exact, adds 70 instructions, and replaces two captured
missing-code placeholders: **59,058 operations / 127 groups / 368 windows /
1,301,777 captured bytes**. The second placeholder is an already discovered
adjacent method; it is not claimed reached. O1/O3 sanitizer builds each match
the eight-instruction constructor against unchanged Intel bytes in 64 cases,
including unaligned objects, exact output and preserved neighboring bytes.
Nine memory/code/budget cases reject per build; AF is excluded from the hardware
flag oracle because OR leaves it undefined. The fixture stack/object/guards are
owned models, not full Windows or original-entry execution. All 59,073 dispatch
routes and ten corrupted-preparation controls pass per build. ARM64 compile only.

The fresh object-initializer replay reuses126objects and builds three; linking
completes342.258672seconds. Original-entry native execution is running under
the same global/window limits. Actual passage through this initializer is pending.
Complete game/graphics initialization, GTA gameplay, iPhone deployment,
120 FPS, ≤10% phone work and sustained low heat remain unqualified.
No iPhone connection is needed yet.

**Earlier, 13 November — vector initializer passes in original GTA:**
The original-entry run completes in **755.159659 seconds**, at
**14,502,399,889 native-budget units / 25,587 API dispatches / 25,584 handled
records**. It adds 384 units and ten API calls. All 25,574 prior records and
the retained one-million-unit checkpoint compare. The new XMM state is
consistent with passage through the two original `UNPCKLPS` instructions;
GTA proceeds through the following lock initialization and into `CutSceneStore`
setup. No interpreter, truncated trace or wall-bound stop occurs.

The next actual guard is **CODE_CHANGED 10 at `0x1416223dc`**. An old one-byte
missing-code placeholder expected `26`; two admitted 4 KiB observations agree
on original live code beginning `40534883ec20`. Its original caller is
`0x1400032ed`, return `0x1400032f2`, with type argument 20 and a captured
`CutSceneStore` string. The guard correctly prevents using stale preparation.

The smallest next step is original code coverage. No runtime/API behavior
changes: the captured helper chooses a pointer by type through signed branches.
Its complete 144-instruction/569-byte routine now matches unchanged Intel bytes
for 132 cases per O1/O3 sanitizer build, covering types 0–32, two flag seeds
and high argument bits. Four unsupported inputs retain the original outbound
call and explicit stop; eight memory/code/budget cases reject. The fixture uses
owned stack/guard plumbing and is not an original-entry or full Windows oracle.
All 59,003 routes per build and ten altered-preparation controls pass.
ARM64 compilation is separate evidence, not a phone deployment.

`gta-cutscene-selector-code-v1` retains all 44,020 previous scalar bodies and
124 prior groups byte-for-byte, replaces only the reached placeholder and
adds 143 instructions: **58,988 operations / 126 groups**. The previous vector
extension, original assets, roots, runtime, permissions and execution bounds
stay intact. The next original-entry replay reuses125objects, builds three and links in
226.820670seconds. The original-entry native execution is running with unchanged
18b/1485s/1500sglobal limits and the qualified2Mwindow. Complete game/graphics initialization, interactive GTA, iPhone
play, 120 FPS, ≤10% phone work and sustained low heat remain unqualified.
No iPhone connection is needed yet.

**Earlier, 13 November — seeded-table return and vector qualification:**
The original-entry continuation completes in **1,027.333970 seconds**, at
**14,502,399,505 native-budget units / 25,577 API dispatches / 25,574 trace records**.
It adds 115,895 units and 7,476 calls, exactly 2,492 thread-data getter triples.
All 18,098 earlier records and the retained one-million-unit checkpoint compare.
It reaches **UNSUPPORTED 9 at `0x14194e19f`**, original `UNPCKLPS` (`0f14c8`),
in the next initializer. The current stack return is `0x141804ff4`; the original
seeded-table routine has returned. No interpreter, truncated trace or wall stop.

The raw run retains its failed comparison receipt: the old adapter paired new
clock values with the previous run's dates. A separate sealed reconciliation
corrects only that comparison interval and rejects ten corrupted inputs. No
game execution was repeated for this reporting fix, and raw data stays intact.

The narrow register-form vector translation now matches Intel in 5,120 state
cases per O1/O3 sanitizer build, including 640 alias cases per build, NaN bit
patterns, flags, MXCSR and other registers. Unsupported prefixes/memory forms
stay unsupported. ARM64 compilation is separate evidence, not a phone run.
Fresh preparation preserves every prior scalar body and admits three old vector
stops plus twelve captured successor instructions: 58,845 operations / 125 groups.
Preparation/routes qualify with10corruption rejections and58,860cases per O1/O3
build. The fresh replay reuses122objects, builds five and links227.885000seconds;
original-entry native execution is running with unchanged bounds.
Full game/graphics initialization, interactive GTA, phone deployment, 120 FPS,
≤10% phone work and five-to-six-hour heat remain unqualified. No phone is needed
yet. See [the current startup investigation](JSNOW-INDEXED-VTABLE.md).


**Earlier, 12 November:** the exact string routine passes its old guard and
executes strlen/allocation. The original-entry run finishes in889.033185seconds:
**14,501,992,889 units /354dispatches /351handled backend records**, +6,957units/
two dispatches, with all349previous records compared. The game requests13bytes
at alignment1 and gets guest pointer`0x300000c040`. It then reaches a CONTROL
stop at`0x1417f81e1`→`0x1417f8300`, the copier's13-byte jump-table case; the copy
has not completed. The captured unsigned0–16bound and all17table entries now
prepare100new instructions with allprior58,456instructions and118groups exact.
Controlled native case checks cover copied bytes, overlaps and rejected access;
these are not GTA gameplay. The original-entry replay with those targets is
being built. No phone is needed yet; game initialization, GTA frames/gameplay,
120FPS/≤10%phone-work/power and sustained low heat remain unqualified.
See [the current startup report](JSNOW-INDEXED-VTABLE.md).


**Earlier 12 November — actual initializer continuation:** the full captured-batch
run completes in **943.685211 seconds**, adding **7,301 native-budget units /
four API dispatches**: **14,501,985,932 units / 352 dispatches / 349 handled
records**. All 345 prior records compare. Two further original pool allocations
are observed through lock enter/leave calls, with return pointers
`0x3000008040` and `0x3000008060`. The actual next CODE_CHANGED guard at
`0x1402b7d18` rejects an old missing-code placeholder. Two identical live
captures contain its 94-byte string-duplication routine; RCX points to the
observed “Riots Tuning” string. Exact preparation is next. No complete game
initialization, GTA frame/phone gameplay, FPS/power or extended heat result.
No phone connection is needed yet. See [the current investigation](JSNOW-INDEXED-VTABLE.md).


**Earlier 12 November — actual startup:** the captured indexed accessor now
passes in the original-entry GTA run. It adds 1,755 native-budget units and
seven API dispatches: **14,501,978,631 units / 348 dispatches / 345 handled
trace records**, in 623.401660 seconds. All 338 previous records compare; the
actual runtime and execution limits are unchanged. GTA returns to its static
initializer loop at `0x141804ff2`, calling `0x14195b8b4`. The captured remaining
table has 7,933 entries. Their entry bytes are available in existing live-code
captures; bounded batch preparation is next. No phone connection is needed.
This is startup progress, with complete initialization, GTA graphics/gameplay,
120 FPS, ≤10% phone work/power and extended low heat still unqualified.
See [the current startup investigation](JSNOW-INDEXED-VTABLE.md).


**Earlier 12 November:** the free-list helper passes in the original GTA
retry: +1,242 units / one dispatch, 338 handled records with the prior prefix
compared. Captured pool state records the aligned backing block and split.
Next actual CONTROL stop: `0x14130621a` → `0x1412e1efc`, a captured nine-byte
object accessor. Its target admission is next. This is startup progress, not
a GTA frame, phone gameplay or a performance/heat qualification.
See [the current allocation result and next requirement](JSNOW-INDEXED-VTABLE.md).
No phone connection is needed yet.


**11 November latest verified execution:** the isolated zero-flags lock fix
passes in original GTA. The original-entry run completes in **618.745069
seconds**, adding **374 native-budget units / 24 dispatches** to
**14,501,975,002 units / 339 dispatches / 336 trace records, all 336 handled**.
The previous 311-record prefix compares. Actual calls 312–315 initialize four
40-byte lock objects at `0x142f8bc60`, `0x142f8bc88`, `0x142f8bcb0` and
`0x142f8bcd8`, with the expected unlocked state and zero effective spin.
Three further original callbacks register through real APIs. The inspector
verifies every compiled runtime source and the exact one-file candidate delta.

The new actual boundary is **CONTROL at 0x14000130c → 0x1412df684**. The
captured live vtable slot at `0x141b4ba30` matches that target, whose live bytes
are captured and already covered by the existing preparation windows. Its
entry is not yet admitted. The target forwards through an object-selected
secondary vtable; the current owner+8 and secondary slot need a properly bound
investigation before claiming the following path. No unsupported instruction,
permission or stale-code check is skipped.

The active runtime/compiler files remain unchanged; this experiment compiles
the qualified private runtime candidate and records its actual source hashes.
Its O1/O3 ASan/UBSan SDK/state/rejection checks and ARM64 C compilation do not
constitute a signed iPhone release. All three original-entry runs are complete
and the sole build/run lane is released. No iPhone connection is needed yet.

The selected PDF path stays one-time Mac preparation, private Telegram
storage/delivery and physical native JSNOW on iPhone. Complete GTA
initialization, a GTA scene, interactive gameplay, private title delivery,
iPhone execution, 120 FPS, ≤10% phone work/power and five-to-six-hour low heat
remain unqualified. All JSNOW phone work counts toward phone hardware use.
See [the exact lock result and next requirement](JSNOW-CRITICAL-DEFAULT.md).

**Earlier 11 November checkpoint:** the original constructor passes both table loops.
Its actual replay advances 501 units with 235 prior records preserved; all 2,120
explicitly written object bytes and shared flag 5 are checked. Next actual guard:
0x1412e3ce4. Its captured helper needs memory-operand DIV, now qualified against
Intel, real guest permissions and owned PE dispatch. The next 322 original bytes
are prepared within unchanged capture/execution bounds; the original-entry
replay is active. See [the current evidence and limits](JSNOW-MEMORY-DIVIDE.md).
No original GTA frame, phone run or performance/heat result is claimed.

**11 November latest completed result:** the three-word initializer and its
immediate caller pass. The original-entry restart advances the predicted 17
units to 14,500,594,054 native-budget units/238 dispatches/235 handled records,
with every earlier record compared, unchanged bounds and no interpreter or
wall stop. The actual object is `[0x301d210000,0,0]`; final registers, defined
flags, XMM preservation, return word and unchanged VM state check. Twelve
corrupt controls reject. An initial inspector's wrong zero-flag assumption is
retained and corrected against the original earlier flag-mask-1 store; no
runtime/native result was changed. This is bounded consistency, not a Windows
whole-program oracle.

The actual guard is now **0x1412ddf9c**. Its 176-byte constructor and adjacent
18-byte known-caller constructor are prepared together (59 windows/65,214 bytes/
6,872 instructions) but not executed. The next direct callee 0x1412e3ce4 has no
live bytes yet; do not guess a return. Separately, 405 original mesh/layout
cases now pass actual Mac Metal attribute readback, checking 484,996 components
with an owned vertex-only probe. There is still no original GTA shader draw or
game frame. Read [the current ranked requirements](JSNOW-CONSUMER-ARITHMETIC.md)
and [graphics scope](JSNOW-GTA-VERTEX-INPUTS.md). All lanes are released; no USB
connection is needed for the next Mac preparation step. Startup/gameplay/phone/
120FPS/10%-usage/power/extended-heat milestones remain unqualified. Earlier dated
entries below preserve their original boundaries.

**11 November latest actual boundary:** the seven-byte forwarder now runs.
The original requests another 8 MiB plus a protected tail page, receives
0x301d210000 and successfully marks the final 4 KiB NOACCESS. The unchanged-limit
restart advances 37 native-budget units/two API calls to 14,500,594,037 units,
238 dispatches and 235 handled records. The actual allocation/page map, all
earlier 233 records and consumer state are independently checked; ten corrupted
controls reject. A reporting timestamp KeyError after native completion is
preserved in the raw receipt and resolved by the separate investigation, with
the historical driver frozen and the timestamp placement fixed for later runs.

The new actual guard is 0x1407d7380. Its captured 17-byte initializer zeros three
words and returns the original object pointer, using already qualified XOR/MOV/
RET operations. Its fresh preparation preserves the earlier roots/assets/proven
bodies (58 windows/65,020 bytes/6,827 partial instructions). The next original
entry replay is active with the same runtime/profile/bounds and a read-only
post-stop object sample. See [the continued investigation](JSNOW-CONSUMER-ARITHMETIC.md).
Separately, [40 original-stage Metal input layouts](JSNOW-GTA-VERTEX-INPUTS.md)
now accept the actual extracted mesh strides; they have not drawn a GTA frame.
No original game initialization/frame, phone gameplay or performance/heat target
is established. Earlier dated entries below preserve the investigation history.

**11 November completed continuation:** the next captured allocation consumer has
independently qualified BSR r64 and IDIV r32 lowering. Intel O1/O3 reference
runs, nine owned-PE cases, unsupported-encoding checks and ARM64 compilation
are recorded in [the arithmetic investigation](JSNOW-CONSUMER-ARITHMETIC.md).
The same 56 windows/64,996 bytes produce 6,821 partial instructions, retaining
all earlier supported operations and proven projected bodies. The next original
entry replay retains the existing limits and captures actual object memory and
the memory-clear branch word. It completes at 14,500,594,000 units/236 dispatches/
233 handled records, advancing 345 units/seven actual calls. A separate sealed
investigation verifies the eight-entry division table, BSR-selected bucket,
67 object fields, allocation header and protected tail, with twelve altered-
evidence rejections. The raw post-run prefix-length reporting failure remains
explicit; the correct qualified 223-record anchor and records 224–226 compare.
The new actual guard is 0x1412e9a1c. Its seven-byte forwarder to the existing
allocation wrapper is prepared in gta-vm-forwarder-code-v2 (57 windows/65,003
bytes/6,822 instructions), not yet replayed. No original game frame,
phone gameplay, FPS, chip-usage or long-session heat milestone follows from it.

## Current continuation — process virtual memory, 10 November

**Completed actual replay:** original GTA now makes the real488,640,512-byte
VirtualAlloc request, receives guest0x3000000000 and successfully protects its
last4KiB as NOACCESS. The post-stop shared page map and rejected tail access
agree with those calls. The run completes in676.253454seconds at14,500,593,655
native-budget units/229dispatches/226handled records,35units/two calls beyond
the previous initializer. All223earlier records/34states and critical-section
record224compare. vm-startup-investigation-v1 adds eight corrupted-evidence
rejections. Latest actual stop: CODE_CHANGED0x1412e5118, a captured original
allocation consumer. Its512-byte prefix is prepared separately, with BSRr64/
IDIVr32candidate stops still explicit. No GTA initialization/frame/phone/FPS/
power/long-session heat result. The completed replay lane is released.

Follow-up vm-regressions-v2 compares seven older service/query consumers and
two-session/1,103-call heap behavior against frozen pre-change sources: all
before/after results match. One broad historical services fixture stops at
GetProcAddress in both; it remains a historical mismatch. The other six old
rejection cases retain their behavior. No memory-runtime fix was needed.

The next captured allocator wrapper is now prepared, and its actual data-memory
dependency is implemented: checked anonymous backing, shared guest4KiB page
state, reserve/commit/recommit, query/protect and whole release. The exact
488,640,512-byte candidate passes owned Windows imported-API fixtures;42core
checks pass atO1/O3with ASan/UBSan, alongside five existing stale-code/permission
checks and partial ARM64compilation. The [VM report](JSNOW-VIRTUAL-MEMORY.md)
records limits, unsupported operations and preserved failed checker attempts.

gta-vm-wrapper-code-v1 contains55guarded windows/64,484bytes/6,739partial
instructions. The original executable, assets, earlier admitted operations,
roots and2,825qualified projected bodies remain unchanged. The dedicated
gta-vm-wrapper-startup-v1 replay completes from the original entry at the
previous18b/1485-second bounds; its actual result is recorded above. No original GTA initialization, frame, gameplay, phone or performance/
long-session-heat qualification is claimed. No iPhone connection is needed yet.

**Latest completed result — 10 November: object setup and its lock pass.**
gta-live-initializer-startup-v2 completes in861.959seconds at14,500,593,620native-
budget units/227dispatches/224handled records. It advances93instructions and
one API dispatch beyond v1 (109instructions beyond the earlier CPUID boundary),
with the same original entry/runtime/CPU profile and instruction/time limits.
The new actual call is InitializeCriticalSectionAndSpinCount at0x1412de0f3,
address0x141f1b498/spin1000: it returns1, LastError stays0 and the actual40-byte
object is initialized. SpinCount0is consistent with the declared one-processor
guest and Microsoft's [documented behavior](https://learn.microsoft.com/en-us/windows/win32/api/synchapi/nf-synchapi-initializecriticalsectionandspincount).
The object bytes are JSNOW's model, not all Windows versions' internal ABI.

initializer-memory-boundary-v1.json checks all prior223records/34states, the
new call and its before/after output, all final general registers/defined flags,
eight return/save stack words and the original image pointer installed in the
object. Eight changed-evidence controls reject bad spin input, false success,
wrong output/register/return/code/object/count. Complete object contents, its
C++ type and an independent Windows execution oracle remain unqualified.

The next actual CODE_CHANGED10is0x1412e9c30, a captured4KiB original wrapper.
Its bytes and actual inputs derive a candidate VirtualAlloc request for
488,640,512bytes, NULL address, MEM_RESERVE|MEM_COMMIT/PAGE_READWRITE, followed
on success by a trailing4KiB PAGE_NOACCESS VirtualProtect. **Neither of those
API calls has executed in this run.** The current stop remains missing code
coverage at the wrapper entry, not an observed failed allocation.

The next shared-memory implementation contract is
[JSNOW virtual memory](JSNOW-VIRTUAL-MEMORY.md): real process-owned reserve/
commit backing, initial zeros, common query/protection state, an enforced guard
page, worker/session lifetime and 4KiB guest pages on larger-page hosts. The
existing4MiB heap cannot substitute for this request. No new allocator return
value or protection success is invented. Prepare this captured wrapper and
qualify the memory layer together before the next original-entry replay.

All lanes are released. No phone connection is needed yet. Complete startup,
graphics, a GTA frame/gameplay, iPhone GTA,120FPS/max-quality/10%chip and
long-session heat remain unqualified. Active-run paragraphs below are history.

**Latest completed result — 10 November: original initializer entered.**
gta-live-initializer-startup-v1 completes in651.346seconds, with the same
runtime/CPU profile/original entry/limits. It passes the old indirect-call
boundary and reaches CODE_CHANGED10at0x1412de060:
14,500,593,527native-budget units/226dispatches/223handled records. The advance
is16original instructions and zero additional API calls, not completed startup.

live-initializer-transition-v1.json verifies the entire223-record prefix and
34earlier states, then checks more than a changed program counter: the16literal
original instructions, all16final general registers, architecturally defined
arithmetic flags and five actual stack return/save words match the observed
call path. Nine altered-evidence controls reject wrong counts, register/flag
state, return/save words, literals, target bytes, API counts and boundaries.
XOR's undefined auxiliary-carry flag is not qualified. The pre-value of the
loaded global is conditionally deduced from this path/final EAX; it was not
independently captured, and the global write was not separately read back.
This is an explanatory bounded path check, not a Windows execution oracle.

The original calls0x1412de060with RCX0x141f19190/RDX0x1d200000/R8=0/R9=1.
No allocation is established merely by that size-shaped argument. The routine
starts by saving registers, storing an original table-shaped image pointer, clearing
object fields and reading per-thread data. The remainder and its dependencies
must be followed before assigning an allocator/service meaning. A4KiB live
capture is retained at the new stop; the old uncovered byte was correctly
rejected by the existing code guard. It was not silently executed.

gta-live-initializer-code-v2 prepares that exact captured window:6,713partial
instructions,54windows/60,388bytes. Three formerly uncovered stop operations
become guarded original instructions; every other prior operation, original
binary asset, indirect root and2,825projected bodies stays exact. No runtime,
CPU answer, original bytes, branch or guest state changes. The recipe separately
binds this added observation/analysis while retaining the first indirect-root
capture as the sealed replay driver's baseline contract; native deltas from
that driver remain relative to the earlier CPUID boundary.

gta-live-initializer-startup-v2 now owns the sole Mac build/run lane, with the
same entry, CPU profile, runtime and limits. Inspect its actual next requirement
before implementing unknown memory/TLS behavior. No phone connection is needed
yet. No initialization/graphics/GTA frame/gameplay/120FPS/10%chip/long-session
heat milestone is qualified. Active-run descriptions below are historical.

**Current work — 10 November: live initializer code captured and prepared.**
The read-only original-entry replay completes in670.944seconds at exactly the
prior boundary:14,500,593,511native-budget units/226dispatches/223records,
CONTROL6at0x141804ff2to0x14194df54. gta-initializer-image-observation-v1 checks
all223records,34pre-terminal samples and the complete terminal state, allowing
only independently checked clock/cookie/pointer relationships. Its post-stop
reads preserve the whole CPU, result and inspection snapshot. It captures
4,928image bytes across target/callee/caller/table. This is new code evidence,
**zero execution advancement**, with no runtime/profile/limit/game changes.

initializer-live-images-investigation-v1.json binds all bytes and seven changed-
evidence rejections. The target calls0x140001068, then its captured prefix reads
the original PE TLS index at0x142f75b60and its per-thread pointer array. The
callee contains flag-conditioned initialization and several further direct
calls; its complete effects and those callees are not yet established. The
generic decoder marks the GS load unallowed, but the existing special emitter
correctly supplies its checked GS-base load. It is **not a newly missing
instruction** or a reason to invent TLS success responses.

The smallest justified change is preparation coverage, not new API behavior.
gta-live-initializer-code-v1 adds the actual indirect-entry root and two exact
captured windows (target4KiB/callee512bytes):53windows/56,292bytes,
6,593partial instructions. Every prior operation, original binary asset and
2,825qualified projected scalar body stays exact; newly discovered bodies keep
the original full-state copy. The captured target window has no unsupported
instruction stop. Further uncovered callee/address-taken edges stay explicit
static stops; they are not all established live blockers. No original byte,
global, branch, CPU-model answer, memory permission or stale-code guard changes.

Ranked next requirements:

1. Execute the now-covered original indirect target with the unchanged entry,
   runtime/profile and limits, checking all223prior API records/34states.
   initializer-prefix-comparison-v1 qualifies the comparison with12altered-
   evidence rejections. Terminal state may advance and is not forced equal.
2. Inspect the next actually reached callee/import/memory operation, including
   its live bytes and arguments. More TLS or allocator behavior is not assumed
   from function shapes or constants. Independently qualify any new service or
   instruction before admitting it.
3. Connect required original modules/resources/draw state as execution reaches
   them, until the PDF's first original scene on Mac is genuinely produced.

gta-live-initializer-startup-v1 owns the sole Mac build/run lane. It starts from
the original entry and rechecks the inherited phase/permission guards. Bounded
post-stop probes additionally retain the next IP/target/RAX/RBX image windows;
invalid or inaccessible requests stay explicit, without affecting guest state.
Its source closure is frozen. No iPhone connection is needed for this run.
Initialization, graphics, a GTA frame, interactive play, phone deployment,
120FPS/maximum-quality/10%chip and long-session heat all remain unqualified.

**Latest verified result — 10 November: CPU-query stop passed.**
The original-entry run reaches a later initializer-table call at
`0x141804ff2`, through RAX to `0x14194df54`. Its final result is CONTROL6,
14,500,593,511 native-budget units / 226 dispatches / 223 handled records,
in 734.239 seconds. The former CPUID stop is no longer terminal: 193 additional
units and eight dispatches execute with the same original limits and guards.
New handled calls are SetUnhandledExceptionFilter, EnterCriticalSection,
DecodePointer twice, HeapSize, EncodePointer twice and LeaveCriticalSection.
These are startup operations, not graphics or interactive gameplay.

`cpuid-startup-transition-v1.json` verifies the retained native output and the
215-record prefix / 34 representative states, with the declared CPU identity
changes explicitly checked. Eight early snapshots retain the complete original
SYSTEM_INFO output; two later snapshots retain a 48-byte variant with the
architecture word already zero in both runs. The independent analysis checks
every byte of each exact variant and conditions only the known identity words.
It does not claim an intact API-structure lifetime or identify the original
writer of that zero word. Other bytes/registers/records remain strict. Nine
altered-evidence checks reject changed identity, padding, slice count, limits,
other results, no progress and unrelated reporting failures. This conditional
comparison is not an independent Windows execution oracle.

The raw replay receipt intentionally stays INCOMPLETE with
`KeyError: 'finishedUTC'`: the builder omitted its finish timestamp before
invoking the clock comparison, after the native process had completed. Its
finally block records the timestamp and exact failure. No raw file was rewritten
and no native run was repeated for reporting. The first independent comparison
also rejected the two later, partly overwritten identity records; that failed
read-only attempt and exact source remain in cpuid-progress-attempt-v1. The
final inspector checks those observed variants explicitly as described above.

**Next actual requirement:** extend the live observation at `0x14194df54`
before translating the next connected routines. The caller's 32 live bytes show CALL RAX followed by the
eight-byte table walk; its RBX is `0x1419b0ee0` and RDI `0x1419c0ac8`.
The first pointer in that original on-disk table matches the actual target.
The target is neither a prepared instruction nor inside an existing guarded
window. **Correction to the earlier summary:** both the final sample and final
code observation already contain its first 32 live bytes in imageProbes[0],
selected from RAX. They start `48 83 ec 28 e8 0b 31 6b fe`: SUB RSP,40 followed
by a relative call to `0x140001068`. Its later captured prefix accesses a TLS
index and GS:0x58. These bytes are observations, not proof of completed TLS
initialization or of the callee's behavior. The on-disk target bytes differ;
they must not replace the captured live bytes in a translation.

terminal-image-observer-v3 qualifies bounded checked image reads against the
current actual core at sanitized O1/O3 (15 cases each), including denied pages,
reserved gaps, invalid ranges, output-copy ownership and unchanged whole CPU,
result and snapshots. Earlier v1/v2 diagnostic builds omitted supporting include
files and remain failed with their exact sources; the source closure is fixed,
without runtime changes. terminal-comparison-v1 checks all 223 actual records
against themselves plus 12 changed-evidence rejections. Only independently
proved DecodePointer inputs, a carried EncodePointer result, the captured QPC
word and known cookie witnesses receive additional conditioning; other final
registers, memory and code probes remain strict. This is not a Windows oracle.

gta-initializer-image-observation-v1 now owns the sole Mac build/run lane.
It adds only post-stop reads of the target (4KiB), its observed direct callee
(512 bytes), caller (64 bytes) and original table (256 bytes). It reuses the
same prepared objects, runtime, CPU profile, original entry and safety limits.
No original instruction is skipped, no guest state or permissions are changed,
and no behavior is inferred from pointer equality alone. Required modules,
virtual files and actual draw state still follow as original execution reaches
them. No new target implementation is made yet.

No initialization, original GTA frame, playable
GTA, iPhone deployment, 120 FPS, 10% phone-chip usage or five-to-six-hour heat
qualification has been achieved. Older active-run paragraphs below are history.

**CPU query implementation — later 10 November; replay completed above.**
The reached bare `0F A2` now lowers to a checked core helper. CPU-model setup is
explicit, copied once before execution/worker creation, and immutable across
the process's guest threads. The bounded subset handles leaves 0 and 1 (their
ECX input is ignored) and leaf 7/subleaf 0. Missing profiles, other leaves,
other leaf-7 subleaves and other instruction encodings retain explicit stops.
It reads the low input DWORDs, zero-extends all four output DWORDs, preserves
the rest of the CPU state, and keeps ordinary budgeting/byte/execute checks.
There is no instruction-time host passthrough or extra API dispatch.

For the **Mac preparation investigation**, an Intel instruction oracle measures
the current machine's feature outputs. A frozen reference profile retains those
feature bits while declaring the existing one-CPU guest topology, basic-query
limit 7 and leaf-7 subleaf 0. This names the intended reference machine; it is
**not a declaration that the partial compiler implements every advertised ISA
family**. Any newly selected, unimplemented instruction must still stop. It is
not an iPhone CPU profile or a performance enhancement. GetSystemInfo now derives
family/model/stepping from a configured profile, and retains its prior exact
record when no profile is installed. The present reference revision is 0x8e09,
versus the earlier unspecified revision 0. No original game file is changed.

`cpuid-v2/receipt.json` records 320 Intel observations; sanitized O1/O3 each
verify the owned Windows executable, 324 accepted whole-state cases, seven
rejected cases and 14 configuration checks. These include immutable copying,
independent sessions, worker inheritance, unknown queries, NX, changed bytes,
unchanged writes and the default-disabled path. All 133 tested encoding forms
are classified; only bare CPUID is added. Five rebuilt core permission/stale-code
checks pass. The helper, Windows service and generated fixture compile into an
ARM64 static archive; this is not a signed app or a phone run. The first test
attempt incorrectly tried to release an active worker and correctly received
BUSY. Its failure/sources remain in cpuid-v1; the fixture now completes or
explicitly cancels its workers, without changing the release guard.

`gta-cpuid-code-v1` has 6,456 partial instructions. Only the old stopped CPUID's
operation changes; all other previously discovered operations, guarded windows,
roots, original binary assets and 2,825 byte-proven scalar transactions stay
the same. Newly discovered scalar functions use the original full-state copy.
Static unsupported candidates remain explicit, not reported as executed.

The reference identity changes GetSystemInfo's level/revision fields.
`cpu-profile-comparison-v1` qualifies a separate comparison that independently
checks both complete 48-byte records and conditions only those identity words.
All arguments, errors, other output bytes, representative states and other
results remain checked by the prior comparison and its cookie/encoding proofs.
It checks the actual 215-record capture against itself, a synthetic declared
profile change and eight altered-evidence rejections. Actual second-run results
are not claimed by those synthetic controls.

`gta-cpuid-startup-v1` used the sole sequential build/run lane. It starts
from the original entry with the same heap/locale/environment and instruction/
time limits, adding only the qualified reference CPU setup. Generated object
reuse checks exact bytes and the unchanged public CPU-state layout. The source
closure was frozen. Its completed native result and separate comparison are
recorded above. No iPhone connection is needed for this next code observation.

**Current verified boundary — 10 November: CPU feature discovery.**
The initializer continuation has finished its native run. It passes the earlier
register-call stop and reaches `CPUID` (`0F A2`) at `0x141809c9f`, with EAX=1
and ECX=0: the guest is asking for processor feature information. The result is
14,500,593,318 native-budget units, 218 dispatches and 215 handled API records
in 653.295 seconds. This is 315 units and three dispatches beyond the previous
run under the same instruction/time limits, runtime and owner profile.

The three new handled calls are two HeapAlloc requests (256 bytes and 4,096
bytes, both HEAP_ZERO_MEMORY) and EncodePointer for the first new allocation.
The final RBX is `0x1419c0ae8`, sixteen bytes beyond the original table start;
the stack contains the table caller's return site. This is consistent with
advancing through the initializer table, not proof that all five callbacks or
all Windows startup semantics are complete. There is no missing API name at
this stop: the native emitter lacks this CPU instruction.

The raw replay receipt remains `INCOMPLETE`: after native execution, its older
report comparator rejected the first late process-specific EncodePointer
output at call 203. That reporting failure is retained, not relabeled as a
successful raw run. `initializer-register-transition-v1.json` separately
verifies the native output, all 212 earlier records, 34 representative states,
the qualified encoding relationships and six altered-evidence rejections.
The native run was not repeated just to correct reporting.

`cpuid-boundary-investigation-v1.json` binds the actual registers, 32 captured
bytes, sealed preparation, decoder and current source hashes. The decoder
recognizes CPUID, but neither special lowering nor scalar emission implements
it. The captured following bytes store its outputs and test ECX bit 20
(SSE4.2). A bounded candidate beyond that captured span also contains leaf 7,
leaf 0 and a conditional Intel-vendor leaf 1 query. Those later queries are
**static candidates, not observed execution**. Microsoft documents the
[input/output registers and feature bits](https://learn.microsoft.com/en-us/cpp/intrinsics/cpuid-cpuidex?view=msvc-170).
No CPU feature response was chosen or injected by this investigation.

### Next requirements, in order

1. **Define the guest CPU capability contract and lower CPUID together.**
   The game is selecting processor-dependent routines. Return the guest's
   supported features, not this Intel Mac's physical capabilities or invented
   performance. Keep processor identity/topology consistent with the existing
   one-processor Windows model. The runtime presently has no qualified CPUID
   profile, and its partial vector instruction support is not proof of an
   entire SSE/AVX instruction family. An arbitrary all-zero result is not a
   qualified Windows x64 CPU model either. Establish the baseline and optional
   feature masks before enabling a GTA continuation; retain explicit stops for
   unspecified leaves. The smallest lowering reads low EAX/ECX, returns the
   four zero-extended DWORD outputs, preserves other registers/flags/memory and
   retains the ordinary instruction budget and live code guards. This is an
   instruction, not an extra Windows API dispatch. Independently compare the
   instruction's register/flag semantics with Intel, test supported and rejected
   queries, session/worker consistency, and NX/changed-code rejection. ARM64
   compilation alone would not qualify the feature claims.
2. **Reprepare the original query routine and validate the continuation.**
   Preserve every existing guarded window/root and unchanged instruction.
   Admit subsequent candidates only with live guards; do not inject registers,
   globals, table values or branch outcomes. Reuse the separately qualified
   opaque-pointer comparison, bound to the preserved raw receipt. Replay from
   the original entry with the existing limits and compare all prior evidence.
   A response that merely makes the next branch run is not a correctness test.
3. **Implement the next actually reached requirement.** Two static PREFETCH
   stops remain candidates elsewhere; no evidence establishes that either is
   the next live blocker. Do not add speculative imports or call all static
   candidates executed. Required virtual files/modules, original dynamic draw
   state and full title initialization remain separate unfinished scene work.

No runtime instruction/profile change or new original-entry replay was made
for that read-only investigation. Subsequent qualified implementation and its
active replay are described above; the diagnostic JSON intentionally retains
its original source hashes and findings. Initialization, graphics initialization, a GTA frame,
interactive gameplay, iPhone deployment, 120 FPS, 10% power and five-hour heat
qualification all remain incomplete. Older active-run paragraphs below record
historical checkpoints; this section states the current boundary.

**Latest completed continuation — 10 November, ten pointer encodings:**
`gta-crt-init-startup-v1` passes the reached encoding loop in664.085seconds:
14,500,593,003native-budget units/215dispatches/212handled records. Ten actual
EncodePointer calls at0x14180c4be return normally. crt-init-transition-v1.json
verifies202prior records/34states,113unit/10dispatch advancement and six altered
controls. The new actual stop is CONTROL6 at0x1418050e3, a register call through
RCX to0x1417f7f90. There is no additional unimplemented API at this stop.

The captured caller walks an eight-byte initializer-pointer table. Its actual
RBX0x1419c0ad8/RDI0x1419c0b00 bounds contain five entries. The unchanged original
file contains0x1417f7f90,0x1417f85f4,0x141809c7c,0x14180ff08and0x141808490.
Only the first is matched to the actual rejected target; the other raw file
entries are static preparation candidates, not newly observed guest values.
Preparation does not replace the live table or force its branch/call choices.

gta-initializer-register-code-v4 prepares these covered candidates, retaining
the earlier explicit root and every other prior instruction's semantics. Its
bounded4KiB view also completes an old truncated4c8b to guarded4c8bd2
(MOV R10,RDX). v2's too-strict old-stop equality rejection and v3's overbroad
tail-stop handling rejection are preserved with exact helper sources; v4 permits
only a proven old window-tail prefix becoming a complete admitted instruction.
Other static stops are not ignored. Six altered table/caller controls reject.
Result:6,399partial instructions,51windows/51,684bytes,2,825exact projected
functions. Two PREFETCH static stops remain explicit and are not proven reached.
That original-entry run, gta-initializer-register-startup-v1, is now completed
as described above, with unchanged runtimeC/profile/limits. No iPhone action.

The frozen old replay comparator requires exact equality for the ten newly
reached opaque EncodePointer outputs, although each process uses a new secret.
pointer-output-comparison-v1 separately qualifies the comparison correction:
all12actual encoding calls must follow that process's independently captured
EncodePointer(NULL) relationship, with only ten late opaque RAX outputs
conditioned. Ten controls include a consistent synthetic re-key and reject
wrong outputs, changing a key mid-process, altered arguments even with a
self-consistent result, errors, callers, unrelated results and memory.
Original raw receipts/output/runtime remain unchanged. The dedicated inspector
now verifies the continuation while retaining the actual raw reporting failure
described above.

Microsoft documents a different secret for each process for
[EncodePointer](https://learn.microsoft.com/en-us/previous-versions/bb432254(v=vs.85)).
The rotate/XOR representation checked here is JSNOW's qualified implementation,
not a claim about Windows' internal encoding bits or a Windows execution oracle.
No startup result here demonstrates completed initialization, a game frame,
interactive play, phone deployment,120FPS,10%power or five-hour cooling.

**Latest completed continuation — 10 November, explicit indirect target passed:**
`gta-observed-indirect-startup-v1` completes in683.501seconds with unchanged
runtimeC/profile/limits. It passes the actually observed0x1417f90f0target and
stops at the next original context, CODE_CHANGED0x14180c4a8:
14,500,592,890native-budget units/205dispatches/202handled records.
`observed-indirect-transition-v1.json` checks all202prior records/34states,
23unit advance, declared compiler-root change and six altered controls.
No additional API was called; this is a passed startup boundary, not completed
initialization or a GTA frame. Final RAX0x14180c414/RCX0x14180b870 and32actual
bytes anchor the next context. Its candidate begins a bounded original callback
table routine; callback semantics are not inferred solely from register changes.

The next preparation retains the qualified explicit root. An initial4KiB view
starting0x180b800would merge with an older0x180b790window beyond the4KiB limit,
so preparation rejects before producing output or starting a run. The attempt
is retained in gta-crt-init-preparation-attempt-v1.json; the replacement starts
at the existing0x180b790boundary under the same limit. No limit, original game
byte, execute permission or stale-code check was changed.

`gta-crt-init-code-v1` retains the explicit observed root and2,825exact projected
functions, producing6,161partial instructions in51windows/48,537bytes. One
static CC stop remains explicit; it is not proven executed. The sole next run,
`gta-crt-init-startup-v1`, replays the unchanged original entry/profile/limits.
The source closure is frozen during that build/run. No iPhone action yet.

Alongside startup, the actual base archive now supplies161static original meshes
and their161material bindings/3,470exact parameters. These are original inputs
for the first-scene gate, not a substitute scene or runtime draw. See
[geometry/material scope and proofs](JSNOW-GTA-ASSET-DECODE.md).

**Latest completed continuation — 10 November, indirect original target:**
the image-validation helper passes. The original then calls through pointer
slot `0x141b9fa08` to `0x1417f90f0`; that target was inside an existing guarded
candidate window but absent from the static discovery graph. CONTROL6 occurs
at caller `0x141804fac`, after14,500,592,867native-budget units/205dispatches/
202handled records in632.217seconds. `crt-image-transition-v1.json` verifies
the202-record prefix/34states,91unit advance and six altered controls.

The compiler now accepts explicitly bounded, provenance-bound discovery roots
inside guarded execution windows. It does not grant new guest permissions,
change API results, generate runtime code or modify original game bytes.
`indirect-entry-roots-v4` compares the default graph with the frozen previous
compiler and checks the owned Windows fixture at sanitizedO1/O3: missing target
CONTROL, prepared target success, NX ACCESS, changed bytes CODE_CHANGED and
unchanged writes success (10runs), nine malformed-root rejections, five core
guards and ARM64 generated-source compilation. Earlier integer-key, incomplete
offline-dependency staging and signed-test-comparison failures remain preserved.

`gta-observed-indirect-code-v1` adds the one actually observed target as a root,
keeping every old instruction's semantics and2,825projected functions exact.
There are5,361partial prepared instructions. The target body remains an inherited
model candidate until live guards accept it: no newly captured target bytes are
claimed. `gta-observed-indirect-startup-v1` is the completed original-entry run
reported above. Its runtimeC, profile and safety limits stayed unchanged.

**Latest completed continuation — 10 November, memory CRT:** the original
heap-release wrapper passes. Its actual HeapFree call releases `0x72001fe0`
and returns 1; the run reaches an image-inspection helper at `0x141816e70`.
Result: 14,500,592,776 native-budget units / 205 dispatches / 202 handled
records in 609.505 seconds. `memory-crt-transition-v1.json` verifies the
201-record prefix, 34 representative states, unchanged limits and six altered
controls. The next bounded 4KiB context is prepared (5,040 partial instructions,
no new static unsupported stop); `gta-crt-lock-startup-v1` is its original-entry
replay. The directory name is historical: the candidate code checks MZ/PE32+
headers and section properties, not an established lock requirement. All
uncaptured model bytes retain live byte/execute guards. No completed GTA
initialization, first scene, phone or performance milestone is established.

**Latest completed continuation — 10 November:** the original copy context
passes and reaches CODE_CHANGED at `0x141802ab8`, an adjacent CRT pointer/heap
release routine. Result:14,500,592,741native-budget units/204dispatches/201records;
all201earlier records/34states compare. A separate reporting check was corrected
to bind the intentionally expanded manifest to its preparation, rather than
require unchanged manifests. Native evidence is unchanged. The nearby bounded
4KiB context is prepared and its original-entry run is active with the same
runtime/profile/limits. See [actual comparison and scope](JSNOW-HEAP-WORD-READ.md).
The first original GTA scene and phone/FPS/power/heat gates remain unqualified.

**Current actual continuation — 10 November:** original GTA passes the heap
word-read fault. It handles two more allocations and reaches CODE_CHANGED at
`0x1417fa8d8`: 14,500,592,576 native-budget units / 204 dispatches / 201 handled
records. All199prior records/34states compare; six altered controls reject.
The next captured helper is prepared with live byte/execute checks and its
original-entry run is active. The qualified read profile and safety limits stay
the same. Read [the implementation and actual comparison](JSNOW-HEAP-WORD-READ.md).
No initialization, original GTA frame or phone/performance result is inferred.

**Latest implementation — 10 November:** read-only original observation shows
the failing word read contains a valid environment string's NUL plus three
bytes of its own backing padding. The live allocation and source conversion
are bound by actual bytes/records; previous-word arithmetic matches. A new
explicit bounded aligned-word-read option is qualified while the strict
default, writes, freed/CRT/environment bounds and code guards remain. Its
original-entry GTA continuation is active under the same limits. Read
[the actual diagnosis and checks](JSNOW-HEAP-WORD-READ.md). No completed GTA
initialization/frame, phone gameplay or performance qualification follows yet.

**Current boundary — 10 November:** the argument-cleanup continuation completes
in 644.955 seconds at 14,500,592,372 native-budget units / 202 dispatches /
199 backend records. It handles 28 additional calls, then original
`MOV RDX,[RAX]` at `0x1418081f1` stops with JN_PREPARED_ACCESS while reading
eight bytes at `0x72001ff0`. The comparison verifies 171 prior records / 34
states and six altered controls. The allocation/string cause is not established.
The qualified offline heap observer is replaying the unchanged original entry
to capture those details after the stop; memory bounds and permissions stay.
No phone action is needed. Read [the current investigation](JSNOW-MODULE-FILENAME.md).
This is startup evidence, with no GTA scene or phone/performance qualification.

**Current completed native result — 10 November:** the reached character helper
passes, handles 27 more calls and reaches CODE_CHANGED at `0x141809277`.
The result has 14,500,591,166 native-budget units / 174 dispatches / 171 backend
records. Its raw report retains a comparison failure caused by assuming a
returned stack frame keeps its cookie. Separate transition v2 validates the real
global, independent arithmetic, literal prologue, earlier records/states and
changed-evidence controls. It changes no native output or guest behavior.
The next guarded argument-cleanup window is prepared; its original-entry run is
active under the same limits and owner inputs. Read [current evidence](JSNOW-MODULE-FILENAME.md).

Two distinct original vertex programs also compile to actual iOS Metal
libraries, alongside the original texture candidates. See [shader scope and
remaining renderer work](JSNOW-GTA-FXC.md). No GTA scene or phone qualification
follows. Older current/pending descriptions below are historical checkpoints.

**Latest actual continuation — 10 November:** original GTA passes the exact
LOCK XADD and GetModuleFileNameA (returns16/error0). At14,500,590,169native-budget
units/147dispatches/144backend records, it reaches CODE_CHANGED at0x1418133b0
in the next original argument/character helper. Its captured32bytes match the
bounded containing model view; that guarded window is prepared and the next
original-entry continuation is running with unchanged limits and owner inputs.
Read [the current requirement and evidence](JSNOW-MODULE-FILENAME.md).

The connected phone has now recovered the actual Telegram `common.rpf` and
`x64a.rpf` archives, 71,816,704 bytes with whole-file hashes. The Mac baker
indexes both, finds 402 supported original texture inputs, and prepares five
rope/cable/water images with all 26 mips into 52 ASTC candidates. Six resource
requirements stay explicit. Read [the original-asset evidence](JSNOW-GTA-ASSET-DECODE.md).
No completed initialization, GTA frame, playable package or phone performance
milestone follows. Earlier pending-run statements below are historical.

**10 November, later checkpoint:** read-only observation now captures the full
later WideCharToMultiByte input. Its sole non-direct word is U+0191; the primary
Windows1252 best-fit table specifies byte 0x83. The smallest correct mapping is
qualified with the actual captured table and retained guards. The original-entry
continuation is running with unchanged limits. See
[actual request, implementation and checks](JSNOW-BESTFIT0191.md).
Separately, [the asset path](JSNOW-GTA-ASSET-DECODE.md) now decodes the original
small DLC directory and 102 resource envelopes; its 45 textures are identical
blank placeholders. No GTA scene, full bake or phone/performance result follows.

**PDF scope review — 10 November.** The whole selected invention PDF was checked
against the actual baker, graphics path and receipts. Recent work is partial
code/Windows-service preparation, not the complete baking/rendering pipeline.
Read the [PDF comparison and full-pipeline checklist](JSNOW-GTA-PREPARATION.md#pdf-alignment-review--10-november).
The next product gate remains an original GTA scene through prepared code,
assets and shaders on the Mac, followed by qualified package/iPhone delivery.

**Latest completed replay — 10 November.**
`gta-reverse1252-startup-v1` completes in 638.007 seconds at 14,500,583,201
native-budget units and 144 API dispatches, with all 141 backend records retained.
The formerly declined lowercase reverse conversion (call 133) now returns 256;
both subsequent uppercase mapping calls also return 256. The next rejection is
a later WideCharToMultiByte invocation (call 141) at the same `0x141812b38`
caller. `reverse1252-transition-v1.json` compares 132 prior records / 34 states
and distinguishes the two invocations. This is real startup progress, not a
GTA frame, complete initialization/bake, phone run or performance result.
Earlier pending-run notes below are historical.

**Current boundary — 10 November: locale mapping passes; reverse conversion.**
With the declared en-US test profile, both actual LCMapStringEx calls return 256
with error 0. The next original call is WideCharToMultiByte at 0x141812b38.
The minimal direct Windows1252 inverse is qualified against all 256 entries,
current SDK/error/ownership tests and core guards. The next original-entry replay
retains the same profile, prepared code, original bytes and limits. Read
[the reached converter, evidence and remaining work](JSNOW-REVERSE1252.md).
No initialization, GTA frame, complete bake/upload, phone gameplay or performance
milestone follows. USB is not needed yet. Older entries remain historical.

**Current boundary — 10 November: complete trace identifies missing locale setup.**
The new run retains all 131 backend records. Actual LCMapStringEx at 0x14181b87d
requests user-default lowercase mapping; the existing service correctly stops
because this process has no default locale configured. The next harness declares
an en-US user/system test profile using the existing qualified configuration API.
Runtime C, original bytes, permissions, entry and limits stay unchanged. Read
[the investigation and controlled profile change](JSNOW-DEFAULT-LOCALE-PROFILE.md).
No GTA initialization/frame, complete bake/upload, phone or performance milestone
is established. No USB action is needed yet. Older entries remain historical.

**Current boundary — 10 November: return passed; complete call capture needed.**
The original GTA replay passes F3 C3 and reaches 0x14181b830, advancing 1,756
native-budget units and five API dispatches. The raw report remains INCOMPLETE
because its 128-record observer filled. A separate limited analysis verifies
125 old records / 34 states and the actual stop, with full trace coverage false.
The qualified 1,024-record observer and guarded next-window preparation address
that diagnostic gap. Read [the current investigation](JSNOW-CASE-MAP.md).
No initialization, GTA frame, complete bake/upload, phone gameplay or performance
milestone follows. No USB action is needed yet. Earlier entries are historical.

**Latest verified boundary — 10 November: classification and cookie checks pass.**
The actual GetStringTypeW returns 1 / error 0. Original GTA reaches its successful
F3 C3 return at 0x14180b864 after 14,500,579,433 native-budget units and 128
API dispatches. The exact prefixed return is independently qualified; it keeps
all original bytes, return-site, memory, execute and stale-code checks. See
[the implementation and evidence](JSNOW-REPEAT-RETURN.md). The next original-entry
replay uses unchanged windows and limits. No GTA initialization/frame, full bake,
private prepared upload, phone gameplay or performance milestone follows.
USB is not needed yet. Earlier entries below remain historical.

**Latest boundary — original character classification, 10 November.**
The stack-helper replay completes572.155s at14,500,579,419native-budget units/
128dispatches. Original output conversion returns256/error0, then actual
GetStringTypeW(1,0x7000f640,256,0x7000fc60)stops. The independently qualified
CT_CTYPE1subset is now in the next original-entry run. Read
[the reached contract, tests and scope](JSNOW-CHARACTER-TYPE.md).
No initialization, GTA frame, complete bake/private upload, phone GTA or
120FPS/max-quality/~10%power/five-hour milestone is complete. USB is not needed.
Earlier entries below are historical.


**Latest actual result — 10 November: the text size query passes.**
gta-multibyte-startup-v1 completes948.298s,14,500,579,260native-budget units/
126dispatches. The original query returns256/error0; next actual changed-code
boundary is the original stack helper at0x1417f90a0 with RAX528. The raw
post-run reporting error is retained beside a verified receipt; no native run
was repeated for recovery. See [the current evidence and next helper](JSNOW-MULTIBYTE.md).
The stack-helper continuation retains original bytes, guards, runtime C and
existing limits. There is still no completed initialization, GTA frame, full
bake/private upload, phone GTA,120FPS/max-quality/~10%power or five-hour proof.
No USB action is needed yet. Earlier entries below remain historical.


**10 November 2026 — latest boundary: Windows byte-to-UTF16 conversion.**
The connected original-entry replay completed730.107s at14,500,579,244native
budget units/126dispatches, advancing1,423units/five dispatches. The actual next
request is MultiByteToWideChar(1252,1,source,256,NULL,0). Its raw reporting
failure is retained beside a verified receipt with an exact nested-cookie
witness; no native run was repeated for recovery. Read
[the connected investigation](JSNOW-CONNECTED-STARTUP.md) and
[the implemented converter and qualification](JSNOW-MULTIBYTE.md).
multibyte-v1 passes all256mapping facts,28PE/5direct/27rejected/4parameter
cases at each sanitized O1/O3, regressions and partial ARM64 compilation.
The next original-entry run retains the existing safety bounds. No GTA frame,
completed initialization, full bake/upload, phone gameplay or performance
milestone follows. USB is not needed yet. Dated entries below are historical.


The next [memory-fill preparation](JSNOW-MEMORY-FILL.md) has now qualified the
captured immediate memory BT against Intel hardware, checked guest memory and
four actual Windows PE fixture runs. `gta-memory-fill-code-v2` retains original
assets and byte guards, 3,994 partial nodes and the existing exact projection
proof. `gta-memory-fill-startup-v1` now completes in 1,332.207 s, with
14,500,577,821 native-budget units / 121 API dispatches. The original helper
returns; its caller reaches the actual next code-version boundary `0x1418107ba`.
`memory-fill-transition-v1.json` checks 118 earlier backend records, 34 prior
representative states and five altered-evidence controls. The 87-unit advance
does not establish graphics, full initialization or gameplay. The requested
257-byte range is valid, but its complete post-fill contents were not separately
sampled. Original entry, assets, guards and limits remain unchanged.

**10 November 2026 — current verified boundary:** GTA has consumed the qualified
Windows1252 metadata. `gta-cpinfo-startup-v1/receipt.json` completes in 945.786 s
with 14,500,577,734 native-budget units and 121 API dispatches. Its actual
GetCPInfo(1252, 0x7000fea0) returns 1; all 18 defined field bytes are captured
and LastError remains 0. `cpinfo-transition-v1.json` compares 117 earlier backend
records / 34 representative states and rejects six changed-evidence controls.
The next original call is a memory-fill routine at `0x1417fa3d0`, with
destination `0x72002018`, byte 0 and count 257. Its live-byte guard rejects the
old preparation before execution. Prepare the actual captured code next; do
not replace it with a host memset or suppress the guard. Original entry, image
and limits are unchanged. This is startup progress, with no GTA graphics/frame,
completed bake/upload, iPhone gameplay, FPS or long-session thermal result.

**10November continuation — availability passes; reached CPINFO metadata qualified.**

The actual native gta-code-page-startup-v2 finishes1360.261s on this battery
run, within the unchanged bounds. It completes14,500,577,727native-budget units/
121API dispatches. IsValidCodePage(1252)at0x1418105b6returns1, preserving
LastError0. Next actual GetCPInfo at0x1418105cbhas the two arguments1252and
0x7000fea0. The five completed-unit/one-dispatch advance is startup only.

The raw launcher receipt remains INCOMPLETE because its old prefix comparator
rejected call114's changed RAXbefore a no-argument GetLastError. A separate
recovery proves both values from the actual captured clock-derived cookie XOR
outer RSP0x7000fe80, checks13literal nested-prologue instructions and both
saved words at0x7000feb8. Only this field is normalized in comparison copies;
116prior backend records/34prior states otherwise match. Five changed residual/
saved-cookie/clock/result/guard controls reject. No raw file is rewritten and
there is no repeated native execution for this reporting correction.

Use gta-code-page-startup-v2/verified-receipt.json with its sealed recovery and
code-page-transition-v2.json as the next authority, retaining the raw failure.
The latter also rejects five altered handling/result/profile/argument/skip
controls. It does not establish complete Windows-state equivalence or a frame.

cpinfo-v2 qualifies the reached service's actual18defined CPINFO field bytes
against a pinned primary NLS reference, with Windows SDK size/offset assertions.
3PE/4direct/11rejected cases pass at each sanitized O1/O3; padding/neighbors
stay unchanged, NULL output reports87and unknown pages/bad pointers stop.
Conversion/error/page-query regressions and five core guards pass; partial
ARM64 compilation remains separate from a phone build. cpinfo-v1retains an
initial fixture macro-name error; only that fixture naming was corrected.

gta-cpinfo-startup-v1 is the next fresh original-entry replay, preserving
original assets, live guards, owner profile, harness and18b/1485s/1500s limits.
Its final receipt is required to claim that GTA used these metadata. No first
GTA scene, complete bake/private upload, phone GTA,120FPS/max-setting/10%or
five-hour qualification exists. The iPhone is not required for this step.

**10November result — real GetACP query passes; code-page validation next.**

gta-ansi-query-startup-v1 completes772.384s,14,500,577,722native-budget units/
120API dispatches. Original GetACP at0x14180ff71returns1252from the explicit
conversion profile. GTA then requests552bytes through the actual HeapAlloc,
receives0x72002000and repeats its thread-data lookup/error restoration while
preparing text tables. The next actual unsupported import is IsValidCodePage
at0x1418105b6with the one UINT argument1252. No graphics request is claimed.

ansi-query-transition-v1.json verifies111prior backend records/34prior states,
the real query/result, context fields, owner profile, original-entry/guard/limit
contracts and five altered handled/page/profile/context/skip controls. The
305-unit/five-dispatch delta contains five new backend records because the
earlier unaccepted GetACP already counted as a dispatch. Complete Windows state
equivalence is not established. Getter/error raw register slots are not their
API parameters. Original assets, game account and saves remain unchanged.

The next narrow service is Windows1252availability under the configured profile.
Other pages remain explicit unsupported cases, not fabricated invalid-page
results that could select a fallback. Separate PE/import/resolved, UINT-width,
CPU/error/worker/profile/session and rejected-input qualification precedes its
next original-entry run. GetCPInfo is a nearby static edge, not yet executed.
No GTA frame, first scene/bake/upload, iPhone GTA/120FPS/max-quality/10%or
five-hour result is qualified. The iPhone remains unnecessary for this step.

context-path-model-v2.json independently explains66completed instructions
plus the final rejected CALL, all16final registers, defined final flags,
unchanged vectors and384known stack bytes, including the context and exact
return tokens. It conditions only the surviving8QPCbytes and declares every
unsampled image/thread/encoded-pointer read. It does not independently capture
those reads or the inferred heap-flag write and is not a Windows-game oracle.
Five altered register/flag/return/context/count controls reject. The retained
v1diagnostic shows the original model's off-by-one assumption: a rejected API
CALL pushes its frame but does not complete/account an instruction. That is
consistent with the core's explicit failure contract, not a skipped instruction.

code-page-v1 qualifies1PE/4direct/10rejected cases per sanitized O1/O3mode,
conversion/error regressions, core guards and partial ARM64 compilation. The
first startup launcher failed before native execution when an entirely reused
object set had no built-object key; a repeated same-directory attempt rejected
the collision. Its failed receipt is retained. The launcher now follows the
sealed reused object and original phase-binary paths. A fresh
gta-code-page-startup-v2 owns the sole lane with unchanged original-entry limits.

**9November continuation — context helper passes; actual GetACP addition qualified.**

gta-context-helper-startup-v1 completes715.270s,14,500,577,417native-budget
units/115API dispatches. It returns from0x1417fa93cto its original caller and
reaches the actual GetACP import at0x14180ff71. context-helper-transition-v1.json
verifies108prior backend records/34states and five changed-evidence rejections.
The66-unit/four-dispatch delta includes three real getter/FLS/restore backend
records and the unaccepted query, for which no backend invocation is invented.

The actual stack context at0x7000fec0holds0x141e7df80,0x141e7da80,
0x72001000at offsets0/8/16and flag1at offset24. Initial image values did not
predict the live pointer comparisons. The speculative0x14180fe2cupdate helper
is not claimed executed. No full context type/Windows-state equivalence follows.

The minimal GetACP service returns the same explicitly configured process page
used by CP_ACP conversion, not an arbitrary constant or the host locale. Unknown
profiles stop. [Contract and qualification](JSNOW-ANSI-QUERY.md) covers imported/
resolved PE use, CPU/error preservation, worker/profile/session rejection,
conversion/error regressions and partial ARM64 compilation. Querying1252does
not expand the existing converter beyond its qualified ASCII subset.

gta-ansi-query-startup-v1 is the next original-entry replay with unchanged
image/guards/harness/owner profile/limits. Its final receipt is required before
claiming this new query passed in GTA. No first scene, full bake/upload, phone
GTA,120FPS/max-quality/10%or five-hour result exists. USB is not needed yet.

**Earlier9November preparation — reached context helper.**

gta-context-helper-model-v1 matches the32actual bytes recorded at0x1417fa93c.
Its remaining992bytes are bounded arithmetic-model candidates, not captured
execution. gta-context-helper-code-v1 preserves original image assets, all
previous instruction semantics outside the added view, and every live original
byte/execute guard. It contains3935partial instructions and no static unsupported
stop inside the new view.2825byte-identical projected bodies inherit the sealed
original qualification; all other functions retain full-state copies. The
latest sealed window list, including the earlier FLS stub, is retained.

The body reads the saved thread-data object's0xC0/0xB8fields, writes a stack
context and compares pointers with global values. A pointer mismatch can call
0x14180fe2c; a different branch can call0x141810224. These are static paths,
not proof either helper or GetACP has run. The original image's initial values
are not live memory observations. No synthetic locale object is introduced.

gta-context-helper-startup-v1 rebuilt the changed units and replayed from the
original entry with the same harness, owner profile and18b/1485s/1500s limits.
The20-case/377-call original-function proof and five core guards passed. The
completed result above supersedes this preparation checkpoint. It is not a GTA
scene, phone run, complete bake,120FPS/10%or thermal qualification.

**Current9November result: saved thread data and real error restoration pass.**

`gta-last-error-startup-v1/receipt.json` completes753.397seconds on the Mac,
14,500,577,351native-budget units/111API dispatches, zero interpretation.
The original code now retrieves its saved0x72001000thread-data pointer, restores
the saved error value through the new SetLastError service, repeats the lookup/
restore, and enters/leaves the same critical-section object0x142f76778.
Both recorded setter calls preserve RAX0x72001000and LastError0. These are VOID
calls with a real checked TEB write, not a fabricated successful guest result.
Separate nonzero fixtures prove writes; a zero-to-zero game call alone cannot.

`last-error-transition-v1.json` verifies102prior backend records and34prior
representative states with checked clock/cookie/QPC conditioning. It links the
original HeapAlloc, FlsSetValue(1,0x72001000), GetProcAddress lookup36and actual
FlsGetValue result, with no intervening recorded FLS invalidation. Five changed
handled/value/error/VOID-result/skip controls reject. The delta is97completed
native-budget units/five API dispatches. There are six new backend records:
the earlier rejected SetLastError was already counted as a dispatch but had
never reached the observing backend. This is not missing/truncated tracing.
Full final Windows-state equivalence and startup completion remain unproven.

The next actual stop is CODE_CHANGED0x1417fa93c, called at0x14180ff3f;
RSP0x7000fe98contains return token0x14180ff44. The old preparation expectsAA
and requires another code view. Actual32bytes begin40534883EC20488BD9C6411800:
pushRBX, reserve stack, save the first argument, then initialize a flag byte.
Do not implement the stale AAas a new instruction or bypass its guard. Current
RCX0x7000fec0is the caller's stack context and RDX0selects its default path.
RAX0x141e7da80points to a readable32-byte image sample beginning DWORD1;
that sample does not identify or qualify an entire locale/codepage object.
Static GetACP/GetModuleFileNameA/LOCK XADD sites still have no execution proof.

In simple language, GTA can now recover information it saved for its thread
and restore Windows' error value afterwards. It then reaches another page of
startup code that has not been prepared yet. This is real startup progress,
without a rendered GTA scene or a completed game initialization.

The implemented [thread-error contract and qualification](JSNOW-LAST-ERROR.md)
passes7source-built PE/9direct and isolation/5rejection cases per sanitized
O1/O3mode. Conversion regressions and core guards pass; a partial ARM64 archive
compiles. Original assets, generated guards, entry restart, owner profile and
18b/1485s/1500s bounds remain. The lane is free; USB is not needed yet.

### Next requirements, ranked by direct evidence

1. Prepare/check the actual0x1417fa93ccontext helper. Its complete body and
   default/nondefault branches are not captured by the32-byte prefix. Use a
   bounded independently modeled decoding candidate, match the actual overlap,
   retain every live-byte/permission check and compare the next original replay.
   Do not invent API calls from the symbol names seen on untaken static paths.
2. Establish the helper's actual state reads/writes as reached. Its stack
   argument/flag initialization suggest CRT context setup; the precise object
   type and whole Windows behavior are not yet independently established.
   Preserve explicit stops instead of assigning guessed pointer/type semantics.
3. Implement only the next actually reached import/instruction with its own
   independent contract, accepted/rejected fixtures and original-entry evidence.
   Existing static LOCK XADD and text-codepage/file-name queries are candidates,
   not currently demonstrated blockers. Keep the separate legacy core-result
   error-channel discrepancy visible; the new setter did not change that core.
4. Complete initialization, then actual resources/graphics and a first baked
   scene on the Mac before private publication. Signed iPhone deployment,
   interactive gameplay, stable extended play and all requested quality/FPS/
   battery/thermal qualification remain separate, uncompleted milestones.

Reproduce the latest service replay only on the free sole lane, with a fresh
output name; this takes Mac preparation time and is not a phone gameplay test:

```sh
python3 Scripts/run_jsnow_last_error_startup.py \
  --checks Reports/local/jsnow-gta-intake-20261109/last-error-v1/receipt.json \
  --output Reports/local/jsnow-gta-intake-20261109/gta-last-error-startup-NEXT
```

No GTA frame, completed bake/private upload, phone GTA,120FPS/max-settings/10%
or five-hour cooling result exists. All corresponding qualification flags remain
false. Original game, account and save data remain intact.

**Earlier9November result: prepared initialization code passes; thread-data stub next.**

gta-post-environment-startup-v1 completes674.142seconds on the Mac,
14,500,577,246native-budget units/104API dispatches, zero interpretation.
It passes0x141809000and enters the one-time codepage initializer, which calls
the thread-data helper at0x1418087a8. GetLastError at0x1418087d6returns0 and
leaves LastError0. Its raw register/stack slots are not API parameters: this
API takes none. The next actual CODE_CHANGED stop is0x141816998, called at
0x1418087e4, with return token0x1418087e9atRSP0x7000fe88. Actual32-byte bytes:
`488b0511567701483305da6c6600740348ffe048ff25fad60b009060488b05fd`.
The old node expectsFAand requires a new guarded window; it must not execute.

post-environment-transition-v1.json verifies100prior backend records and34prior
representative states with recorded clock/cookie/QPC conditioning; five altered
skip/guard/result/limit/delta controls reject. post-environment-state-model-v1.json
independently explains all26new instructions,16final registers, flags0x206,
unchanged vector registers and216known stack bytes, including real return
tokens and only8conditioned QPC bytes. Four altered register/flag/return/count
controls reject. The zero initialization flag and FLS index1are explicit
unsampled image-read conditions, inferred from the reached trace/state. This
conditional model is not independent Windows execution or full state equivalence.

In simple terms, GTA starts choosing its text alphabet and first asks for its
thread's saved information. It reaches a small function-pointer stub for that
request. No GetACP, GetModuleFileNameA, LOCK XADD, completed initialization or
graphics passage has yet been observed; finding those names in code is not
proof they ran. This is26more actual startup-budget units/one API dispatch.

gta-reached-thread-thunk-v1 prepares the exact32-byte capture, adding four nodes
and three functions with the original full-state copy.2825unchanged projected
function bodies inherit the exact sealed proof rather than being optimized or
tested again; the receipt explicitly distinguishes reused evidence. The next
fresh original-entry replay, gta-thread-thunk-startup-v1, is running with rebuilt
function/core checks and the same original bytes/guards/limits. Keep its sources
frozen. USB remains unnecessary. No first GTA frame, full bake/private upload,
phone gameplay, requested quality/120FPS/10%or five-hour result is claimed.

**Earlier9November preparation: reached startup code prepared.**

The completed wide-conversion receipt below is the baseline. A new preparation
tool verifies every earlier decoding window against the current manifest before
adding the reached0x141809000window and the directly referenced0x14180ff08
callee view. The first512-byte view matches the actual32-byte stop capture;
the2048-byte callee view covers its referenced0x1418102e0helper as well.
Uncaptured bytes remain independent-model candidates, never execution evidence.
Every generated instruction still checks live original bytes and permissions.
The original loaded image and executable remain byte-identical; no guest state
is injected and all earlier instruction semantics outside added views match.

gta-post-environment-code-v4 has3889partial instructions,568more than the prior
manifest. Two static stops remain: LOCK XADD bytesF00FC101at0x1418104c7 and
a one-byte truncated window edge at0x141810707. They are retained, not ignored;
the next actual trace determines whether either is reached. The first routine
also contains a later GetModuleFileNameA call; that static discovery alone does
not establish that the API has been called. No speculative API was added.

gta-post-environment-compact-v2 matches the full generated CPU state and memory
effects in180,800cases at each sanitized/O3mode,61,712memory accesses and
18,416rejected-access cases. These compare generated state-copy layouts, not
Windows gameplay. The rebuilt20-case/377-original-function-call proof and five
core permission/stale-code/session guards also pass. Original-entry replay
gta-post-environment-startup-v1 now owns the sole lane, using the unchanged
harness and18b/1485s/1500s bounds. Its completed receipt is needed before any
claim that GTA passed the old stop. No iPhone/USB is needed for this work.

The first preparation attempt's integer/string dictionary-key mismatch is
preserved as an INCOMPLETE receipt; corrected preparations normalize keys.
Old preparation-time runtime hashes are not passed off as current: the tool
binds later core changes to the completed qualified replay, while requiring
compiler and ABI inputs to match. The sole changed address-space header addition
is the existing qualified stdout constant, checked against its exact snapshot.
No GTA scene, complete bake/private upload, phone GTA, max-setting120FPS/10%or
five-hour thermal result has been produced by these preparation checks.

**Earlier9November result: GTA converts the real environment and releases it.**

`gta-local-wide-conversion-startup-v1/receipt.json` completes655.377seconds,
14,500,577,220native-budget units/103API dispatches and zero interpretation.
The original code executes the full new sequence:

1. WideCharToMultiByte's actual size query returns21bytes.
2. The original allocator calls HeapAlloc for21bytes; it returns0x72001fe0.
3. The actual output conversion returns21; checked post-stop bytes at that
   pointer equal `JSNOW_RUNTIME=JSNOW` plus both zero terminators.
4. The original FreeEnvironmentStringsW(0x72001fb0) returns1. The captured
   42-byte old wide range is no longer readable. Future address reuse remains
   possible and is not claimed to be detectable from the numerical pointer.

All four new backend records preserve LastError0. The independent
`wide-conversion-transition-v1.json` checks all input/source/artifact bindings,
96prior backend records with clock/cookie and actual QPC-slot conditioning,
34prior representative states, query/output arguments, byte contents and the
actual release. Five changed result/count/skip/byte/pointer controls reject.
Raw final registers/stack remain in the receipt; full final-state equivalence
to Windows is not proven. The API recorder directly captures four register
arguments and two candidate stack slots; null default pointers are enforced by
the sealed qualified runtime, not an additional raw API-recorder capture.

The next real stop is CODE_CHANGED at0x141809000. The original caller returns
from its environment helper, stores the narrow pointer, and calls the startup
routine at0x141808fe8. Its prologue reaches0x141809000, where the old one-byte
preparation expects D4and requires a new code window. The actual32-byte capture
begins E8036F0000, a call to0x14180ff08. The stale-byte guard stops before
using that old translation. This is a reached code-preparation requirement,
not a new failed Windows API or a reason to skip/bypass original instructions.
The pointer store's global bytes were not directly sampled.

In simple terms, GTA now asks how much space its text needs, gets the space,
creates the byte-form text, and returns the old wide-form memory. That is
genuine startup progress of89budget units/three added dispatches. It has not
finished initializing or drawn a GTA frame. Next prepare and check this reached
code window and its actual next callee, retaining all guards/limits. The build
lane is free and USB is not needed yet. A complete bake/private upload, phone
GTA, max-quality/120FPS/10%and five-hour thermal qualification remain unfinished.

**Earlier9November continuation: reached text conversion qualified.**
The reached WideCharToMultiByte query has a real bounded ASCII1252implementation
with explicit virtual ACP selection, sizing/writes, exact or -1input lengths
and checked eight-argument ABI. Fourteen PE/seven configuration/31direct cases
pass at each sanitized O1/O3. Environment regressions/core guards match; partial
ARM64 compilation succeeds. Other encodings/characters/fallbacks/short-output
modes remain explicit unsupported stops, not guessed conversion success.
[Contract, evidence and limitations](JSNOW-WIDE-CONVERSION.md).

`gta-local-wide-conversion-startup-v1` is the fresh original-entry replay with
ACP1252declared, original assets/generated objects/guards/limits and a read-only
post-stop output capture. The unchanged generated-function proof is sealed and
reused; no guest checkpoint/skip is used. Keep frozen sources unchanged through
completion. The phone is not needed; actual query/later-step passage needs the
completed receipt. No GTA scene/bake/upload/phone/FPS/heat result follows yet.

**Current9November result: GTA reads its actual environment; conversion is next.**

`gta-local-environment-startup-v1/receipt.json` completes690.504seconds on the
Mac,14,500,577,131native-budget units/100API dispatches, zero interpreted
instructions. GetEnvironmentStringsW returns guest pointer0x72001fb0 with
LastError unchanged. The checked post-stop observation captures all42actual
bytes: the nonempty `JSNOW_RUNTIME=JSNOW` block and two UTF-16 terminators.
The original program scans the block and requests WideCharToMultiByte at
0x1418095ac, target0x7fff000010a5, return token0x1418095b2. That remains the
next explicit unsupported import; no text-conversion result was fabricated.

`environment-transition-v1.json` verifies sealed source/artifact/input identity,
95prior backend records with checked clock/cookie and actual stack QPC-word
conditioning,34representative prior states, every final general/vector register,
defined flags and248shared final stack bytes. The nonempty scan and its original
guarded instructions explain all78new budget units/one added API dispatch.
Five changed byte/pointer/count/return/skip controls reject. Auxiliary-flag
semantics after XOR remain undefined; this does not assert a full Windows game
oracle. The matching environment release is fixture-qualified but has not yet
been executed in this GTA prefix.

In simple terms, GTA now receives and reads the settings JSNOW declared for it.
It next asks to convert that text into the byte format its older Windows code
uses. The actual query is CP_ACP0, flags0, source0x72001fb0,21UTF-16 units,
NULL output/zero capacity, and NULL default-character pointers. Both register
and stack arguments are captured. Next establish an explicit virtual ANSI
encoding and test the conversion's sizing, embedded zeros, output bounds and
rejected modes before supplying it. The Mac's encoding is not a Windows profile.

The sole build/run lane is free. USB is not needed yet. Original game/account/
save data remain intact. No completed initialization, graphics, GTA frame,
complete baked package/private publication, phone GTA,120FPS/max quality/10%
or five-hour thermal milestone follows. All receipts above are under
`Reports/local/jsnow-gta-intake-20261109/`.

**Earlier9November continuation: qualified explicit process environment.**
The reached GetEnvironmentStringsW and matching FreeEnvironmentStringsW now
have [a bounded process snapshot and real copy/release lifetime](JSNOW-PROCESS-ENVIRONMENT.md).
Five source-built PE/22configuration/16direct cases pass at each sanitized
O1/O3, plus command-line regressions and five unchanged-core guards. A partial
ARM64iOS archive compiles. Unknown state remains unsupported; no host settings
or fabricated Windows directories enter the guest.

`gta-local-environment-startup-v1` restarts original entry with the explicitly
declared nonempty `JSNOW_RUNTIME=JSNOW` environment and a checked read-only
post-stop observation. Original game assets/objects/guards/limits remain. The
completed receipt must establish whether GTA passes the reached call; the API
fixture alone cannot. Keep its frozen source files unchanged while it runs.
Phone disconnected, no current device step. No GTA frame, complete bake/private
upload, iPhone GTA/120FPS/max quality/10%/five-hour heat result is qualified.

**Current9November result: actual launch-line query passes; environment is next.**

The completed `gta-local-command-line-startup-v1/receipt.json` records
14,500,577,053native-budget units/99API dispatches in688.741seconds on the Mac,
zero interpreted instructions. GetCommandLineA at0x1417f7e33 returns the
configured process pointer0x72000800 with LastError unchanged. The original
code stores that pointer and enters its environment helper. The next explicit
unsupported import is kernel32!GetEnvironmentStringsW at0x141809555, target
0x7fff00001018. Its pushed return token is0x14180955b.

`command-line-transition-v1.json` independently verifies all source/artifact/
input hashes,94backend prefix records with checked clock/cookie differences,
and34prior representative states. The original ten-instruction route explains
every final general/vector register and defined flag. Seven eight-byte stack
writes, including the actual caller/helper return tokens, explain the entire
168-byte shared final stack after conditioning only its surviving eight-byte
recorded QPC value. Overwritten clock locals are not discarded as variability.
Five altered pointer/flags/return/clock/skip controls reject. The raw original
receipts remain unchanged. The stack and next code bytes are directly captured;
the command-line string and global pointer store were not directly sampled in
GTA. Their contents/storage contract are separately fixture-qualified and bound
to this run's sealed runtime/owner declaration, not a complete Windows oracle.

In simple terms, GTA asked for the text used to launch it. JSNOW now supplies
the declared `GTA5.exe` text, and GTA moves on to ask for its environment
settings. This is genuine startup progress of ten budget units/one dispatch;
GTA has not finished initializing or drawn a game frame. Original assets,
byte/permission guards, original-entry replay and18b/1485s/1500s bounds remain.

Next implement a correctly owned virtual-process environment snapshot and
matching allocation/release behavior, with successful and rejected cases first.
Unknown state must not become an invented empty result or leak the Mac's own
environment. See [the reached environment requirement](JSNOW-GTA-PREPARATION.md#reached-environment-caller).
The build/run lane is free and USB is not needed yet. GTA Play, complete bake/
Telegram publication, graphics initialization, phone gameplay and requested
120FPS/max-quality/10%/five-hour heat milestones remain unqualified.

**Earlier9November continuation: explicit GetCommandLineA launch state.**
The runtime now supports an owner-supplied raw ASCII launch line, copied before
any guest API and returned from separate process-owned storage. Quotes, tabs,
spaces and arguments are retained verbatim; the original program parses them.
Missing configuration, late reconfiguration, non-ASCII/control/over-limit input
and foreign backend invocation reject. No host line, hidden arguments, mutable
CRT alias or wide-string support is invented. The reached GTA run declares
exactly `GTA5.exe` with no extra arguments before guest execution.

`command-line-v1/receipt.json` checks six real source-built PE cases, eleven
configuration cases and five direct/rejection cases at each sanitized O1/O3.
Imported/resolved calls, max/empty/quoted/tabbed input, copied/aliased owner data,
stable pointers, separate CRT storage, two-process isolation, LastError/register/
flag preservation and rejected freeing are covered. File-type regression cases
recompile against the current runtime and match; five unchanged-core guards
pass. Partial ARM64 compilation succeeds; it is not a signed phone app.

`gta-local-command-line-startup-v1` is the current original-entry replay. Only
two runtime files and the explicit owner declaration change. Original game
assets, generated objects, byte/permission guards and18b/1485s/1500s limits stay.
Do not edit its frozen sources or start another heavy build while it runs.
The iPhone can stay disconnected. No current GTA game frame, complete native
initialization, prepared-package upload, phone run or FPS/thermal result exists.
All receipts remain under `Reports/local/jsnow-gta-intake-20261109/`.

Contract: Microsoft's [GetCommandLineA documentation](https://learn.microsoft.com/en-us/windows/win32/api/processenv/nf-processenv-getcommandlinea).
This specifies borrowed process-string semantics; it is not an independent
Windows execution oracle or evidence of GTA gameplay.

**Current9November result: GetFileType passed; GetCommandLineA reached.**
The actual native child in `gta-local-file-type-startup-v1` completed in
662.961seconds:14,500,577,043native-budget units,98API dispatches, zero
interpreted instructions. It passes the output-type query, initializes the
stdio descriptor's critical section, releases the IO lock, then stops at
kernel32!GetCommandLineA at0x1417f7e33. The next return token is0x1417f7e39.
This is75budget units/four dispatches past the immediately prior boundary.

The raw runner receipt is intentionally still INCOMPLETE: its Python checker
asked for finishedUTC before finally recorded it. Its native stdout, actual
timestamps, source freeze and artifact hashes are retained. The independent
`file-type-transition-v1.json` verifies the completed native output and repeats
the pending comparisons, including91prior backend records with checked clock/
cookie differences,34recorded pre-final snapshots, actual GetFileType return2
and unchanged LastError. Four altered-evidence controls reject. It does not
rewrite the raw receipt or rerun/modify GTA to repair a reporting error.
Afterward the runner's timestamp ordering was corrected for future runs; that
Python change is not presented as a new native game run.

The build/run lane is free. Next establish the real guest launch-command-line
contract and independent checks for GetCommandLineA. The current program-name/
CRT strings are not automatically a full Windows command-line implementation;
inspect quoting, arguments, lifetime, ownership and process isolation first.
Legacy core IO's error-result channel must also be reconciled with the Win32
TEB before calling standard IO complete. The phone is not needed for this
remaining Mac compatibility work. No complete initialization, graphics, game
frame, prepared GTA upload, phone GTA or requested FPS/heat result exists.

**Latest9November checkpoint: allocator/stdio passed to GetFileType.**
`gta-compact-inner-allocation-startup-v1` completes14,500,576,968native-budget
units/94API dispatches in662.200seconds. The prior inner-allocator stop at
0x141802af8passes. Actual allocation/lock/stdio setup continues to GetFileType
at0x141808f4d, which was unsupported. Its argument is the existing core output
capability,0xfedc0001. Seven additional backend calls and761budget units beyond
the immediately preceding completed run are genuine startup progress. There
are91backend trace records; the additional three dispatches are two core
GetStdHandle calls and the rejected GetFileType call before backend invocation.

`allocation-transition-v1.json` checks the84-call prefix with clock/cookie
conditioning, new40/2816byte allocations, captured critical-object state,
output/descriptor pointers and original return token. Three altered-evidence
controls reject. It does not prove every new register/memory transition against
Windows. The checked scalar-copy layout remains in use. Changing Mac power
conditions prevent attributing the shorter elapsed time solely to that layout.

The smallest reached API addition classifies only the existing virtual character
output device; invalid values return UNKNOWN/ERROR_INVALID_HANDLE, and an
unwritable TEB error slot rejects atomically. No fictitious disk/pipe support
is added. `file-type-v3/receipt.json` checks eight source-built Windows PE cases
and twelve direct/rejection cases at each sanitized O1/O3, actual core output
bytes, resolved/imported entry points, preserved successful LastError, invalid
handle errors and foreign-backend/read-only rejection. The five memory/code
guard controls still agree at both levels. A partial ARM64 archive compiles.
The v1/v2 qualification preflight errors are preserved; they are not game runs.

`gta-local-file-type-startup-v1` now replays original entry with precisely those
three sealed source changes, unchanged generated/original assets and unchanged
18b/1485s/1500s bounds. Preserve its frozen sources until it completes. No game
frame, complete initialization, GTA phone run, prepared GTA upload,120FPS/max
settings or five-hour power/heat qualification has been produced. All current
receipts are under `Reports/local/jsnow-gta-intake-20261109/`. The phone may
remain disconnected; ask for USB only for an actual device step.

API contract: Microsoft's [GetFileType](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-getfiletype)
and [GetStdHandle](https://learn.microsoft.com/en-us/windows/console/getstdhandle).
These define behavior; they do not validate GTA gameplay or independently
execute Windows for comparison.

**Earlier9November continuation:** the creator prioritizes the original GTA V
upload after the small-title path. The selected Invention Plan permits one-time
Mac baking, private Telegram storage and native HALLOW execution on the physical
iPhone. The8November parking note below is historical. See
[the current GTA preparation and evidence](JSNOW-GTA-PREPARATION.md).

The existing HALLOW account authenticated all202legacy document metadata
records and recovered whole GTA5.exe/PlayGTAV.exe bytes. The creator then selects
the existing local Incoming/GTA5 copy; both whole local executable hashes match
that current Telegram source and the earlier original below. All199manifest
paths are present locally; this does not verify every large asset's full bytes.

After an initial battery-limited timing stop, AC power recovered. The completed
local v3 continuation passes actual FlsAlloc registration and reaches a guarded
changed-code stop at0x141815e94:14,500,575,935native-budget units,77APIcalls,
692.264seconds of Mac preparation. Its32captured helper bytes contain unsigned
DIV RCX, previously unsupported. Added register64 DIV only; real Intel results,
faults/rejections, PE dispatch and ARM64 emitter compilation qualify this
instruction addition. Guest divide-exception delivery remains unsupported.

The helper replay then completes real HeapAlloc for1144bytes, returning guest
pointer0x72001000, and stops at an old truncated caller-window edge at
0x141809ae8. Its extension subsequently executes actual FlsSetValue(1,0x72001000),
returning1and reaching a lock helper at0x141809e2c:79calls,
14,500,576,008native-budget units. The512byte helper candidate is prepared.
Lock-startup-v2 hits its wall limit during recorded Mac clamshell sleep; it
does not reach a new game boundary. gta-local-lock-startup-v3 completes with
the same binary/limits and idle-sleep prevention:82calls,
14,500,576,054units, actual lock13 enter/leave and lock12 enter. Next captured
CODE_CHANGED is a reference-count helper at0x14180fb64. Its bounded512byte
candidate subsequently executes in gta-local-locale-reference-startup-v1:
84calls/14,500,576,199units, lock12 leaves and GetCurrentThreadId returns2.
The next0x141809b07stop is a truncated PUSH R14 in an older allocation window.
Its extension subsequently reaches inner allocator0x141802af8:
84calls/14,500,576,207units, no new heap API yet. The reached inner helper is
prepared. A checked scalar-copy specialization keeps original instruction
metadata/assets, memory calls and guards intact; all2429scalar functions match
the old layout at O1with ASan/UBSan and O3. The actual377original-function calls
and five core guards also pass. gta-compact-inner-allocation-startup-v1 is the
current fresh original-entry replay. Read its completed receipt under
Reports/local/jsnow-gta-intake-20261109/ before claiming further progress or speed.
No GTA game frame, complete bake,
prepared-package publication, phone GTA run,120FPS/10%or five-hour thermal
qualification follows from these startup results. Existing app/account/game/
save data remain intact; the historical records below keep their dated scope.

**Latest8November correction:** the creator parks native compatibility work and
asks for a small whole-software-machine experiment. See
[the completed SM14 experiment](JSNOW-SOFTWARE-MACHINE.md). Its exact prepared
state lookups still run on this Mac's CPU; hardware-free and AAA/resource goals
remain unmet. The pending original FLS replay was intentionally stopped; it has
an incomplete receipt and no final continuation result. Dated work below is
compatibility evidence, not an active startup job or the requested invention.

Current direction,8 November: the creator now permits iPhone hardware for
JSNOW, targeting at most10% CPU/GPU use while retaining Telegram as permanent
game/preparation/save storage. All JSNOW work is device work. Compatibility
translation is being extended to preserve the original game's behavior;
neither that translation nor stored preparation creates offloaded processing.
The10% target,120FPS/max-settings and five-hour thermal targets remain
unqualified. See [the current product requirement](HALLOW-PRODUCT-FLOW.md).

## 8 November: separate original-game graphics reference

Inspected the earlier physical HALLOW run in
`Reports/local/jsnow-m3-20261102/startup-observer-device-v1/`. That existing
Wine/DXMT/checked-CPU reference reached intro/loading output, not controllable
GTA gameplay. It does not implement the selected upload-prepared GTA runtime
or establish the creator's10%whole-phone CPU/GPU target. It is being used to
investigate actual original-title graphics requirements, not to replace that
product requirement or reinterpret loading frames as gameplay.

Found and corrected two concrete Metal bridge errors. Color store action3 is
StoreAndMultisampleResolve; action4 is deferred Unknown, not a resolve action.
The supported bridge now accepts valid2/3 resolves and stops explicitly on
unimplemented deferred selection. Render attachments may have different sizes;
the pass uses their minimum dimensions and any smaller explicitly requested
target. Resolve checks use each color's own source dimensions, while scissor
bounds respect the actual constrained target. Original descriptors, resource
ownership, sample-count checks and invalid-range rejection remain in force.

`Reports/local/hallow-real-game-20261108/render-contract-v1/receipt.json`
records20store cases and22extent cases under ASan/UBSan/Werror, an independent
native ownership/descriptor sink,254retained checks and ARM64 compilation
against Apple's SDK enums. The identical new fixtures observe5store and12extent
contract differences in the preserved old renderer. These checks use test
resources; they are not a GPU game frame or gameplay measurement. The SDK's
MTLRenderPass.h explicitly documents target dimensions at most attachment minima;
the pinned DXMT context emits store action3 for resolve passes.

The prior real GTA buffer failure omitted its requested size and rejection
stage. Added at most one scalar diagnostic per stage/process bridge without
changing allocation limits, return statuses, ownership or original game bytes.
`buffer-diagnostics-v1/receipt.json` under the same report root checks25public
calls with independent allocation/reference/mapping cleanup, copy failures and
diagnostic suppression. Per-process reports now retain existing buffer-byte and
creation/upload counters. No memory budget was increased.

The fresh full iOS build froze the changed renderer include as an actual build
input. Its first attempt failed because an old compatibility-resource folder
was missing. Restored93files byte-identically from the preserved signed app;
these contain compatibility resources and metadata, no GTA executable/assets.
The next unsigned build and existing-profile signature succeeded. Investigation
build20261108114611 was installed in place, preserving the account/container.
The original240second diagnostic limit and memory/thermal guards remain.

The new session's observed report became background/inactive with zero presents
and stopped updating. Activating the same process did not yield an active
foreground report. It is not a comparable completed loading run, and it does
not establish which descriptor caused the earlier GTA failure. The creator was
asked to unlock the phone and leave HALLOW open. Whole-app CPU, GPU, distinct
gameplay frames, maximum settings and five-hour heat remain unqualified.
The creator subsequently confirmed playing BGMI and putting HALLOW in the
background. Treat this as an interrupted foreground observation, not proof
that either renderer correction failed. A fresh run requires HALLOW to remain
open; no further activation over the creator's other game is implied.
See `Reports/local/hallow-real-game-20261108/play-route-v1/reference-scope.json`
and the fresh device observation; keep these separate from the prepared Mac
startup evidence below.

### Foreground continuation and the next graphics requirement

After the creator confirmed foreground readiness, a fresh same-build session
`8448C67A-99CF-42AF-AE5D-14EEC7EC8FB0` completed its original240second bound.
Every retained application-state observation was active. Its final UI report
records240.830579seconds,5,172presentation callbacks and thermal state1(fair);
the child reports5,175Metal presents. These are presentation observations,
not distinct interactive game frames or measured120FPS. The creator has not
yet identified this session's visible content as a controllable game world.
Evidence: `buffer-observer-device-v2/` under the same report root.

The first actual buffer admission failure now has a precise cause:4,096bytes
requested,16,384bytes charged,268,421,632bytes already charged against a
268,435,456byte buffer budget. The remaining13,824bytes are insufficient.
No native allocation was attempted at that rejection. Completed command status
and balanced autorelease pools do not prove that all buffers should be freed.
No buffer budget has been raised and no live resource is forcibly released.

The next source candidate implements the actual pinned24byte OS-version query
(Unix operation111), using the native provider and a checked output-only guest
publication. It neither guesses a version nor fabricates a handle. It also
selects DXMT's existing `DXMT_SHADER_CACHE=0` guest-environment fallback while
native persistent-cache operations remain unsupported. The real compiler and
in-memory shader objects still run; game bytes and rendering quality settings
are unchanged. Cache persistence is disabled, not implemented by this fallback.
An explicitly replaced child environment can override it; ordinary inherited
environments retain it.

Added bounded resource ownership inventory at the first budget rejection and
original scalar render-attachment facts at each first rejection stage. These
distinguish buffers owned by the guest from retained dependencies and preserve
the descriptor before guest capabilities become native objects. They change
neither admission nor failure statuses. `graphics-continuation-v1/receipt.json`
records43OS-version cases,28buffer diagnostic observations,12public render
calls with rejection/recovery/deduplication checks,20store/22extent cases and
254retained renderer checks under ASan/UBSan and warnings-as-errors. Mock
providers establish contracts, not actual phone GPU behavior.

The new native session source also reuses the existing whole-app getrusage CPU
accounting. All app threads count, with separate one-core and initial logical-
core-capacity denominators, interval peaks and explicit interruption rejection.
Its window begins at native session start; earlier preparation is excluded.
Pause, inactive/background state, accounting failure, changed core count or a
sampling gap over four seconds invalidates continuous foreground interpretation.
This measures CPU use; it does not enforce a10%cap or measure GPU/device power.
Full unsigned ARM64 Release build `graphics-continuation-app-v1` succeeded with
42frozen inputs matching current source. Existing-profile signing produced
build20261108122844 and `graphics-continuation-device-v1` records its in-place
installation without a new launch. Foreground readiness is pending. Build,
installation and subsequent original-title observations remain separate;
the old session is not evidence of these newly installed changes. Startup,
interactive gameplay,120FPS/max-settings,10%CPU/GPU and five-hour heat remain
unqualified.

## Prepared startup input provenance


Input provenance: these Mac investigations use the previously extracted
`Reports/local/gta-readiness/GTA5.exe`,46,263,280bytes (44.12MiB), whose SHA-256
matches the September30 archive-inspection record. The host executes its
guarded native translation and embedded initial image. This is not a full PC
game installation or a live Telegram/HALLOW gameplay launch. Matching this
cached executable to the creator's current Telegram upload remains unverified
by the runs below. A read-only check of the November6 cached phone catalog
finds GTA5.exe with the same46,263,280byte length, but no content checksum.
That size match is not proof of identical contents or current cloud availability.
`Reports/local/jsnow-m6-20261107/startup-input-provenance-v1.json` records
the local SHA, historical record and limited cached-catalog comparison without
printing account or remote document references. Actual product gameplay must consume that upload through
HALLOW/JSNOW; retain Telegram as permanent game/save storage.

Latest archived native continuation,7November: [user locale name](JSNOW-USER-LOCALE-NAME.md).
8November continuation: [supported locale-name validation](JSNOW-VALID-LOCALE-NAME.md)
now has independent raw-data and real SDK calling-path qualification. The new
original-startup replay is recorded separately; its result must be read from
the completed receipt, not inferred from its running instruction counter.

8November completed original replay: IsValidLocaleName now resolves to0x760013e0
at0x141816d74. The actual next stop is GetProcAddress(LCMapStringEx) at0x141816d92.
Counts:14,500,575,589native-budget/0interpreted,61API attempts/60handled,
16,095after the unchanged original rewrite boundary. No new API body ran.
854.004223501seconds is diagnostic cost, not FPS. Original hash,18b ceiling,
1500s process/1485s native-wall limits,100k followup and guards are unchanged.
All140 frozen sources match that run. Fresh20 original-function cases/377calls
and five memory/code guards pass. Complete64m/first-write states and34pre-final
samples match. The transition analysis checks the first59API records, actual
clock/cookie-derived differences,27lookup encodings, defined flags/registers
and the real final return token0x141816d98. Three corrupted evidence copies
reject. These are consistency checks, not an independent whole-Windows oracle.
Evidence: Reports/local/jsnow-m6-20261108/gta-valid-locale-startup-v1/,
valid-locale-transition-v1.json and valid-locale-transition-negative-v1/.

The subsequently [corrected native/import return core](JSNOW-NATIVE-ENTRY-RESULTS.md)
preserves precise errors and stack identity, rejects unsupported backend
suspension and prevents callbacks after rejection/exit. It has separate51-case
O1/O3 observation and16-build SDK regression evidence. Its bounded original
comparison is separate; do not ascribe the preceding full trace to a different
core hash. Original executable, assets and archived evidence remain unchanged.
The new core's full64m and first-write (1,416,551,981native-budget units) recorded
states now match exactly in native-entry-startup-v1; fresh20function cases/377calls
and five guards pass. Its full14.5b boundary was not replayed. Aggregate
native-continuation-final-v1.json seals144 matching current source hashes and
the four intentional differences from the preceding full trace. No phone used.

## Ranked next requirements after the8November continuation

1. **Actual FLS callback registration and eventual cleanup.** The reached
   [lock implementation](JSNOW-CRITICAL-SPIN.md) now initializes14actual GTA
   objects, each with TRUE/zero LastError and captured40-byte unlocked state.
   Its36-entry table does not imply36API calls. The helper returns TRUE and the
   original caller then calls this changed function. The old translation expects
   first byte34; the captured live byte is48. CODE_CHANGED is the correct stop,
   not an unsupported XOR that may be executed with an old byte expectation.

   gta-spin-startup-v1 records14,500,575,910native-budget/0interpreted,76actual
   API calls and16,416post-rewrite. Same original/limits/guards; no checkpoint,
   skipped original work or patch. Both full prior checkpoints and pre-final
   samples match. spin-transition-v1.json checks62prefix records with clock/
   cookie arithmetic, all14lock outputs, returned TRUE and actual caller return
   token. Diagnostics use this Mac's CPU and the historical executable only.

   gta-captured-thunk-version-v2 now prepares exactly32observed bytes as a new
   immutable decoding view. All42old window records and operations outside that
   capture remain identical; original loaded assets do not change. Live-byte
   guards stay required and the new partial edge stays explicit. The32-byte
   view is a Windows-service forwarding thunk, not gameplay. A separate fresh
   gta-captured-thunk-startup-v1 replay completed under unchanged limits:
   14,500,575,913native-budget units and77API calls. Three additional thunk
   instructions reach actual FlsAlloc(callback0x141808674), which rejects the
   non-null callback explicitly at0x141816970. The76-call prefix, captured
   clock/cookie and final defined register/stack transition compare consistently.
   Empty import-only missingFunction is a diagnostic limitation; the native
   observer names the reached FlsAlloc body.

   [Bounded primary-thread FLS registration](JSNOW-FLS-REGISTRATION.md) now
   qualifies22SDK/four core-guard cases perO1/O3 sanitizer build, preserved
   native-entry/lock regressions and ARM64 archive compilation. It stores actual
   callbacks/data; required nonzero cleanup/free/exit stops before data loss.
   It does not execute FLS callbacks and rejects guest workers in this profile.
   The separate gta-primary-fls-startup-v1 original replay was intentionally
   stopped after the creator's direction correction. Its64m/first-write states
   match, but no completed original registration/next-boundary result exists.
2. **Full original initialization and external behavior reference.** Continue
   only actual reached instructions/modules/services, with the correct Win32
   contract and independent owned cases. The complete original-loop/loader
   reference remains unverified; changing PCs or consistent self-traces do not
   close it. No guessed register state, patched game or skipped original work.
3. **Actual current title identity and complete content.** The new authenticated
   Telegram source reader can verify selected original parts/files; this Mac run
   still uses the historical cached executable, not a verified full current game
   installation. Bind the creator's actual catalog/index/content hashes before
   preparing or enabling that title. Preserve accounts, original files and saves.
4. **Original world/graphics and deployment.** The separate shared-world schema
   cannot supply GTA missions, physics, scripts or shaders. Supported original
   behavior/modules and actual graphics initialization/output must exist before
   a playable adapter can qualify. ARM64 archives are compilation evidence;
   signed iOS-safe code delivery and actual phone integration remain required.
5. **The requested resource/quality targets.** These are an unresolved design
   gap, not a performance benefit established by the compatibility work. There
   is no verified mechanism in current JSNOW that bounds arbitrary AAA game
   simulation/rendering to10%of iPhone CPU/GPU. All translated work is physical
   device work, even when preparation/results are stored in Telegram. After
   real interactive gameplay,
   measure whole-process CPU and GPU work separately, distinct displayed frames,
   requested settings, battery and long-session thermals/comfort. Preparation
   may eliminate proven fixed/repeated work; it cannot assume every future
   dynamic action is precomputed. No10%/120FPS/max-settings/five-hour result yet.
   Do not launch another identical full startup replay merely to repeat an
   established prefix, or claim that clearing another API proves this resource
   gap solved. A further replay needs a specific reached change and comparison;
   compatibility and resource qualification remain separate.

GTA milestones remain separate: startup execution is observed but incomplete;
complete initialization, graphics initialization, interactive play, extended
play, iPhone deployment and performance/battery/thermal qualification are all
unachieved. A reached API lookup is genuine narrow compatibility progress,
not completion of any later milestone.

Archived final Mac compatibility diagnostic,7November: the original executable
passes GetProcAddress(GetUserDefaultLocaleName),return0x760013d0 at0x141816d56,
and stops at the actual IsValidLocaleName lookup0x141816d74.14,500,575,584native-
budget/0interpreted,60attempts/59handled,16,090post-rewrite. Neither body ran.
808.640618390seconds is diagnostic cost,notFPS. Same original/18b/1500s/1485s-
native-wall/100k followup/guards; no skipped instructions/checkpoint/game patch.
All136 frozen sources match. Fresh20 function cases/377 calls and five guards
pass; full64m/first-write and34pre-final snapshots match. Captured clock/cookie,
26lookup encodings,all other first58API fields,defined flags/registers and real
return0x141816d7a check. Three corrupted clock/flags/return-stack copies reject.
This is trace consistency,not an independent whole-Windows oracle or game frame.

user-locale-name-v6 qualifies987 canonical profiles/1,990 actual SDK calls,
20 stops plus20 separate direct checks perO1/O3 ASan/UBSan/Werror;12 current-core
regressions and ARM64 archive compile. Earlier61 exports stable,104 sources
match. Canonical underscore comparison fixed; all failed attempts retained.
Resolved-entry rejection still maps to legacy ABI4; precise adapter stops are
independently checked. No guessed locale or fake success. Aggregate
user-locale-name-startup-evidence-v1.json. No Telegram executor,game frame,
phone/gameplay/FPS/heat qualification. All lanes free; no device/data actions.

Earlier source-bound time continuation:

Latest continuation,7November: [real bounded time formatting](JSNOW-TIME-FORMAT.md).
Original portable time renderer and real six-argument SDK adapter qualify with
an independent immutable time profile/local-clock owner interface. O1/O3
sanitizers/Werror,174,807format cases perbuild,24 retained reference cases,
all86,400seconds and987AM/PM rows;63 SDK calls/13 explicit stops perbuild,ten
current-core regressions and ARM64 compilation pass. Quotes,suppression with
long discarded prefixes,actual time ranges,ignored dates,exact/short/zero output
and guarded/overlapping guest buffers qualify. Earlier60 export addresses
stable;61st GetTimeFormatEx is0x760013c0. No stub or guessed clock/profile.

Fresh gta-time-startup-v1 passes that lookup and reaches
GetProcAddress(GetUserDefaultLocaleName),0x141816d56:14,500,575,579native-budget/
0interpreted,59attempts/58handled,16,085post-rewrite. Neither body ran. Same18b/
1500s/1485s-native-wall/100k-followup/original/guards; no checkpoint/skip/patch or
cap increase.740.347471047seconds is diagnostic,notFPS. All132sources match;
20function cases/377calls and five guards pass. Full64m/first-write and34pre-final
states match. Captured clock/cookie,25lookup encodings,all other first57API
fields,defined flags/registers and actual return0x141816d5c check; three corrupt
trace copies reject. One actual lookup passed,not full initialization/frame/
gameplay/phone/maxsettings/120FPS/battery/extended heat. Next actual user-name
query has [a specific profile/SDK/edge-case plan](JSNOW-DEFAULT-LOCALE-NAME-PLAN.md).
Live storage/Play/saves,production NLS/clock and signed code delivery remain open.
Aggregate time-startup-evidence-v1.json. All lanes free; no USB needed.

Earlier locale-info continuation,7November: [typed locale information](JSNOW-LOCALE-INFO.md).
Bounded text/DWORD/font-signature queries and actual four-argument SDK behavior
qualify:36,536 expected payload cases,68 SDK calls/12 stops perO1/O3 sanitizers,
eight current-core regressions and ARM64 compilation. Correct neutral/default,
weekday and Unicode-only code-page transformations; real typed sizes and guarded
atomic output. Generic user/UI/alias behavior remains explicit unsupported.
Earlier59 entries stable;60th GetLocaleInfoEx is0x760013b0. Initial v1 fixture
expected-DWORD buffer error retained; corrected v2 qualifies.

Fresh original gta-locale-info-startup-v1 passes that lookup and stops at
GetProcAddress(GetTimeFormatEx),0x141816d38:14,500,575,574native-budget units,
0interpreted,58API attempts/57handled,16,080post-rewrite. Neither query/time body
ran. Same18b/1500s/1485s-native-wall/100k-followup/original/guards; no checkpoint,
patch,skip or increased cap.779.758488688seconds is diagnostic cost,notFPS.
All120sources match; fresh20function cases/377calls and five guards pass.
Full64m/first-write and34pre-final snapshots match. Captured clocks/cookie,
24lookup encodings,all other first56API fields,defined flags/registers and
actual return0x141816d3e check; three corrupt evidence copies reject.
One actual lookup passed,not completed initialization/graphics/gameplay/phone/
maxsettings/120FPS/battery/extended heat. Next actual time-format requirement
has [a concrete formatter/environment/SDK plan](JSNOW-TIME-FORMAT-PLAN.md).
Live storage/Play/saves,production NLS/clock and signed code delivery remain open.
Aggregate locale-info-startup-evidence-v1.json. All lanes free; no USB needed.

Earlier date continuation, 7 November: [real bounded date formatting](JSNOW-DATE-FORMAT.md).
The original Gregorian core and actual7argument SDK adapter qualify with explicit
locale identity and immutable-preference/local-date provider policy. O1/O3
sanitizers/Werror,2059independent calendar cases and37SDK cases/14explicit stops
perbuild, six prior-service regressions and ARM64 compilation pass. An inventory
weekday-order mistake and wrong initial flag bits were caught and corrected;
SDK assertions bind the current flag values. Failed/superseded evidence remains.
Valid unqualified calendars/layout/era/single-y and missing environment settings
stop explicitly. No actual date body was observed in GTA.

Fresh gta-date-startup-v1 now resolves GetDateFormatEx0x760013a0 at0x141816cfc,
then reaches GetProcAddress(GetLocaleInfoEx),0x141816d1a. Counts:
14,500,575,569native-budget/0interpreted,57attempts/56handled,16,075post-rewrite.
Same18b/1500s original/guards;767.655569910seconds is diagnostic, notFPS. The
five-unit difference includes the next unsupported call attempt. No checkpoint,
patch, skipped original code or cap increase. Fresh20function cases/377calls
and five guards pass; full64m/first-write and34pre-final states match. Captured
clock/cookie,23lookup encodings, every other first55API field, defined flags/
registers and actual return0x141816d20 check. Three corrupt evidence copies reject.
No complete initialization/frame/gameplay/phone/120FPS/extended heat result.

Next [locale-information plan](JSNOW-LOCALE-INFO-PLAN.md) has actual raw data
inventory and typed string/DWORD/blob/default/preference/SDK requirements.
No speculative query export, fabricated localized name or selector result.
Actual requested selectors remain unknown. Live provider/Play/saves, production
NLS/date owner and signed code delivery remain open. Aggregate:
date-startup-evidence-v1.json. All lanes free, sources thawed; no USB needed.

Previous continuation, 7 November: [real weighted comparison](JSNOW-COMPARISON.md).
Native pinned collation, checked nine-argument SDK calls, explicit owner defaults
and UTF-16/flags/LastError behavior qualify at O1/O3 ASan/UBSan/Werror.86 imported/
resolved cases per build, core reference/property/allocation-failure checks, four
current-core locale/semaphore regressions and ARM64 compilation pass. Non-NULL
versions and unconfigured defaults remain explicit stops; earlier57 entries stay
stable. No actual GTA comparison arguments/body were observed.

Fresh gta-comparison-startup-v1 passes GetProcAddress(CompareStringEx), returning
0x76001390, then reaches GetProcAddress(GetDateFormatEx) at0x141816cfc. Counts:
14,500,575,564native-budget/0interpreted,56API attempts/55handled,16,070after
unchanged rewrite counter14,500,559,494. Same18b/1500s;879.974211138seconds is
startup diagnostic cost, not gameplay FPS. The five-unit difference includes
next unsupported-call attempt. No patch, checkpoint, skipped guest code or cap
increase. Full64m/first-write and34pre-final snapshots match. Fresh20function
cases/377calls and five guards pass; clock/cookie,22lookup encodings, every
other first54API field, final defined flags/registers and real stack return
0x141816d02 are checked. Three corrupt evidence copies reject. Bounded trace
consistency is not an independent Windows execution oracle.

This advances one real lookup; no complete initialization/frame/gameplay/phone/
120FPS/max-settings/extended-heat result. The next confirmed requirement has a
[date-format plan](JSNOW-DATE-FORMAT-PLAN.md) with actual metadata inventory,
locale-identity/calendar/default/clock dependencies, reference gaps and precise
qualification steps. No speculative date export. Live provider/save/Play and
signed code delivery remain open. Comparison-startup-evidence-v1.json seals
current evidence. All lanes free, sources thawed; USB is not needed yet.

Previous continuation, 7 November: [real locale callbacks](JSNOW-LOCALE-ENUMERATION.md).
The bounded iterator enumerates1,001 admitted locale names through actual guest
code, with low-DWORD FALSE stop, isolated mutable buffers and real lifetime/
cancel/exit/guard handling. Two O1/O3 sanitizer groups,32 legacy regression runs
and ARM64 compilation qualify the component. Fresh original gta-locale-startup-v1
now resolves EnumSystemLocalesEx to0x76001380 and stops at the actual next
GetProcAddress(CompareStringEx),0x141816cde:14,500,575,559native/0interpreted,
55attempts/54handled,16,065post-rewrite. Neither locale/comparison body ran.
Same18b/1500s;1146.624670444seconds diagnostic, notFPS. Fresh functions/guards,
complete64m/first-write and34pre-final snapshots agree. Captured clock/cookie,
every other first53API field, final flags/registers and real pushed return are
checked; three corrupt evidence variants reject. No patch/checkpoint/skip/cap
increase. This advances one lookup, not full initialization or a game frame.
The [comparison implementation plan](JSNOW-LOCALE-COMPARISON-PLAN.md) has actual
pinned tables and official mapping/specification references; nine-argument
marshalling, locale/default/version behavior and weighted comparison remain.
Initial runner/admission failures are preserved. Full init/graphics/gameplay/
phone/FPS/heat and live provider/save/Play remain unverified. Sole lane released;
no USB needed for this Mac-side requirement.

Previous source-bound continuation, 7 November: [process DLL search](JSNOW-DLL-SEARCH.md).
Real SetDefaultDllDirectories policy and catalog candidate behavior qualify at
O1/O3 ASan/UBSan/Werror, including actual selected SDK DLL export execution11/22.
The56th callable export retains earlier55 entries; actual ARM64 compilation only.
General LoadLibrary/API-set/SxS remains unfinished. A fresh original-entry run
now passes the actual setter name lookup, returning0x76001370, and stops at
GetProcAddress(EnumSystemLocalesEx),0x141816cc0:14,500,575,554native/0interpreted,
54attempted/53handled,16,060post-rewrite. The setter body was not invoked by GTA.
Same18b/1500s;775.219304125seconds diagnostic cost, notFPS. Fresh20function cases/
377calls, five guard cases, complete64m/first-rewrite records and34pre-final
snapshots agree. Transition-v2 checks captured clock/cookie arithmetic, every
other first52 API field, final defined XOR flags/registers and pushed return.
Corrupted clock/flags/return evidence rejects. No patch/checkpoint/skip/limit change.
The next [locale callback/data requirement](JSNOW-LOCALE-PLAN.md) is investigated:
existing data has1,001non-alias entries, versus64fixed callback slots and no
locale early-FALSE mode. No fake locale list or success export was added.
Full init/graphics/gameplay/phone/FPS/heat and live provider/save/Play remain
unverified. Sole lane released; no USB needed for the next Mac-side work.

Previous source-bound continuation, 7 November: [guest filesystem and real symbolic links](JSNOW-TELEGRAM-FILESYSTEM.md).
The reached CreateSymbolicLinkW service now has real namespace/link state and a
bounded file-index/range provider interface, qualified through actual Windows
SDK imports and native resolved calls at O1/O3 ASan/UBSan/Werror. The55th callable
export retains earlier54 addresses. ARM64 compilation only. The sealed-host
original-entry retry now passes the actual link lookup, returning0x76001360,
and stops at GetProcAddress(SetDefaultDllDirectories),0x141816ca2:
14,500,575,549native/0interpreted,53attempted/52handled,16,055post-rewrite.
No symbolic-link body has run in GTA. Complete64m/first-write states and34
pre-final deep samples agree; filesystem-original-transition-v1 separately
checks clock/secret arithmetic and every other first51 API field. Same18b/1500s,
1102.40s diagnostic cost, notFPS. A preceding timing-preflight stop is preserved;
the retry used the identical sealed host, no checkpoint/skipped original code.
Next establish actual per-process DLL search/module-candidate behavior before
advertising SetDefaultDllDirectories. Actual flags/paths remain unobserved.
The actual live TDLib provider, save persistence and HALLOW Play
adapter remain unconnected to this backend. No game frame/phone/FPS/heat result.

Previous source-bound continuation, 7 November: [actual loader and callback lifetime](JSNOW-IMAGE-LIFECYCLE.md).
Automatic DLL/TLS attach, rollback and thread/process detach, static TLS,
borrowed namespace lookup, and trusted real selective unload now qualify for
the bounded prelinked set. A real native-dispatched Windows simple callback
can defer an acquired DLL release until its actual return; normal imported and
GetProcAddress-resolved FreeLibraryWhenCallbackReturns calls qualify. The new
callable export52 is backed by checked instance/reference/return/detach/unmap
behavior, not a success-only stub. Guest queue scheduling and general runtime
module admission remain unfinished. O1/O3 sanitizer/Werror and independent
export-table checks pass; ARM64 archive compilation only.

Current exact-code guards qualify ten cases/four malformed-window rejections.
The archived/current original64m prefix still matches all41 recorded states,
25APIs and resume0x143509914. The fresh original replay passed the previous
FreeLibraryWhenCallbackReturns lookup at0x141816c2a: it returned real entry
0x76001330 and GTA reached GetCurrentProcessorNumber at0x141816c48. Counts:
14,500,575,534native/0interpreted,50attempted/49handled APIs,16,040instructions
after the identical rewrite-entry counter14,500,559,494. The instruction-budget
counter increases by five, including the next explicitly unsupported call;
one previously blocked lookup really succeeds. This is not GTA
invoking the callback-release body, completing initialization or rendering.
The18b/1500s investigation limits were unchanged;1022.79s is startup diagnostic
cost, not an FPS result. Receipt: gta-callback-startup-v1 under the7November set.

Full64m and first-write records match the prior corrected-stack run exactly;
all34 pre-final deep snapshots also match. The first48 API records differ in
real clock inputs, pointer-secret outputs and derived values. They were not
silently projected away: callback-original-transition-v2.json verifies guarded
original cookie arithmetic from captured FILETIME/QPC/thread/process/stack
inputs, both pointer encodings, every available lookup-encoding transition,
and exact equality of every other first48 API field. This is a bounded
trace-conditioned consistency check, not an independent Windows oracle.

GetCurrentProcessorNumber now implements the existing one-virtual-processor
model (number0). It does not report a host core number or add processing power.
processor-number-v2 qualifies main/three real workers, SDK import/named/native
calls, DWORD zero-extension, preserved registers/flags/LastError, foreign backend
and unaligned-entry rejection, and unchanged earlier52 exports; ARM64 compilation
only. Its v1 failure exposed an invalid fixture assumption about builtin ordinal
lookup. That lookup remains explicitly rejected and now has a negative probe;
the fixture uses supported named/native paths. No resolver restriction was lifted.

A second fresh original replay, gta-processor-startup-v2, passed that real
processor-number lookup and reached GetLogicalProcessorInformation at
0x141816c66:14,500,575,539native/0interpreted,51attempted/50handled APIs,
16,045post-rewrite. The previous lookup returns real entry0x76001340; GTA has
not invoked its body. processor-original-transition-v1.json verifies the
unchanged pre-final snapshots and separately explains clock-derived values.
The first attempt, gta-processor-startup-v1, stopped at its wall limit before rewrite
reentry after the Mac's recorded clamshell sleep. Its6,907,260,928native/25API
prefix is not further startup progress. Its derived postEntryNativeInstructions
field incorrectly subtracted a zero/unreached target; the immutable receipt is
retained and processor-replay-partial-assessment-v1.json explicitly corrects it
to null. The diagnostic now emits null and a separate partial-run status when
reentry was never reached. Native CLOCK_MONOTONIC includes sleep; Python's
mach_absolute_time elapsed excludes it, as the installed macOS clock manual
confirms. The retry, gta-processor-startup-v2, uses the same caps and a temporary
idle-sleep assertion; a closed lid still suspends the Mac. No limits increased.

GetLogicalProcessorInformation is now qualified as export54 at0x76001350.
It describes the same one virtual CPU with core, NUMA-node and package records;
it invents no cache sizes or physical processing power. processor-topology-v1
checks the SDK's actual32byte record layout, all96 short-buffer capacities,
real size-query/copyout and state preservation, invalid/read-only/aliased output
rejection, unchanged earlier53 exports and ARM64 compilation. O1/O3 sanitizer/
Werror runs pass. Microsoft's
[query contract](https://learn.microsoft.com/en-us/windows/win32/api/sysinfoapi/nf-sysinfoapi-getlogicalprocessorinformation)
and [record layout](https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-system_logical_processor_information)
define this component behavior, not GTA compatibility or hardware performance.

gta-topology-startup-v1 completed from the original entry under the same18b/1500s
bounds:14,500,575,544native/0interpreted,52attempted/51handled APIs,
16,050post-rewrite. The real topology lookup at0x141816c66 returns0x76001350;
the next actual unsupported lookup is CreateSymbolicLinkW at0x141816c84.
No processor-query body is invoked by GTA in this trace. It reused only eight
hash-verified unchanged native translation objects; runtime/backend were rebuilt,
no guest checkpoint restored and no original guest instruction skipped. Current
native function/optimized guard checks and complete64m/first-write comparisons
pass. All34 pre-final deep snapshots match. topology-original-transition-v1.json
checks original clock/secret arithmetic and every other first50 API field;
its new analysis source preserves the earlier source under a matching hash.
785.67seconds is diagnostic startup cost, not gameplay FPS or a phone measurement.
See [processor-query evidence and next requirements](JSNOW-PROCESSOR-QUERIES.md).
No GTA initialization, graphics/frame, gameplay, iPhone,120FPS or long-session
thermal result. No phone/account/upload/save/cache/live Telegram action.
Continue the [pre-device checklist](JSNOW-PRE-DEVICE-CHECKLIST.md) before asking
for USB. Historical sections below retain their original source-bound scope.

Earlier continuation, 6 November: [EXE and DLLs in one process](JSNOW-MULTI-IMAGE.md).
A fixed-base process mapping/linking path now executes an owned Windows EXE
and two SDK DLLs with shared memory and real cross-image calls/returns/callbacks.
Imported-call fall-through sites were missing from the compiler's return list;
that concrete bug is fixed. Tail calls, split native units, process isolation,
failed-link atomicity and NX/changed-code/invalid-return stops qualify at O1/O3
ASan/UBSan/Werror. Existing thread services and isolated DLL/lifetime checks
also pass; ARM64 compilation only. Automatic attach/notifications, module handle
lookup, selective unload and typed threadpool/release export remain unfinished.

Fresh pre-change/current original64m prefix matches25APIs and all41 recorded
snapshots/results at resume0x143509914, with unchanged64m/45s bounds and no field
projection. The new DLL path is not executed in GTA; no further startup or deep
14.5b replay. No full initialization/frame/gameplay/phone/120FPS/extended-heat
result. Telegram persistence/minimal necessary local state stays the target;
cache migration pending. No phone/game/account/upload/save/cache/Telegram action.
Earlier sections retain their source-bound historical evidence.

Earlier continuation, 6 November: [isolated DLL entry, exports and lifetime](JSNOW-LIBRARY-IMAGE.md).
Explicit export metadata and a separate dormant DLL-image constructor now admit
an owned source-built DLL. Actual attach/export/worker-return/detach/free events
connect to the lifetime component in a trusted fixture. O1/O3 ASan/UBSan/Werror,
28 export checks with an independent LLVM reader, wrong-role/TLS/guard rejection,
thread-service regressions and ARM64 compilation pass. This is one isolated image,
not a same-process multi-DLL loader or guest callback-release/threadpool API.
No kernel32 export was added; same-process images/notifications remain next.

Fresh archived/current original64m prefix:25APIs,41identical recorded samples,
resume0x143509914; all recorded fields match under unchanged64m/45s bounds.
All20prior original PE metadata attributes also match. No further GTA startup;
deep14.5b boundary was not replayed. No game initialization/frame/gameplay/phone/
120FPS/extended-heat result. Telegram persistence/minimal local storage remains
the target; cache migration pending. No phone or game/account/save data changed.
Earlier sections retain historical source-bound evidence.

Earlier implementation, 6 November: [restricted Windows services on guest workers](JSNOW-THREAD-SERVICES.md).
TLS/FLS now use process-wide allocated indexes and separate per-thread values.
Three real x64 workers call imported/native services, share index free/reuse
and release their own values safely. The opt-in backend admits 12 services;
full graphics/CRT, cleanup callbacks, DLL notifications and threadpool remain
unsupported. Builtin kernel32 has 51 qualified entries with old addresses stable.

Fresh old-core/old-Win32 versus current comparison: both run the original 64m
prefix with 25 APIs, 41 identical recorded snapshots/results and resume
0x143509914. This is regression evidence, not further startup. The deep 14.5b
trace was not replayed under this source version. GTA gameplay/phone/120 FPS/
long-session heat remain unverified. Telegram persistence/minimal necessary
local data stays the target; cache migration is pending. No phone data changed.
Earlier sections retain their historical source-bound evidence.

Latest implementation, 6 November: [real serialized guest workers](JSNOW-SERIALIZED-WORKERS.md).
The core now shares process memory/permissions while giving bounded workers
separate CPU/stack/TEB/static TLS state and completion. Actual owned Windows x64
code runs and returns through the production core. Win32/GDI backends and TLS
notifications remain rejected for workers; DLL/threadpool/lifetime integration
is still required. No new Windows export is registered.

A fresh original-entry comparison executes 64 million native-budget instructions
and 25 API calls on both archived and new cores, with identical recorded results,
41 register/memory samples and resume 0x143509914. This is a regression check,
not further startup. The prior deep 14.5-billion trace was not replayed with the
new core. Earlier deep results below retain their own source versions. No GTA
frame, phone gameplay or 120 FPS/heat qualification. Telegram persistence and
only necessary local storage stay the target; cache migration remains pending.
No phone/game/account/upload/save data was changed.

Latest implementation, 6 November: [module ownership and deferred release](JSNOW-MODULE-LIFETIME.md).
A new internal C component tracks acquired versus borrowed references, reserves
one reference until callback return, and orders detach before unmap. Host-memory
checks and ARM64 compilation pass. It is not yet connected to a Windows DLL
loader or guest worker, so no new Win32 export or GTA advancement is claimed.
The last original result remains 49 attempted/48 handled APIs at
`0x141816c2a`, FreeLibraryWhenCallbackReturns. Next: real loader and worker
integration, then qualify the adapter before registering the export. Telegram
remains permanent storage; minimal local storage is the target, with cache
migration pending. No phone data, original game or existing runtime changed.
Earlier sections retain their source-bound historical evidence.

Latest diagnostic continuation: [native-call names and checked stack slots](JSNOW-NATIVE-CALL-OBSERVATION.md).
The original replay keeps the same49attempts/48handled and14,500,575,529 native
budget boundary at FreeLibraryWhenCallbackReturns,0x141816c2a. It adds98readable
candidate stack slots and qualified native-call provenance, with no further
startup or new GTA service body. Real callback/module lifetime remains next.
The new minimal-local-storage preference is recorded; cache migration remains
unfinished. No phone/data cleanup or GTA gameplay/FPS/heat result occurred.
Earlier source-bound results below retain their original evidence.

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

5–6 November 2026. This is early compatibility work on the creator's original
GTA5.exe, not GTA gameplay or a Windows host process. It uses this Mac's CPU;
the same generated slice and supporting runtime also compile for ARM64 iOS.
No phone installation, live Telegram access or performance/thermal run occurred.

The selected direction remains native JSNOW plus Telegram storage. The original
install/connect/upload/preparation/Play/save flow stays the product target.

## Latest result — timer entries resolve; wait-object service is next

Latest continuation: [never-armed timer lifecycle and next wait request](JSNOW-THREADPOOL-TIMER.md).
Real timer records retain callback/context and support unset query, cancellation,
empty wait and close; deadlines remain unsupported. Actual original GTA resolves
four timer exports, then requests CreateThreadpoolWait at `0x141816bb2`:
14,500,575,509 native-budget /0 interpreted,45 attempts /44 handled,
16,015 post-rewrite. No timer body or worker executed in GTA. Same original
prefix/assets/guards/limits; no game frame, phone run or FPS/heat qualification.
Earlier results below retain their own source/evidence boundaries.

## Earlier result — query entry resolves; timer service is next

Latest continuation: [stack-guarantee query and actual timer request](JSNOW-STACK-GUARANTEE.md).
The zero-size query is qualified; nonzero emergency reservations remain explicit
stops. Original GTA resolves its address, then requests CreateThreadpoolTimer at
`0x141816b3a`: 14,500,575,489 native-budget /0 interpreted,
41 attempts /40 handled, 15,995 post-rewrite. The function body is not
invoked in GTA. Same original prefix/assets/guards/limits; no frame or phone/FPS/
heat result. Timer worker/callback lifecycle is the next actual requirement.
Earlier observations below retain their original boundaries and sources.

## Earlier result — semaphore export passes; stack guarantee is next

CreateSemaphoreExW now has a coherent bounded implementation: real process-owned
handles/counts, access rights, release, immediate waits and close. An SDK-built
Windows program completes actual lifecycle checks; identical bytes reproduce
the earlier missing export on the archived backend. Invalid modes and required
blocking/alertable waits stop. Current module has 37 entries; regressions and
ARM64 backend compilation pass. Original replay is recorded separately; these
component checks do not establish GTA initialization, a game frame or iPhone FPS.

Actual `gta-startup-semaphore-v1` now resolves the creator at `0x76001200` and stops
at GetProcAddress(SetThreadStackGuarantee), `0x141816b1c`: 40 attempted /39 handled,
14,500,575,484 native-budget /0 interpreted,15,990 post-rewrite,739.853s. Same
original entry/rewrite/prefix/assets/guards/limits; current 37-entry backend.
`semaphore-result-v1` checks actual arguments/result against parsed module and
sealed sources/artifacts/raw output. GTA has not invoked the semaphore body.
The next default guarantee/reserved overflow space/exception model is not yet
established; no success-only setter or fake absent-feature fallback was added.
[Current semaphore report](JSNOW-SEMAPHORE.md).

## Earlier result — original module, FLS and lock export lookups pass

Actual `gta-startup-critical-ex-v1` reaches GetProcAddress(CreateSemaphoreExW)
at `0x141816afe`: **39 attempted /38 handled services**, native instruction-budget
count **14,500,575,479**, zero interpreted, 15,985 after the unchanged original
rewrite entry. GTA obtains the owned kernel32 module, all four implemented FLS
addresses and InitializeCriticalSectionEx at `0x760011f0`. It has not called the
FLS/lock APIs themselves in this trace. Full original replay: 718.343 seconds,
startup cost, not FPS. `critical-ex-result-v1` checks actual arguments/results,
parsed module table, source/artifact identities, raw output, unchanged prefix/limits.

Current source includes a bounded InitializeCriticalSectionEx implementation:
NO_DEBUG_INFO only, real lock state/recursive ownership, capacity failure and
delete/reuse. Its eight PE/backend cases /16 sessions pass under ASan/UBSan;
its export now resolves in original GTA; actual lock initialization is unobserved.
Current module and latest actual replay both have 32 entries. Unsupported
callbacks, lock flags and ownership misuse stop. Rejected indirect services retain an existing ABI-status diagnostic
limitation, documented separately. No game/asset patch or guard/ceiling bypass.

Next: coherent semaphore handle/count/wait/release/close state, independently
qualified before registering its export. Actual creation arguments are not known
from a lookup. Complete initialization, graphics, interactive/extended gameplay,
signed iPhone deployment and FPS/battery/heat qualification remain unachieved.
Play stays gated.
[Actual comparisons, implemented subsets and ranked work](JSNOW-BUILTIN-MODULE.md).

## Earlier result — actual kernel32 request and conservative export correction

Original GTA passes the old0x141816a48 code guard and requests GetModuleHandleW
at0x141816a55 with exact UTF-16 argument kernel32.dll. The diagnostic admission
barrier records and withholds the unqualified service:33attempts /32handled,
14,500,575,450native-budget count /0interpreted. This is not a newly handled
Windows service. Independent x64 execution matches all16GPRs, flags and two
new stack writes across the four local operations. The counter increases by
three because the old failed guard had already charged one attempt.

An independent core audit reproduces false export availability and false missing
exports in the import-list shim. The smallest correction now rejects both
explicitly while retaining supported calls;14old/current SDK PE/backend cases,
28sessions, qualify it separately. The actual GTA replay precedes that correction;
archived sources distinguish them. Module identity/export metadata remain the
next requirement, not a guessed kernel32 success. v11 is now compiled and partly
executed on Mac, with partial ARM64 compilation only. No full init, graphics,
GTA gameplay, phone/FPS/battery/heat qualification. Play stays gated.
[Current evidence, scope and ranked requirements](JSNOW-MODULE-LOOKUP.md).

## Earlier result — original GTA passes heap and pointer initialization

Original startup now handles all32 attempted Windows API calls: the real
process-heap request and two EncodePointer calls pass. Counter14,500,575,447native
/0interpreted,15,953after unchanged rewrite entry14,500,559,494. The next explicit
CODE_CHANGED stop is0x141816a48, a rewritten module/symbol resolver whose code
was not prepared in that run. All32 captured entry bytes match the separate
bounded model. No missing import is yet proven reached at this new boundary.

The process heap has actual backing/allocation/free/resize/requested-size,
zeroing/ownership/failure checks. Pointer helpers use per-process secret
obfuscation; EncodePointer is actually observed in GTA, DecodePointer remains
fixture-qualified. Current owned success/rejection checks pass under ASan/UBSan.
Original files, exact guards, memory bounds and safety ceilings remain intact.

Both original replays and their source-bound assessments are preserved. Latest
full replay1132.82s versus449.99s earlier: startup cost, not FPS. A short profile
and changed native grouping are recorded; the timing cause is not isolated.
New v11 source prepares the next resolver body but has not been compiled/run.
Actual module/export behavior needs argument/outcome observation before further
API implementation. Full initialization, graphics/gameplay, phone,120FPS and
long-session heat remain unverified; Play stays gated.
[Evidence, ranked next work and exact reproduction](JSNOW-PROCESS-HEAP.md).

## Earlier result — original GTA reaches process-heap initialization

Actual startup now handles 29 Windows API calls, including thread/process IDs
and a real performance counter. Fixed the Win64 entry stack's missing 32-byte
caller home area; the original caller's former out-of-bounds spill now passes.
Original native counter **14,500,575,394**, including **15,900** after the full
rewrite entry; zero interpreted instructions. API attempt30 stops explicitly at
**kernel32!GetProcessHeap, `0x141808ca0`**. This is CRT startup, not completed game
initialization or a GTA frame.

The stack fix keeps the same memory bounds and original game bytes. A fresh
64-million prefix and independent x86 diagnostic match all41 raw snapshots and
210 memory windows with the corrected initial state. Owned Windows PE fixtures
reproduce the old fault, validate all four caller homes and reject writes above
them. Identity/time, version guards and current critical-section ownership have
focused success/rejection coverage under ASan/UBSan. ARM64 evidence is compilation
only; this GTA build has not been installed or played on the iPhone.

The final native driver used an outdated pre-stack-fix API trace and rejected
valid changed addresses. Its failed receipt remains intact; a separate fresh
source/asset/binary-bound assessment validates the preserved execution against
the correct raw baseline. The driver comparison is corrected for future runs.
No checkpoint restore, model-state injection, original-check skip, stale-code/NX
bypass or game/asset patch occurred.

Next is a coherent process-owned Windows heap with checked allocation, requested
size, flags, ownership and error behavior; no dummy heap handle was returned.
Full startup, graphics, actual gameplay, extended play, phone deployment and
120 FPS/battery/heat qualification remain unfinished. Play remains gated.
[Investigation, exact comparisons, tests and ranked next work](JSNOW-CODE-COVERAGE.md).

## Earlier investigation — the next phase is understood locally

The v16 frame identifies block 355, round 30/64 of a repeated eight-byte rewrite.
It records 2,840 selected bytes read and 2,832 written. A separate unsigned 32-bit
model predicts all three saved arithmetic values exactly. Original arithmetic
and scatter-writer match independent x86 execution and actual generated native
units on 20 controlled cases / 377 calls, including 7 expected access rejections.
These fixtures do not restore a game checkpoint or change production behavior.

The whole phase's round body alone requires at least 11,032,263,360 original
instructions, derived from 4,658,895 blocks × 64 rounds × 37 instructions. This is
not timed execution or FPS and does not fit the existing 1.6 billion profile.
The static return path restores registers and leads to `0x14382abbb`, whose
original bytes `49af` are an unsupported stop inside the rewrite ranges. That
path/target has not actually executed. Do not add a guessed opcode or disable
CODE_CHANGED; capture the actual code version and prepare it correctly.

See [post-scan investigation, ranked work and exact evidence](JSNOW-STARTUP-PHASE.md).
The first actual image write is now verified separately under the same limits:
eight bytes at `0x140001000` change exactly as predicted, and the original writer
returns at `0x143761ced` after 1,416,551,981 native instructions / 25 API calls.
This uses the unchanged sealed v16 host, starting from entry. It verifies a real
image rewrite, while the later v16 boundary below remains the furthest actual
native observation. No newly written code or GTA frame has been executed here.

## Latest verified result — original scan completes and startup advances

`gta-startup-v16-scan-continuation` reaches the original scan comparison after
**1,416,548,711 native translated instructions**. Actual guest accumulator,
original comparison value and independent full-data sum all equal `0x04f78656`.
The unchanged comparison executes, then another1million original instructions
reach a different processing phase. Final total1,417,548,711native/0interpreted,
25APIcalls; resume0x1431ff6a5. This is genuine progress beyond the earlier
64million-instruction boundary, **not completed startup or GTA gameplay**.

The current instruction is CMP EAX,EDX, with counter30/limit64 in registers and
memory. The following unsigned-below branch would continue a shift/XOR/add loop.
Its larger input/output/outer-loop behavior remains unverified. Two addresses in
its data state also occur in static unsupported stops; that is not evidence those
bytes execute as instructions. No new actually reached missing import or
unsupported instruction can be named from this run.

The larger observation is explicitly evidence-bound, not an arbitrary count
increase. Full range decoding, independent CPU prefix agreement, actual native
reader tail/sentinel/access cases and measured observer timing justify it.
An initial420second v15 attempt timed out and is preserved as failure. v16 adds
retained progress, a checked before-instruction stop/resume, wall-limit state
retention and source-bound object reuse. Its caps are1.6billion instructions,
600seconds outer/585internal and1million post-comparison instructions; the last
allowance ended the observation. Normal defaults remain64million/45seconds.
Original runtime/compiler semantics, input bytes, permissions and stale-code
checks remain unchanged. No checksum/state was injected or original check skipped.

See [the complete scan and next phase](JSNOW-STARTUP-STREAM.md) and evidence
ROOT/Reports/local/jsnow-m6-20261105/completed-scan-analysis-v2/analysis.json.
The first8recorded states and all25API outcomes match v14. Separate ARM64 archive
compiles; no phone/account/Telegram operation, new host, spending or game patch.
Next investigate the new phase's original inputs/writes/exit and any changed-code
boundary, implementing only understood mismatches. Full Windows loading, startup,
graphics, gameplay, iPhone deployment,120FPS/max-settings and thermals remain open.

## Earlier continuation — independent CPU and decoded startup scan

The [range-stream investigation](JSNOW-STARTUP-STREAM.md) now explains the current
startup loop. Original code reads four-byte words through a compressed list of
125,150 image ranges and adds them into an accumulator. The list selects
37,271,153 bytes and has a decoded termination sentinel. At the current stop,
1,678,744 selected bytes have been consumed. The actual JSNOW accumulator,
independent CPU execution with replayed API replies, and an offline original-byte
prefix calculation all give0x4c961f18.

The existing local Unicorn2.1.4 diagnostic reproduces64million original x86
instructions,25replayed calls, all41 recorded register/memory states and flags,
and finalPC0x143509914. It validates an independent CPU under the same initialization
and recorded API outcomes; it does not independently validate Windows APIs/loader,
every intermediate state, iPhone execution or the whole game. No interpreter or
external host was added to the product.

Fresh gta-startup-v14-loop-watch adds only an optional read-only image watch.
Runtime/compiler sources, limits, counters, APIs and all prior recorded states
remain the same as v13; original file/guards unchanged. Generic observer checks
cover read-only valid watches, invalid addresses and malformed/outside/overflow
arguments. The directly watched accumulator supplies the JSNOW side of the
three-way prefix comparison. Partial ARM64 archive compiles separately.

The original caller alone needs at least195,673,548instructions to request the
complete four-byte words in this unchanged list, excluding all helpers. Therefore
the whole scan cannot fit the current64million observation ceiling. That is a
derived bound, not a performance measurement. Neither ceiling nor45second process
deadline was raised. The tail byte, sentinel return and following startup were
not executed. Startup has not advanced beyond the old boundary.

Evidence ROOT/Reports/local/jsnow-m6-20261105/: startup-cpu-reference-v2-loop,
gta-startup-v14-loop-watch, startup-observer-v2-watch and startup-stream-analysis-v2.
The initial analysis assertion omitted the post-return JMP from caller accounting;
failed v1 is retained, corrected v2 counts it. Production code was not changed.
Next independently qualify reader tail/exit behavior and improve the understood
native execution path while preserving original operations, counts and guards.
Any later broader observation needs a justified work bound and explicit deadline.
Exact-input native Windows loading remains a separate unresolved reference gap.
No GTA frame, full initialization, phone deployment,120FPS or heat result follows.

## Earlier investigation — same startup boundary, one real query fix

The explicit v11 investigation is complete within the available evidence.
Read [GTA startup investigation](JSNOW-STARTUP-INVESTIGATION.md) for the final
instruction, bounded memory interpretation, all 25 API calls, ranked requirements,
independent checks and exact v11/v12/v13 comparison.

v11 did not contain API arguments or memory windows. A read-only observation
repeat, gta-startup-v12-investigation, reproduces all 41 recorded register states,
64million instructions/25calls and resume0x143509914 without changing the runtime.
The cursor in the current frame advances through image data. The final MOV would
read1486; following NEG/ADD would compute1607-1486=121. Actual emitted local
MOV/NEG/ADD/CMP/JAE agrees with Intel hardware. This does not verify the entire
loop, its larger purpose, termination or complete Windows semantics.

One reached defect is fixed: the final VirtualQuery region ended half a page
short. PreparedPE now reserves zero-filled backing through a full final guest
page and uses that extent for queries/protection, retaining logical image/section
bounds and stale-code/NX guards. Original SizeOfImage and all file bytes stay
unchanged. gta-startup-v13-page-tail uses the same64million/45second limits.
All counts, final PC and 41 recorded register/memory samples match v12; the sole
recorded result difference is call24 region size0xb52800→0xb53000. This is an API
correctness improvement, **not further startup advance**.

Evidence ROOT/Reports/local/jsnow-m6-20261105/: memory-protection-v5,
startup-arithmetic-v2, startup-observer-v1, win32-query-v5 and
startup-investigation-v2. The first arithmetic test harness failed from its own
pointer-expression/IP setup errors; corrected v2 passes without changing the
production arithmetic. Failed evidence remains preserved. v13 generated code
and actual runtime/services compile into a separate ARM64 iOS archive; not a
signed app or phone result.

The next behavior change is evidence-blocked: the exact input declares unaligned
SizeOfImage0x3c95800 with SectionAlignment0x1000, and native Windows admission/
initial state have not been verified. A reference for the complete processing
loop is also missing. Do not repair the header, skip the loop, guess its state,
batch speculative APIs or raise the ceiling. Obtain exact-hash loader/loop
register and memory reference observations, then fix the first established
mismatch. Startup, initialization, graphics, gameplay, extended play, iPhone
deployment and FPS/thermal qualification remain separate and incomplete for GTA.

## What changed

- Added x64 PUSH imm8/imm32 emission using the existing checked stack helper.
  Signed immediates occupy eight bytes without changing guest flags. Operand-size,
  lock, repeat, segment and address-size variants outside this subset stay stops.
- Added GetSystemInfo for the current serialized x64 guest: one virtual processor,
  4KiB guest pages and64KiB allocation granularity. These describe the runtime's
  model; they do not create processors, measure speed or promise physical power.
- Added VirtualQuery for the actual mapped image/stack/thread/Win32-heap arenas.
  It reports page-rounded regions and image section protections, including
  adjacent matching image sections and reserved image gaps. Unknown ranges,
  including memory owned by another backend, remain explicit unsupported stops.
  Heap object bounds remain stricter than residency of the containing arena.
  Small output buffers and over-limit addresses return errors; invalid/read-only
  output pointers cannot be written. No host pointers are exposed.
- Added real guest VirtualProtect for committed image/stack/thread pages. Memory
  reads/writes, queries and execution share session-owned page state. Supports
  NOACCESS, READONLY, READWRITE, EXECUTE, EXECUTE_READ and EXECUTE_READWRITE;
  reserved-gap or cross-allocation changes fail without partial mutation.
  Copy-on-write, guard/cache/CFG modifiers and backend-owned heap protection
  remain unsupported (error50), not success-only stubs. Existing exact image
  section and heap-object bounds remain in force in addition to page permissions.
- Each newly generated instruction checks execute permission and detects changed
  original bytes on potentially written pages before using its native translation.
  A changed instruction stops with CODE_CHANGED; a non-executable page stops with
  ACCESS. Unchanged writes remain valid. Guard ABI1 requires regenerated sources
  and prevents silently linking older unguarded programs with this runtime.
  These are guest permissions, not iOS kernel changes or dynamic native code.
  Loader writes to import cells/TLS indexes also mark affected pages before the
  first instruction; they cannot bypass this byte-change check.
- Added a bounded owned-startup builder/observer. It retains exact original bytes,
  seals sources/input/decoder/manifest/binaries, compiles with ASan/UBSan on Mac,
  caps guest instructions and applies a process deadline. A partial ARM64 static
  archive is separate compilation evidence, not a signed app or full game.

API definitions were checked against Microsoft's
[SYSTEM_INFO](https://learn.microsoft.com/en-us/windows/win32/api/sysinfoapi/ns-sysinfoapi-system_info),
[VirtualQuery](https://learn.microsoft.com/en-us/windows/win32/api/memoryapi/nf-memoryapi-virtualquery)
and [MEMORY_BASIC_INFORMATION](https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-memory_basic_information).
Protection behavior uses
[VirtualProtect](https://learn.microsoft.com/en-us/windows/win32/api/memoryapi/nf-memoryapi-virtualprotect)
and [memory-protection constants](https://learn.microsoft.com/en-us/windows/win32/memory/memory-protection-constants).
These references specify API behavior; they do not validate JSNOW gameplay.

## Observed original-game boundary

Evidence is under ROOT/Reports/local/jsnow-m6-20261105/:

| Receipt | Original GTA startup observed on Mac | Boundary |
|---|---|---|
| gta-startup-v4/receipt.json |61 native instructions,0 interpreted,1 API call |GetSystemInfo missing |
| gta-startup-v5/receipt.json |85 native instructions,0 interpreted,2 API calls |VirtualQuery missing |
| gta-startup-v6/receipt.json |109 native instructions,0 interpreted,3 API calls |VirtualProtect missing at0x140a7c35e |
| gta-startup-v7/receipt.json |100,000 native instructions,0 interpreted,11 API calls |Budget, startup not complete |
| gta-startup-v8/receipt.json |1,000,000 native instructions,0 interpreted,25 API calls |Budget, startup not complete |
| gta-startup-v9/receipt.json |8,000,000 native instructions,0 interpreted,25 API calls |Budget, startup not complete |
| gta-startup-v10/receipt.json |64,000,000 native instructions,0 interpreted,25 API calls |Budget at resume0x143509914; startup not complete |
| gta-startup-v11/receipt.json |64,000,000 native instructions,0 interpreted,25 API calls |Loader-write guards; investigation baseline, startup incomplete |
| gta-startup-v12-investigation/receipt.json |64,000,000 native instructions,0 interpreted,25 API calls |Read-only API/memory observation; same boundary |
| gta-startup-v13-page-tail/receipt.json |64,000,000 native instructions,0 interpreted,25 API calls |Final-page accounting corrected; same boundary |
| gta-startup-v14-loop-watch/receipt.json |64,000,000 native instructions,0 interpreted,25 API calls |Read-only accumulator watch; decoded scan and prefix sum, same boundary |
| gta-startup-v15-scan-boundary/receipt.json |420second timeout; no final observation |Failed attempt retained; not completed startup evidence |
| gta-startup-v16-scan-continuation/receipt.json |1,417,548,711native instructions,0interpreted,25APIcalls |Original scan/comparison passed;1million post-scan instructions, next arithmetic phase |

The v11 partial preparation contains1,176 discovered instructions and7 explicit
unsupported instruction stops. This is not full-program discovery, and static
stops are not all proven executed. The earlier VirtualProtect stop is passed;
the latest run stops at its explicit instruction budget. Guest snapshots show
changing startup addresses/registers, not completed startup or a verified game
world. Current observer allows at most64million total instructions and a45second
startup-process deadline. These are safety bounds, not throughput/FPS goals.
v11 uses O1 native Mac compilation with ASan/UBSan; its ARM64 archive remains a
separate compilation check. This is not an optimized, deployed iPhone game build.

Exact original SHA-256:
`e5db0e8a1f8f6d743c09fcf95973197b9b49645dfd95b4ed15d8c7a7ba9de3f7`.
No original executable, game asset or certificate file was patched. The game
can request changes to its own guest memory through the implemented API; that
does not authorize protection bypasses or executing stale native translations.

push-immediate-v2/receipt.json checks11 encodings against Intel hardware,
unchanged registers/flags, actual PreparedPE stack writes and rejected stack
ranges;55 unsupported prefix variants are rejected. The initial v1 harness
omitted the byte field normally attached by preparation; that failed attempt
is preserved. win32-query-v2/receipt.json uses Windows SDK layout assertions and
translated service fixtures for valid queries, page-tail rounding, size/address
errors, null/read-only output rejection and unknown-range stopping. Existing
service/router behavior is retained. These fixtures are not game results.

Reproduce on the sole build lane, with a fresh output directory:

```sh
python3 Scripts/build_jsnow_owned_startup.py \
  --input Reports/local/gta-readiness/GTA5.exe \
  --output Reports/local/jsnow-m6-20261105/gta-startup-NEXT \
  --instruction-ceiling 64000000
```

## Next implementation boundary

The earlier VirtualProtect boundary is passed by the supported guest-page model.
memory-protection-v4/receipt.json covers the actual core under ASan/UBSan and a
source-built Windows executable using real imported APIs. Its unchanged-code
case exits normally; changed-code and removed-execute cases stop before stale or
non-executable code runs. Core cases include two-page rounding, reserved-gap
atomicity, access modes, stack/thread state, session isolation and cross-page
instruction changes. win32-query-v4/receipt.json retains existing CRT/query/router
behavior with the new shared model. These fixtures do not demonstrate gameplay.
The v4 proof also rejects intentionally overlapping import/TLS loader mutations
in owned fixture bytes. The v3 diagnostic build's constant-logical-operand warning
is retained; its condition was corrected without disabling compiler warnings.
v10 and v11 produce identical recorded guest traces (41 representative snapshots)
before/after loader-write tracking. This comparison is bounded to this observed
startup prefix; it is not an independent Windows behavior or game oracle.
Aggregate owned-startup-evidence-v2.json seals all three final proof receipts,
matching current sources, original executable, generated guards/assets and ARM64
archive. All gameplay/FPS/phone/long-session-heat qualification flags remain false.

Read-only guest snapshots after execution slices permit bounded startup tracing
without exposing host context/data pointers. The observer retains representative
instruction addresses, register state and API counts. A budget stop is not a game
failure or completion. Changing addresses/counters alone are not proof that every
executed instruction matches Windows semantics or that startup will complete.

An iOS-safe preparation/code delivery path remains required for newly discovered
executable code; changed bytes are rejected, not dynamically translated by this
prototype. Preserve original game behavior and DRM/security boundaries; do not
patch an error path or use an outdated prepared instruction.

The bounded-state investigation is now recorded in JSNOW-STARTUP-INVESTIGATION.md.
It found and corrected page-tail query accounting without advancing startup.
The next required evidence is exact-input loader/whole-loop behavior, before a
further justified behavior change. Do not repeatedly increase budgets, assume
changing program counters prove correctness or invent a next missing import.
A playable native adapter must qualify the original title before the
HALLOW library enables Play. This work has produced no GTA game frame, no GTA
phone run, no120FPS/max-settings result and no long-session cooling evidence.

# JSNOW: real DLL entry and exports in an isolated image

Subsequent continuation: [fixed-base shared-process EXE/DLL execution](JSNOW-MULTI-IMAGE.md).
Current-source thread and isolated-DLL regressions pass. A new original64m
prefix comparison is identical; no further GTA startup, automatic DLL loader,
notifications, selective unload or gameplay is established. The results below
retain their original source versions.

6 November 2026. A DLL is a toolbox that a Windows program opens while it runs.
JSNOW can now read that toolbox's list of tools, call its real initialization
function, use its functions, and run its cleanup before releasing its memory.
An owned Windows DLL also stays mapped until a real prepared worker returns.
The missing next step is opening several such toolboxes inside GTA's process.
This change qualifies an isolated component; it does not complete that loader.

Execution here uses the Mac's physical CPU. Core, backend, lifetime component
and the actual prepared DLL compile for ARM64 iOS, without installing an app.
Telegram remains permanent game/engine/save storage; minimal necessary local
state remains the target. Cache migration is pending. No phone, account, game,
upload, save, cache, live Telegram or paid-resource action occurred.

## What was investigated and implemented

The existing preparer rejected PE directory zero, the export directory. The
core admitted only one compiled image per process and would start its entry
point as an executable. Workers and the module-reference registry existed,
but no real guest DLL linked those components. These were concrete gaps
before implementing the pending callback/module-release service.

`PEMetadata.export_metadata` now parses bounded address, name and ordinal
tables. It retains ordinal-only exports, aliases, empty address slots, data
exports and forwarder strings. Only executable RVA candidates become discovery
roots. Section permissions cannot prove a function's signature; actual source
and execution qualify the functions used by this proof. Data and forwarders
are never exposed as callable native services. Forwarders are described,
not resolved. Export tables and strings cannot be decoded as instructions,
including when they reside in an RX section.

The profile caps address slots and names at 4,096 each and strings at 512 bytes.
Counts, table reads, relative ordinals, name ordering, duplicate names, ordinal
arithmetic and mapped targets are checked. Multiple sorted names may share a
slot. Forwarders must terminate inside the export directory; forwarded ordinals
must fit the admitted nonzero WORD range. Malformed or unsupported inputs fail
explicitly. Entryless DLLs and images without the required import directory
remain outside this initial preparation subset.

Export parsing requires explicit `allow_exports=True` or `--export-metadata`.
Default export-directory rejection remains in place. Manifests record image
role and export metadata; no existing instruction or API support is inferred
from that metadata. This follows Microsoft's
[PE export-table description](https://learn.microsoft.com/en-us/windows/win32/debug/pe-format#the-edata-section-image-only).

`jn_prepared_library_image_create` admits exact compiler-bound DLL bytes into
an isolated process image. Ordinary session creation rejects a DLL, and library
creation rejects an EXE. The image owner is dormant: stepping it reports
unsupported without executing the DLL entry as an EXE. Prepared functions can
be called through the existing restricted worker interface. Image role is
checked against immutable original input, not guest-writable headers. Guard ABI,
exact input binding, original instruction-byte checks and page protection remain.

All static TLS is rejected on this library path. It supplies neither dependency
loading, a process loader lock, thread/TLS notifications nor guest loader APIs.
The isolated owner is not a second image inside an existing executable process.
The caller remains responsible for actual entry calls, attach result handling
and cleanup; the constructor itself does not claim successful attachment.

## Real entry, return and lifetime proof

`Tests/Fixtures/JsnowOwnedLibrary.c/.def` builds a real Windows x64 DLL with the
Windows SDK compiler. Its export table contains eight slots: named code,
ordinal-only code, data, holes and one forwarder. The valid prepared fixture
discovers 85 instructions with no unsupported stops. Its imports obtain real
runtime-owned guest process/thread identities.

`Tests/PreparedLibraryImageChecks.c` acts as a trusted component dispatcher:

1. It calls the actual DLL entry with module base, PROCESS_ATTACH and NULL,
   checks its returned BOOL, and observes the source-owned attach state.
2. After successful attach it registers one module reference, then calls the
   prepared named and ordinal-only exports with checked expected results.
3. A real exported worker enters, records its thread ID and waits on an owned
   fixture flag. Only after entry is observed does the dispatcher begin the
   lifetime callback record and transfer one existing reference to completion.
4. Ordinary release cannot consume that reserved reference. Checked worker
   teardown refuses unfinished work. The mapped DLL remains readable and its
   detach counter remains zero while the worker waits.
5. After the source-owned flag is released, the worker returns through the
   actual core return gate with its expected result. The dispatcher releases
   its context and only then completes the lifetime callback record.
6. Last release produces a detach ticket. Premature unmap acknowledgment fails.
   The dispatcher calls actual PROCESS_DETACH while the image remains mapped,
   checks the source-owned cleanup state, and acknowledges detach.
7. With no worker contexts remaining, checked owner release frees the real
   backing allocation. Only afterward is unmap acknowledged and the reference
   registry destroyed. No freed pointer is dereferenced as an alleged proof.

The failed-attach variant returns FALSE, publishes no attached registry record,
calls actual PROCESS_DETACH, then releases its mapping. Attach/detach arguments
and failed-load handling follow the
[DllMain contract](https://learn.microsoft.com/en-us/windows/win32/dlls/dllmain).
Detach's return value is not used as a load-success decision.

Entry and export calls here use internal serialized contexts; they do not
qualify Windows thread creation or its DLL_THREAD_ATTACH/DETACH notifications.
The lifetime handoff is driven by trusted test code, not an implemented guest
TP_CALLBACK_INSTANCE or FreeLibraryWhenCallbackReturns call. There is no new
kernel32 export; its existing 51 entries remain unchanged. This is one isolated
DLL lifecycle, not a complete LoadLibrary/FreeLibrary implementation.

## Verification and preserved attempts

Evidence is under `Reports/local/jsnow-m6-20261105/`:

- `library-image-v3/receipt.json`: valid and failed-attach O1/O3 builds use
  ASan/UBSan/Werror. Every real entry/export call returns through the core;
  neither case runs an interpreter or a game. Valid lifecycle accounting is
  130 native-budget instructions and four API calls; failed attach/cleanup is
  50 and three. These counts are fixture evidence, not throughput or FPS.
- Each fixture's 28 export checks cover opt-in, table/string bounds, malformed
  forwarders, aliases and original-byte preservation. LLVM's independent PE
  reader matches every slot's ordinal, name and RVA or forwarder target.
- Actual prepared calls reject data/forwarder addresses, NX pages and changed
  original code. Separate SDK-built EXE and static-TLS DLL cases reject wrong
  image roles and unsupported TLS admission. Owned guard-rejection probes do
  not execute a function after detach or bypass a protection check.
- ARM64 core/backend/lifetime/actual DLL compilation produces a static archive,
  not a signed app, runnable iPhone artifact or deployed title.
- `library-image-thread-regression-v1/receipt.json`: existing restricted
  TLS/FLS workers pass all eight O1/O3 cases. Legacy FLS, five memory-protection
  cases and serialized fence/host-handoff checks pass with current sources.
- `library-image-default-metadata-v1/receipt.json`: archived/current parsers
  compare all 20 prior original GTA metadata attributes, including complete
  mapped bytes, sections, imports, TLS, relocations and code roots. They match;
  the new fields are image role and absent exports. This is parsing, not game
  execution or full game integrity verification.
- `library-image-startup-prefix-v1/receipt.json`: fresh compilation of the sealed
  v11 preparation compares pre-change core/backend against current sources.
  Both restart at original entry: 64,000,000 native-budget instructions, zero
  interpreted, 25 APIs, 41 samples, budget stop at resume `0x143509914`. Every
  recorded result/API/register/memory field matches exactly; no normalization
  or projection. The existing 64m/45s bounds are unchanged. The measured process
  durations (about 16.0/18.5 seconds) do not establish an FPS or speedup result.

The last deep source-bound GTA observation remains native-observer-v2:
14,500,575,529 native-budget instructions, 49 attempted/48 handled APIs,
GetProcAddress(FreeLibraryWhenCallbackReturns) at `0x141816c2a`. It was not replayed
with the new core, and neither the new DLL path nor callback-release body ran
in GTA. This continuation preserves a bounded original prefix, not further
startup or Windows-equivalent behavior of the complete program. Current-source
admission proofs are required before a later deep run; do not reuse old hashes
as evidence for new runtime sources.

`library-image-v1` preserves an LLVM-output reader failure: LLVM prints a
ForwardedTo field rather than an RVA for forwarders. v2 fixes the reader and
passes its narrower checks. Its fixture counters double-counted the already
observed worker prefix; v3 subtracts prior per-worker counters and adds explicit
forwarder-call rejection and expanded malformed-metadata checks. Old receipts
and source snapshots remain untouched; use v3's corrected fixture counts.

The original game executable and assets were not patched. The new library proof
uses only owned source-built DLL bytes. This is neither a DRM experiment nor an
authorization to execute modified/stale game instructions.

Reproduce in fresh directories on the sole build lane:

```sh
python3 Scripts/check_jsnow_library_image.py \
  --decoder Reports/local/jsnow-m6-20261105/gta-startup-v16-scan-continuation/decode-pe \
  --output Reports/local/jsnow-m6-20261105/library-image-FRESH
```

## Next concrete requirements

1. **Same-process DLL images.** Replace the core's single compiled-image
   assumption with guarded per-image dispatch/memory ownership, checked base
   placement/relocations, real dependencies and import/export resolution.
   Forwarders and circular/failed loads need defined bounded behavior. Prove
   with source-built EXE plus DLLs in one process before claiming a loader.
2. **Real loader notifications.** Serialize entry calls in the correct caller
   context, support required DLL/static-TLS notifications and failure rollback.
   This isolated function-call proof cannot substitute for those events.
3. **Typed threadpool dispatch.** Admit callback records tied to actual process,
   worker and module ownership; implement required queue/cancel/join/return and
   cleanup ordering. Then connect real loader/dispatcher events to the existing
   lifetime component and qualify FreeLibraryWhenCallbackReturns before export.
4. **Other thread state as actually reached.** Non-NULL FLS cleanup, CRT and
   broader services remain rejected. Widen only with understood semantics and
   independent positive/negative tests; actual GTA body arguments are unknown.

Startup execution, complete game initialization, graphics initialization,
interactive gameplay, sustained gameplay, iPhone title deployment and FPS/
battery/heat qualification remain separate milestones. N4 remains open. No new
GTA initialization, frame, phone gameplay, 120 FPS or long-session heat result
is demonstrated by this component work. Cache migration also remains pending.

# Preserve observed code targets when placing a DLL

This task supports actual GTA initialization, not scenery or gameplay
qualification. Its Bink dependency graph contains three libraries with colliding
preferred addresses. The loader already accepts bounded, data-only relocated
views, but preparation rejects guarded observed targets in such views. That
prevents retaining the asiloader initialization targets already investigated.

Use the existing compiler and relocated-image admission. Permit bounded code
windows/explicit roots with an offline relocated DLL only when each window is
identical to the original executable-section bytes. Keep the existing root
provenance, bounds, duplicates, instruction limits, DIR64 validation and runtime
guards. Do not admit changed executable bytes or combine selected-export roots
with the separate observed-root profile. Original files remain immutable.

Keeping a library at the colliding preferred base cannot form the process.
Dropping already observed targets repeats old stops. The existing data-only
placement plus guarded original targets is the smallest consistent extension.

Implementation and evidence checklist:

- [x] Add an independently constructed owned DLL with an indirect call through
  a DIR64 data pointer to a hidden function; observe preparation rejection first.
- [x] Extend PreparePE.py's explicit relocated profile, requiring original code
  window bytes. Reject changed code, data roots, malformed provenance, overlap,
  duplicates and unsupported combinations.
- [x] Execute the actual generated owned DLL under the existing loader with
  ASan/UBSan. Show missing coverage stops, admitted coverage initializes, and
  changed guest code remains rejected. Compile the same sources for ARM64 iOS.
- [x] Prepare the original three-library graph using original inputs and sealed
  observation roots. Link it and invoke normal initialization in loader order;
  record the first genuine execution boundary without bypassing it.
- [x] Implement further reached behavior only if its expected semantics are
  understood and independently testable. Update the startup report with actual
  scope and retain separate gameplay/phone/FPS/thermal milestones.
- [ ] Complete initialization of every original dependency. Current execution
  reaches further original code; the loader has not completed initialization.

Current results, reviewed fixes and raw receipt map are in
[the 12 December investigation](JSNOW-DEPENDENCY-STARTUP-20261212.md).

Primary files: jsnow/Compiler/PreparePE.py,
Tests/test_jsnow_relocated_roots.py and
Tests/PreparedRelocatedRootChecks.c. Diagnostics and receipts stay private under
Reports/local/jsnow-relocated-roots-20261211/ and
Reports/local/jsnow-bink-initializer-20261211/. One build lane, no phone install.

## Reached next boundary: XGETBV

The complete graph maps/links, then launc initialization reaches original
`0f01d0` at RVA 0x12ffe, ECX=0, after 173 native units and four implemented API
calls. Add the exact instruction only. Keep CPU-profile ABI1 unchanged; store
an independently configured, immutable virtual OS XCR0 in the private process.
Only x87+SSE state (mask 3) is admitted by this subset. This is an explicit
virtual OS choice, not a measurement of Mac/Windows/iPhone XCR0. Require the
existing explicit CPU profile's XSAVE and OSXSAVE bits. Never read host XCR0
implicitly or advertise AVX context-state implementation.

Configure only on the dormant primary process, before steps/workers, once.
XGETBV with ECX=0 returns the configured low/high halves in zero-extended
EAX/EDX, preserving all other state. Unknown profiles/masks/indexes remain
explicit unsupported stops; xstate exception delivery, XSETBV, XSAVE/XRSTOR and
ECX=1 are not implemented. Test literal results, state preservation, rejection,
worker sharing/isolation, immutable configuration, Intel read-only instruction
effects and ARM64 compilation before re-running the original chain. Do not
change original instructions, their feature-check branches or execution limits.

## Reached next boundary: synchronization API-set loading

After the query, original launc initialization stops at `0x1900165a7` on
`LoadLibraryExW(L"api-ms-win-core-synch-l1-2-0",NULL,0x800)` (237 native
units, five API attempts). Microsoft documents API sets as OS-schema names
redirected to a real implementation host, not necessarily on-disk DLL files.
The following original constant is `InitializeCriticalSectionEx`, already a
real JSNOW service. It is static context, not an asserted next executed call.

Implement an explicit, pre-execution synchronization-schema opt-in, requiring
the existing modern critical-section model. Admit only that exact version,
case-insensitive and with/without `.dll`, through `LoadLibraryExW` with NULL
hFile and `LOAD_LIBRARY_SEARCH_SYSTEM32`. Map it to the already mapped JSNOW
kernel32 host. Add real acquired-reference accounting and `FreeLibrary` for
matching acquired host references; retain the process's initial host reference.
Borrowed handles must not create acquired references. Unsupported modules,
flags, searches, ordinals, exports and unowned releases remain explicit stops.
This is not a complete Windows module loader or synchronization API catalogue.

Test actual returned function-pointer execution, lock behavior, two loads/two
releases, borrowed lookup, rejected requests, LastError/register preservation,
default-disabled configuration, process isolation and ARM64 compilation. Then
retry original initialization using unchanged prepared original code and the
same one-million-unit/ten-second bounds. No original GTA entry, game frame,
phone use or final performance qualification follows from these fixtures.

References: [LoadLibraryExW](https://learn.microsoft.com/en-us/windows/win32/api/libloaderapi/nf-libloaderapi-loadlibraryexw),
[API-set loader operation](https://learn.microsoft.com/en-us/windows/win32/apiindex/api-set-loader-operation),
[FreeLibrary](https://learn.microsoft.com/en-us/windows/win32/api/libloaderapi/nf-libloaderapi-freelibrary).

## Following actual initialization, 12 December

The unchanged FFE0 helper now reaches the real `InitializeCriticalSectionEx`
entry. Its next observed request is the exact fibers l1-1-1 API-set contract,
for `FlsAlloc` (the symbol is original static/captured context). Extend the
same host-mapping mechanism with a separate explicit opt-in requiring the
existing primary-only FLS profile. Both aliases share actual acquired host
references. Preserve all current FLS callback/lifetime/worker stops; this does
not add fiber switching, callbacks or unsupported exports. Independently
exercise returned FLS pointer allocation/set/get/free and mixed-contract
reference accounting, then retry under the unchanged limits.

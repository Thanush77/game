# JSNOW: an EXE and DLLs in the same guest process

6 November 2026. Previously, each prepared program lived in its own box. One
Windows EXE can now share its box with two real source-built DLLs: they use the
same memory and thread identity, call each other, and return to the right place.
The EXE also receives a real callback from inside a DLL. This removes the
single-image restriction for a bounded prepared set; it does not yet provide
Windows's automatic DLL loader or demonstrate GTA initialization.

This work uses the Mac's physical CPU. Current core/backend and actual prepared
EXE/DLL translation units also compile for ARM64 iOS. No phone installation,
launch, account/game/upload/save/cache change, live Telegram or paid action.
Telegram permanent storage and minimal necessary local state remain the target;
cache migration and phone gameplay/performance/thermal qualification are pending.

## Implementation and boundaries

`JNPreparedImageProgram` binds immutable native dispatch and metadata to exact
original DLL bytes. `--program-namespace jn_leaf` emits independently named
globals, dispatch functions, split native units, a descriptor and a hashed
declaration header. Runtime helpers remain shared. These sources must compile
before signing; this is not runtime native code download, JIT or relocation.
The auxiliary generator currently uses the small C-image profile, not the
large-image binary-storage profile. Primary large-image preparation is retained.

The process owns at most three auxiliary DLL images in addition to its primary
image. Mapping uses each DLL's prepared preferred base within [4 GiB,64 GiB),
with exact input, original base/entry/size, DLL role, namespace, collision and
bounded metadata checks. Static TLS is rejected, including a TLS directory in
the original headers. Custom backend owners must keep their additional memory
ranges disjoint; this trusted internal descriptor is not a guest-controlled
mapping API. Known core/Win32/GDI regions are outside the admitted auxiliary
address band or checked against the primary/auxiliary mappings.

Each auxiliary image has its own allocation, page permissions, dirty bits,
original expected bytes and import bindings. Memory reads retain exact section
bounds; queries and VirtualProtect use the correct image allocation. Execution
and stale-code guards apply to the image containing the instruction. Return
addresses and prepared targets are looked up across admitted images, without
making arbitrary executable addresses valid. A serialized process dispatcher
switches native programs only at a checked cross-image target. Unknown targets
and unsupported instructions retain explicit stops.

Mapping/linking run under the existing process lease with only the root context
alive. Images cannot be added after linking. All mappings remain process-owned
until the last context is released; selective unload and dependency reference
counts are not implemented by this path. This is not LoadLibrary/FreeLibrary.

The linker resolves the complete supplied set before changing any IAT. A missing
module/symbol, unsupported data/forwarder export or unresolved backend service
leaves all image bytes and bindings unchanged. DLL names use bounded ASCII
case-insensitive matching; export names remain case sensitive. Callable targets
must be prepared code. Kernel32 resolution admits actual existing native
entries; GetStdHandle/WriteFile/ExitProcess retain their checked core gates.
There is no new kernel32 export or fabricated API success.

These import/export structures follow Microsoft's
[PE description](https://learn.microsoft.com/en-us/windows/win32/debug/pe-format).
The runtime retains Win64 stack alignment, register arguments, shadow storage
and checked stack returns, consistent with the
[x64 calling convention](https://learn.microsoft.com/en-us/cpp/build/x64-calling-convention?view=msvc-170).
Those references specify contracts; our fixtures do not establish complete
Windows-equivalent execution of arbitrary code.

## A concrete compiler bug found and fixed

The first cross-DLL run reached a real return from LeafEntry to EXE address
`0x14000105c`. The stack contained that correct address, but JSNOW rejected it:
the compiler listed ordinary and indirect call return sites while omitting
direct IAT calls. That omission had been hidden when native API calls completed
synchronously inside the runtime.

Preparation now records the fall-through of actual imported call instructions.
Import tail jumps reuse their caller's return and do not add a fictitious return
site. No arbitrary address was whitelisted, return validation was not disabled,
and no original game bytes were patched. Old sealed v11 preparation is preserved;
new multi-image code needs the new preparation/dispatch support.

## What the owned EXE/DLLs actually do

The SDK compiler builds `root.exe`, `upper.dll` and `leaf.dll` from
`Tests/Fixtures/JsnowImage*.c/.def`. The leaf's 600 source-owned NOPs deliberately
force separate native compilation units; they are not an optimization or speed
measurement. Final preparations discover 63 EXE,58 upper and660 leaf
instructions. Leaf has two dispatch groups/three translation units.

The EXE explicitly calls the actual two DLL entry points with module base,
PROCESS_ATTACH and NULL, in dependency order. The source-owned calls execute
on the EXE's actual guest thread; attach state and identities are observed.
This is an explicit fixture protocol, **not automatic loader initialization**.
No DLL_THREAD_ATTACH/DETACH or static-TLS notification semantics are qualified.

The EXE calls UpperCompute through its linked IAT. Upper calls LeafCompute
through a different IAT, and leaf invokes the EXE callback through a real function
pointer. The chain updates shared state and returns its expected arithmetic
result. A serialized guest worker repeats the chain using the existing restricted
Windows services; process identity is shared and thread identity is distinct.
UpperTail jumps through the leaf import and returns through the original caller's
gate, independently exercising imported tail calls. Finally, the EXE explicitly
calls real detach entries before ExitProcess. Actual backing storage is released
when its last context is released.

## Evidence and remaining work

Evidence lives in `Reports/local/jsnow-m6-20261105/`. `multi-image-v6/receipt.json`
contains the final source/binary/preparation hashes and O1/O3 ASan/UBSan/Werror
runs. The checks cover real imported calls/returns/callbacks/tails, caller and
worker IDs, shared data, process isolation, atomic failed linking, missing/data/
forwarded/case-mismatched exports, wrong base/TLS/duplicate admission and actual
NX/changed-code/invalid-return stops. Separate native descriptor probes cover
numeric ordinal resolution/rejection; they are not SDK ordinal-import binaries.
The auxiliary small-image parser's ordinal-import limitation remains explicit.
ARM64 compilation produces a static archive, not a signed or deployed title.

Preserved attempts:

- v1 stops on the missing imported-call return site.
- v2 adds the exact stop/stack diagnostic and confirms that boundary.
- v3 fixes the compiler and passes the initial two-DLL path.
- v4 adds split units/tail calls but fails compilation because renamed dispatch
  table globals lack forward declarations. The compiler now emits those
  declarations, without weakening warnings.
- v5 passes the expanded path. v6 adds the owned ordinal/case metadata probes;
  production code is unchanged from v5.

`multi-image-thread-regression-v1/receipt.json` passes all eight current
TLS/FLS worker cases, plus the prior FLS lifecycle, five memory-protection cases
and serialized fence/handoff checks. `multi-image-library-regression-v1` retains
the four O1/O3 isolated attach/lifetime/failed-attach cases,28 export checks per
fixture, role/TLS/guard rejection and ARM64 compilation with current sources.

`multi-image-startup-prefix-v1/receipt.json` freshly recompiles sealed v11 GTA
translation units and compares the archived pre-change core/backend against
current sources. Both start at original entry under the same64m/45s bounds:
64,000,000 native-budget instructions,zero interpreted,25 APIs,41 samples,
budget stop at resume `0x143509914`. Every recorded result/API/register/memory
field matches exactly, without projection or normalization. Process durations
about14.3/17.3seconds do not establish FPS, a speedup or Windows equivalence.
This is preserved startup behavior, not further original execution. The new
multi-image path does not run in this sealed original prefix.

The next implementation requirements are automatic caller-context attach/detach
and failed-load rollback; correct DLL/static-TLS/thread notifications; a real
module-handle/export namespace; dependency ownership and selective unload; then
typed threadpool queue/instance/return/finalization and qualification of
FreeLibraryWhenCallbackReturns. The internal lifetime registry is unchanged and
is not yet attached to this multi-image mapping path.

No new DLL or service body was executed in GTA. The deep source-bound observation
remains GetProcAddress(FreeLibraryWhenCallbackReturns),`0x141816c2a`,49 attempts/
48 handled after14,500,575,529 native-budget instructions; it has not been
replayed with this refactor. Further original admission/replay must use current
source fingerprints rather than copying historical qualification hashes.

N4 remains open. Startup execution, full initialization, graphics initialization,
interactive gameplay, extended gameplay, iPhone title deployment and FPS/battery/
thermal qualification remain distinct. No GTA game frame,120FPS/max-settings
result or long-session heat result is demonstrated by these fixtures.
Upload preparation/code delivery, Telegram-backed execution storage and the
remaining customer Play/save flow also require title-level qualification.
Final inventory: `Reports/local/jsnow-m6-20261105/multi-image-evidence-v1.json`.

Reproduce on the sole sequential build lane, in a fresh directory:

```sh
python3 Scripts/check_jsnow_multi_image.py \
  --decoder Reports/local/jsnow-m6-20261105/gta-startup-v16-scan-continuation/decode-pe \
  --output Reports/local/jsnow-m6-20261105/multi-image-FRESH
```

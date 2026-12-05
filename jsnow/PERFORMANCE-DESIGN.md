# jsnow performance design — 21 October 2026

Research and implementation proposal for HALLOW, with the first optional CPU
optimization implemented and benchmarked below. An optional compact register IR
prototype is now implemented and checked, but has not passed its host performance
gate. The user-requested physical copy comparison is recorded below; it does not
establish an integrated speedup or qualify 60 FPS.

Build a native-assisted x86-64 interpreter inside HALLOW: compact intermediate
instructions, fused operations implemented in signed native handlers, selected
native library services, correct parallel guest execution and native Metal
rendering. Preserve the current checked interpreter as the reference and
fallback while each component earns its place.

The user's flow remains install/open HALLOW → connect Telegram once → upload
→ Play. Runtime preparation and supported game profiles are automatic. The
distributed app contains its CPU handlers and native services. Telegram holds
uploaded originals; HALLOW maintains the local working set needed for execution.

## What other projects actually demonstrate

| Project or technique | Evidence | Applicable lesson | Limit of that evidence |
| --- | --- | --- | --- |
| Native Apple game ports | Apple's porting guidance describes recompiling source and adapting rendering and platform services. | Compile the components we have source for to ARM64; use native Metal and prepare known shaders before play. | A commercial source port does not establish that arbitrary Windows binaries will achieve the same speed. |
| PPSSPP on iOS | The developer credits its cached IR interpreter for running PSP games without JIT. Its current source uses threaded dispatch and block chaining. | Cache a simpler instruction representation; reduce dispatch and repeated decode work. | PSP workloads are not an x86-64 AAA workload. |
| UTM SE / QEMU TCTI | The project documents a no-JIT threaded interpreter using compiled handlers. | Signed handler code can process a runtime-generated instruction stream stored as data. | Full-system emulation adds work that HALLOW does not need. |
| Winlator / Box64 / FEX | Winlator combines Wine, CPU translation and graphics components. Box64 documents native library use and a large additional gain from its dynamic recompiler; FEX documents native library forwarding. | Move eligible library work out of CPU emulation, with explicit ABI wrappers. | Winlator's dynamic recompiler performance cannot be assumed for a no-JIT iOS build. |
| N64Recomp | Generates C functions from binaries plus function metadata for compilation ahead of time. | Prepared, signed implementations can avoid interpretation of known code. | It requires target-specific metadata. It cannot automatically produce signed native implementations for every game uploaded after HALLOW ships. |

Sources: [Apple porting workflow](https://developer.apple.com/videos/play/wwdc2024/10089/),
[PPSSPP developer explanation](https://www.ppsspp.org/news/live-on-app-store/),
[PPSSPP IR execution source](https://github.com/hrydgard/ppsspp/blob/master/Core/MIPS/IR/IRInterpreter.cpp),
[UTM SE design](https://github.com/utmapp/UTM#utm-se),
[TCTI backend design](https://github.com/ktemkin/qemu/blob/with_tcti/tcg/aarch64-tcti/README.md),
[Winlator components](https://github.com/brunodev85/winlator),
[Box64 design](https://github.com/ptitSeb/box64),
[FEX forwarding](https://wiki.fex-emu.com/index.php/Development:Setting_up_Thunks),
[N64Recomp requirements](https://github.com/N64Recomp/N64Recomp).

These are precedents for the techniques. Their performance numbers are not
predictions for jsnow. The architecture below is our proposed application of
those techniques to the current measured runtime.

## Starting point and performance target

Use native HALLOW build `20261021082108` as the current configuration reference,
not the older Debug build or the instrumented interpreter with chaining disabled.
Its saved run contains approximately 30.943 billion retired guest instructions,
11.148 billion through the retained signed block registry, 115.17 seconds of
whole-app user CPU, 53 created guest threads, and a 1.053 GB peak sampled physical
footprint. The registry accounts for about 36% of instruction retirements; that
is **not** a CPU-time attribution. Guest execution is still serialized.

The run displays the intro at a median 26.48 compositor callbacks per second,
then exits with an access violation. CLFLUSH at `0x1412ec623` receives address zero
with RCX and R8 zero. The origin of this argument is not established. This is
not evidence that performance work alone fixes startup, and it is not gameplay.
Its repeated first-compositor time of 31.56 seconds is not a controlled unplugged
cold-start qualification. iOS reported nominal and fair thermal states.

Evidence: `Reports/local/jsnow-20261021/hallow-native-device-v8/` and the v6/v5
comparison. The earlier consecutive comparison reduced first-compositor time
44.4% and CPU time to the same stop 37.5% across several combined changes.

Define "10×" against an exact jsnow baseline and identical workload. The user's
whole-game target remains a research objective; the measured gain below applies
only to a CPU component. It is not a verified whole-game result or a claim of
being faster than every emulator. For a serial region occupying
fraction f of elapsed time, speeding it up k times gives
`1 / ((1 - f) + f / k)`, if the remaining cost is unchanged. Accelerating half
the time by 10× yields only 1.82× overall; accelerating 90% by 10× yields 5.26×.
Measure coverage and bottlenecks rather than multiplying unrelated speedups.

## Execution architecture

```mermaid
flowchart LR
    T[Telegram originals] --> C[Bounded local file cache]
    C --> W[Windows loader and services]
    W --> I[Decode x86 to compact IR data]
    I --> H[Signed CPU handlers and fused operations]
    I --> F[Checked interpreter fallback]
    H --> N[Signed native library services]
    H --> D[Direct3D compatibility layer]
    F --> D
    D --> M[Native Metal command submission]
    M --> S[HALLOW display and input]
```

CPU handlers are compiled and signed into HALLOW during app development.
Runtime IR contains operation IDs, operands, guest addresses and constants;
it is never mapped executable. A dispatcher resolves IDs through an internal
handler table. Persisted IR must never contain trusted raw host code pointers.
Unknown instructions and failed optimization guards use the checked fallback.

### 1. Compact IR and fused execution: first performance implementation

The current `AdapterBlockOperation` is 128 bytes, with the full decoded
instruction embedded after its hot fields. Introduce an optional jsnow IR
sidecar using 16-byte common operations and an extension pool for uncommon
64-bit operands. Keep original bytes, precise instruction boundaries and fault
metadata separately. The hot representation can be 4–8× smaller for supported
forms; that is a storage target, not a predicted speedup.

Lower already-decoded operations first. Do not replace the x86 decoder or
Windows loader in the first implementation. Preserve the current signed
registry and its guards. Initially support integer register arithmetic, loads,
stores, effective-address calculation and conditional exits. Fall back for the
rest. Allocate registers and simplify flags within a block; materialize exact
architectural state on every exit or operation that can observe it.

Compile a small bank of **general** fused handlers into the app: common
load/arithmetic/store sequences, compare/branch sequences, bounded copy/search
loops and later eligible SIMD operations. Match semantics and aliases, not
only a game address. Do not fuse across atomics, observable callbacks, page
changes or unknown side effects. Floating-point operations need the x86
rounding, NaN and exception contract; unsupported cases stay on the reference.

Use a C threaded dispatcher first. Inspect optimized ARM64 assembly to ensure
the compiler did not merge the dispatch back into a slow shared tail. A later
assembly implementation may retain more guest values in host registers, but
must respect Apple's ABI, reserved registers and callback save/restore rules.
Threaded dispatch here means handler dispatch, not multicore execution.

First implementation: `jsnow/CPU/IRFormat.h`, `IRLowering.inc`, `IRExecute.inc`
and `jsnow/Tests/IRChecks.c`, connected through `PC_JSNOW_COMPACT_IR` in the
existing adapter. The `.inc` files share the checked adapter's internal types
and flag semantics. Supported register arithmetic, moves/extensions, shifts,
increment/decrement and branches lower to 16-byte operations; memory, stack,
SIMD and other operations retain the original checked path. Native dispatch
handlers are compiled into the executable; lowering generates data only.

The original decoded metadata remains for precise writable-code checks and
fallback. Consequently this prototype adds 1,024 bytes per cached block rather
than reducing total cache allocation: at 4,096 entries the upper bound grows
by 4 MiB per engine. Smaller hot entries are not evidence of a smaller total
footprint. Removing cold metadata needs a separate ownership/fault design.

Every transformation must preserve partial progress before faults, flags,
retired instruction accounting, hooks and bounded cancellation. Initially keep
writable-code validation exactly as it works today. Generation-based invalidation
can replace checks only after all mutation paths, aliases and native/GPU writers
are accounted for. Checksummed cached IR is still untrusted input and is fully
validated when loaded.

### 2. Native library services: remove eligible work from interpretation

Existing native memory hooks already accelerate memcpy/memmove/memset. Extend
that mechanism only where measured CPU time justifies it: supported compression,
hashing, math or media-library entry points for which a correct implementation
and redistribution rights exist. Pass checked guest buffers and explicit value
structures across the ABI. Preserve overlap, allocation ownership, callbacks,
thread-local errors and floating-point behavior.

An ARM64EC PE DLL is not automatically an executable iOS library. Native
implementations must be compiled into the app's normal signed Mach-O code and
called through an implemented guest ABI bridge. Do not promise that VideoToolbox
decodes an arbitrary game's proprietary video format. Do not replace gameplay,
ownership checks or game error paths to make a benchmark pass.

First add per-service aggregate timing and counts at existing native boundaries,
without restoring per-instruction profiling. Select the next service by its
measured time share and expected net gain after marshaling. The historical
module attribution is not a substitute for a current measurement.

### 3. Multicore execution: share memory correctly before adding runners

The current `uc_struct` holds one mutable Machine, backing state, error state
and run nesting; process/kernel code also has a mutable current-thread field.
Calling it concurrently is not a safe implementation of multicore emulation.

Separate a shared process address space from per-worker CPU state. Each guest
thread needs its own registers, TEB/GS, TLS, exception state, stack and local
decode/TLB state. Native service jobs can use a bounded GCD queue first, with
owned immutable inputs and completion messages consumed by the scheduler.
Host completion callbacks must not directly reenter guest execution.

Parallel guest runners require a common VM mutation protocol: quiesce active
runners before unmap/protect/backing replacement, publish a new generation,
invalidate affected caches, and resume. Outstanding GPU leases also participate
in resource retirement. Synchronize handles, process/thread lifecycle, callback
dispatch, waits and signals. Preserve x86 memory ordering and atomic operations
on ARM; a mutex around system calls alone is insufficient.

Validate two guest runners first, then scale the bounded pool with runnable
work and thermal pressure. Use public QoS and event waits; leave physical core
placement to iOS. Idle helpers sleep on real signals. Apple's scheduling guidance
recommends coarse jobs, worker pools and avoiding busy waits; waking every core
for tiny work can add overhead and heat.
[Apple's CPU scheduling guidance](https://developer.apple.com/videos/play/tech-talks/110147/).

Files: the adapter plus `JitFreeThreadKernel.inc`, `JitFreeSessionKernel.inc`,
`JitFreeGuestMemory.c`, shared kernel objects and Metal callback ownership.
Keep the serial scheduler available until VM, atomic and lifecycle checks pass.

### 4. Graphics: native submission, reuse and correct pacing

Retain the working native Metal providers. Reduce unnecessary guest/native
transitions with owned command batches. Retain every referenced resource until
GPU completion; preserve ordering and guest-visible errors. Extend native
Direct3D work only after timing it. Recompiling known-source graphics components
helps, but a COM/vtable/callback ABI bridge is still required.

Cache translated shaders and pipeline states with complete keys: shader bytes,
compiler/translator version, pipeline descriptor, GPU and OS compatibility.
Use public Metal binary archives where available. Known authorized shaders can
ship prepared with the app; new uploads need on-device translation and cache
population before those entries exist. Keep fallback compilation for misses
and invalidation. Apple documents both distributed and device-built archives.
[Metal archive workflow](https://developer.apple.com/documentation/metal/metal-binary-archives).

Use argument buffers or indirect command buffers for compatible repeated work
when profiles show submission cost. Neither is an automatic rewrite of an
arbitrary game's scene graph.
[Argument buffers](https://developer.apple.com/documentation/metal/managing-groups-of-resources-with-argument-buffers),
[indirect commands](https://developer.apple.com/documentation/metal/encoding-indirect-command-buffers-on-the-cpu).

Use a bounded set of in-flight buffers and real completion events to overlap CPU
and GPU work without reusing data too early. Avoid unnecessary waits for GPU
completion. This must preserve DXGI latency and readback contracts.
[CPU/GPU synchronization](https://developer.apple.com/documentation/metal/synchronizing-cpu-and-gpu-work).

Apply supported game resolution/quality settings automatically. Spatial MetalFX
is an optional presentation improvement. Scaling an already-rendered frame does
not reduce the game's CPU cost or its original rendering cost. Temporal upscaling
requires correct color, depth and motion inputs; a final swapchain image alone
is insufficient. Count real game frames separately from any generated frames.
[MetalFX inputs](https://developer.apple.com/documentation/MetalFX).

Start with the SDK-compatible Metal path. New A19/M5 features are optional,
capability-checked follow-up work; do not infer every M5 performance claim applies
to A19 Pro or require a Metal 4 rewrite to begin improving the CPU.
[Apple's A19/M5 discussion](https://developer.apple.com/videos/play/tech-talks/111431/).

### 5. Memory, Telegram and heat

Keep explicit budgets for IR, decoded blocks, shader/pipeline caches, guest
reservations, in-flight GPU resources and the file cache. Record their ownership
and total app footprint. Respect available process headroom; the device's total
RAM is not the app's allocation budget. Do not request a larger memory entitlement
as a dependency of this design.

Use the upload/preparation step to fetch startup files and the predicted asset
working set. Coalesce range requests, verify chunks and prefetch asynchronously.
Do not place a network round trip in a render-critical read when preparation can
avoid it. Telegram is storage, not an execution provider or RAM replacement.
Offline play needs every required asset locally available; a partially cached
remote game cannot guarantee that. Persist cache identities, not unsafe host
pointers or live GPU objects.

Control heat by removing work, event-driven waits, bounded helper concurrency
and supported graphics scaling. Target a stable frame budget, initially 16.67ms
for 60 FPS; 120 FPS needs 8.33ms and separate sustained qualification. Reduce
background work first under thermal pressure. Saturating all cores continuously
is not the goal. Measure energy where instrumentation is available; thermal
state alone is not watts or a surface-temperature measurement.

Apple's iPhone porting guidance covers prepared shaders, asset budgets and
resolution scaling. Its Sustained Execution Mode requires an entitlement, so
that capability is not a dependency under the user's no-special-permission rule.
[iPhone porting guidance](https://developer.apple.com/videos/play/tech-talks/111372/).

## First source implementation, kept off the phone

The existing checked byte-copy specialization now has an optional
`PC_BLINK_BULK_FRAME_COPY` implementation. It coalesces redundant control-frame
updates within a fully checked chunk, preserves forward overlap propagation,
handles counter wrap and stops before an alias or page boundary. This is an
incremental implementation of fused operations on a loop already in the trace;
it is not the proposed compact IR executor or a complete new engine.

The existing interpreter differential was extended at incoming control-frame
alias boundaries and passes 257,008 checks with ASan/UBSan, including a timed run whose exact
retired prefix is replayed against the reference. A separate benchmark
compares this candidate with the frozen current fast handler, using direct
backing, exact retirement and checked outputs. The candidate can execute at most one checked data page per batch, with a
deadline check before every such batch and exact caller-budget limits. The
benchmark records batching coverage rather than assuming all instructions use
a fused handler. Baseline/candidate identities and results
are saved under `Reports/local/jsnow-20261021/bulk-copy-research-v1/`.

Five alternating paired process runs, with warmups excluded and thread CPU
time measured, give a **12.08×** combined speedup across four copy workloads
against the existing optimized copy path. Individual gains range from 10.97×
to 13.28×. Forward overlapping copies expand a verified repeating prefix using
disjoint native copies; they preserve propagation rather than using an
incorrect snapshot. The exact receipt is `benchmark-v5/result.json` under the
report root above. This is a CPU-component result on the Intel Mac, not a mixed
game workload, ARM64 timing or evidence of whole-game 10× performance.

The final source also compiles for ARM64 iOS with the retained signed CPU
registry enabled. The combined registry differential passes 6,103 checks with
ASan/UBSan. `Scripts/prepare_jsnow_bulk_copy_candidate.py` checks current source
and proof hashes before enabling this option in the native HALLOW side-project.

This optional feature is enabled in the v9 HALLOW candidate. Its
serialized-memory ownership contract must be reconsidered before any parallel
guest runner can observe intermediate stores. A component result does not meet
the integrated benchmark or gameplay gates below.

Native candidate `20261021090759` enables the optional handler and compiled
successfully in Release for iOS, initially with signing disabled. The original
HALLOW project, UI and runtime resources are unchanged. Build evidence is
`ios-build-result.json` under the report root; its configuration is
`Reports/local/jsnow-20261021/hallow-native-config-v9/`.

The user then explicitly requested installation and a physical comparison.
The signed candidate starts without a debugger and presents actual GTA intro
imagery. First compositor: 30.896s versus v8's 31.562s; intro callback median:
26.594 versus 26.482 per second; whole-app user CPU: 115.257s versus 115.171s.
Cache/thermal history is uncontrolled. This does not establish a meaningful
integrated gain. The same null-address CLFLUSH fault ends the game at 125.782s.
Thermal samples stayed nominal; no gameplay, 60 FPS or unplugged cold-start
qualification. The copy benchmark cannot substitute for measuring dominant
real-workload costs. Evidence: `hallow-native-device-v9/qualification.json` and
visually checked `frame-1800.png` under the jsnow report root.

## Compact executor experiment: source works, performance gate fails

`Reports/local/jsnow-20261021/compact-ir-v1/` retains the frozen optimized
baseline, two measured variants and final checks. The unchanged differential
passes 202,519 reference cases under ASan/UBSan. A focused shift/flag-observer
suite passes another 22,464 cases, including zero counts, ADC/SBB, partial flag
writers, parity reads, instruction prefixes, faulting observers and writable
code. Its counters prove 74,304 compact operations executed and identical
retirement totals. The final adapter compiles for ARM64 iOS together with the
existing signed registry and bulk-copy options.

Five alternating paired processes after excluded warmups use thread CPU time
on three authored workloads: register xorshift, integer memory, and mixed SSE
with fallback. First variant: combined speedup 1.042×; register-only 1.110×.
Second variant defers shift flags until observed or overwritten, preserving
the reference's complete flag policy; combined speedup 0.913× (slower), with
the mixed fallback workload at 0.758×. These are separate measurement sessions;
their baseline timing differs, so do not directly attribute cross-session
differences to the flags change. Neither variant meets the 20% host gate.

Keep this as an opt-in research implementation, disabled in the HALLOW project.
No new phone build or run is warranted by these results. The next CPU experiment
should separate compact runs from cold fallback dispatch and investigate
register promotion and dispatch cost. This is a hypothesis to measure, not an
established explanation or a promised 10× gain. No comparison against a JIT
backend was performed.

## Implementation order and gates before another phone performance test

| Order | Deliverable | Gate |
| --- | --- | --- |
| 0 | Freeze current sources/configuration and aggregate timing scopes; preserve null-pointer evidence. | Separate CPU execution, native services, GPU work, file waits and scheduler waits. Do not label instruction frequency as time. |
| 1 | Optional compact integer IR with checked exits. | Existing reference and candidate agree on state, memory, defined flags, faults, cancellation and retirement. |
| 2 | General fused handlers selected from measured hot code. | Randomized and boundary cases plus a representative mixed-workload host benchmark against the current optimized build. |
| 3 | One measured native service plus IR cache persistence. | ABI/ownership/error checks pass; cache mutation/version mismatch falls back safely; saved work exceeds marshaling cost. |
| 4 | Bounded independent native service workers, then isolated parallel guest CPU state. | VM quiescence, atomic ordering, TLS, exceptions, cancellation and GPU lease tests pass before concurrent guest runs. |
| 5 | Shader/pipeline reuse and bounded command batching. | Original versus candidate image/readback and GPU-completion checks match; cache misses stay correct. |
| 6 | Integrated build with the startup fault's actual cause corrected. | Do not install merely to repeat the known null-pointer exit. A runtime fix needs causal evidence; a speedup must not be used as a crash workaround. |
| 7 | One controlled physical comparison, then sustained gameplay qualification. | Same game/settings/assets, recorded cache state, cool start and debugger absent. Report loading-screen time, actual simulation/rendered FPS, frame-time tails, footprint and thermal history separately. |

Before the phone, require a host median execution-time improvement of at least
20% across a fixed, weighted mixed CPU workload, no unexplained large regression
in its important components, unchanged results and bounded memory. This is a
candidate-selection threshold, not a promised A19 speedup. Compile the ARM64
candidate and inspect dispatch/ABI output. Intel Mac timings cannot establish
A19 FPS, battery use or heat; final physical measurement remains necessary.

Do not expand the phone test count until the combined host checks pass and the
candidate contains a substantive change. Keep rollback and installation in the
existing HALLOW container. For gameplay, record a reproducible scene with input
and sustained real frames; the intro video and compositor callback rate do not
qualify it. Passing CPU checks also does not resolve the current startup fault.

The next CPU task is revising the compact prototype against the unchanged
mixed-workload gate; its first representation alone did not deliver the target.
The first compatibility task is tracing the
proven null argument back to its originating operation, without changing the
game's checks or ignoring the fault. These are distinct deliverables.

## iOS distribution boundary

Normal app signing is required. This design requests no runtime CPU-JIT,
debugger, VPN, helper-app, private-API or elevated-memory capability. Apple's
security documentation requires native executable code to be signed; dynamically
downloaded native CPU modules cannot be the mechanism for accelerating new games.
[Apple code signing](https://support.apple.com/guide/security/sec7c917bf14/web).

Technical no-JIT operation is not App Store approval. Current guidelines allow
PC emulators to offer game downloads under 4.7, with additional restrictions;
2.5.1, 2.5.2 and 4.7.2 still matter for APIs and downloaded software. Native
providers must remain app-owned implementations behind validated guest services,
not general access to arbitrary host APIs. Review distribution rights and the
final implementation before submission.
[Current App Review Guidelines](https://developer.apple.com/app-store/review/guidelines/).

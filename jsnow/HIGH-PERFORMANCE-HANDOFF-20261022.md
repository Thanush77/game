# HALLOW / jsnow: gameplay and sustained performance handoff

Written 22 October 2026. This is an implementation plan, not a performance
qualification. The user now confirms that HALLOW reaches the GTA loading screen.
Preserve that progress. The next product milestone is controllable gameplay;
the performance objective is sustained native-rendered gameplay above 60 FPS.

**Decision:** extend the existing native HALLOW path: build-time ARM64 regions,
the checked x64 fallback, native Windows services, and native DXMT/Metal.
The development team builds and signs the native functions; customers receive
them in HALLOW. Do not restart the Android VM, replace everything with WebKit,
or add an external streaming service in this campaign.

## 1. Product contract and execution boundaries

- Install/open HALLOW → connect the user's Telegram account once → upload and
  automatic preparation → Play. Keep the existing HALLOW appearance and controls.
- No customer computer, cable, helper app, VPN, developer mode, or manual JIT
  preparation. Developer build machines are not customer launch dependencies.
- Telegram retains originals. HALLOW needs a bounded local asset working set,
  local durable saves, CPU execution and GPU rendering. Storage is not compute.
- Native CPU functions are compiled into the signed application before release.
  Runtime decoded instructions/IR are data. Downloaded ARM64 fragments cannot
  be treated as automatically executable because the app contains a compiler.
  [Apple runtime security](https://support.apple.com/en-in/guide/security/sec15bfe098e/web).
- Native acceleration applies to matching supported code. Unknown versions and
  changed/generated guest code use the checked fallback. Extending native
  coverage may require an ordinary HALLOW update. Do not advertise universal
  native-speed support for arbitrary uploads.
- Use normal documented platform APIs. Preserve game behavior, errors and
  licensing; do not suppress faults or fabricate successful service results.
  App Store review and redistribution rights require separate release review.
- This handoff does not resume the user's paused tests. During an implementation
  session, respect its current authorization. If testing remains explicitly
  paused, prepare source/build artifacts and mark them unvalidated; do not
  install an unvalidated CPU replacement as a completed performance upgrade.

Read `AGENTS.md`, `Docs/AGENT-COORDINATION.md`, and
`Docs/HALLOW-PRODUCT-FLOW.md` before editing. Codex owns builds and the phone.
Check `Reports/local/wine-pipeline.log` and active processes before building.
The Mac has two cores and 8 GB RAM: one heavy build, at most two build jobs.
Never clean the repository or delete game/account data to obtain build space.

## 2. Starting evidence: do not repeat work or inherit false conclusions

| Item | Verified state / limitation |
| --- | --- |
| Latest user observation | GTA reaches its loading screen. Exact current build and subsequent gameplay are not supplied with that observation. |
| Last saved physical receipt | `Reports/local/jsnow-20261021/hallow-native-device-v13/combined-result.json`, build `20261021174208`, native checked engine, debugger absent. |
| That historical run | First compositor at 31.123 s, 2,273 Metal presents, then guest exit `0xc0000005` after about 116 s; fault PC `0x1439484f9`, address `0x220`. Intro cadence is not gameplay FPS. |
| New compiler candidate | `Reports/local/jsnow-20261022/signed-compiler-v1/result.json`: 123 native functions compiled; selective register effects; no semantic or performance validation. |
| Full candidate build | `Reports/local/jsnow-20261022/hallow-native-build-v1/build-result.json`, build `20261021194455`: unsigned, uninstalled. Do not confuse this with the installed build. |
| Preserved installed package | `Reports/local/jsnow-20261021/signed-compiler-v3/previous-installed-v13.app`; retain rollback. |
| Earlier copy optimization | About 12× in a Mac copy microbenchmark, but no meaningful integrated GTA gain established. Do not repeat or sell that as whole-game acceleration. |
| Compact IR experiment | Existing optional prototypes did not meet their host performance gate. Do not enable them solely because their data representation is smaller. |

The older `jsnow/PERFORMANCE-DESIGN.md` and `jsnow/NATIVE-PORT-PLAN.md` contain
useful design detail but historical v8/v9 faults and baselines. This handoff's
starting evidence is newer; a newly identified user build supersedes it.
Do not assume the old AV is fixed or still reproduces without identifying the
current build. Obtain existing reports before spending another phone run.

## 3. Architecture to implement

```mermaid
flowchart LR
    TG[Telegram originals] --> CACHE[Verified bounded local cache]
    CACHE --> WIN[Windows loader and native services]
    WIN --> DISPATCH[jsnow checked dispatch]
    DISPATCH --> NATIVE[Matching ARM64 regions signed into HALLOW]
    DISPATCH --> FALLBACK[Checked interpreter and validated fused handlers]
    NATIVE --> DX[Existing Direct3D and native DXMT bridge]
    FALLBACK --> DX
    DX --> METAL[Metal queues and completion fences]
    METAL --> UI[HALLOW display and controls]
```

The main acceleration hypothesis is **less guest work interpreted, plus fewer
state transfers and waits**. It is not more allocation, a larger app, or more
threads by itself. Use profiles to determine which hypothesis applies.

## 4. Implementation tickets and gates

**P0 — Identify the baseline and preserve the working path.**

Files: `PCGameRuntime/App/HallowNativeGameSession.swift`, existing configuration,
observation and qualification scripts under `Scripts/*jsnow*`.

1. Record current app build, CPU flags, game/module identities, OS/device,
   graphics settings, cache state, source hashes and last run result.
2. Associate the user's loading-screen observation with a build when possible;
   otherwise retain it as an unversioned observation rather than inventing a run.
3. Preserve the installed package, saved-game data and current source snapshot.
   Use fresh report directories; never overwrite historical qualification.
4. Keep compiler/region/service changes separately selectable in developer
   configuration. End users should not see engine switches.

Gate: one identifiable reference and one candidate. No conflicting builds or
phone sessions. This ticket does not need another full test campaign.

**P1 — Reach gameplay and record actual faults precisely.**

Files: `RuntimeDeviceProbe/JitFreeModuleBridge.c`,
`JitFreeExceptionKernel.inc`, `JitFreeThreadKernel.inc`, and
`Tests/JitFreeGtaStartupProbe.c`.

1. If the current build exits, capture the original exception context before
   exception dispatch changes it: PC, GPRs, flags, stack, thread, access type,
   fault address, relevant mappings and checked nearby instruction bytes.
   Reuse the existing Windows-context capture rather than inventing a second ABI.
2. Use a bounded first-fault/terminal-fault record. Separate legitimately handled
   exceptions from the terminal failure. Final registers after guest return
   are not automatically the faulting registers.
3. Follow the actual instruction operands and last relevant Windows-service
   result. Classify CPU semantics, memory lifetime, service behavior, or game
   behavior using evidence. Do not infer a cause from a null address alone.
4. Correct the identified runtime defect, with the smallest reproducer that
   distinguishes the defect from a correct execution. If no failure is present
   in the current version, retire this historical fault instead of repairing it.

Gate: enter the game world, walk, move the camera, enter/drive/exit a vehicle,
and save/reload. Loading screens and moving touch controls do not pass this gate.
Performance preparations P2/P6 may proceed alongside this ticket, but cannot
substitute for gameplay correctness.

**P2 — Collect one useful performance timeline.**

Files: `HallowNativeGameSession.swift`, `Tests/BlinkUnicornAdapter.c`, existing
native bridge boundaries, `JitFreeMetalSurfaceProvider.m`,
`JitFreeDisplayHost.m`, and `Scripts/qualify_jsnow_game_session.py`.

Add or reuse a bounded record with session/build IDs, guest Present ID, native
command-buffer IDs, scene marker and monotonic timestamps. Record separately:

- Guest CPU execution, native-service work and graphics CPU encoding.
- Runnable versus blocked guest threads; file misses and synchronization waits.
- Command submission, GPU start/end when available, completion and presentation.
- Unique submitted frames, dropped/repeated presentations, input response,
  physical footprint and thermal state. Mark unavailable measurements unknown.

Use non-overlapping CPU scopes or explicit nested scopes so service time is not
double counted. GPU duration comes from completed GPU work, not CPU encoding
duration. CPU/GPU/worker work overlaps: do not add every duration into a frame.
One Present can involve multiple command buffers; correlate rather than assume
one-to-one. Start/end timestamps are profiling data, not exact energy readings.

Keep counters/rings in memory; periodically write compact summaries off the
render path. No per-instruction file logging, periodic stop-all-thread sampling,
or synchronous report serialization at every frame. Measure observer overhead.
For hot-code attribution, use permitted sampling if available or bounded
coarse timed execution windows; instruction counts alone do not give CPU time.

Gate: identify the dominant gameplay critical-path cost, not merely the largest
instruction counter. Preserve a fixed scene/save and route for comparisons.

**P3 — Qualify the existing compiler before making it larger.**

Files: `jsnow/Compiler/CompileBlocks.py`, `DecodeBlocks.c`, `SignedBlocks.h`,
`Tests/AotBlockReplay.h`, `Tests/BlinkAotDispatch.inc`, and
`Scripts/build_jsnow_signed_blocks.py`.

1. Independently decode original bytes, as the compiler already does. Keep
   rejection reasons; do not turn an unsupported instruction into a no-op.
2. Compare generated routines against the reference engine for arbitrary input
   state. Cover arithmetic/carry, shifts including zero/oversized counts,
   partial register writes, flag reads/writes, branches and early exits.
3. Exercise checked memory boundaries, overlap, aliasing, partial progress,
   hooks, instruction budgets, cancellation and changed code. Verify selective
   register masks preserve unchanged values on every partial exit.
4. Add tests only for this changed contract, then run the affected existing
   suites as one batch. Compilation and old registry checks do not validate
   the new generated registry. Use sanitizers on host checks where appropriate.
5. Inspect ARM64 output for unnecessary state copies and actual native work.
   Host x86 timings are a filter, not an iPhone performance prediction.

Gate: semantic equivalence and correct fallback. The already compiled
123-function candidate is not eligible for release until this passes.

**P4 — Compile larger native regions: the main CPU experiment.**

Extend the current compiler instead of replacing the whole decoder/runtime.
Proposed files (not implemented by this document):
`jsnow/Compiler/Regions.py`, `jsnow/NativeABI/Region.h`, and a dispatch include
beside `Tests/BlinkAotDispatch.inc`. Use an opt-in developer flag initially.

1. Choose high-cost, supported control-flow regions from P2. Existing saved
   block frequency suggests candidates but does not establish time saved.
2. Begin with 2–8 verified blocks containing register-only integer operations
   and direct branches. Require nonwritable code, no hooks/callbacks, and no
   stack/base-register changes. Unsupported exits return to ordinary dispatch.
   Do not displace a faster existing copy/search/signed-loop specialization.
3. Emit a single native C function per region. Import live input registers once,
   carry values between blocks as C locals, and publish changed registers once
   at an exit. Let the compiler optimize locals; inspect resulting ARM64 code.
4. Use an explicit result contract: next guest PC, retired guest instructions,
   dirty-register/flag state and exit reason. Distinguish guard miss before
   execution, normal branch exit, budget/deadline exit and completed prefixes.
   A fallback must neither replay nor skip already completed instructions.
5. Revalidate all region source bytes and mappings at entry. Preserve the
   existing permission and code-mutation contract. Do not remove checks using
   page generations until every guest, native and aliased write is tracked.
6. Preserve exact instruction limits, stop addresses and bounded cancellation;
   poll between bounded chunks, never let a native loop run indefinitely.
   Every observable exit must materialize architectural flags/registers.
7. Expand only after the initial region form earns its place: checked memory
   access with fault-prefix publication, then needed SIMD forms. SIMD must
   preserve x86 lane/rounding/NaN/denormal and MXCSR semantics; ARM equivalents
   are not automatically identical. Use the reference for unsupported cases.
8. Registry identity includes original code/version and compiler ABI. It contains
   no captured player state. Runtime IR/caches contain validated IDs and operands,
   never trusted serialized native pointers or newly executable native bytes.

Gate: correctness plus net reduction in representative CPU critical-path time,
including entry guards and fallback. Build-count growth is not the success metric.
Keep a region disabled when checking/transferring its state costs more than it saves.

**P5 — Native services and useful concurrency.**

Files: `jsnow/Windows/TrustedPEBridge.c`, existing native service hooks,
`RuntimeDeviceProbe/JitFreeThreadKernel.inc`, `JitFreeSessionKernel.inc`,
`JitFreeGuestMemory.c`, and relevant graphics completion code.

Rank services by time. Candidate work includes copies, compatible decompression,
math/audio processing, and media decoding only when the actual codec is supported.
Use explicit Win64-to-native ABI wrappers, checked buffers, correct error/TLS
state, overlap rules, callbacks and ownership. Do not wrap a name and assume ABI
compatibility. Existing memory-copy fast paths are already present.

First parallelize independent native jobs with owned inputs and completion
messages: file prefetch, eligible decompression and shader preparation. Use
bounded queues, backpressure and event waits. Never reenter guest execution
directly from an arbitrary GPU/network completion thread.

Do not run the current `uc_engine` concurrently: it has shared mutable Machine,
run/error state and current-thread/kernel assumptions. Actual guest multicore
execution is a later separate project: per-runner CPU/TLS/exception state,
shared VM quiescence for map/unmap/protect, cache invalidation, synchronized
handles/waits, x86 atomic/memory ordering and resource retirement. Validate two
runners before scaling. Native copy batching's serial visibility assumptions
must be re-audited. Keep serial execution as a fallback.

Gate: lower whole-scene time without races or increased frame-tail latency.
More occupied cores alone does not establish better performance or less heat.

**P6 — Remove asset and shader stalls.**

Files: `PCGameRuntime/App/TelegramGameStore.swift`,
`PCGameRuntime/Core/Networking/TelegramRangeReader.swift`,
`RuntimeDeviceProbe/PCGamesCloudFiles.c`, `JitFreeShaderBridge.c`, and native
DXMT pipeline creation/completion paths.

1. Keep a versioned manifest with integrity checks, cached ranges/chunks,
   required startup dependencies and explicit pin/lease ownership. Verify
   actual Telegram retrieval behavior; do not assume arbitrary efficient range
   reads unless the upload/chunk format and reader support them.
2. Pin startup assets and in-use resources; prioritize demand reads above
   predictive prefetch. Bound disk cache, decompression memory and concurrent
   transfers. Avoid repeated download/decode and simultaneous duplicate requests.
3. Commit saves locally and durably outside disposable asset caches; retry
   Telegram synchronization asynchronously. Handle network loss and disk-full
   states without deleting originals, credentials or unsynchronized saves.
4. Fix launch ordering: the current `playThroughNativeRuntime()` waits for
   Telegram authorization before cache preparation. Add a validated already-ready
   local path before network dependence. Reuse prepared account/game state;
   network reconnection must not block a complete cached launch. Missing required
   assets legitimately need preparation/network; do not pretend they are present.
5. Cache shader translation separately from complete pipeline states. Keys must
   cover shader bytes, translation options, pipeline descriptors and relevant
   compiler/device/OS compatibility. Bound storage, invalidate stale entries,
   retain correct compilation on misses, and avoid excessive compile workers.
   Use supported Metal archives where applicable. [Apple GPU binary workflow](https://developer.apple.com/videos/play/wwdc2022/10102/).

Gate: a prepared route avoids recurring download/compilation stalls; interruption,
eviction and stale caches remain correct. A full arbitrary offline session
requires all assets it will access to be available locally.

**P7 — Improve graphics only where the GPU/driver timeline warrants it.**

Files: `RuntimeDeviceProbe/JitFreeMetalBridge.c`, `JitFreeMetalRender.inc`,
`JitFreeMetalPresentation.inc`, `JitFreeMetalSurfaceProvider.m`, and the pinned
native DXMT command queue implementation.

- Preserve existing DXMT chunks/encoder/completion threads. Inspect forced
  flushes, redundant state, copies and blocking query/readback calls before
  adding another batching layer. Respect guest-visible ordering and errors.
- Acquire drawables after avoidable preparation and bound frames in flight.
  Never reuse guest/native resources before GPU completion or drop a fence
  because it appears slow. Avoid idle busy polling and unnecessary global waits.
- When GPU time dominates, lower a validated scene render resolution and use
  spatial upscaling if it produces a net gain. Keep HUD/text correct. Temporal
  scaling requires verified depth, motion, jitter and history integration; it
  is not a generic toggle for an arbitrary backbuffer.
- When CPU work dominates, prioritize P4/P5. Lower resolution does not make
  interpreted game logic execute faster. Smaller CPU encoding time is not proof
  that GPU time is already small.

Gate: equivalent rendering/resource/query behavior and improved gameplay timing.
Do not count interpolated or repeated images as additional simulated game frames.

**P8 — Frame pacing, heat and lifecycle.**

Files: `PCGameRuntime/App/HallowNativeGameSession.swift`,
`PCGameRuntime/Core/Performance/HostMetrics.swift`, display and runtime scheduler.

Implement a policy with hysteresis, driven by actual CPU/GPU timings, memory
pressure, thermal state and low-power mode. Request an appropriate display rate
and verify what the device actually delivers. Start with a stable 60-FPS mode;
qualify a supported higher mode separately (90 FPS = 11.11 ms, 120 = 8.33 ms).
Do not hard-code all devices to maximum clocks, worker count or display rate.

Reduce nonessential preparation/prefetch under pressure. Apply validated
resolution/quality changes to GPU pressure and worker/frame-cap changes where
appropriate. Avoid oscillation with sustained thresholds and cooldown periods.
Keep emergency thermal protection; a short nominal sample does not prove a
long cool session. [Apple sustained game performance guidance](https://developer.apple.com/videos/play/wwdc2018/612/).

Suspend guest work coherently when the app backgrounds; release/reacquire
presentation resources without racing outstanding GPU work. Restore input and
release held buttons on interruption. A resumable paused session and a cold
launch are separate features. Check audio, landscape and save integrity.

Gate: representative unplugged gameplay for 20–30 minutes, including driving
and asset-streaming transitions, with frame-time tails, memory, thermal changes
and battery change recorded. Advertise the sustainable measured mode, not a
brief peak or a promise of zero heat.

## 5. Performance accounting and promotion rules

Keep three startup intervals separate: first acquisition/upload/download,
automatic preparation, and **prepared cold launch** (process terminated, required
assets already available). Measure Play → recognizable GTA loading screen and
Play → controllable gameplay separately. First compositor is not image identity.
Also qualify launch after device reboot; OS cache history differs.

For each optimization, record baseline/candidate IDs, same game/save/route,
settings, cache state, background activity and thermal start. Alternate comparison
order when repeating. Host checks filter defects; physical ARM64 measurements
decide device benefit. A compilation-only result never becomes a speedup claim.

Suggested engineering gates, to be explicitly configured rather than advertised:

| Gate | Proposed criterion |
| --- | --- |
| Correctness | Zero new known mismatches in the changed contract; original exceptions, side effects and fallback preserved. |
| Measurement | Observer overhead quantified; rates are labelled intro/loading/menu/gameplay. No missing metric silently treated as zero. |
| Candidate promotion | Prefer at least 10% improvement in the targeted gameplay critical-path metric, larger than run variance, with no material regression in other scenes, p95/p99 latency, memory or thermal behavior. A smaller gain needs explicit evidence that it is repeatable and worth its cost. |
| 60-FPS mode | Actual unique gameplay frame delivery near the requested 60 cadence; report p50/p95/p99 and missed frames rather than only average FPS. CPU production and GPU work need headroom inside the 16.67-ms budget. |
| Above-60 mode | Choose and record an actually supported target. Qualify unique gameplay frames and frame-time tails over the sustained route; 60-FPS playback on a 120-Hz display does not pass. |
| Standalone | Terminate/reopen normally with no debugger or computer; repeat after reboot. Separate an offline cached run from a Telegram-connected streaming run. |
| Loading target | Prepared cold Play → visually identified GTA loading screen under 60 s in each specified qualification run; report exact timings and cache/network conditions. Treat 10 s as a further target, not established behavior. |

Before building a proposed optimization, estimate its ceiling using measured
time share: speedup = 1 / ((1 - f) + f / k) for a serial fraction f accelerated
by k, with the rest unchanged. Account for overlapping CPU/GPU work separately.
A routine consuming 5% of time cannot deliver a large whole-game gain even if
made almost free. Re-rank bottlenecks after an accepted improvement.

If fallback still dominates and verified native regions/services cover too
little of the critical path, record that coverage problem. Do not compensate
with larger caches, unrelated GPU settings, fake FPS counters, or endless small
rewrites. Decide whether a broader supported-code port is justified by concrete
profiles and coverage. No predetermined number of tests guarantees completion.

## 6. Efficient work order and validation

Dependency order: P0 → P1/P2 → P3 → P4/P5 → P7/P8 → integrated qualification.
P6 can proceed alongside P1/P2. Reorder performance tickets only when the measured
bottleneck justifies it. Keep gameplay correctness as a prerequisite for claims.

One lower-model integrator should own the main CPU/ABI edits and all builds.
If extra workers are used, delegate read-only reviews or disjoint cache/graphics
files with explicit claims. Never let several workers edit the adapter or drive
the phone simultaneously. Do not pay for several agents repeating the same audit.

Use one host validation batch for independent changed components; collect all
failures and fix them together. A real game cannot safely execute past arbitrary
fatal faults to discover every later defect at once. Resume from the next valid
state after causal fixes; never mask errors to keep a test running.

Existing tools to reuse after inspecting their current options:

- `Scripts/build_jsnow_signed_blocks.py`: compiler component build only.
- `Scripts/prepare_jsnow_signed_candidate.py`: prepares a sealed candidate;
  not a semantic test, signing or installation step.
- `Tests/BlinkAotDispatchTests.c`, `Tests/AotBlockReplay.c`,
  `Tests/BlinkIntegerDispatchTests.c`, `Tests/BlinkPredecodedFormTests.c`:
  extend/adapt for the new registry/region contract; do not assume old cases
  exercise newly generated functions.
- `Scripts/verify_jsnow_cpu.py`, `verify_jsnow_compact_ir.py`, and existing
  memory/publication checks: select relevant coverage instead of rerunning
  unrelated matrices unchanged.
- `Scripts/run_jsnow_native_hallow_candidate.py`,
  `observe_jsnow_game_session.py`, `qualify_jsnow_game_session.py`: actual HALLOW
  receipts and observations. Read first: the run tool installs/launches.
- Avoid running historical `Reports/.../host_engine_tests.sh` blindly: it removes
  its output directory and references old generated sources. Use fresh paths and
  current explicit inputs; preserve saved reports.

Before a phone performance comparison: changed semantic checks pass, the iOS
Release build passes, candidate/source hashes match, and the change has a specific
expected integrated benefit. Repeat testing only for new changes, observed
failures, variance or unqualified requirements. Never install every minor edit.

## 7. Required deliverables from the implementing model

- [ ] Current baseline and user-observed loading screen associated where possible.
- [ ] Historical fatal stop resolved or superseded by newer evidence.
- [ ] Controllable gameplay and durable save/reload demonstrated.
- [ ] Bounded CPU/GPU/I/O timeline identifying the current critical path.
- [ ] Existing signed compiler semantically validated before promotion.
- [ ] Native regions or services showing integrated improvement, or a precise
      rejection result preserving the faster baseline.
- [ ] Automatic verified asset/shader preparation with correct cache recovery.
- [ ] Sustained frame pacing, lifecycle/input/audio and thermal qualification.
- [ ] No-customer-computer cold launch and separately labelled offline coverage.
- [ ] Compact final receipt: exact build, changed components, measured improvement,
      remaining limits and rollback. A test count alone is not the result.

The implementing agent's first action is P0: inspect current reports and source,
then pick P1 if the game still exits, otherwise P2's gameplay profile. Do not
restart research, rewrite the UI, or claim that the compiled registry already
solves the performance target.

# JSNOW invention candidates and CEMS source review

**1 December follow-up:** the [research experiment plan](JSNOW-RESEARCH-EXPERIMENT-PLAN.md)
adds layered-cache literature, exact invalidation experiments and a read-only
component dependency map for selected original GTA shaders. These are analysis
results and proposed mechanisms, not an executed shader optimization or GTA run.

**1 December implementation:** the [offline arithmetic compiler candidate](JSNOW-CEMS-OFFLINE-SHADERS.md)
now imports five selected pinned files and qualifies an owned static kernel.
The review below records the preceding 30 November state; its no-import and
no-build statements are historical. No GTA/phone performance target is completed.

30 November 2026. Research and source inspection. All ten Invention PDF pages
and the current GTA checklist were rechecked. No build, benchmark, phone
operation, game run or third-party source import was performed in this review.

## Decision

**CEMS contains useful game work on the exact branch from the pasted chat.**
Its main branch is a different application. Review scope is only `jsnow/` on
`claude/bold-ride-o1uaug`, pinned to commit
`f3785ae366bc0bf8c19d21824a8ae30789013c9c`.

The branch already includes Phase F: compute support, shader compilation and
reported vkQuake runs. Repeating the pasted Phase F prompt from scratch would
duplicate work. Its timings remain author-reported cloud results, not locally
reproduced measurements or iPhone evidence.

The selected product architecture remains one-time Mac preparation, private
Telegram storage and native JSNOW inside HALLOW on the iPhone. The CPU-only
renderer is a candidate/reference path. Removing GPU use can increase CPU work;
placement decisions must follow total phone cost and required fidelity.

## Useful CEMS components

[Pinned source tree](https://github.com/Eepl-software/cems/tree/f3785ae366bc0bf8c19d21824a8ae30789013c9c/jsnow).

| Component | Source inspection | Proposed use |
|---|---|---|
| `icd/jit.cpp` | Supported SPIR-V operations generate SIMD C++; a system compiler produces a shared object loaded with dlopen. | Candidate offline bakery stage and shader reference. Its runtime compiler/loader is not a ready iOS delivery route. |
| `src/simd.hpp` | AVX2, paired 128-bit NEON and scalar implementations. | Selected math kernels after classifying exact/approximate behavior and ARM64 qualification. |
| `src/raster.cpp` | Tiling, visibility IDs, deferred attributes and tile-local shading. | Reduce overdraw and intermediate traffic while preserving supported original draw/shader semantics. |
| `src/post.cpp` | Camera/depth reprojection, validity flags and fresh-sample fallback. | History bookkeeping reference; needs actual object motion, disocclusions and changing material/light handling. |
| `src/shadow.cpp` | Shadow caching assumes a static scene and sun; coverage checks decide reuse. | Extend with actual geometry/light dependency invalidation before moving GTA-world use. |
| `icd/spirv.cpp` | Interpreter, compiled execution and fiber-based workgroup scheduling. | Supported-operation reference and differential-test material; not a universally validated implementation. |
| `src/threadpool.hpp` | Fork/join workers spin before sleeping. | Scheduling reference, with phone-energy evaluation of idle/spin costs. |
| `tools/bench_mac.sh` | Builds the standalone renderer; explicitly excludes the Linux/X11 driver. | Optional reference benchmark. It does not test GTA or the iPhone. |

The latest report gives vkQuake at **15.0 FPS at native 1280×720** and
**24.2 FPS with reduced internal resolution**, on the cloud Xeon. These are
separate from earlier high-FPS synthetic scenes. See the
[final report](https://github.com/Eepl-software/cems/blob/f3785ae366bc0bf8c19d21824a8ae30789013c9c/jsnow/FINAL_REPORT.md)
and [progress log](https://github.com/Eepl-software/cems/blob/f3785ae366bc0bf8c19d21824a8ae30789013c9c/jsnow/PROGRESS.md).
No 120-FPS AAA, maximum-quality, 10% phone or sustained-heat result follows.

### Corrections required before adoption

- The driver uses XCB/X11; shader compilation invokes a C++ compiler and loads
  `.so` output. Those platform dependencies require a different iOS execution
  and delivery implementation.
- `CreateImage` logs unsupported multisampling/3D image cases and still returns
  VK_SUCCESS. Render-pass resolve attachments can be logged as ignored.
  Faithful game use requires correct implementation or explicit rejection.
  Samples reaching presentation do not establish Vulkan conformance or MSAA.
- Camera reprojection does not describe independently moving objects. The
  standalone every-other-frame reuse path is not a complete game's simulation.
- Approximations, depth/blending, barriers and interpreter fallback need
  independent expected-output tests. Shared helpers can share bugs.
- The final profile attributes only a small share to generated shader code.
  Faster shader code alone cannot accelerate all remaining driver work by the
  same factor. Fusing supported per-block work is a more relevant candidate.

No source was merged into our `jsnow/`; these are different implementations
sharing a name. Review provenance/notices for selected code before importing.
No unrelated CEMS application modules are selected.

## Best integrated invention candidate

**Bake conditions that prove when work can be reused; run only the changing
remainder through efficient supported operations.**

For each understood expensive region, preparation would emit immutable data,
complete input dependencies, a cheap validity check, an exact supported miss
path and an explicit unsupported result where needed. A static building's
material work could remain prepared while a moving car invalidates affected
collision, shadow and reflection calculations. The engine still produces fresh
consequences of player choices.

This goes beyond the existing trusted pure Swift callbacks by requiring the
compiler to derive sound dependencies from supported original code. That
automatic extraction is not already implemented. Incremental computation and
decoupled shading have prior work; our research contribution would be their
actual integration with original game semantics, delivery and phone budgeting.
[Adapton author project](https://matthewhammer.org/adapton/),
[decoupled-sampling author project](https://people.csail.mit.edu/jrk/decoupledsampling/).

## Candidates for the remaining issues

| Issue | Mechanism to implement | Acceptance decision |
|---|---|---|
| GTA initialization | Compile/link actual reached auxiliary bodies and correctly bind services, continuing from BinkStartAsyncThread. | Original dependencies and reached calls complete with understood effects. CEMS graphics does not supply this Win32 work. |
| Repeated simulation | Extract conservative read sets/pure regions; reuse exact outputs keyed by relevant registers, FP state and resource/object generations. | Direct and optimized state/flags/errors/effects agree on fresh inputs and invalidations; total tracking/miss cost improves. |
| Physics, skeletons, NPCs | Reuse immutable acceleration/clip data and exact pose subexpressions; schedule rules by proven input/timer dependencies; use conservative separation conditions for some pair tests. | Contacts, IK, RNG, timers and off-screen mission consequences remain correct. Unknown bounds force normal calculation. |
| Shading and bandwidth | Split supported shader expressions at constant/material inputs; keep reusable object-space data; fuse compatible visibility/attribute/shading/store stages. | Required original operations/quality and measured whole-frame benefit; no replacement of arbitrary shaders with the demo's PBR model. |
| Dynamic shadows/reflections | Version caster geometry, lights, materials and spatial influence; invalidate old and new affected regions on movement. | Moving sun/car/door and exposed surfaces retain reference behavior; unknown dependencies retain live work. |
| 120-Hz output | Evaluate motion/depth-aware reconstruction, fresh visibility and separate UI; maintain original simulation timing and fuse compatible composition work. | Report simulation/rendered/generated/presented cadence, artifacts and latency separately; reduced-resolution/history output is not automatically max-quality proof. |
| Runtime compilation cost | Investigate the CEMS generator as an offline front end for supported prebuilt CPU kernels or Metal shaders. | Shader semantics and legitimate signed delivery both pass. New downloaded native kernels cannot bypass code requirements. |
| Arbitrary baked-code delivery | Compare a signed general runtime with fixed precompiled operations and validated data-driven programs against known-title code inside signed HALLOW builds. | New owned prepared content executes through the intended route; measure dispatch/validation cost rather than assume zero overhead. |
| Telegram asset stalls/storage | Pack a startup working set and locality groups; use paged content-addressed manifests, coalesced reads and bounded prefetch/RAM/disk caches. | Cold launch, fast travel, misprediction, disconnect and pressure preserve integrity within actual storage limits. |
| Preparation longer than upload | Run an incremental dependency DAG during file availability; reuse version-bound products and prioritize startup dependencies. | Measure required critical-path completion. Upload ending cannot itself declare preparation or compatibility complete. |
| Save loss/divergence | Journal actual title saves, upload immutable changes, commit roots only after payload acknowledgment and preserve conflicts. | Original GTA progress survives interrupted sync, Exit/crash and fresh-install restore. |
| Heat and battery | Eliminate measured copies, polling, spin waits and redundant full-screen passes; batch background transfers within latency limits; choose CPU/Metal placement by energy evidence. | Joint quality/cadence/load target holds in five-hour gameplay. Deferring work or hidden quality cuts cannot be counted as a pass. |
| New games/patches | Bind code, shader, dependency descriptions and qualification to exact versions; rebuild only affected products. | Each title/build is qualified independently; no universal compatibility claim follows from GTA. |

## First implementable research mechanism

A candidate original-code region contract includes original-byte identity,
entry registers, FP environment, conservative read dependencies, outputs,
object lifetimes, exceptions and allowed effects. Start with a pure region.
Preserve arithmetic order and observable FP behavior. Time/RNG must be inputs
or prohibit reuse; unknown external effects prohibit reuse.

The current `jn_prepared_memory` returns raw pointers; existing dirty bits serve
stale-code checking. **Those bits are insufficient cache invalidation.** Track
actual writes/lifetimes, including backend/API mutations, aliases and retained
writable pointers. Unknown foreign writes invalidate affected caches or disable
reuse. Generation wrap, freed/reused addresses and concurrent mutations need
explicit handling. Permission and stale-code checks remain independent.

Use coarse understood regions, not per-instruction hashing across the whole
game. Compare guarded and direct behavior with fresh inputs and every rejected
case. Measure bookkeeping, misses, copies and eviction as well as saved work.
This tests a region optimization, not whole-GTA correctness or performance.

## jas.black assessment

The site describes browser-local visual-art tools. Code Painter exports drawing
programs. Its associated 3D viewer uses Three.js/WebGL and a 30-FPS canvas
capture. These are visual reconstruction on the user's device, not extraction
of a game's logic or an AAA executor.

Useful inspiration: compact prepared descriptions can reconstruct some visual
content. Apply that only where original geometry/material semantics and quality
are preserved. Stylizing an already rendered image does not remove the cost
of producing that original image.

Reviewed Code Painter commit:
`a4aeead2bd5562b41ee176a0a76b1e9cf0397604`.
[README](https://github.com/JasBlack/code-painter/blob/a4aeead2bd5562b41ee176a0a76b1e9cf0397604/README.md),
[viewer](https://github.com/JasBlack/code-painter/blob/a4aeead2bd5562b41ee176a0a76b1e9cf0397604/viewer3d.js).
The README reserves rights to the main project; the included Three.js licence
does not automatically license all painter code. No painter source was imported.

## Selection and next order

1. Preserve the pinned CEMS map; skip already completed Phase F work.
2. Advance the reached original GTA dependency and signed-code delivery gates.
3. Prototype one automatically justified original pure-region contract and one
   graphics dependency/invalidation mechanism, keeping correct direct paths.
4. Borrow CEMS tiling/SIMD/generation only for a measured bottleneck after
   independent correctness checks.
5. Connect native Telegram file access and reach interactive original GTA;
   assess the combined actual phone cost and quality on its scene.
6. Complete integrated optimization, product flow and five-hour qualification.

These are concrete research candidates, not demonstrated AAA solutions. No
success probability, power saving, speed multiplier or worldwide novelty claim
is assigned. They refine the [35-item delivery plan](JSNOW-FEASIBILITY-AND-DELIVERY-PLAN.md).
All five GTA delivery areas and final phone targets remain open.

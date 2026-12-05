# JSNOW: one complete path from upload to live GTA

Latest execution allowance: the creator now authorizes JSNOW calculations on
the iPhone within a10%CPU/GPU target. This supersedes the earlier zero-hardware
gate. Telegram holds permanent engine/game/prepared/save data; JSNOW's executable
runtime and temporary active state need actual device resources. See the current
[product flow](HALLOW-PRODUCT-FLOW.md). Upload preparation should identify supported
original code/assets and prepare bound reusable work; the actual title/compiler
adapters remain open. The shared-world component now adds opt-in exact pure-work
reuse; its verification status is in [the component report](JSNOW-SHARED-WORLD.md).
No10%phone/120FPS/GTA/extended-heat qualification follows from a component change.

8 November 2026 (IST). Creator's latest steering: design our own complete
execution method, rather than continue isolated Windows-API additions. This is
the active engineering blueprint and task order. Earlier experiments remain
evidence; none is promoted to GTA readiness. This document specifies proposed
work, not an implemented universal game compiler or a performance guarantee.

Research update: [construct-as-you-play research and experiment plan](JSNOW-CONSTRUCTION-RESEARCH.md)
now supplies the source-backed technique selection, B1–B20 blocker register and
R1–R7 experiment sequence mapped to this checklist. The creator clarifies a new
engine rebuilding supported original behavior/content. Prioritize the actual
title/rule contract and object-space reusable work; layered views are a separate
conditional experiment. This update is planning only and completes no gameplay
or performance gate. Use that report's R1 as the next implementation work order.

## The result we are building

Install HALLOW → connect Telegram once → upload an owned game while preparation
runs → Play → real controls, world, graphics and sound → automatic saved progress.
Telegram holds permanent originals, prepared packages and verified saves. GTA is
the first named title; modern AAA compatibility remains the eventual scope.
The target is maximum requested settings, 120 distinct live frames/second,
at most 10% phone CPU/GPU as separately defined/measured, and comfortable,
stable play beyond five hours. These targets have not been achieved.

No paid host, external gaming GPU/server, bot, Serverless, Cocoon, neural
renderer, game/DRM modification or kernel bypass is introduced. Original game
files remain byte-identical. Derived preparation lives in a separate namespace.

## Our proposed method: prepare fixed work, update changed work

Build JSNOW as a compiler and a live dependency engine. During upload, inspect
the title, decode supported assets and programs, and separate calculations whose
inputs are already known from calculations needing live world state. Evaluate
the known parts once. Compile the remaining parts into explicit typed operations
with complete dependencies. At play time, run only operations whose real inputs
changed. Reuse previous results only when their full dependencies still match.

This differs from pre-recording possible playthroughs. Controls still drive the
actual supported rules; a new collision, mission event, camera view or NPC action
must compute a new result. Reuse cannot guess outcomes. A small exact
material/shading cache already demonstrates this principle in the numerical
prototype; a title compiler and a full dependency renderer do not yet exist.

Physical location is explicit: under the latest supplied PDF's local-CPU
experiment, the signed JSNOW runtime performs preparation and live computation
on the phone's physical CPU. The OS displays its output and may use GPU hardware
for composition. Telegram stores/transports data; a stored package does not
execute there. Optimizing software must reduce actual work enough to meet the
phone budget. Calling that work “JSNOW” does not remove it from phone accounting.
No 90% software/10% hardware split is claimed.

```mermaid
flowchart TD
  U[Owned upload through HALLOW] --> T[Telegram: originals and content index]
  U --> P[JSNOW preparation on physical CPU]
  P --> C[Prepared immutable data and residual typed programs]
  C --> T
  T --> W[Bounded active working set in phone RAM]
  I[Fresh controls] --> S[JSNOW: update live world and effects]
  W --> S
  S --> G[Dependency graph: reuse exact hits, execute misses]
  W --> G
  G --> R[CPU software rendering and audio generation]
  R --> D[HALLOW: actual display and audio output]
  S --> V[Versioned save checkpoint]
  V --> T
```

## How the engine must preserve real gameplay

The title adapter must carry the game's actual program/script behavior, object
state, timing, randomness, physics, animation, missions and audio dependencies.
Assets alone cannot supply that behavior. For closed-source GTA, use supported
original executable/script semantics through independently implemented adapters;
never replace missing logic with invented missions or generic NPC behavior.
Reorganizing execution does not remove the semantics of APIs the game needs.

The compiler may fold only proven constant operations. Writes, random-number
consumption, timers, callbacks and external effects cannot disappear because the
player holds the same control. An optimized world step must commit the same
state/effects as the corresponding supported unoptimized step. Unknown code,
formats, shader operations and system services remain explicit unsupported cases.

Each reusable pure node needs this effective key:

`program + compiler/runtime/float-mode version + original-content hashes + all input values + ordered upstream result identities`

Use canonical typed encodings, immutable versioned resources and equality checks
appropriate to the key; never use object ID, pointer, approximate camera pose or
a dirty flag alone. Dynamic dependencies must be discovered and invalidated
soundly. Side-effectful nodes need explicit state transitions and an effect log,
not a pure-function cache. Do not create whole-world hash/copy work on every
frame; maintain bounded versions while recording all writes, or decline reuse.

For rendering, include geometry, transforms, camera, material/shader resources,
animation, lights, shadows, visibility, depth/blend order and render state.
A moved off-screen shadow caster can invalidate visible pixels. Camera motion
usually invalidates screen-space results; reprojecting an old frame is not exact
reuse. Cold/moving/busy scenes must also fit the frame budget. Hashing pixels
after drawing cannot save the drawing work just performed.

## What we learned from the RTX 5090

NVIDIA describes separate programmable execution, texture/raster operations,
ray-tracing units, memory and media/display engines. Its published 5090 has
21,760 CUDA cores and 32 GB GDDR7; the architecture paper specifies nominal
1,792 GB/s memory bandwidth. These are physical resources, not capabilities
obtained by renaming a software object. [NVIDIA specifications](https://www.nvidia.com/en-us/geforce/graphics-cards/50-series/rtx-5090/),
[architecture paper, sections SM/GDDR7/RT and Appendix A](https://images.nvidia.com/aem-dam/Solutions/geforce/blackwell/nvidia-rtx-blackwell-gpu-architecture.pdf).

Our engineering inference is to eliminate redundant work before executing the
remaining operations, rather than claim those hardware resources exist in JSNOW.
The following is a work map, not a claim of equivalent speed or picture quality.

| Work needed | Proposed JSNOW implementation | Current implementation |
| --- | --- | --- |
| Execute game rules and programs | Title adapter, constant specialization, live typed operations | Bounded x64 startup work and separate owned numerical world; no GTA rule compiler |
| Execute vertex/pixel/compute shaders | Supported shader IR and exact constant specialization | Small opaque flat-lighting numerical model; no general AAA shader executor |
| Geometry, texture sampling, raster, depth and blending | CPU kernels, spatial bins and sound reuse | Clipping/depth/nearest textures; blending, full filters and AAA effects absent |
| Ray traversal and dynamic lighting | Explicit supported CPU algorithms with correct dependencies | No complete ray-traced renderer |
| Resource bandwidth and residency | Immutable assets, bounded working set, prioritized chunk reads | Storage components exist; title-specific residency integration open |
| Input, audio and presentation | Existing HALLOW controls plus native runtime output | Components exist; no GTA audiovisual integration |

Tensor/AI marketing throughput and generated frames are not measurements of
JSNOW's game execution or 120 newly rendered live frames. No RTX comparison was
run. The numerical prototype's Mac results remain limited to its original scene.

## One ordered A–Z checklist

Each row has an actual deliverable. A check means that deliverable exists and
meets its stated scope; it does not complete later rows. Do not repeatedly build
an unrelated scene while the named-title gate remains missing.

8November implementation continuation: the actual original-program adapter is
being extended under stepF. The shared-world schemas alone cannot recover GTA's
rules. Qualifying a reached Windows service helps retain original semantics; it
does not implement the title compiler, rendering or the10% performance target.
See [the original startup report](JSNOW-OWNED-STARTUP.md) for the actual reached
boundary, separate from static leads and constructed fixtures.

| Step | Deliverable and completion rule | State |
| --- | --- | --- |
| A | Record actual allowed processing/data locations and product flow in this blueprint | Written; physical phone computation remains part of this experiment |
| B | Inventory the archived GTA executable, imports, observed calls and current boundary without claiming a full game install | Done for archived input only; receipt below |
| C | Verify the actual Telegram title/build manifest and hashes through existing HALLOW/TDLib; bind its files to preparation | Verified source reader and automatic bounded executable inspection integrated; live current-title identity still pending |
| D | Implement a versioned title profile identifying executable, scripts, assets, shaders, required services and startup dependencies | Upload intake collects bound PE imports; complete original-title program/content profile pending |
| E | Define the typed live-state/program/render contracts and every side effect needed by that profile | Pending; existing World/Numerical schemas cover their owned fixtures only |
| F | Decode the selected original title's formats and original program/script semantics, with explicit unsupported cases | Pending; cannot substitute the owned JSON world |
| G | Derive sound read/write dependencies, including indirect memory/resource access and external effects | Pending; do not guess purity from an asset name |
| H | Specialize only constant subprograms and supported shaders; retain residual dynamic operations | Pending; generic compiler missing |
| I | Publish derived packages to Telegram with content hashes and compiler/profile/version binding | Pending for this design; keep originals unchanged |
| J | Integrate concurrent upload/preparation state; Play requires complete verified preparation and runtime support | Pending; target is preparation finished by final upload chunk |
| K | Bind HALLOW's bounded Telegram range reader to the actual title's starting working set | Account/hash-bound executable reads exist; complete title residency and starting working set pending |
| L | Run original supported world rules with live input, clock/RNG ownership and atomic effects | Pending for GTA |
| M | Add sound dependency-keyed result reuse and bounded invalidation/eviction | Small material cache and opt-in pure-module reuse exist; title/compiler graph pending |
| N | Implement original title shader/material/texture semantics in the CPU renderer | Pending; prototype lighting is not GTA lighting |
| O | Add spatial/tile scheduling, visibility and exact image-result reuse with complete dependencies | Pending; require correct output on misses as well as hits |
| P | Integrate animation, audio mixing, video assets and synchronized presentation for the title | Pending; proprietary/unsupported dependencies stay explicit |
| Q | Produce the first original-title interactive world and newly rendered frame on the development lane | Pending; no GTA frame currently exists |
| R | Verify a real control-driven activity and resulting persistent state using the original rules | Pending; e.g. vehicle interaction and later world continuation, not a scripted substitute |
| S | Integrate versioned Telegram save/restore, conflict handling and interrupted-session recovery | Components exist; new-runtime/title integration pending |
| T | Establish the named workload's critical path, cold/miss cost, RAM/streaming limits and full-frame timing | Pending; current owned-scene Mac timings are not title results |
| U | Optimize measured title hot paths; include reuse bookkeeping and cache misses in every claimed saving | Pending; no assumed 100× speedup |
| V | Integrate the qualified runtime/profile through supported iOS code delivery into actual HALLOW | Pending; signed runtime stays in app, data packages may be fetched |
| W | Ask for USB once phone execution/input/display is the next required check; deploy actual title | Pending; no new phone connection requested now |
| X | Establish actual distinct-frame cadence, settings, CPU/GPU accounting, memory, battery and responsiveness | Pending; 120 Hz display alone is not 120 FPS |
| Y | Run over five hours with bounded telemetry, no thermal frame-rate decline and reported thermal/comfort observations | Pending; do not infer heat from short CPU timings |
| Z | Enable that verified title's normal Play/save/resume flow; extend the profile/compiler to additional games | Pending; one title never proves every AAA title |

## Existing code to reuse, and missing code to build

- `CloudGaming/gameStream/HallowGamePreparation.swift`: upload-prefix metadata
  inspection. Extend it with the real preparation job/profile binding; it does
  not already compile a game or every shader.
- Existing TDLib/range-reader/catalog/save modules: reuse account and transport
  ownership. Keep upload jobs and unconfirmed saves until remote integrity is
  established; do not launch a bot or demand a customer helper app.
- `jsnow/World`: reuse typed dependencies, atomic state, bounded input and
  checkpoint interfaces. Its modules are currently trusted fixture closures,
  not extracted GTA programs. CPU admission is sampling, not a hard power cap.
- `jsnow/Numerical`: reuse immutable asset identities, basic CPU rasterization,
  frame buffers and exact shading-cache checks. Replace no missing AAA effect
  with a claim that the present flat-shaded scene is equivalent.
- `jsnow/Compiler`, `jsnow/Windows`, `jsnow/Graphics`: retain supported original
  instruction/service/shader semantics as potential adapters and independent
  checks. Expansion is driven by the title contract, not unrelated API count.
- New work: title profile and format/rule adapters; typed residual-program
  compiler; sound dependency discovery and incremental executor; complete
  title graphics/audio; storage/output/lifecycle integration. These are the
  major missing implementations, not just wiring between existing modules.

Do not download native executable code from Telegram and assume stock iOS can
execute it. The shipped signed engine must support the package's data/program
representation; newly generated native code requires an approved signing and
delivery path. None is silently supplied by this blueprint.

## Current facts and next action

Read-only archived-input inventory:
`Reports/local/jsnow-design-20261108/a-to-z-v1/gta-contract-inventory.json`.
Its recorded input hashes match the cached original executable and prior
startup manifest/receipt. It finds 445 imported entries across 33 libraries,
2,920 instructions in a partial prepared slice and 47 static unsupported stops.
These are not the complete game program, 445 executed requirements or 47 proven
reachable failures. The last trace stops at the `IsValidLocaleName` lookup;
resolving a function address is separate from executing that function's body.
No new game execution or live Telegram request was performed for this inventory.

The unverified language-API candidate started before the creator's latest
steering is retained under
`Reports/local/jsnow-m6-20261108/valid-locale-paused-v1/`.
The published backend is restored exactly to its pre-edit version. No candidate
qualification or original-GTA progress is claimed.

Next implementation is C–F: bind the actual uploaded title to a versioned
profile and identify the precise original program/content contract that JSNOW
can translate into live state and rendering. C requires the logged-in
HALLOW/Telegram lane; D–F design and existing-input analysis can precede USB.
Do not replace these with another phone demonstration of the owned box scene.

This plan's central research question remains whether sound specialization and
reuse leave little enough fresh work for busy GTA scenes. Existing exact reuse
improved small-scene Mac medians about 10–23% in one sequential comparison;
even that scene missed the 8.33 ms frame budget. This supports investigating
reuse, not predicting AAA speed. The new compiler/renderer must demonstrate the
remaining improvement; a different method is not itself evidence of success.

JSNOW is **not GTA-ready**. Connect the phone for actual title testing only when
the required title/runtime/output path exists. Startup, complete initialization,
graphics, interactive play, extended stability, iPhone deployment, and measured
performance/heat remain separate milestones with direct evidence for each.

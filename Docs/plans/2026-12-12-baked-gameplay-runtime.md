# HALLOW / JSNOW baked gameplay tool and live runtime

12 December 2026. **Proposed implementation plan, not a working GTA runtime.**
This is the current combined-tool proposal. Older preparation/importer plans
remain component specifications and historical evidence. No production runtime,
source access, game readiness or phone result changes by writing this plan.

## Result to deliver

HALLOW connects to the creator's Telegram account once. The creator uploads a
supported game; preparation runs once on the Mac during/after upload. A complete
qualified package enables Play. During play the Mac is unnecessary: HALLOW's
signed JSNOW runtime executes changing game behavior, renders using prepared
assets, accepts controls, produces audio and persists progress through Telegram.

The requested title is actual GTA V free roam. Original player movement,
driving, physics, pedestrians, combat and persistent state are required. A
custom simulation, camera tour, model viewer or generated imitation does not
qualify. The creator previously excluded missions from the immediate free-roam
slice; story/mission and full-title compatibility remain separate later scope.
Do not silently present that slice as a complete GTA V port or every AAA game.

High/max-quality pictures, 120 displayed frames/s, approximately <=10% phone
CPU/GPU workload and five-hour thermal stability remain joint acceptance targets.
They are not consequences of placing work inside a module named JSNOW. All of
JSNOW's physical CPU/GPU work counts. No paid service, cloud gaming host, extra
app or hardware is selected. Existing game/account/save data remain preserved.

## One tool, two substantive outputs

Extend `Scripts/prepare_hallow_gta.py`; do not create a competing preparation
driver. Reuse `Experiments/ProvingGround/world/hallow_game.py` for its existing
scene preparation and preflight operations. The latter is not at
`Scripts/hallow_game.py`.

The combined preparation process must produce BOTH:

1. A qualified **behavior implementation** and a manifest naming the exact
   implemented operations, code version, source bindings and state schema.
2. A qualified **content package** containing world, collision, actor, animation,
   material, lighting and audio data required by that behavior.

The tool coordinates these implementations; its existence cannot manufacture
an absent operation. Completing an archive read, a bake or a manifest is not
completion of output 1.

The runtime and supported native title code must be included in a properly
signed iOS build. Telegram supplies content and saves. Do not assume the app
can download arbitrary new ARM64 code and execute it. A permitted interpreter
for supported program data is an alternative execution mechanism, with its
own correctness, distribution and performance qualification. Interpreting code
is not free processing. Prove the selected delivery mechanism before investing
in full-title preparation; neither App Store approval nor arbitrary future-game
support is established by this plan.

## What is baked and what remains live

| During one-time preparation | During play inside JSNOW |
|---|---|
| Supported code/shader translation and source/dependency analysis | Apply actual input to the game's implemented behavior |
| Static mesh/material/texture conversion and LOD generation | Player and vehicle motion, collision response and damage |
| Static diffuse lighting, reusable visibility and spatial indexes | Pedestrian tasks, combat, world changes and dynamic lighting effects |
| Actor rigs, animation clips and reusable pose data | Select/blend/interact with animations and update moving transforms |
| Spatial packages, checksums and prefetch dependencies | Stream required chunks, draw the current state, produce audio |
| Versioned state schema and compatibility identity | Capture/restore changing state, RNG/time and persistent entity IDs |

Static preparation may eliminate repeated work where the inputs are unchanged.
It must not replace fresh collisions, AI decisions or changed light/geometry
with stale results. Cache identity includes every input needed for validity.

## The live behavior contract

Add a title-neutral boundary between HALLOW scheduling and a real provider.
The following are conceptual interfaces, not APIs already implemented:

```text
create(package_identity, filesystem, supported_services) -> session
apply_input(session, sequence, simulation_tick, controls)
step(session, simulation_tick) -> state_changes, events
snapshot(session) -> immutable render/audio snapshot
save(session) -> versioned state
restore(session, validated_state) -> atomic success or explicit error
capabilities(session) -> supported operations and evidence identities
```

Requirements:

- Give each input a sequence and simulation tick. Retain discrete action edges
  until consumed; do not lose a fire/enter/exit press while the rules queue is busy.
- Derive the simulation cadence from supported original behavior. Rendering at
  120 Hz does not justify changing physics time or duplicating actions per draw.
- Own mutable state on one serial simulation lane. Render/audio consumers take
  immutable snapshots; snapshot publication cannot expose half-updated state.
- Detect overload and report it. Do not drop simulation time and still claim
  unchanged original behavior. The current test-world drop policy is not an
  accepted GTA simulation contract.
- Represent actual moving entities, transforms, rigs, event/audio references and
  interactions. The existing PGDraw/test-world actions are not a GTA schema.
- Capture and restore after in-flight work completes, preserving event sequence
  numbers and RNG state. Restore must not replay old one-shot audio or actions.
- Reject unknown operation IDs, unsupported native calls, bad state versions,
  missing essential content or changed source code. Never fabricate success.

The current OpenWorld implementation already runs custom changing behavior.
Wrapping or renaming it would not implement this title. Its source locations
are `OpenWorld.swift::advance`, `App.swift::setupOpenWorld/freeWalk` and
`Experiments/ProvingGround/sim/ow_sim.cpp`.

## Critical behavior implementation decision

For exact original behavior, prefer preserving and correctly executing the
original game logic rather than guessing replacements from tuning values.
This is a proposed hybrid research direction: preserve the behavior semantics,
and replace only work proven equivalent to prepared data. Separating those
operations from the original renderer remains unimplemented and unproven.
The separately parked original EXE recovery experiment is not resumed by this
plan, and no repack helper or protection check may be skipped to make it run.

A readable game script can describe calls but still require proprietary engine
operations. A script VM or a table of native names is not those implementations.
The inspected pass has no YSC scripts; other archives remain uninspected.
Readable original tuning/tree data does not establish a movement, vehicle,
pedestrian or weapon update algorithm.

If original code cannot be used in the supported execution path, a faithful
replacement requires a sufficiently specified behavior contract and controlled
original reference observations. Neither is present for the missing GTA
operations. This is the first substantive unresolved dependency. Do not hide
it behind a completed orchestration, importer or provider-registration task.

No claim of universal or 100% title equivalence can follow from finite fixtures.
Maintain exact input/version/operation coverage and known deviations.

## Known issues and implementation work

| # | Current issue | Concrete work and existing code to reuse | Evidence needed to close it |
|---|---|---|---|
| 1 | Missing original gameplay behavior | Implement the provider above with actual original-code semantics or a justified replacement. Reuse relevant Windows services and checked prepared-code facilities only where applicable; add no guessed success. | Controlled inputs produce correct movement, vehicle response, combat and world changes. A provider that only registers or reports capabilities fails this gate. |
| 2 | Incomplete source access/version selection | Extend the existing bounded source/range inventory to required sources, including nested metadata where accessible. Resolve active base/update/DLC load order. Bind bytes, definitions and behavior to one version. | Required-code/data closure has no unknown active replacement or missing indispensable input. Unavailable/protected inputs remain specific access errors; no cracking or older-version fallback. |
| 3 | No proven iOS execution/delivery path for new title code | Prove one supported signed-runtime mechanism for the actual behavior program; record signed build/provider identity in the package. | The matching iPhone build executes that program through HALLOW without a Mac game host, private API or unsigned native-code download. |
| 4 | Original actors/vehicles/animation absent | Generalize rigs, clip/root-motion and vehicle-part import, then connect supported original data to provider events and render snapshots. | Correct poses, entry/exit, steering/wheels, damage and interruption behavior; sample people/carts cannot substitute. |
| 5 | World, collision and physical response incomplete | Close placement/archetype/LOD/material/collision/navigation dependencies. Reuse qualified `collision_world_c` queries; implement needed swept/contact/rigid-body response and masks/layer selection. | No missing spawn/travel dependencies; literal contact tests plus supported original behavior references. Segment queries alone are insufficient. |
| 6 | Prepared visuals do not match original graphics | Localize the existing image error, correct bindings/filtering, add supported dynamic effects and compare actual renderer output. Reuse surface baker and `hallow_game.py`. | Existing 6.0 internal gate remains unchanged; broader original-view/motion/lighting comparisons still required. No exposure fit or scenery omission to claim quality. |
| 7 | Custom saves are not GTA state | Bind provider/state schema to stable entity IDs, owned vehicles, damage/inventory, clocks and RNG. Extend existing queue/atomic-save/Telegram transport, including cloud retry and conflict handling. | Save/exit/relaunch continues the same supported state, including interrupted uploads/version conflicts. Original GTA save compatibility is separate. |
| 8 | No complete qualified Telegram Play package | Publish checksummed content only after the source/provider/smoke gates; install essential spawn dependencies before stepping; integrate existing TDLib, library and RegionStore. | Fresh-cache launch, responsive controls/audio, travel and restart/restore on the phone using the package's actual provider. A local scenery inspection is not delivery. |
| 9 | Joint quality/120 FPS/low-workload/heat target unproven | Profile the working full pipeline; eliminate measured repeated work, cull/instance, reuse valid static data, compress/stream bounded content and optimize the measured limiting passes. | Joint five-hour gameplay measurements. Record CPU and GPU separately, frame cadence, simulation lag, input latency, energy, thermal state and battery. Meeting every target remains unproven. |

## Execution order and stop rules

Implemented collision subtask (12 December): continuous nominal sphere queries
and C/Swift access, verified on the retained authored geometry. This is part
of issue 5, not completion of its physical solver or B0/B1/B2. See
`Docs/JSNOW-SPHERE-SWEEP-20261212.md` for limits and measured query-work reduction.

- [ ] **B0 — Establish usable behavior inputs and the iOS execution mechanism.**
  Inspect only required available input/code metadata. Produce the exact missing
  code/native-operation/data list. Do not rebake scenery to make this step look
  productive. Source protection or absent semantics is not solved by a tool name.
- [ ] **B1 — Execute an actual source-qualified changing behavior.**
  Demonstrate a real input-to-state operation under the selected behavior
  implementation, with rejection cases and an independent reference. This must
  be a substantive original operation, not a camera walker or another API-only
  fixture. Do not select its source address or algorithm without evidence.
- [ ] **B2 — Connect behavior, original actors and physical world.**
  Advance to a bounded GTA free-roam area with walking, vehicle enter/drive/exit,
  a supported world interaction/combat action, sound and persistent state.
  These are an integration slice; record omitted title features explicitly.
- [ ] **B3 — Complete preparation and delivery of that qualified slice.**
  Use the existing scene/content tools only for the dependencies B2 requires.
  Enable the actual title provider, stream through Telegram and prove cold-cache
  Play and save restoration. No test-world substitution.
- [ ] **B4 — Expand supported GTA content and operations.**
  Follow transitive dependencies and unsupported operations from real behavior.
  Broader coverage is new work, not inferred from the first area.
- [ ] **B5 — Qualify the joint phone targets.**
  Optimize complete gameplay while preserving tested behavior and quality.
  Separately report rendered/presented/generated frames and simulation updates.
  Run the full five-hour session before making a sustained thermal claim.

At B0/B1, if the necessary logic or correct semantics cannot be established,
stop that implementation and state the exact missing evidence. Do not
implement guessed GTA behavior, repeatedly increase execution budgets, loop
on completed tests or spend days rerunning static bakes. The current source
review places us at this B0 dependency, not immediately before B3 delivery.

## Tool mechanics to implement around the real runtime

Each stage records input hashes, recipe/runtime/build versions, output hashes,
required capabilities and a concise failure. Status is one of pending, running,
passed, needs-source, unsupported, missing-implementation, failed or invalidated.
Retries handle transient transfers; they do not change engine semantics.
Changed source/version invalidates dependent results. Unchanged passing stages
are reused, not rerun to accumulate test counts.

Only complete packages are published. A title launch requires matching provider,
content and state identities. An absent GTA provider cannot fall back to OW.
Unknown references and incomplete uploads must not become empty scenery.

Parallel source, actor and graphics work is useful after the B0/B1 contract is
established. Keep code ownership disjoint; one operator still owns the iPhone
and only one multi-core build runs at a time. No pushes, purchases, account-data
copies or destructive cleanup are part of this plan.

## Phone acceptance definitions

At 120 Hz the presentation interval is about 8.33 ms. Record frame-time
distributions and stalls; an average FPS alone does not establish smoothness.
CPU share uses process CPU time divided by elapsed time and documented core
count; GPU activity is reported separately with its counter definition and
clock/performance-state context. Neither metric is a literal percentage of
maximum physical power. All rendering, simulation, decoding, streaming,
animation and background work counts toward the app.

Hold brightness, resolution, ambient conditions, network and charging status
in the run record. Record thermal state/temperature where available, energy,
battery drain and throughput over five continuous foreground hours. Zero heat
generation is not an acceptance claim; avoiding measured thermal degradation
and meeting the requested workload/quality/cadence are the target. No shorter
component test may complete this gate.

## Sources and current evidence

- `Docs/JSNOW-PREPARED-GTA-BEHAVIOR-20261212.md`: current actual behavior gap.
- `Docs/JSNOW-GTA-PREPARATION.md`: current source/render/delivery boundaries.
- `Docs/HALLOW-WORLD-SAVES-20261210.md`: actual custom state support and remaining
  Telegram retry/conflict/device requirements.
- `Docs/HALLOW-GTA-RENDERER-20261211.md`: actual renderer and unchanged image gate.
- [Cfx native functions](https://docs.fivem.net/docs/scripting-manual/introduction/about-native-functions/)
  describe calls provided by the game, not a standalone GTA implementation.
- [TDLib downloadFile](https://core.telegram.org/tdlib/docs/classtd_1_1td__api_1_1download_file.html)
  provides bounded offset/limit download requests, not game execution.
- [Apple review guidelines, 2.5.2 and 4.7](https://developer.apple.com/app-store/review/guidelines/)
  distinguish general downloaded-code restrictions and permitted emulator/game
  software categories; they do not grant arbitrary native-code execution.
- [Apple Metal performance analysis](https://developer.apple.com/documentation/xcode/analyzing-the-performance-of-your-metal-app)
  guides measurement of the complete CPU/GPU/thermal pipeline.

Planning outcome: this specifies the end-to-end tool and the live behavior
work it must coordinate. It does not establish a solution for the missing
original behavior implementation or guarantee the requested performance.

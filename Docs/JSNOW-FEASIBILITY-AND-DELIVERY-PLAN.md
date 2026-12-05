# JSNOW: feasibility judgment and delivery plan

## 3 December: a learned approximation is now explicitly acceptable

The creator requests GameNGen-like JSNOW and chooses **“Accept an approximate
AI-generated version.”** This changes the fidelity contract for a separate
neural experiment: it may learn a generated game world rather than execute the
original GTA program. [The design and experiments](JSNOW-GAMENGEN-DESIGN.md)
retain HALLOW/Telegram, no paid or live external host, and the demanding phone
quality/performance/heat targets. They distinguish source research, proposals
and unverified results. Training data and a qualified mobile world model remain
required; no model or GTA gameplay was produced by this planning work. The older
exact-game recommendations below are historical to this new approximation
decision, not proof that either approach meets the final target.

## 1 December: new ideas, same HALLOW product

The creator asks for a fresh approach toward actual modern AAA gameplay at high
graphics/frame rate with sustained thermal comfort. They explicitly clarify
that "forget" means ideas: keep everything inside HALLOW with Telegram storage.
This does not authorize another app, purchases, a paid server, data deletion or
calling a processed recording gameplay. Earlier 120-FPS and low-workload goals
remain unqualified targets, not assumed capabilities.

The next delivery gate is an interactive original-game scene with controls,
audio and a save/load round trip. Work on a colour or neural video effect is
parked as a separate experiment. Existing storage, saves and successful small
titles remain useful; they do not establish modern AAA support.

The execution strategy under evaluation is a complete, matched Windows-to-Metal
core embedded behind HALLOW's existing library. Use maintained Wine/FEX/graphics
implementations for broad behavior and apply checked baking/translation work
where it actually reduces cost. This avoids making every Windows service a
new independent invention. It is a candidate integration, not a completed switch
or a claim that upstream supports the final performance target.

- [x] Recheck the PDF, current execution evidence and actual connected device.
- [x] Inspect a fresh, separate upstream source snapshot. Madeira
  `fbad430410b4075192166172447c859714726de9` is 1,330 commits beyond the recorded
  September baseline. Its allocator passes a syntax check against the installed
  iOS SDK; this is not a full build, link or execution result.
- [ ] Establish a coherent build of that snapshot's matching Wine/FEX/Metal
  components. Do not mix old native objects or PE modules with a newer ABI.
  The fresh snapshot is only a sparse source review; submodules are not built.
- [ ] Prove the executable-delivery route inside HALLOW. The reviewed runtime
  requires JIT preparation; no-helper final startup must be resolved rather than
  assumed from a developer-debugger test. No helper app has been selected.
- [ ] Qualify an actual owned title with its complete dependencies, input,
  audio, changing game frames and persistent saves on this phone.
- [ ] Compare complete frame cost before/after asset/shader preparation,
  upscaling and any frame generation. Obtain actual depth/motion inputs before
  selecting temporal reconstruction. Generated and rendered frames stay separate.
- [ ] Measure whole-app CPU, GPU, accelerators, energy and sustained thermals
  together. Disable an enhancement that costs more than its measured benefit;
  final quality/FPS acceptance still requires direct evidence on the phone.

Upstream [architecture and requirements](https://github.com/willfaust/Madeira/blob/fbad430410b4075192166172447c859714726de9/README.md)
describe a research runtime with variable title compatibility. Our inspected
snapshot is unchanged under `ThirdParty/madeira-refresh-20261201` and its intake
is `Reports/local/hallow-runtime-refresh-20261201/receipt.json`. The current Mac
has Xcode 16.1; full compatibility with the newer build chain is unestablished.
No source review or isolated successful compile proves GTA gameplay, universal
AAA compatibility, 120 FPS, low phone use or thermal comfort.

Meanwhile, a real lookup correction and fresh original-library observations are
recorded in [the startup investigation](JSNOW-OWNED-STARTUP.md). The next observed
DLL requirement is registration/lifetime of its non-NULL FLS cleanup callback;
the main game's original Bink thread boundary is unchanged. Neither observer
initialization nor higher instruction counts count as the interactive-scene gate.

## 1 December: month review and the new AI proposal

The creator now explicitly allows exploring our own AI as part of JSNOW. This
updates the earlier no-AI restriction for research; it does not authorize paid
resources, an external live game host, invented gameplay or different end
results. Preserve the approved Mac preparation / Telegram persistence / native
HALLOW architecture. A proposed model is not already trained or integrated.

The month produced a working small-title product path and a partial original
GTA runtime. It did not produce the requested GTA gameplay. There is no sound
percentage-complete estimate or verified total of unique tests; repeated runs,
instruction counts and vector comparisons must not be counted as delivered
gameplay features.

| Evidence | Actual result | Remaining distinction |
|---|---|---|
| LibreQuake, private Telegram and HALLOW | Upload/retrieval, real native phone play, controls, acknowledged save and fresh-home restore | Source-specific small title, not an arbitrary Windows game |
| Two short integrated phone observations | 119.885516 / 119.920005 presentations/s; median CPU 23.412333 / 25.215485% of one core | Not 120 newly changing pictures/s, a whole-chip percentage or six-hour qualification |
| Same presentation samples | 1,296 / 1,295 changed successive buffers over about29 seconds; nominal categorical thermal state | Unchanged pictures can be legitimate, but presentation cadence alone cannot establish simulation/render throughput or long-session heat |
| Latest actual original GTA run | 14,505,003,984 native-budget units; stops at BinkStartAsyncThread | No completed initialization or original GTA frame |
| Original Bink preparation | 30,362 described instructions, 135 explicit static stops, separate Mac/ARM64 compilation | Not original DLL initialization/execution; a static stop is not necessarily reached |
| First original arithmetic reuse experiment | Correctness proved for its integer profile; best retained path is the optimizing compiler | Generic MRU costs1.0646ns/value versus0.5751 for the constant baseline on this Mac; no speedup admitted |

The raw receipts are the two integrated phone receipts and original GTA receipt
already linked below, `middleware-bink-reached-export-v6/receipt.json` under the
GTA intake root, and
`Reports/local/jsnow-mru-20261201/original-region-v5/receipt.json`.
The approximately35-second phone scenarios and their roughly29-second measured
windows are distinct. GPU display-pass milliseconds are not total GPU activity.

### Best AI experiment to preserve this game's behavior

**Use a preparation-time AI to propose cheaper exact work; let a small verified
runtime execute the accepted result.** Train/search on the Mac once, keep the
private prepared data in Telegram, and keep inference out of the phone's frame
loop unless measurements justify it. This is a research candidate, not a proven
universal low-power engine or a claim of unprecedented novelty.

1. Obtain a representative, correctly executing original workload with its
   complete changing inputs, outputs and cost. Actual original game scenes are
   not available yet. Static instruction graphs cannot substitute for frequency,
   memory behavior or training targets. Complete the reached Bink thread,
   initialization and other actual compatibility requirements meanwhile.
2. Search over whole supported pure regions: specialization, common subexpressions,
   loop fusion, exact cached results and smaller intermediate representations.
   Use an AI only to propose/order candidates. It cannot declare its own output
   equivalent, safe or faster. An initial deterministic search is a useful control.
3. Independently establish equivalence over the admitted input domain, including
   integer width, floating-point rules, memory effects and exceptions. Unknown
   proofs reject. Where a transformation cannot be established, retain the
   original supported computation. Model confidence is not correctness evidence.
4. Emit source/version bindings, complete read dependencies and explicit
   invalidation. Check every relevant write and resource lifetime. Untracked
   aliases or unknown state disable reuse; the existing dirty-byte guard is
   insufficient for a general result cache. Save/mission/physics state remains
   authoritative and original, not inferred from a generated picture.
5. Measure the same complete workload against its optimized original baseline.
   Include policy, guards, cache lookup/misses, data movement, reconstruction,
   audio, networking and display. AI/controller work consumes the same phone
   resources as other JSNOW code. No selection based on a slower artificial
   baseline or tiny isolated operation is sufficient.
6. Integrate only an actually cheaper, correct region through the valid signed
   runtime/data route. Then qualify a real interactive title on the phone,
   counting rendered/generated/repeated frames separately and reporting CPU,
   GPU, accelerator and power measurements independently. Final acceptance is
   the joint maximum-quality/120-FPS/CPU-below10%/six-hour target.

For one reuse region, account in consistent units:
`new cost = policy + guards + lookup/movement + hit_fraction*hit_cost +
(1-hit_fraction)*exact_miss_cost`. Add every unaffected stage to compare total
frame cost. These are quantities to measure, not assigned savings. An ordinary
AI model also executes physical operations; its work cannot be excluded from
the10% target or treated as free just because the weights live in Telegram.

Neural game simulation is a genuine research direction: GameNGen reports DOOM
at over20FPS on one TPU, using recorded gameplay to train next-frame prediction.
Its paper explicitly describes an inexact simulation. This supports investigating
learned behavior, but does not establish exact GTA missions/saves/physics,
120FPS on iPhone, or the requested phone budget. Using it as a replacement would
need to establish those properties rather than assuming them from visual clips.
[Author project](https://gamengen.github.io/),
[original paper](https://arxiv.org/html/2408.14837v1).

No training, model inference, live original-game workload capture, new phone
measurement or gameplay success is claimed by this review. The concrete next
runtime work remains the actual Bink thread contract; the AI path is admitted
as an optimizer experiment, not a replacement for the unmet gameplay gate.

30 November 2026. Planning review requested by the creator. This document
preserves the target and makes the engineering forecast explicit. It does not
record a new implementation, build, game run or phone measurement.

The [invention candidates and CEMS review](JSNOW-INVENTION-CANDIDATES.md) maps
concrete proposed mechanisms to these gates. Its external cloud benchmarks are
author reports, not new local/iPhone qualification or completion evidence.

The [1 December research experiments](JSNOW-RESEARCH-EXPERIMENT-PLAN.md) add
specific adoption/rejection criteria and a completed read-only dependency audit
of 48 existing original shader inputs. No gameplay or performance gate is closed
by that audit.

## Answer now, using the work already done

**A supported-title compatibility system with Telegram delivery is a credible
direction. The complete universal performance promise is not currently a
credible delivery commitment.** On the evidence available, I do not expect the
present design to deliver every modern AAA game at maximum settings, 120 FPS,
at or below 10% phone CPU/GPU use, with five-hour low heat. That is an engineering
forecast, not a proof that no future technique could improve the result.

The month of work establishes useful storage, native-player and compatibility
components. It has not established the main performance invention: preserving
a demanding game's changing behavior and picture quality while making its
total phone cost small enough. That distinction should have governed progress
reporting and prioritization earlier. More startup fixes alone cannot establish
the performance claim.

The result remains the creator's target. If a gate below cannot be passed,
report the target as unmet and identify the exact missing capability. Do not
silently reduce quality, count repeated pictures as fresh game frames, exclude
JSNOW's work from phone usage, or add a paid/live external rendering host.

## Contract and evidence

The current approved architecture is the ten-page
[Invention Plan](../Experiments/JSNOW%20Engine%20%E2%80%94%20Invention%20Plan.pdf):
one-time Mac preparation, private Telegram storage and subsequent native JSNOW
execution inside HALLOW on the iPhone. The Mac is a preparation machine, not a
live gaming server. Storing JSNOW in Telegram does not move execution off the
phone. The signed phone runtime, live game state, asset buffers and any disk
cache consume actual phone resources.

PDF SHA-256:
`0598dd66f781f1b92eedcb5be2dc94d857c2420173752d5bd69559d53658946e`.

| Area | What the work establishes | What it does not establish |
|---|---|---|
| Telegram/native player | LibreQuake private upload, checked retrieval, actual native phone play, acknowledged cloud save and fresh-home restore. Corrected short observations: 119.886 and 119.920 presentations/s. | Arbitrary PC-game support, locked 120 FPS, AAA graphics or long-session cooling. |
| Phone cost | Those integrated observations report median process CPU of 23.412 and 25.215% of one core. Thermal state stayed nominal during short 35-second scenarios. | Whole-chip power, at most 10% CPU/GPU activity, surface temperature or five-hour stability. A one-core percentage neither proves nor disproves the whole-device target. |
| Preparation | A known source-specific title has native baked gameplay; original GTA startup translation and Windows services have advanced. | A universal complete baker for unknown Windows games, shaders, scripts and dynamically discovered code. |
| Original GTA startup | Latest completed original-entry observation stops at `bink2w64.dll!BinkStartAsyncThread`, caller `0x140dbb7a2`. | Complete initialization, any original GTA frame, interactive GTA or iPhone GTA. |
| Latest middleware work | Owned relocation/loader controls pass; actual Bink/asiloader/launc metadata and partial entry graphs prepare. | Execution or initialization of those original DLLs. Their retained static stops are not all proven reached blockers. |
| Product delivery | A signed known-title adapter and data-only Telegram package work for the small title. | Uploading any new AAA title and executing newly generated native code in the installed app with no further signing/delivery step. |

Evidence: [Telegram title report](JSNOW-PREPARED-TELEGRAM.md),
[phone player report](JSNOW-PHASE0-PLAYER.md),
[current original startup report](JSNOW-OWNED-STARTUP.md).
The LibreQuake baseline uses a 320×200 CPU software renderer and a Metal display
pass. Its approximately 120 presentations/s cannot be extrapolated to modern
AAA maximum-quality rendering.

Raw integrated receipts:

- `Reports/local/jsnow-phase0-telegram-20261109/reopen-v2/receipt.json`
- `Reports/local/jsnow-phase0-telegram-20261109/cloud-restore-v2/receipt.json`
- `Reports/local/jsnow-gta-intake-20261109/gta-vtable-object-startup-v1/receipt.json`
  (SHA-256 `fa1d441d0c5779800bac8ee7feb8e10d4302090306ed9e05615f01495addd601`).

## Why the performance forecast is cautious

1. Ahead-of-time translation removes work from play time; it does not remove
   changing simulation, collisions, animation, dynamic lighting or pixel work.
   Caches help only when the inputs that produced a result remain valid.
2. The PDF's 40 rendered plus 80 generated frames, claimed power savings and
   Neural Engine allocation are hypotheses. Apple's documented MetalFX path
   uses two rendered frames, motion vectors and depth to produce an intermediate
   frame. It still needs integration, processing, pacing and buffering. It is
   not evidence for our 40-to-120 implementation or power budget.
   [Apple's integration explanation](https://developer.apple.com/videos/play/wwdc2025/211/).
3. A governor can react to load and thermal conditions. Maintaining an absolute
   workload budget can require reducing work; preserving maximum settings and
   frame rate simultaneously is the difficult unsolved requirement. A nominal
   thermal-state value alone does not measure temperature or energy.
   [Apple's thermal-state API](https://developer.apple.com/documentation/foundation/processinfo/thermalstate-swift.property).
4. Games differ in CPU behavior, graphics features, dependencies, memory and
   content. Passing GTA would qualify that tested build, not every AAA game.

These corrections already appear in [the bakery report](JSNOW-MAC-BAKERY.md).
They are now early decision gates rather than caveats deferred until delivery.

## Ordered checklist

All unchecked items below remain open. A receipt for a component closes only
that component; it never closes its containing gameplay/performance gate.

### 1. Freeze measurable acceptance and resource accounting

- [ ] Bind one legitimate GTA build, required dependencies and complete content
  to hashes. Unchanged supplied files are not automatically authenticated
  publisher files. Preserve originals and all security/DRM boundaries.
- [ ] Record output resolution, graphics settings and reference views. Keep
  maximum-settings visual quality as the target; disclose internal resolution,
  upscaling and every quality tradeoff.
- [ ] Track simulation updates, rendered frames, generated frames, repeated
  images and actual presentations separately. Report input latency too.
  A 120-Hz presentation loop alone does not establish 120 newly rendered frames.
- [ ] Report whole-app CPU and GPU activity separately with explicit denominators
  and sampling windows. Count physics, rendering, translation, audio, storage,
  networking and reconstruction performed by JSNOW. Do not equate utilization
  with chip power or average CPU/GPU percentages together.
- [ ] Define the separate power and thermal measures. Log available temperature
  measurements, categorical thermal state, battery, ambient conditions,
  brightness and charging state. A comfort-temperature threshold remains to be
  specified before thermal acceptance; do not invent one as a measured result.
- [ ] Define and measure peak RAM, bounded local disk cache and startup/network
  conditions. Telegram holds permanent content; active data needs local memory.

### 2. Resolve signed execution and performance feasibility early

Run these investigations alongside the existing compatibility lane, before
claiming that completing startup will deliver the final product.

- [ ] Demonstrate the intended executable delivery route using owned prepared
  code. A developer-signed USB build does not establish the final install →
  upload → Play flow for newly baked native code.
- [ ] Evaluate explicit routes: known-title code in the signed HALLOW binary/app
  update, or a permitted general runtime that consumes downloaded game data/code.
  Record what either route means for automatic preparation and performance.
  Do not assume a downloaded ARM64 file or dylib is executable merely because
  it was baked. Current App Review rules include both general downloaded-code
  restrictions and provisions for PC emulator games; neither by itself proves
  our native AOT delivery route works.
  [Apple guidelines, 2.5.2 and 4.7](https://developer.apple.com/app-store/review/guidelines/).
- [ ] Check the actual phone OS, SDK and API support for each proposed graphics
  reconstruction stage. Select no undocumented Neural Engine offload.
- [ ] Build an attributable cost breakdown for actual GTA work as soon as a
  valid representative workload is available: simulation, rendering,
  reconstruction, presentation and asset transfer. Compare baseline and each
  optimization on the same content and conditions.
- [ ] If faithful captured graphics work is available before interactive GTA,
  use it only to assess that graphics cost. It cannot qualify simulation,
  compatibility or gameplay. If no representative workload is available,
  record this gate as blocked until the first scene; a simple sample cannot
  substitute for it.
- [ ] Decide whether the measurements support the joint quality/cadence/load
  budget. If they do not, identify a concrete work-removal technique and its
  observable expected effect before more performance claims. Keep the universal
  guarantee unsupported even if one scene fits the budget.

### 3. Finish the reached original-GTA compatibility requirements

- [ ] Qualify original auxiliary DLL entry/export bodies and required placement,
  resolve already implemented services correctly, and initialize the real
  dependencies. The next observed game call is BinkStartAsyncThread.
- [ ] Trace the next actual missing service or instruction; independently test
  its expected behavior, errors and rejected inputs before admission. Static
  import slots are not a list of proven runtime requirements.
- [ ] Preserve memory permissions, stale-code checks, original assets and
  explicit unsupported reporting. No fake successful returns, skipped modules,
  patched error paths or budget increases presented as gameplay progress.
- [ ] Establish completed initialization and the first real original game
  scene. A changing program counter and increasing counters are insufficient.

### 4. Connect the complete game to Telegram storage

- [ ] Complete the per-file/chunk integrity map for the current game and
  dependencies. The existing legacy catalog alone does not prove completeness.
- [ ] Connect the actual native guest filesystem to verified Telegram range
  reads, with correct handle/seek/read/error behavior and title working-set
  prefetch. The current startup harness has no live catalog provider.
- [ ] Bound RAM/disk caching and backpressure; retain retry/cancellation and
  account-change isolation. Measure cold and warm launch, never promise a
  network-independent instant start.
- [ ] Qualify original save locations, immutable versions, conflict handling,
  interrupted sync and fresh-install restore for GTA itself.

### 5. Demonstrate original interactive GTA, then the iPhone build

- [ ] Implement and validate the graphics/audio/input interfaces actually
  reached by GTA. Existing triangle/Pong/LibreQuake results do not qualify them.
- [ ] Pass the PDF's first-scene Mac preparation check before publishing a
  playable package. The Mac then stops serving any live gameplay role.
- [ ] Bind the prepared title to the route from step 2 and run it in HALLOW on
  the iPhone. Keep Play disabled for unsupported or unqualified title builds.
- [ ] Demonstrate fresh player choices, walking/driving, collisions, NPC/world
  behavior, audio, save, Exit and restore. A cinematic, captured playback or
  scripted visual reconstruction is not an interchangeable acceptance result.

### 6. Optimize the actual gameplay bottlenecks

- [ ] Profile the same demanding original scene and representative gameplay
  transitions before each change. Improve the largest measured cost first.
- [ ] Extend valid AOT coverage and shader/pipeline preparation; handle
  dynamically discovered code/shaders explicitly. No promise that static
  discovery can precompile every future path.
- [ ] Reuse data only with exact dependency/version invalidation. Dynamic
  objects, lights, weather and player choices must retain original behavior.
- [ ] Reduce duplicate copies and storage stalls while measuring memory peaks.
- [ ] Evaluate upscaling/interpolation with honest rendered/generated cadence,
  artifacts, latency and total phone cost. The PDF's two-generated-frame path
  needs its own implementation; one intermediate frame is a separate experiment.
- [ ] Require measured net benefit at the required quality. Do not multiply
  independent speculative savings together to claim a final speedup.

### 7. Qualify the complete session and automate the product flow

- [ ] Meet the agreed 120-FPS cadence/quality and CPU/GPU targets together in
  actual phone gameplay; retain raw frame times and percentile/tail misses
  against the actual display clock. A rounded mean is insufficient.
- [ ] Run at least five uninterrupted hours of the qualified gameplay build
  with real scene/action variation. Report late-session FPS, throttling,
  thermal/battery behavior, storage growth and network interruptions. Nominal
  state for 35 seconds is insufficient. This gate takes actual wall-clock time.
- [ ] Complete automatic upload/preparation, resume, immutable package
  publication, supported-title readiness and save recovery in the unified app.
  Upload completion alone must never label an unsupported game playable.
- [ ] Reproduce install/open → Telegram connection → upload/preparation → Play
  → Exit → later restore without a live Mac, helper app or manual JIT setup.
- [ ] Qualify each additional game/version independently, including Wukong's
  actual feature requirements. Keep a support matrix; do not infer universal
  compatibility from GTA or copy one title's performance results to another.

## Work organization and reporting

Compatibility, data delivery and signed-code/performance feasibility can advance
as separate workstreams. On this Mac they share one heavy build lane and one
device operator, with process checks before builds. Do not overload the machine
to make the activity count look larger.

Each engineering update must state: the original-game behavior/capability newly
enabled, the evidence for it, the next observed boundary and the still-unmet
delivery gates. Reuse verified unchanged preparation instead of replaying the
same startup merely to show the same stop. Keep negative/failed observations.

There is no defensible percentage-complete or hours-to-AAA estimate from the
current startup instruction count. The remaining work is substantial engine,
graphics, delivery and performance engineering. This checklist is an experiment
and delivery program, not a guarantee that every target can be met.

This review changes documentation only. It does not enable GTA Play, deploy a
new phone build, complete any of the five gameplay delivery areas, or replace
the creator's goal with a smaller product.

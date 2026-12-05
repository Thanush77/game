# JSNOW research plan: construct the game as the user plays

8 November 2026, Asia/Calcutta. Research and planning only. No engine code,
gameplay test, phone deployment, account operation or paid resource in this work.
This is the research specification for the [A–Z work order](JSNOW-A-TO-Z.md),
incorporating the creator's clarification that JSNOW rebuilds the interactive
experience instead of launching the original GTA PC execution pipeline.

## Recommendation

Current creator allowance: JSNOW may use the iPhone's physical CPU/GPU within
a10%target, superseding the earlier zero-hardware gate. The engine should prepare
supported code/assets during upload and calculate live changes itself. Read
[the current product decision](HALLOW-PRODUCT-FLOW.md) and
[the native component work](JSNOW-SHARED-WORLD.md). The research below retains
its original scope and does not itself qualify an implementation or performance.
Historical zero-work conditions later in this report are superseded, not solved.

Build one original runtime around three representations: **the actual game
rules, reusable surface data, and the current world state**. During upload,
produce a separate prepared package from supported original content. At play
time, advance the rules and construct the current view using valid prepared
results plus freshly calculated changes. Keep original files unchanged.

The invention hypothesis is an automatic preparation/compiler stage that chooses
this split safely and cheaply for a supported title. It has not been built or
shown to meet the performance target. Surface reuse, image-based views, program
specialization and incremental computation have prior research; the combination
and our implementation are a proposal, not a verified first-ever discovery.

The full target remains install/connect/upload/Play/save; faithful GTA first,
eventually other modern AAA games; requested maximum settings, 120 live frames/s,
at most 10% phone CPU/GPU and comfortable play beyond five hours. No external
gaming machine, paid host, bot, Serverless, neural rendering or protection bypass.
Telegram holds permanent data. Under the currently allowed local experiment,
the physical phone CPU executes JSNOW; display/composition can also use phone
hardware. This research does not establish hardware-free computation.

## What the primary sources establish

These sources support individual techniques, not the complete requested result.
Their reported platforms, pictures, costs and limitations cannot be transferred
to GTA on our iPhone without new evidence.

| Research finding | How it helps this idea | Boundary that matters |
| --- | --- | --- |
| A different engine can use original game content: [OpenMW's own FAQ](https://openmw.org/faq/) describes replacing Morrowind's program | Supports the content-plus-new-runtime architecture | It is a title-specific engine, not an automatic GTA converter or hardware-free system; FAQ was available through indexed primary-source text, direct fetch returned403 |
| [CodeWalker's README](https://github.com/dexyfex/CodeWalker/blob/master/README.md) distinguishes GTA model, texture, fragment/physics and map-placement formats | Gives a concrete starting content inventory for a GTA profile | Viewing a map does not implement GTA missions, native functions or complete physics; no project code is imported here |
| [LLVM's optimization reference](https://www.llvm.org/docs/Passes.html) documents constant propagation and dependency analyses | Fold work only after proving its inputs constant | An optimizer needs correct program semantics first; arbitrary game behavior is not extracted by texture inspection |
| [Remill's project documentation](https://github.com/lifting-bits/remill) describes translating machine instructions to LLVM representation | A possible reference for understanding otherwise unavailable native behavior | Instruction semantics are separate from operating-system services, game rules and rendering; not an adopted dependency |
| [Acar et al., self-adjusting computation](https://www.cs.cmu.edu/~guyb/papers/ABBHT09.pdf) records dependencies and propagates changes | Recompute affected work and preserve unaffected results | Changes can affect much of a computation; tracking and reuse can cost more than recomputation |
| [Decoupled Sampling](https://people.csail.mit.edu/jrk/decoupledsampling/) separates visibility samples from shading samples | Reduces repeated shading while retaining a live visibility calculation | It does not remove visibility work; adaptive quality/performance settings are not automatically exact equivalence |
| [Adaptive Texture Space Shading](https://fileadmin.cs.lth.se/graphics/research/papers/2014/atss/) evaluates reusable shading in object-space textures | Strong lead for retaining surface work across changing views | Its reported GPU/stochastic-rendering results do not predict CPU-only phone performance or GTA fidelity |
| [Layered Depth Images](https://www.microsoft.com/en-us/research/publication/layered-depth-images/) stores more than the frontmost surface | Candidate for reconstructing prepared local views through small viewpoint changes | Layers cover represented surfaces, not arbitrary unseen geometry, deformation or every lighting condition |
| [Light Field Rendering](https://lightfield.stanford.edu/papers/light/) constructs views from sampled light information | Confirms that a view can be reconstructed from a different representation | The foundational model assumes a static scene with fixed illumination; sampling/storage and dynamic state remain issues |
| [Epic's Lumen details](https://dev.epicgames.com/documentation/en-us/unreal-engine/lumen-technical-details-in-unreal-engine) documents surface cards and their limitations | Concrete evidence for object-space caching and the need for missing-coverage handling | Dynamic deformation, view-dependent materials and fast camera changes cause difficulties; its “software” tracing still requires graphics hardware |
| [TDLib downloadFile](https://core.telegram.org/tdlib/docs/classtd_1_1td__api_1_1download_file.html), [deleteFile](https://core.telegram.org/tdlib/docs/classtd_1_1td__api_1_1delete_file.html) and [Telegram file APIs](https://core.telegram.org/api/files) provide ranged retrieval and local-cache management | Store large content remotely while fetching a bounded working set | Network latency, cache files, account rate limits and request scheduling remain real; storage is not live RAM or execution |
| [Apple ProMotion guidance](https://developer.apple.com/documentation/quartzcore/optimizing-iphone-and-ipad-apps-to-support-promotion-displays) and [game power/performance guidance](https://developer.apple.com/videos/play/meet-with-apple/242/) distinguish pacing, system conditions and energy | Define the final phone performance/thermal qualification | Requested refresh rate is a hint; CPU utilization alone does not measure energy or temperature |

A recent alternative was also checked: [MirrorBall, September2026 preprint](https://arxiv.org/html/2609.16423v1),
uses conservative lifting at every possible instruction offset. Its prototype
targets Linux ELF, excludes self-modifying code, multithreading and C++ unwinding,
and reports substantial code/runtime expansion. This is an interesting coverage
reference, not a drop-in Windows/GTA/iOS solution or a speed improvement to adopt.

## Chosen design and alternatives

**Choose:** a title-specific rule adapter plus prepared surface information and
live dependency-driven updates. The main graphics experiment is reuse in object
space, where camera movement need not invalidate all material information.
Keep a correct calculation path for every unsupported reuse case. That path
uses the same local runtime and must also meet the final workload budget.

**Conditional research branch:** layered depth/view packets. Try them only for
regions and view changes with explicit coverage and image-error checks. Missing
surfaces return to source geometry; view-dependent lighting remains live. An
approximate reconstruction stays a separately labelled experiment. It cannot
silently satisfy the creator's requested faithful maximum-settings result.

**Do not select:** a table containing every possible playthrough; an asset-only
GTA viewer labelled as gameplay; reuse of final colors under changed lighting;
unverified automatic native-code downloads; or a hidden remote game host.
The destination stays the same when a proposed optimization is rejected.

## Proposed data and execution contracts

The following are design contracts, not implemented formats.

| Representation | Required contents |
| --- | --- |
| Title profile | Original build/hash set, format versions, required behavior/native services, shader features, timing/precision, supported settings and save schema |
| Prepared region | Source-bound models and surface coordinates, texture/material data, collision/navigation references, scene dependencies, lossless derivation provenance and bounded page index |
| Rule program | Typed state reads/writes, actual actions/timers/RNG consumption, control flow, side effects and supported native-function semantics |
| Reusable result | Producing program/version, exact input/resource versions, dependency closure, output format and invalidation conditions |
| World checkpoint | Stable entities, transforms, velocity, damage, inventories, mission flags, timers, RNG and pending durable effects; exact fields come from the title profile |
| Frame record | World/presentation time, camera/settings/resource versions, constructed output ownership, submitted/completed presentation identity and any missing-feature report |

During upload, stream inspection and hashing into the preparation job; prioritize
the startup dependency set, deduplicate immutable results and publish prepared
objects separately. Commit a complete root manifest only after its referenced
objects are verified. A provisional index is not a playable commit.

Preparation can interpret supported scripts or translate understood program
operations. It must not infer mission logic from the appearance of assets.
Required native behaviors need equivalent implementations or correctly handled
original semantics. Changed/undiscovered code and unresolved native calls remain
visible compatibility requirements even under a new engine architecture.

The surface program stores view-independent facts and proven constant shader
subexpressions. If lighting or view direction affects the output, retain those
as live inputs. Derivatives, texture filtering, color spaces, alpha, depth order,
shadows and animated geometry are part of correctness. Final-color reuse needs
the complete matching dependency set; material ID alone cannot authorize it.

At each input/world step: apply original rules, process due events, commit state
and effects, propagate dependencies, gather visible prepared data, calculate
missing/changed work, and construct the present view/audio. Preserve the title's
actual simulation timing. A120Hz presentation target does not require inventing
a new physics tick rate or duplicating old buffers to inflate a frame counter.

Telegram stores originals, prepared objects and confirmed save versions. The
signed runtime, active working data, output buffers and necessary credentials/
catalog state reside locally. TDLib can use temporary disk files. Retain only
what is necessary and account for it honestly; remote caches cannot substitute
for every active local read. Preserve unconfirmed uploads/saves before eviction.

## Blocker register and proposed resolutions

This covers the currently identified blockers and foreseeable failure classes.
It cannot enumerate every future bug. Each new unknown joins this register with
its triggering input, source version, responsible stage and a concrete check.

| ID / priority | Problem | Proposed resolution | Evidence needed before closing |
| --- | --- | --- | --- |
| B1 / first | No verified complete binding to the actual Telegram GTA upload | Obtain the existing catalog/build manifest through HALLOW/TDLib; match content hashes and required files, using bounded reads | Exact identity and accessible dependencies, not the old cached executable's size |
| B2 / first | Assets do not contain an automatically usable full replacement engine | Build the versioned GTA profile; distinguish script rules, native engine functions, model/material data and missing behavior | One supported original interaction with accounted state/effects; then extend every required rule, not invented GTA-like behavior |
| B3 / first | No complete behavior oracle for the reconstructed title | Bind authoritative original semantics/specifications or an available approved reference run and its inputs/state; retain independent instruction/API checks for translated parts | A video or a plausible picture alone cannot prove physics/mission equivalence; full-title fidelity stays open without an adequate reference |
| B4 / high | New native-code preparation conflicts with ordinary iOS code delivery | Ship signed generic engine kernels; use an explicitly supported interpreted representation for fetched programs, or separately established signed delivery for native output | Actual supported-device execution and distribution assessment; renaming program code “data” is insufficient |
| B5 / high | Unknown/indirect/self-changing behavior escapes preparation | Preserve checked code/version boundaries; expand only understood semantics; record unsupported source addresses/operations | No silently skipped branch or stale translation; no unsupported protection bypass |
| B6 / high | Camera motion makes whole-frame caches miss | Prefer surface/material-space reusable work; do visibility/projection at the actual camera; optional view packets require coverage checks | Unseen camera paths and rapid turns with correct newly exposed surfaces |
| B7 / high | Lighting, reflections, transparency and deformation invalidate cached colors | Keep view/light/time/geometry-dependent terms live; track shadow casters and blend order; refine or reject incomplete coverage | Moving light/occluder, wet reflective car, glass, animation and particles under the same settings |
| B8 / high | Live actions, physics and NPCs still need calculation | Use original rule semantics, immutable collision acceleration data, active collision sets and due-event scheduling; sleep/defer only when equivalent to the original behavior | Collision/contact/event comparison and off-screen consequences; no freezing unseen NPCs just to meet CPU numbers |
| B9 / high | Dependency bookkeeping costs more than it saves | Use coarse pure work units, explicit resource versions, bounded cache lookup and sound invalidation; retain a direct path | Paired whole-workload measurements including key creation, tracking, misses and eviction; correct output on both paths |
| B10 / high | Misses or stream delays cause stutter | Prefetch a startup set and predicted neighbouring regions; prioritize required ranges; keep network off the per-frame critical path where data are resident | Cold turn/fast travel/reconnect traces with measured demand, residency and waiting; no assumed bandwidth or guaranteed zero network stalls |
| B11 / high | Existing upload/index structures cannot scale indefinitely | Introduce paged manifests and bounded page validation/recovery rather than merely raising array limits | Current2,048entry guards, root sizes and cross-page integrity tested before any old-format migration |
| B12 / high | Prepared views/textures explode in size or take longer than upload | Prepare reusable surfaces and startup dependencies first, use lossless deduplication and content/version-bound reuse, measure useful work per byte | Prepared expansion, required/optional preparation time and actual critical-path completion; no promise that every new title is ready at its final upload byte |
| B13 / high | Local memory/cache eviction breaks correctness or loses progress | Separate immutable pages, active state and pending saves; pin in-use pages, evict confirmed immutable data first, bound TDLib and engine caches together | Peak app/TDLib/disk/RAM totals, interruption recovery and no loss of unconfirmed data |
| B14 / high | CPU-only work misses120FPS or10% accounting | Vectorize/batch proven hot kernels, remove copies, reuse exact work and reduce housekeeping; retain fidelity/settings while evaluating changes | Actual target-device CPU-time denominator, GPU/display accounting and complete live frame deadlines; admission stalls/input drops are not a passing result |
| B15 / high | Long sessions heat despite short low-utilization results | Include display, network, memory traffic, preparation/background jobs and audio in energy accounting; optimize the largest measured contributor | More than five hours of real supported play, settings/pacing/battery/thermal state and reported comfort; unknown temperature remains unknown |
| B16 / medium | Save state is incomplete or tied to old program data | Version snapshots against title/program/asset schemas; journal durable changes; upload immutable versions and commit confirmed roots; preserve conflicts | Save/load at arbitrary actions, crash/reinstall recovery and later continuation with correct pending effects |
| B17 / medium | Audio/video/animation can diverge although geometry looks right | Implement title-specific decode/mix, animation sampling and timeline ownership within JSNOW | A/V sync, original animation/action events and resumable state; unsupported codecs/native services stay explicit |
| B18 / medium | Patches, new titles and devices invalidate qualification | Bind profiles/results to exact builds, settings and device/runtime versions; incrementally re-prepare changed dependencies | No transfer of one title's success to every AAA game; new features add explicit requirements |
| B19 / high | Five hours of play exceeds the available battery/energy budget | Include display/radio/audio and actual battery energy in the session budget; reduce measured wasted work while preserving the target | Establish usable energy and average power; required average power is at most usable watt-hours divided by five hours. Record charging separately, including its heat; do not assume a battery lasts five hours. |
| B20 / high | Downloaded content can exceed bounds or escape a trusted module | Validate/limit archive expansion, typed programs, shader resources and every guest access; use an actual checked runtime for fetched programs | Parser/program limits, rejected malformed content and explicit memory/operation faults; existing trusted Swift closures are not a sandbox for game uploads |

Physics activity and determinism techniques are documented by the
[Jolt author project's architecture notes](https://github.com/jrouwe/JoltPhysics/blob/master/Docs/Architecture.md).
They are references for scheduling discipline, not evidence that Jolt behavior
equals GTA physics. No physics dependency is adopted by this plan.

For B4, current [Apple review guidelines2.5.2 and4.7](https://developer.apple.com/app-store/review/guidelines/)
distinguish self-contained executable requirements and permitted categories of
downloaded software, including PC emulators. They do not grant arbitrary native
code execution or guarantee approval for this design. Development signing and
the eventual consumer flow must both be established without manual customer JIT.

## Feasibility calculations before implementation

120FPS allows **8.333333ms per presentation interval**. This is a required
deadline, not a newly measured speed. All CPU, streaming coordination, audio,
construction and presentation costs count; overlapping work must be measured
as a real critical path rather than summing unrelated benchmark minima.
If CPU percent is normalized across n logical cores,10%at120FPS permits an
average of `0.1*n/120` CPU-seconds per frame across the **whole app**, not just
its renderer. Record the actual n, raw core-seconds and critical-thread time.
This accounting identity is not a power model or a measured phone allowance.

For one reusable work unit, an illustrative cost model is:

`C_new = C_tracking + C_lookup + h*C_hit + (1-h)*C_fresh`

Here h is the real hit fraction for that workload, including cold/miss behavior.
Reuse helps only if C_new is lower than the direct cost. No universal hit rate
is assumed. A perfect removal of90% of a workload gives at most10× speedup for
that workload, not90% work magically executing outside hardware. This is an
Amdahl-style illustrative bound, not a comparison to an RTX5090.

For our current explicit RGBA8888 plus Float-depth representation, writing each
buffer once at1920×1080×120 is **1,990,656,000bytes/s**, before texture reads,
overdraw, copies or display. This is accounting for that representation, not a
universal lower bound or measured DRAM/energy use. A new representation must
actually reduce traffic or eliminate work; storing it on Telegram does neither
for the active frame by itself.

A thousand1920×1080 color-plus-depth views occupy **16,588,800,000bytes** before
compression, extra layers or dynamic variants. These are illustrative dimensions,
not estimates of a GTA package. Factor reusable objects/materials instead of
enumerating every world state or camera. Do not hide expansion by assuming an
unmeasured compression ratio.

Concurrent upload/preparation has a readiness bound of at least
`max(upload completion, required preparation completion)`, with dependency waits
and startup retrieval additionally accounted. The aim is preparation ending by
upload completion. It is not established for arbitrary100GB titles. Cold first
use, interrupted preparation and reinstallation need separate reported timings.

## One experiment sequence after this research phase

All steps are currently **pending**. The existing numerical scene is a component
reference, not a replacement for the GTA data and behavior below. These gates
refine the A–Z checklist; they are not a second independent product mission.

| Gate / A–Z mapping | Exact next deliverable | Completion / decision |
| --- | --- | --- |
| R1 / C–F | GTA source/profile dossier: actual uploaded build, accessible region/model/texture/fragment/map/rule dependencies, required native behaviors, shader features and an adequate original-behavior reference | Every required element is identified as available/supported/missing. If a rule is missing, solve that rule's semantics before calling the output GTA gameplay. File access alone does not pass behavior fidelity. |
| R2 / E–H,L | Derive the first rule-and-state slice for one real GTA activity: vehicle control, a collision, affected actor/object state and a later saved continuation | Supported original state/effects/timing are accounted; no prerecorded action or generic replacement. This is a narrow requirement for the final engine, not full-game completion. |
| R3 / G–K,M–O | Prepare the same region's surfaces and compare direct evaluation, exact surface reuse, and a separately labelled layered-view candidate | Separate correctness from performance; use fresh views chosen after preparation. Exact reuse must match its direct evaluator byte-for-byte under the same precision model. Approximate view errors remain reported and cannot pass exact reuse. |
| R4 / I–K,S | Bind the successful representation to paged Telegram objects, upload-time jobs, bounded retrieval, versioned saves and interruption recovery | Both engine and TDLib working sets measured; no source loss, remote-commit ambiguity or unlimited manifest growth. Run normal-rate requests with documented waits, no paid limit bypass. |
| R5 / L–R,T–U | Combine rules, actual assets, graphics, animation and audio for a live GTA episode; extend to all required game systems | A continuously controlled, persistent world with source-bound behavior; first rendered title frame, interactive episode and complete-game compatibility are recorded separately. |
| R6 / V–X | Integrate that supported title/runtime into actual HALLOW and request USB when needed for deployment/display/input/resource evidence | Supported code delivery; actual presentation, fresh input, settings and CPU/GPU accounting. A requested120Hz link or build success is not gameplay qualification. |
| R7 / Y–Z | Extend to full-game coverage and long-session qualification, then more title profiles | Creator sees supported full gameplay; more than five hours retains the requested performance/comfort; install/connect/upload/Play/save/reinstall flow works. Every unqualified target remains open. |

R1 and R2 are critical: a visually plausible asset viewer must not consume months
while the game rules remain missing. R3 is the central representation experiment;
it must expose both successful reuse and the expensive cases, not benchmark a
stationary warmed-up picture alone. No USB is needed for this planning phase.

For R3 use the same assets, settings, camera times and world states on each path.
Include stationary view; ordinary driving/turning; a rapid180°camera change;
occluder reveal; deforming actor; moving shadow; reflective/wet material; and
an uncached region transition. Inputs/views are chosen after package preparation
to prevent encoding just the answer trace. Report unimplemented cases explicitly.

R4 must checkpoint/journal progress during play as well as at normal Exit.
Background suspension or termination may prevent a final-session upload. Retain
the latest unconfirmed local save until a remote version is verified; save roots
carry parent/version identities so reconnects and another device cannot silently
overwrite a newer branch. A complete checkpoint must also restore pending effects.

As a proposed research continuation screen, require at least2×lower p95 **total
construction time** across the representative suite at unchanged exact output,
including bookkeeping and miss work, before a large investment in the cache
design. This is a predeclared experiment criterion, not evidence for120FPS,
phone10%, RTX parity or full GTA. Report individual workloads and worst cases so
an aggregate cannot conceal a failed view. Change the mechanism if it fails;
record any revised criterion before another run rather than relabelling a miss.

Final phone acceptance uses the actual requested settings and documented output
resolution, not automatically the first1920×1080engineering viewport. Record
app construction time, submitted/completed display times, missed slots,
input latency, simulation progress and full app CPU/GPU/energy/memory. Static
frames can legitimately have equal pixels, but repeated presentation of stale
world state cannot manufacture a120FPS gameplay result. Record CPU time in
core-seconds and normalized percent, device core count, sampling and peaks;
GPU unavailable counters remain unknown, not zero. Thermal state is not degrees.

The five-hour run includes real changing gameplay and network/region/save work,
with brightness, ambient conditions, charging, radio, battery and device/OS
recorded. Retain bounded timing rings plus totals/histograms and all exceptions;
avoid expensive full-frame hashing on every frame. Respect thermal protection.
Any reduced fidelity/frame rate is recorded as a failed final target, even when
used to keep a development session responsive. [Apple's device-condition guide](https://help.apple.com/xcode/mac/current/en.lproj/dev308429d42.html)
and [ProMotion guidance](https://developer.apple.com/documentation/quartzcore/optimizing-iphone-and-ipad-apps-to-support-promotion-displays)
explain why system conditions and long-run pacing matter.

## Focused invention question: eliminate redundant work in three workloads

This section answers the creator's latest request specifically. All algorithms
could belong to JSNOW without a third-party game engine or execution host.
Ownership does not create a separate physical processor. The following designs
still use a physical CPU for preparation, validation, fresh results and reads.
They are proposed mechanisms, not new implementation/performance results.

### World changes: conditions that permit work to be skipped

**Collision:** prepare immutable spatial structures and retain a conservative
separation condition for a candidate pair. For a positive gap g along a valid
separating axis, assume a proved bound V on closing speed and A on additional
closing acceleration. Include changes in rotated extents in these bounds.
The bodies remain separated while:

`V*t + (A*t*t)/2 < g`

For A>0, the positive boundary can be written as
`t_limit = 2*g / (V + sqrt(V*V + 2*A*g))`.
For A=0,V>0 use g/V; for A=V=0 the condition lasts only until a dependency
changes. Contact or g<=0 requires normal handling immediately. A teleport,
force/velocity/shape change, new body or changed motion bound invalidates the
condition; an unknown bound authorizes no skipped work. A robust implementation
would round conservatively and verify the separating geometry, coordinate/time
model, broadphase candidate discovery and expiry before claiming correctness.
This equation is a derivation under stated assumptions, not a GTA collision proof.

The potential saving is avoiding repeated pair work until expiry or invalidation.
It does not solve an actual impact: changed contacts still need correct response,
damage and gameplay effects. Queue maintenance, input observation and validity
checks also cost CPU time. The original title's integration/contact behavior
must remain the reference. [Kinetic Collision Detection, author paper](https://graphics.stanford.edu/~feng/projects/kincoll_icra_01.pdf)
is prior work on motion-dependent separation conditions, not a zero-work engine.

**Skeletons:** prepare immutable clip data and share an evaluated local pose only
when skeleton, exact sample time, blend weights, retargeting, procedural/IK
inputs, constraints and relevant versions match. Recompute affected bone
descendants after a dependency changes. A shared local pose does not imply
equal world-space bones: each character's root placement still participates.
Cloth, contacts and per-character notifies/effects cannot disappear into a pose
cache. [Epic's animation-sharing documentation](https://dev.epicgames.com/documentation/unreal-engine/animation-sharing-plugin-in-unreal-engine)
demonstrates shared pose evaluation; it does not guarantee arbitrary GTA poses
match or remove skinning/transform/output work.

**NPC decision states:** compile understood rule reads, timers and event effects
into dependency subscriptions. Reevaluate when an observed value, perception
condition or timer changes; preserve the original state transition, RNG and
effect order. Identical held controls are not identical world inputs. A polling
rule cannot become an event-driven rule until its relevant changes can be
detected soundly. Off-screen NPCs may still affect missions and the world.
Unknown native behavior remains unsupported, not an excuse to leave NPCs idle.

Lowering update rates or omitting unseen characters is a quality/behavior
change unless the source semantics permit it. [Epic's animation budget allocator](https://dev.epicgames.com/documentation/unreal-engine/animation-budget-allocator-in-unreal-engine)
uses such tradeoffs; that is useful comparison evidence, not our exact-fidelity
solution. No Unreal dependency/plugin is selected.

### Lighting and pixels: reuse transport only while its assumptions hold

For fixed geometry/materials and a specified linear lighting model, consider
`s = T*l`: a prepared transport operator T applied to current lighting l.
Preparing T can move repeated bounce/visibility work into preparation. Its
application still performs live arithmetic. Finite low-frequency bases are
approximations for lighting outside that basis; a mathematically equivalent
formula can also change floating-point rounding if evaluation is reassociated.
[Precomputed Radiance Transfer, original research](https://www.microsoft.com/en-us/research/publication/precomputed-radiance-transfer-real-time-rendering-dynamic-low-frequency-lighting-environments/)
supports this direction within its stated lighting/geometry scope, not arbitrary
dynamic GTA reflections, deformation or a universal maximum-quality shortcut.

Our proposed split is: preserve exact supported shader semantics, cache proven
constant material work, and calculate remaining view/light/visibility terms
against current state. A moved door, vehicle or light can invalidate transport;
altered geometry can affect remote shadows and reflections. Keep a static
acceleration structure for unchanged geometry and update changed structures,
but trace/evaluate genuinely new queries when no sound cached answer exists.
An expired result is a miss, not a visually plausible answer to display anyway.
Hardware-free ray traversal or fresh pixel evaluation is not supplied here.

### Textures and geometry: avoid duplicate transfers, retain real residency

Use one immutable page identity for each source/version/format and share checked
views while a page is resident. Retain explicit leases until every reader and
display operation completes. Avoid unpacking/repacking the same unchanged data
per frame; decode required pages once, prioritize future demand and evict only
unreferenced, recoverable content. Count hidden copy-on-write, bridge conversions,
decompression and framebuffer ownership changes as real traffic.

Memory mapping may reduce application copies for suitable local files, but it
still uses virtual memory, page faults and physical memory access. Apple's
[data reading options](https://developer.apple.com/documentation/foundation/nsdata/readingoptions)
describe mapping as a hint, not a zero-copy or zero-hardware guarantee. It does
not map Telegram into local RAM. Remote retrieval still requires networking and
local buffering; TDLib cache ownership and its request leases stay intact.

The saving to seek is fewer redundant copies and fewer cache misses. Even an
ideal hit still reads physical memory; an uncached new asset must be fetched
and decoded. “No continuous swapping” is an optimization aim, not a statement
that memory channels perform no activity.

### Decision and evidence required

One common experimental mechanism can connect these proposals: each prepared
result has explicit dependencies and a conservative validity condition. Reuse
only while that condition holds; calculate and replace only affected results
on a miss. The compiler must actually derive those conditions from supported
rules/programs; this section does not assume that a general GTA analyzer exists.
This refines R2/R3 of the existing plan and creates no second gameplay route.

Future checks must cover unexpected input invalidation, expiry near contact,
shared versus per-character poses/effects, dynamic lighting/occlusion, residency
and lifetime transitions, and total dependency/queue/miss cost. Preservation
comes first; any proposed speed improvement must include the remaining work.
No runtime check, simulation, renderer build or phone measurement ran in this
focused research update. No zero-hardware,10%,120FPS or GTA result is qualified.

The creator's current **zero-hardware readiness condition remains unmet**.
These proposals identify work that can sometimes be eliminated; they do not
identify a mechanism for processing fresh input without physical execution.
Do not label JSNOW ready, request phone gameplay or silently substitute the
older10%target on the strength of this document.

## Internet-as-executor investigation — 8 November 2026

The creator proposes JSNOW as an independent environment, with prepared results
and state in Telegram and the internet supplying execution. This investigation
separates network transport, computations inside network devices, and remote
storage. It selects no new execution location or runtime implementation.

- **Ordinary transport:** the Internet Protocol delivers datagrams between
  hosts. Its delivery interface does not install or execute a JSNOW program.
  This is a scope statement about IP, not a claim that network equipment does
  no physical computation. See [RFC791, sections1.2/2.3](https://www.rfc-editor.org/info/rfc791/).
- **Programmable network execution:** P4 describes packet processing, including
  match/action tables and operations on metadata, on a specific target. Its
  compiler maps the program to that target's resources. This is a real way to
  place supported computations inside network equipment; it still uses physical
  hardware and does not supply a universal PC-game engine. See the primary
  [P4 language specification, sections3/4](https://p4.org/wp-content/uploads/sites/53/p4-spec/docs/P4-16-v-1.2.3.html).
- **Deployment is required:** a P4Runtime controller can install a compatible
  forwarding configuration and manage the device's exposed entities. The
  specification describes protected controller/device communication and client
  roles. Ordinary internet access is not a configuration grant. No controllable
  P4 target or installed JSNOW network program was identified in the project
  evidence reviewed. See [P4Runtime, sections3/5/14](https://p4lang.github.io/p4runtime/spec/v1.4.1/P4Runtime-Spec.html).
- **Telegram storage:** file upload/range retrieval supplies data, not a process
  running the retrieved instructions. A prepared-result library needs an
  executor for key construction, lookup, state changes and new outcomes not
  covered by valid entries. See [Telegram file APIs](https://core.telegram.org/api/files).
- **Existing remote proof:** [the archived Telegram report](JSNOW-TELEGRAM-EXECUTION.md)
  records finite Boolean operations during preview processing and sequential
  state reconstructed by replay. It does not establish incremental game memory,
  general execution or an interactive game. Sparse control-to-result samples
  were575–2,082ms; they are not isolated execution time or a throughput/FPS
  measurement. This used Telegram's physical processing. The creator-rejected
  preview route remains historical; no retry is selected here.

**Result:** no hardware-free internet executor or usable JSNOW execution target
was established. A future concrete proposal must identify its accessible
executor, program-loading interface, state/update mechanism and returned output
before a runtime experiment can validate it. Frame cadence and input latency
need separate evidence; fast transport alone proves neither. This investigation
does not authorize an external host or substitute phone execution. No code,
game/account data, runtime test, deployment or performance qualification changed.

## Existing implementation boundaries and next coding order

- `HallowGamePreparation.swift` reads at most64KiB from the checksum pass; it
  detects headers, not a GTA rule program. Its readiness never manufactures Play.
- `HallowNativeUpload.swift`, `HallowSavedCatalog.swift` and preparation records
  contain2,048entry guards; the catalog root is at most2MiB and preparation
  records8MiB. Plan a versioned paged schema before expanding prepared pieces.
- `TelegramRangeReader.swift` caps each read at8MiB and serializes its reader
  because changing TDLib offsets can cancel another request. Preserve leases,
  range availability checks and cancellation. Request limits are not a bound
  on whole-app disk/RAM or service latency.
- `jsnow/World` supplies trusted callback coordination, not an uploaded-code
  sandbox or extracted GTA logic. Its sampled CPU admission cannot ensure
  simultaneous120FPS and10% by itself. Backlogged controls are a latency problem.
- `jsnow/Numerical` supports owned JSON/box geometry and a limited opaque
  material model. Its existing10–23%one-run Mac median improvement supports a
  small exact-reuse mechanism only. No GTA ingestion, real-title renderer,
  phone-load or long-session result follows.
- The archived original executable's445imports and startup lookup boundary are
  retained as requirement evidence. No additional standalone locale API work
  is selected before the title/representation contract is established.

Start implementation with the R1 dossier/schema and first original behavior
slice, then R3's surface representation. Do not migrate accounts, delete caches,
alter originals, publish a prepared game or enable Play as part of this plan.
No helper app or manual JIT step enters the intended customer workflow.

The research supports a coherent experiment for **less repeated computation**.
It does not yet establish faithful automatic GTA reconstruction, all-title
compatibility, maximum graphics at120FPS/10% phone use, or five-hour cooling.
Those are explicit questions this sequence is designed to answer and improve,
not results supplied by the plan itself.

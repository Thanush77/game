# JSNOW numerical runtime and CPU renderer

8 November 2026 (IST). This work follows the creator-supplied seven-page
`IndependentWindowsApp/JS_Snow_Coding_Agent_Instructions_and_Test_Plan.pdf`,
SHA-256 `4169217308e345ea5c937e4f3652846aaea7457569b492b6e5981569b00afb00`.
The PDF explicitly selects local CPU software execution as the no-external-host
starting experiment. Telegram is optional storage/transport. Hardware still
executes the software. AAA fidelity, maximum settings, 120 FPS, the earlier 10%
phone-load target and long-session thermal comfort remain acceptance targets.

This is an original numerical/graphics scene, not GTA, original PC game execution
or extracted commercial-game behavior. Nothing is installed or run on iPhone.
The existing HALLOW account, upload, title readiness and Play paths are unchanged.

## Repository inspected before implementation

- `jsnow/CPU`, `Compiler`, `Windows`: existing prepared x64/Windows compatibility
  experiments. Their historical evidence does not qualify this new runtime.
- `jsnow/Graphics`: existing native Metal/DirectX translation experiments.
- `jsnow/World`: typed shared state, dependency ordering, CPU admission and native
  input worker. Its latest unsigned unified HALLOW build and 20+16 focused checks
  passed before this work; no AAA or phone load qualification follows.
- `CloudGaming/gameStream`: existing HALLOW integration/storage/input components;
  no external host or legacy stream is selected by this experiment.
- `jsnow/Numerical`: new native Swift implementation below. Swift preserves the
  existing Swift/SwiftUI/TDLib product stack rather than adding a JS dependency.
- `Reports/local/.../game 2/halo-os`: historical JS/Wasm/media prototypes, preserved.

## Execution and data ownership

```mermaid
flowchart LR
  I[Local live controls] --> W[Physical CPU: fixed-step world]
  P[Explicitly supported package] --> A[Checked assets and IDs]
  A --> W
  W --> R[Physical CPU: projection, clipping, rasterization]
  A --> R
  R --> F[RGBA8888 framebuffer]
  F --> D[Platform display adapter and OS compositor]
  W <--> S[Storage adapter: snapshots]
  T[Future Telegram storage adapter] -.-> S
```

The selected output contract is a local RGBA8888 framebuffer. The developer
window displays it through CGImage/AppKit. The platform compositor may use GPU
hardware; the simulation and rasterizer issue no Metal/OpenGL/WebGPU commands.
ImageIO encodes evidence PNGs outside benchmark intervals. Loading system graphics
frameworks does not establish that the core uses their GPU render APIs.

## Source map

| File under `jsnow/Numerical/` | Responsibility |
| --- | --- |
| `SnowMath.swift` | Vectors, camera, checked mesh/texture/material assets, immutable asset fingerprints |
| `SnowWorld.swift` | Stable numerical entity IDs, transforms/yaw/velocity, bounded inputs, fixed-step vehicle model, ground-plane AABB contacts, snapshots, save/load and replay |
| `SnowIngestion.swift` | Supported owned-world JSON index/checksum and mesh/material reference checks; storage/input/output adapter interfaces and bounded in-memory storage |
| `SnowRenderer.swift` | Six-plane homogeneous clipping, fixed-point top-left coverage, depth, perspective-correct nearest texture sampling, flat directional lighting, framebuffer and bounded exact shading reuse |
| `SnowScene.swift` | Original box meshes, procedural textures, two vehicles, eight buildings, ground/road, visual cabins and following camera |
| `SnowImages.swift` | CGImage/PNG output adapter; no simulation or game rules |
| `SnowChecks.swift` | State, rejection, replay, collision, reference-image and shading-reuse checks |
| `SnowBench.swift` | Separate simulation/raster/combined CPU measurements and a bounded profile workload |
| `SnowCommand.swift` | Developer check/benchmark/profile command |
| `SnowInteractive.swift` | Native Mac developer window, actual responder input, pause/reset/save/load and CPU framebuffer presentation |

`Scripts/build_jsnow_numerical.py` builds on the sole sequential lane, retains
source snapshots/commands/stdout/stderr and compiles the same core for ARM64 iOS.
It does not sign/install apps, contact accounts, read game payloads or rent resources.

## Behavior and correctness limits

Entities carry ID, kind, position, yaw, velocity, half-extents, mesh/material
references, health and held controls. An ID is a lookup key, not an object model.
Simulation is at 60 fixed updates/s in the scene; display timing is separate.
Integration order is stable ID order. Failed candidate state is not committed.
Replay inputs are validated before stepping, including target kind, tick/order
and bounds. Same-build/platform replay and save continuation are checked; no
cross-architecture floating-point bit-equivalence is claimed.

Collision is a prototype discrete ground-plane AABB response with penetration
separation, a simple restitution impulse and contact-edge damage. It is not GTA
physics, a continuous collision detector or a full 3D rigid-body system. Thin/fast
objects can tunnel. Rotated boxes still use axis-aligned collision bounds. There
are no mission, NPC, animation, audio, vehicle dynamics or commercial-script adapters.

The sole supported ingestion format is bounded `jsnow-owned-world-v1` JSON with
explicit references to the owned fixture assets. Unknown assets and other format
versions stop. No GTA/Wukong archive, executable or script importer is implemented.
Save data is bounded/validated, but is not authenticated, encrypted or synced to
Telegram by this experiment. The memory adapter and world require one owner.

Rendering supports opaque triangles only, double-sided geometry, a single fixed
directional light, flat face shading and nearest textures. It does not implement
PBR, shadows, transparency, antialiasing, gamma-correct lighting or AAA effects.
Low-resolution fixture pictures do not establish maximum-settings game fidelity.

The Mac harness drives the simulation from elapsed time with an explicit catch-up
cap, reporting dropped wall time. It is not a sustained frame pacing result. Its
automated input check constructs NSEvents and sends them through the actual
NSWindow responder chain; it is separate from human keyboard/iPhone touch approval.

## Exact shading reuse experiment

Material RGB/texture content and dimensions are fingerprinted during asset setup.
For textures up to 4096 texels, a shaded texture is prepared for an exact material
fingerprint and the exact binary lighting coefficient. Pixel lookup reuses those
colors. Changed content under the same material ID or changed lighting cannot
reuse the old entry. Visibility, projection, coverage, depth and perspective UV
remain live calculations. Larger textures use the direct shading path.

The shader operation order/rounding remains the direct renderer's order. Up to128
entries and4MiB of pixel payload are retained FIFO; keys/container overhead and
framebuffers are additional memory. The active set resides in local RAM, not in
an executing Telegram store. Initialization and a miss use physical CPU work.
All loop/caching overhead is included in timed rendering. This is a concrete
example of preparing/reusing graphics results, not a general AAA shader compiler.

Before this change, a two-second native Mac profile placed the overwhelming
majority of sampled execution in triangle drawing, with additional array
uniqueness checks and framebuffer clear work. Buffer storage is now borrowed
once per clear/triangle; per-pixel counters are accumulated locally. These changes
preserve bounds and are checked under ASan. Do not attribute their entire gain
to shading reuse; the same final binary also benchmarks direct shading separately.

## Reproduction and live controls

Use a fresh output directory, with no other build running:

```sh
python3 Scripts/build_jsnow_numerical.py \
  --benchmark --compare-direct-shading --interactive-self-test \
  --output Reports/local/jsnow-numerical-20261108/build-NEXT
```

To open the retained developer scene for manual input, run its built executable
with an output directory, omitting `--self-test`:

```sh
"Reports/local/jsnow-numerical-20261108/build-v4/JSNOW Numerical Scene.app/Contents/MacOS/SnowScene" \
  Reports/local/jsnow-numerical-20261108/manual-scene
```

W/S or arrows drive; A/D or arrows steer; P pauses; R resets; F5 saves; F9 loads;
Esc exits. This developer harness is not a new consumer helper-app requirement.

## Measurement contract

Benchmark modes: input+simulation, rasterization, and combined input/simulation/
visual scene assembly/camera/rasterization. Resolutions:320×180,640×360,1280×720
and1920×1080. Each mode excludes10 warm-ups and records60 raw intervals plus
nearest-rank median/p95/p99. In raster-only mode simulation/scene assembly are
outside timed render intervals. No PNG encoding, display compositor, network,
input-to-photon, battery or temperature is included in these intervals.

CPU uses process user+system time divided by wall time and active logical CPU
count. This is not power. Memory is the process lifetime RSS high-water mark,
not per-stage retained bytes. The minimum explicit framebuffer is8bytes/pixel
for RGBA+Float depth, with assets, copies, metadata and cache additional.
Simulation-only timings are short and noisy. Benchmarks are unpaced throughput
workloads; they do not establish displayed FPS or low CPU at a fixed frame rate.

Host: Intel MacBookAir8,1,8GiB RAM,macOS14.8.5. iOS compilation targets ARM64
iOS17 using the installed iOS18.1 SDK. No physical target-device run occurred.
Device model/OS/battery/thermal/120FPS fields remain unqualified.

## Acceptance and remaining work

Completed source-bound run: `Reports/local/jsnow-numerical-20261108/build-v4/`.
All21 owned checks pass under ASan/warnings-as-errors, with empty compiler and
sanitizer logs. The optimized command and Mac developer window build; the same
core/output adapter compiles into a Mach-O ARM64 iOS17 object. The actual window
responder receives four constructed key transitions; vehicle state and pixels
change and save/load matches. This is not human keyboard or phone confirmation.

The final binary's sequential A/B results below are measured combined frame
times, in milliseconds, with60 samples after10 warm-ups at each resolution:

| Resolution | Cached median | Direct median | Cached p99 | Direct p99 |
| --- | ---: | ---: | ---: | ---: |
|320×180|8.978106|11.689322|11.043228|17.222904|
|640×360|33.714982|38.691011|150.362998|58.423853|
|1280×720|131.631766|149.317622|235.533456|193.556902|
|1920×1080|295.457090|329.807542|733.300591|687.770816|

Observed median reductions range about10–23%; slow-frame tails do not consistently
improve. This is one ordered Mac run, not randomized/alternating trials or a
statistical confidence result. The independent buffer-access cleanup's contribution
is not isolated from the older v2 baseline. No tested resolution meets an8.33ms
median/p99 budget in this run, even for this small scene. No displayed120FPS,
phone energy saving or RTX comparison follows.

Final reference image comparison:1024 primitive pixels,zero differing channels,
MSE0 and infinite PSNR (exact equality). Every final benchmark PNG at all four
resolutions is byte-identical between cache on/off and the original v2 baseline.
Moving/steering scene checks also compare all color and depth values; changed
material content and lighting coefficients miss the cache; eviction and the large
texture direct path are checked. These establish this implemented shading model's
equivalence, not the appearance or behavior of a commercial game.

Raw per-frame values, p95 values, normalized CPU time, process RSS, cache counters
and exact commands are in `build-v4/benchmark/receipt.json`, `benchmark.csv` and
`build-v4/benchmark-direct/receipt.json`. Pixel/source preservation is independently
sealed in `final-evidence.json` beside the runs. The final interactive check
records32 framebuffers and0.300935816s dropped wall time; these are neither shown
FPS nor smoothness qualification. They expose the developer loop's catch-up cap.

| PDF gate | Evidence/status |
| --- | --- |
| G1 numerical world | Owned state/collision/rejection/replay/save checks; read final source-bound receipt |
| G2 software drawing | Hand-derived primitive coverage/depth image, measured channel error/MSE/PSNR; projection/clipping/UV checks |
| G3 interactive scene | Native Mac responder-route check, changed state/pixels and exact save/load; human and phone input pending |
| G4 performance | All four resolutions/modes measured on this Mac; final A/B results in linked raw receipts, no AAA/FPS qualification |
| G5 device endurance | Not run; actual iPhone execution,30–60minute PDF run and later five-hour target remain open |
| G6 real-game feasibility | GTA V and Black Myth:Wukong not supported by this module; faithful content/code/script/physics/audio/graphics dependencies need title adapters |

Next work must use the measured expensive path, preserve output/state fidelity
and establish a real game's adapter. Global novelty, RTX5090-equivalent speed,
arbitrary-title compatibility and the final phone experience are not established.
The existing install/connect/upload/Play/save user flow remains the product goal.
No unsupported title is enabled by the experiment.

Raw runs: `Reports/local/jsnow-numerical-20261108/`. The initial PDF is retained
under `initial-v1/brief.pdf`. v1 retains the rejected iOS object-output build;
v2 retains the first Mac CPU baseline and failed global event-queue check; v3
retains the corrected responder check and ARM64 compilation; `profile-v1/`
retains the native CPU sample. Later versions retain their exact source snapshots.

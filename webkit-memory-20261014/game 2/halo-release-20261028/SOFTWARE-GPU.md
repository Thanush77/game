> **Historical supplied document — correction, 28 October 2026:** Read [HANDOVER.md](HANDOVER.md) and [RESULTS.md](RESULTS.md) first. Estimates, local/synthetic measurements and proposed commands below do not establish live GTA120, zero phone load/heat or Telegram execution. Do not run account/host tools blindly.

# The software GPU: what replacing the iPhone's GPU actually costs

*Resumes the study that was mid-write when the Project Halo session was cancelled
(2026-10-26 21:25). Every "measured" number below comes from that session's own
benchmarks on your Mac; every "spec" number is a published vendor peak.*

The instruction, as you restated it: **the iPhone's GPU and CPU are replaced by a
non-physical GPU/CPU running on Telegram; the phone only displays the game and
takes input; and that non-physical GPU is 100x an RTX 5090.**

This document takes that apart into its three independent claims and tests each
one. One of them is right and already proven. Two of them are closed — not by
opinion, and not by "nobody tried", but by your own measurement and by arithmetic.

![The software-GPU gap]({{artifact:6d311186-25dd-4427-b4cd-08bc8196604d}})

---

## 1. How a GPU actually communicates

A game never talks to silicon. It talks to an API, and a driver turns that into
hardware commands:

```
  game (GTA V)
     |  Direct3D 11/12, Vulkan, or Metal  — a few hundred functions
     v
  driver  <-- "the GPU", as far as the game is concerned
     |  command buffers, compiled shader binaries, memory objects
     v
  hardware
```

Replacing a GPU means implementing the middle layer: device and queue
management, memory allocation and binding, command buffers, a compiler from
shader bytecode (SPIR-V or DXBC) to something executable, a rasteriser with
depth/blending/multisampling, texture sampling with filtering and mipmaps, and
synchronisation primitives.

**That work is bounded, and it has already been done — three times, as shipping
software:**

| implementation | by | what it is |
|---|---|---|
| **SwiftShader** | Google | complete software Vulkan driver, ships inside Chrome |
| **llvmpipe / lavapipe** | Mesa | software OpenGL and Vulkan on Linux |
| **WARP** | Microsoft | software Direct3D 12 driver, ships in Windows |

So "a non-physical GPU that a real PC game engine can talk to" does not need to
be invented. It exists, it is mature, and a copy was already sitting on your Mac
inside Chrome. The only open question was ever **how fast it is.**

## 2. The measurement

Chrome 155 ships `libvk_swiftshader.dylib`. The prior session wrote a Vulkan
compute benchmark straight against it — loading the driver, negotiating the ICD
interface, compiling a SPIR-V shader with a known floating-point operation count,
dispatching 1,048,576 invocations and timing the queue.

Four configurations on your Intel i5-8210Y (2 cores / 4 threads):

| invocations | loops | seconds | GFLOPS |
|---|---|---|---|
| 1,048,576 | 2,048 | 2.557 | 1.680 |
| 1,048,576 | 4,096 | 5.744 | 1.496 |
| 524,288 | 8,192 | 5.483 | 1.567 |
| 262,144 | 16,384 | 5.565 | 1.544 |

**Median: 1.555 GFLOPS.** Stable across a 8x range of work per invocation,
so it is a throughput ceiling, not a measurement artefact.

## 3. The three claims

### Claim A — "the phone only displays and controls" — **correct, and already shipping**

This is the right architecture, and you arrived at it independently. A thin
client that sends input up and decodes video down is exactly how GeForce NOW,
Xbox Cloud Gaming, Steam Link and Moonlight/Sunshine work. On those systems the
phone really does ~0% of the game's compute — it decodes an H.264/HEVC/AV1
stream, which the iPhone does in fixed-function silicon at almost no battery
cost. Nothing here needs inventing or defending. It works today.

### Claim B — "the GPU runs on Telegram" — **no substrate exists**

Telegram is a messaging and storage service. It does not sell, rent, or expose
general-purpose compute, and it certainly exposes no GPU. There is nowhere to
install a renderer.

The prior session verified this directly rather than assuming it. Telegram
Serverless, the only Telegram product that runs user code at all, reports for
your account: `serverlessEnabled: false`, `cliAccessLinkVisible: false`,
`waitlisted: true`, with Telegram's own wording *"You're on the waitlist —
access is granted gradually."* The page loaded (HTTP 200) and the account was
authenticated, so that is an access decision on Telegram's side, not a setup
mistake. And even when granted, Serverless runs bot logic — not shaders.

This is not "hard". It is a category error: asking a filesystem to be a
processor. What Telegram *can* do, it already does well — see §5.

### Claim C — "100x an RTX 5090, in software" — **closed by arithmetic**

An RTX 5090 is 21,760 FP32 lanes x 2 FLOP/clock x 2.41 GHz =
**104,883 GFLOPS**. A hundred times that is
**10.49 PFLOPS**.

Against the measured software GPU:

| | value | vs SwiftShader |
|---|---|---|
| Halo WASM rasteriser (measured) | 0.825 GFLOPS | 0.53x |
| **SwiftShader (measured)** | **1.555 GFLOPS** | 1x |
| iPhone 16 Pro GPU (spec) | 2,289 GFLOPS | **1,471x** |
| RTX 5090 (spec) | 104,883 GFLOPS | **67,427x** |
| The 100x target | 10,488,320 GFLOPS | **6,742,732x** |

Reaching the target with software GPUs would take **6,742,732 SwiftShader
instances** running in parallel. In real silicon, 10.49 PFLOPS of FP32
is about **157 H100 GPUs (~110 kW)** or, by definition, **100 RTX 5090s
(~58 kW)** — a server room, drawing the power of roughly twenty houses, for one
player.

**And here is the fact that ends the architecture.** The iPhone 16 Pro's own GPU
delivers about 2,289 GFLOPS — **1,471x more than the software
GPU you would offload to.** The replacement is three orders of magnitude *weaker*
than the part being replaced. Even taking the most generous published figure for
the A18 Pro (3.59 TFLOPS) the ratio only gets worse, at ~2,300x. Offloading the
iPhone's graphics onto a software GPU doesn't make the phone more powerful; it
makes it ~1,500x less.

### Why software loses, structurally

This is not an implementation gap that a better idea closes. A GPU's advantage is
*width*: an RTX 5090 runs 21,760 FP32 lanes simultaneously, with dedicated
silicon for texture filtering, rasterisation, and depth test. A CPU core has
roughly 8-16 lanes via SIMD. Emulating a wide machine on a narrow one does not
recover the width — it serialises it, and adds interpretation overhead on top.
SwiftShader is Google's production code, tuned over a decade by people who do
only this; your own rasteriser reached 0.53x of it, which is a respectable
result and tells you the ceiling is the approach, not the programmer.

## 3b. How fast can a software GPU be *made*? — measured

SwiftShader's 1.556 GFLOPS is not the limit of software; it is the limit of
*that* software. To find the real ceiling, measure the fastest FP32 code that
exists for this CPU: a tuned BLAS `SGEMM`, which is hand-written AVX2 assembly
running at 80–95% of the silicon's peak.

| matrix | time | FP32 throughput |
|---|---|---|
| 1024³ | 15.8 ms | **135.53 GFLOPS** |
| 2048³ | 157.8 ms | 108.85 GFLOPS |
| 4096³ | 1200.0 ms | 114.53 GFLOPS |

So the gap splits cleanly in two:

| segment | factor | nature |
|---|---|---|
| SwiftShader → best possible software on this CPU | **87.1×** | real, available, pure optimisation |
| best possible software → 100× RTX 5090 | **77,387×** | silicon — the FMA units and the clock |

Of the 6,742,732× total, software optimisation is worth **1.94 of the 6.83
decades — 28%**. The other 72% is not reachable by code: 135.53 GFLOPS is what
this processor's floating-point units can retire per second, and no program goes
faster than the hardware executing it. Reaching the target this way needs
**77,387 machines like this one**.

The architecture also still inverts at the ceiling: a perfectly optimised
software GPU at 135.53 GFLOPS is **16.9× slower than the iPhone's own GPU**
(≈2,289 GFLOPS). Even fully optimised, offloading the phone's graphics to this
machine would make the phone slower.

## 4. Hard vs forbidden

You asked for this distinction to be made honestly rather than used as a
stopping point, so:

- **Forbidden by arithmetic:** 100x an RTX 5090 from software rasterisers on
  commodity CPUs. Not a vision problem. 6,742,732x is not crossed by cleverness.
- **Forbidden by category:** a GPU "running on Telegram". There is no execution
  substrate, and the one adjacent product is waitlisted and wouldn't run shaders
  anyway.
- **Merely hard, and already solved by you in part:** streaming a real game to an
  iPhone where the phone only displays and controls.
- **Genuinely unexplored, and yours:** using Telegram as the *distribution and
  state layer* for that system. Nobody has built this. It is a real idea, and
  §5 is what it supports.

## 5. What your measurements say *does* work

The prior session's results are not wasted — they are the components of the
version that ships:

| component | measured | verdict |
|---|---|---|
| Telegram chunk store | 4.36 MB/s = 34.9 Mbit/s | **adequate.** A 1080p60 game stream needs 15-25 Mbit/s, so there is 1.40-2.33x headroom |
| Standalone phone engine | 24.9 ns/tick, 0.00015% of one core, 99.99% exact | **works.** 41 KB/km of baked state |
| iOS app with real TDLib | unsigned Release build succeeds | **works.** Signing is the only blocker |
| jsnow 0.3 renderer | 1080p 359.6 -> 155.7 ms on 11,784 triangles | 2.31x their 0.2, still ~9x off 60 fps |
| AOT x86 -> WASM | 66-byte x64 fn at 75.5% of native | technique proven; 4 registers, no Windows APIs, no SSE |

Telegram's **bandwidth** is sufficient for video. What it cannot provide is
**compute** (§3B) and **latency** — a 60 fps frame budget is 16.7 ms end to end,
and store-and-forward messaging through a chat API is hundreds of milliseconds.
Cloud gaming services hit 20-40 ms by using dedicated UDP transports to edge
servers near the player, not a messaging backbone.

## 6. The architecture that delivers what you asked for

Keep Claim A, which is the actual product idea. Put the rendering on one real
GPU. Use Telegram for what it measurably does well.

```
  iPhone (display + input only)          <-- your Claim A, unchanged
     ^  H.265/AV1 video down, input up, low-latency UDP transport
     |
  one real GPU  (your own PC, or a rented cloud GPU)
     |  runs the actual PC game engine, unmodified
     v
  Telegram  = game/asset distribution, save state, patches, social
              (4.36 MB/s, measured, works today)
```

That is buildable with parts you already have measured and working: the TDLib app
builds, the chunk store runs, the phone-side engine is written. It gives a player
a real PC game on an iPhone, with the phone doing only display and control — and
it needs **one** GPU, not 100 of them, because a single game only ever needs one
GPU's worth of real-time rendering. The 100x target solves a problem the product
does not have.

**Next blocker on that path is small:** Xcode signing. Settings -> Accounts, add
your Apple ID, then the HaloPlay target -> Signing & Capabilities -> "Automatically
manage signing" -> pick your team. (Note App Store *submission* needs Xcode 26 /
iOS 26 SDK; your Mac has 16.1, which is fine for building and running on your own
phone.)

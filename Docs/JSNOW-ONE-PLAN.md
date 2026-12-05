# JSNOW: the A-to-Z plan

**Time-Shifted Execution** · 3 December 2026 · one document: the idea, every problem with its solution, the formats, the build order and the tests. Nothing else needs to be read to rebuild the project.

## 0. Summary

**What is wanted.** Any AAA PC game, stored in Telegram, played inside HALLOW on the iPhone 17 Pro Max at 120 FPS with top graphics, the phone's GPU at 10% or less, and no other machine running while you play. Available: one Mac and the iPhone.

**The invention in one sentence.** *Run the game once, slowly, ahead of time; keep everything it produced in Telegram; while you play, the phone only looks results up and puts them together.*

**Why this is not magic.** Work cannot be deleted, but it can be moved in time. A game normally does all its work in the 8 milliseconds before each frame, which is why it needs strong hardware. Time-Shifted Execution does the heavy work days earlier with no deadline, so a weak machine is enough, and stores the results, so nothing is computed twice. Storage is the one resource this project has without limit.

**What it upgrades.** Google's GameNGen makes a neural network invent every pixel of every frame: huge compute, 320x240, blurry, approximate. Here pixels are never invented. They are the game's own pixels, rendered once at full quality and stored. Only a tiny "state" (where everything is) is computed live.

**God's Eye (measured 3 December).** Preparation does not have to run the game at all. While the files pass through HALLOW on their way to Telegram, a reader opens them like a book: level geometry, textures, baked lighting, object placements, free space. Our own software renderer then draws the stored views from that data. Test on the Mac with LibreQuake, the game never running: pictures made from the files alone matched 96 unseen frames of the real game with a mean error of 5.8 of 255 (the real game's own previous frame scores 7.2), and stored views built from the files scored 5.8 on 16 of those frames. The first run failed, because the reader drew walls that the game does not create in single-player play; after applying the game's own rule, read from the same files, it passed with the gate unchanged.

**What is guaranteed and what is not.**

| Claim | Status |
|---|---|
| A phone can show pre-rendered scenes of any quality at a small, fixed GPU cost | Certain. Google Seurat did it on a 2017 mobile chip; id Software's Rage streamed a fully pre-lit world at 60 FPS on 2005 consoles; our own test passed on the Mac (synthetic maze) |
| A game's world can be read from its files and redrawn without running the game | Measured for LibreQuake. Each engine family needs its own reader; encrypted or protected archives are out of scope |
| Telegram storage, streaming, saves, 120 Hz display in HALLOW | Done in this project (LibreQuake, 119.9 FPS, saves restored from Telegram) |
| Every stage below ends in something playable and measured, so no effort is wasted | Guaranteed by the build order |
| The static world of a game looks like its maximum settings at 10% GPU or less | Expected, not yet shown; stages 1 to 3 are the proof |
| A closed game plays **identically** without its own program running | Not possible to promise. Learned rules are close, not identical. Identical rules need the game's own rules to run (provider E3 below) |
| Any title works with no per-title effort; the heaviest titles can be prepared on this 8 GB Mac | Not promised; settled by short tests in stages 5 and 7 before big effort is spent |

## 1. The goal as numbers

| Name | Pass condition |
|---|---|
| G-FPS | 120 frames shown per second, fewer than 1% late, over 10 minutes |
| G-GPU | GPU busy time at most 100 ms in every second (10%), from Metal command-buffer GPU start and end times, cross-checked in Xcode Instruments |
| G-IMG | Phone image versus the game's own maximum-settings image at 200 unseen camera positions: mean error at most 6 of 255 |
| G-PLAY | Same inputs as a reference run of the real game give the same outcome (position, kills, pickups, mission state) |
| G-STORE | Package downloaded from Telegram matches its hashes; a save survives delete and restore |
| G-HEAT | Thermal state stays "nominal" for 60 minutes of play |

## 2. The mechanism

```
 UPLOAD GATE (once, game never runs)   TELEGRAM            IPHONE inside HALLOW (live)
 God's Eye reader -> Distiller    ->   package   ----->    State engine -> Storage renderer -> Presenter
 opens the files     our renderer      cells, objects,     tiny, on CPU    look-ups, <=10% GPU   120 Hz
 like a book         makes look-ups    logic, saves
 Fallback for content the reader cannot open: Recorder + Explorer (real game under a slow clock on the Mac)
```

**A0. God's Eye (the upload gate, the main path).** Runs on the device that uploads, while the files stream to Telegram. A reader for the game's engine family parses the archives and extracts level geometry and collision, textures and materials, baked lighting, light and object placements, models, animations, sounds, and the rules that are stored as data (tables, flags, scripts). Free space comes from the level's own collision data, so the lattice of view cells is chosen without any exploring. Our own software renderer, which may be far heavier than the game's (path tracing, for example), draws each cell. Nothing of the game is executed. Limits: one reader per engine family; archives that are encrypted or protected are not opened; rules that exist only as compiled program code cannot be read as data (see E2 and E3).

**A. Recorder (Mac), fallback only.** For content the reader cannot open, the real game runs on the Mac. The Mac has the same Intel processor family PC games are built for, so the game's program runs directly, inside a Linux virtual machine with Wine. Two changes make a weak Mac sufficient:

- **Slow clock.** Every time source the game can read (performance counter, tick count, system time, sleep and wait time-outs, audio clock, the processor's time-stamp counter through the virtual machine) is replaced by a virtual clock that advances exactly 1/120 s per shown frame, however long that frame really took. The game cannot tell it is running slowly. Tool-assisted speedrun software works this way.
- **Software GPU.** Graphics calls go to a GPU written entirely in software (Mesa lavapipe or Google SwiftShader, both complete open-source Vulkan implementations). It is slow, but under a slow clock speed does not matter, and maximum settings cost only time. This is the literal "no GPU hardware" part.

The Recorder taps the graphics calls and saves, per frame: final colour image, depth image, camera matrices, and the list of objects drawn (mesh, textures, position, whether it is animated).

**B. Explorer (Mac).** A script that plays inside the Recorder. It builds a map of free space from the depth images, walks to every reachable grid point (frontier search, then shortest paths), and at each point holds game time still and turns the camera until every direction is covered. Every pixel becomes a 3D point, so any set of overlapping views works. During these captures the draw calls of moving things are skipped, so the static world is captured clean. *Guided mode:* you play the story once at lowest settings, which is fast enough to be interactive; the Recorder logs your inputs and replays them later at maximum settings in slow time.

**C. Distiller (Mac; later also the iPhone at night on the charger).** Turns captures into look-up data:

- **Static world -> view cells.** One cell per grid point: the surrounding colour and distance, simplified to a small textured mesh (at most 30,000 triangles and one colour atlas). Cell size grows with the distance to the nearest surface: about 1 m in corridors, 5 to 10 m in open streets.
- **Lighting changes -> basis captures.** Light adds linearly, so the image under any mix of light sources is a weighted sum of images under each source alone. A few captures per cell (sun positions, sky, night lights) give every time of day.
- **Moving things -> object library.** Mesh, textures, skeleton and recorded animation clips for every character, vehicle and prop; effects (fire, smoke, explosions) as short image sequences placed in 3D.
- **Light probes.** Each cell's surround image is reduced to 27 numbers plus a small reflection map, so moving objects are lit to match the stored world.

**D. Package (Telegram).** Region files of at most 2 GB with a hash-listed manifest. HALLOW's existing Telegram range reader streams the cells around the player and caches them.

**E. Player (HALLOW on the iPhone).** Per frame:

1. **State engine.** Input plus previous state gives the new state: player and camera, every object's position and animation frame, world flags. Three interchangeable providers:
   - **E1, open game.** The game's own open-source rules compiled for the phone. Exact. Already working here.
   - **E2, logic twin.** A small model learned from Recorder data that predicts the next state. Needs no game program on the phone. Approximate.
   - **E3, the closed game's own rules.** Exact, but the game's own program must be prepared for the phone. That is the separate prepared-native work in this repository and is not specified in this document. With E3 the GPU work is still replaced by look-ups.
2. **Storage renderer.** Draws the 2 to 4 nearest view cells with a depth test, then moving objects lit by the cell probes, then effects and the HUD.
3. **Presenter.** MetalFX upscaling to 2868x1320, and depth re-projection of the last frame to the newest camera when the internal rate is 60, to show 120.

**Why the GPU cost stays small.** The phone never runs the game's lighting, shadows, geometry or post-processing. It draws a few pre-coloured meshes with the cheapest shader that exists. Cost depends on the stored resolution, not on how heavy the original scene was.

## 3. Every problem and its solution

| # | Problem | Solution | Status |
|---|---|---|---|
| 1 | No machine here can run AAA at maximum settings | God's Eye never runs the game; our renderer works offline at any speed. Fallback: slow clock plus software GPU | Measured on LibreQuake; a reader per engine family is engineering |
| 2 | The Mac has 8 GB of memory | Game and software GPU share memory, the rest goes to swap; the slow clock tolerates swapping. Free about 40 GB of disk first (move files to Telegram) | Engineering; the heaviest titles may be impractically slow |
| 3 | Preparation takes very long | Capture only the static world, once; adaptive cell size; later let the iPhone GPU render captures at night by replaying the recorded graphics calls | Measured in stage 5 before committing |
| 4 | Exact camera position of each capture | Read the view matrix from the tapped calls; cross-check by aligning the depth of neighbouring captures | Engineering |
| 5 | Story-locked areas | Guided mode, or start the Explorer from saves at several story points | Engineering, per title |
| 6 | The world shifts with position (parallax) | Distance per pixel plus re-projection. Measured: 3.6 times better than without depth, no holes | Measured, synthetic |
| 7 | Mirrors, wet roads, shiny metal | Second layer per surface, looked up by the reflected direction in the cell's surround image, corrected for position | Engineering, with an image gate |
| 8 | Time of day, weather | Basis captures and a weighted sum | Certain in principle; storage 3 to 4 times |
| 9 | Glass, leaves, fences | Capture twice, the second time skipping transparent draw calls, giving two layers | Engineering |
| 10 | Motion blur, depth of field, bloom, auto-exposure | Switched off for capture, because they depend on the camera; re-applied on the phone with cheap versions | Engineering |
| 11 | Doors, destruction, pickups | Anything that ever moves lives in the object library, not in cells; permanent changes get replacement cells selected by a world flag | Engineering |
| 12 | High-quality characters and vehicles | Real meshes with their real textures, a light shader fed by cell probes, one small shadow map for nearby movers | Engineering; close to maximum settings, not identical |
| 13 | Fire, smoke, water | Recorded image sequences in 3D; water as a stored animated surface | Engineering; approximate |
| 14 | Huge open worlds | Adaptive cells, region files, streaming ahead of the direction of travel, coarse far-field cells for the whole region | Estimate: 0.1 to 0.5 TB for a city |
| 15 | 120 FPS at 10% GPU or less | Cells are cheap; fall-backs: 2 cells, smaller meshes, lower internal resolution, 60-to-120 re-projection | Measured in stage 2 |
| 16 | Rules of a closed game without its program | Logic twin trained on states read from the graphics calls; story moments replayed from guided recordings | Research: close, not identical |
| 17 | Sound | Sounds are files; triggers come from state events | Engineering |
| 18 | Saves | The state is the save; stored in Telegram as today | Done for E1 |
| 19 | Anti-cheat, online checks, copy protection that reacts to slow time | Not supported. The slow clock and call tap must never be used to defeat protection. Single-player offline titles only | Rule |
| 20 | Rights | Prepared packages stay private in the owner's Telegram and are never shared. All proofs use open-licence games. For a commercial title, check its licence or ask the publisher first | Rule |

## 4. Recipes

**Package layout.**

```
manifest.json    title id, version, grid, lighting bases, world flags, every file with sha256
region-NNNN.bin  cells: id, centre, box size, mesh (positions, uv, indices), colour atlas (HEIC),
                 basis atlases, probe (27 floats), reflection map
objects.bin      per object: mesh, textures, skeleton, animation clips
effects.bin      image sequences
logic.bin        E1: game data files.  E2: twin weights and state schema
saves/           state snapshots
```

**Building one cell.** Captures around the grid point -> 3D points (pixel direction times distance) -> merge with the neighbours' points -> triangulate the depth image, cut triangles at depth jumps -> simplify to 30,000 triangles -> pack the colour atlas. Reference maths and tests: `Experiments/JSNOWNeuralWorld/viewcells.py`, `test_viewcells.py`.

**Phone frame loop.** (1) Read input. (2) State engine step on the CPU, 2 ms at most. (3) Choose the 4 nearest cells with a clear line to the camera; request region data ahead of travel. (4) Draw cells, movers, effects, HUD at internal resolution (start at 1434x660). (5) MetalFX upscale; re-project for the in-between frame. (6) Add up GPU time per second and log it. Budget: 0.83 ms of GPU per 120 Hz frame.

**Logic twin (E2).** State per object: type, position, rotation, velocity, animation clip and phase, 8 flags; up to 256 objects plus 256 world flags. Model: one small network applied to each object, attending to its 16 nearest neighbours and the player's input, 1 to 3 million weights, under 1 ms on the phone. Train to predict the change of state, on 64-step roll-outs of its own predictions (our earlier models failed without this). Collision uses the stored depth of the cells, so walls are exact.

**Explorer.** Occupancy map from depth -> list of unvisited frontier points -> shortest path on walkable cells -> inject keyboard, mouse or controller input -> detect being stuck -> repeat until no frontier is left.

## 5. Build order, A to Z

Each stage: what to build, the pass condition, what to do on failure. Do not start a stage before the previous one passes.

| Stage | Build | Pass | On failure |
|---|---|---|---|
| 0 | Already exists: HALLOW, Telegram storage and saves, native LibreQuake in HALLOW at 119.9 FPS, view-cell reference code and tests | - | - |
| 1 | Cells for a whole real level from its files (God's Eye). First measurement done: 5.8 of 255 on 16 real frames with 52 cells | G-IMG on 200 positions; whole level packaged | Halve the cell size once; if it still fails at 1 GB per level, stop and report |
| 2 | Storage renderer in Metal inside HALLOW, driven by the existing native rules (E1) | G-FPS, G-GPU, G-HEAT, G-STORE | Apply the fall-backs of row 15 once each; then stop and report |
| 3 | **The proof of the idea.** Re-make the cells with a far heavier offline renderer (path tracing, or 16x supersampling with bounce light) | Phone numbers of stage 2 unchanged; image matches the heavy render | Report which effect breaks |
| 4 | Movers, effects, lighting bases, reflections, transparency on the open game | G-IMG with enemies active; G-PLAY (exact, since E1) | Fix per effect |
| 5 | A second God's Eye reader for a modern open engine; and the fallback Recorder (slow clock, software GPU, call tap). Proven on the same open game built as an ordinary Windows program, so the answer is known | Recorder cells equal stage 1 cells within G-IMG. Record seconds per capture and peak memory | If over 60 s per capture, plan night baking on the iPhone before going on |
| 6 | Logic twin on the open game, where exact rules exist to compare against | After 60 s of unseen inputs: player within 1 m of the real run, same kills and pickups in 9 of 10 runs | Record the real score; it sets expectations for stage 7 |
| 7 | First closed single-player title the Mac can start, rights checked. Guided mode plus Explorer, package, play with E2 | G-FPS, G-GPU, G-IMG for the static world; G-PLAY reported honestly | Report; do not relabel |
| 8 | Scale up: open-world streaming, night baking on the iPhone, more titles; E3 if the prepared-native work delivers it | All six goals for one full title | - |

## 6. Numbers to expect

All are estimates until the stage named measures them.

| Quantity | Estimate | Measured in |
|---|---|---|
| One cell on disk | about 1 MB | stage 1 |
| One level of a corridor game | 2,000 to 9,000 cells, 2 to 9 GB | stage 1 |
| A city-size open world, all lighting | 0.1 to 0.5 TB | stage 8 |
| God's Eye on LibreQuake, plain Python on the 2-core Mac | 52 cells and 126 full views in 174 s | measured |
| Mac software capture (fallback Recorder) | roughly 20 s per megapixel view on a heavy scene; could be 10 times off | stage 5 |
| Preparing one level on the Mac | about a week of machine time | stage 5 |
| Preparing an open world on the Mac alone | not practical; needs night baking on the iPhone, roughly 100 times faster | stage 8 |
| Phone GPU for the static world | a few percent | stage 2 |

## 7. Rules that keep results true

- Every result has a receipt with hashes. A failed gate is written down as failed. Thresholds are never loosened to pass.
- Name the game truthfully. No claim of AAA, 120 FPS, 10% or cool running without its own receipt.
- Preserve game, account and save data. Never defeat copy protection, anti-cheat or iOS security.
- One heavy job on the Mac at a time; check `Reports/local/wine-pipeline.log` before any build or phone action.

## 8. Where things are

| Item | Path |
|---|---|
| View-cell maths, tests, results | `Experiments/JSNOWNeuralWorld/viewcells.py`, `test_viewcells.py`, `Reports/local/jsnow-neural-world-20261203/viewcells-synthetic-v1/` |
| God's Eye reader, renderer, tests, results | `Experiments/JSNOWNeuralWorld/godseye.py`, `test_godseye.py`, `Reports/local/jsnow-neural-world-20261203/godseye-v2/` (v1 is the failed first run) |
| Negative control: plain frame look-up | `Experiments/JSNOWNeuralWorld/storage_lookup.py` |
| Open engine and game data | `ThirdParty/downloads/jsnow-phase0-tyrquake/`, capture in `Experiments/JSNOWNeuralWorld/capture.py` |
| Native game in HALLOW with Telegram | `Docs/JSNOW-PHASE0-PLAYER.md`, `Docs/JSNOW-PREPARED-TELEGRAM.md`, `PCGameRuntime/App/TelegramGameStore.swift` |
| Neural models tried (optional hole filler) | `Experiments/JSNOWNeuralWorld/onestep.py`, `diffusion.py`, `README.md` |
| Phone measurement app (written, never built) | `Experiments/JSNOWNeuralProbe/` |

# HANDOVER: HALLOW, the JSNOW engine and the SALTLINE car game (5 to 22 December 2026)

> **Read this first if you arrive after 23 December.** Sections 0 to 14 below were written on 22 December at 09:15 IST and are
> still the right explanation of what everything is. What changed since (sunset became plain daylight; the picture is judged
> in rendered frames and in a "phone view" of the published level before anything goes to the iPhone; several causes of a
> fake-looking phone picture found and fixed; the iPhone's own memory numbers) is in section 15 at the end and, in full, in
> `Docs/SALTLINE-GAPS.md` from the heading "Resume here (written 22 December, 21:20 IST): daylight" onward.

Written 22 December 2026, 09:15 IST, by Claude, for whoever continues this project. It assumes you know nothing.
Read it top to bottom once. Every number in it was measured; where something was not measured, it says so.

---

## 0. The project in ten sentences

1. Andrew (GitHub committer `andrewroshan21-alt`; the repository belongs to `Thanush77`) wants big PC-style games
   to play on his **iPhone 17 Pro Max** inside his own iPhone app, **HALLOW**.
2. The engine that draws them is his own idea, **JSNOW**: the expensive work (light, shadows, what the world looks like)
   is done **once, ahead of time, on a computer** ("baking"); the phone then only draws the prepared result and runs
   the light rules (driving, physics, characters).
3. Game data is stored in **his own Telegram account** (Saved Messages) or, for the current car game, on **GitHub**,
   and the phone downloads (streams) only the part it needs.
4. Between 3 and 10 December the engine was proven with **LibreQuake** (a free, open Quake-style game) and **Sponza**
   (a free 3D test building): 120 frames a second on the iPhone.
5. From 18 December the work moved to **SALTLINE**, a photoreal coastal driving game (sunset sea road, palms, jungle,
   a black race car), first as a web game, then inside JSNOW on the iPhone.
6. The level is built in **Blender** on **GitHub Actions** (free cloud computers), light is baked there too, and the
   result is published to a git branch that the phone downloads from.
7. A Mac (`/Users/syedkhaja/game`) builds the iPhone app with Xcode and installs it; a small script (the "lane")
   does build, install, run, screenshot and measure, one request at a time.
8. On 22 December at 08:34 IST Andrew set the full kilometre aside and asked for **the opening view only** to be made
   fully photoreal first, as a template for the rest. That work is in progress (section 12).
9. Hard rules (section 3) are not optional: no cracked or unlicensed game files, no bypassing protections, never type
   his passwords, never invent results.
10. The fastest way to continue is section 12 (exact state) and section 13 (next steps).

---

## 1. Words you will meet (glossary in plain language)

| word | what it means here |
|---|---|
| **HALLOW** | Andrew's iPhone app (Swift/SwiftUI). The "front door" where games are listed and played. |
| **JSNOW** | Andrew's engine idea: bake once, draw cheaply on the phone. The code that draws is in `Experiments/JSNOWCells`. |
| **JSNOWCells** | The Xcode project of the test app that contains the JSNOW engine (`Experiments/JSNOWCells/JSNOWCells.xcodeproj`). On the phone its bundle id is `local.drive.uitests.xctrunner`. |
| **bake / baking** | Doing the slow lighting work on a computer ahead of time and saving the result to files. |
| **God's Eye** | Andrew's name for "everything pre-seen and pre-lit once, ahead of time". |
| **stored views** (engine v1) | Engine version 1: pictures recorded along a route; the camera must stay near that route. Used for LibreQuake. |
| **surface light** (engine v2) | Engine version 2: the light is stored *on the surfaces* of the level (a "light atlas" per tile), so you can go anywhere. Used for Sponza and SALTLINE. |
| **tile / region** | The level is cut into squares (tiles); files are grouped into regions that the phone downloads as it moves. |
| **stream** | The folder of a baked level, ready for the phone (`base.jsnw` + region files + a manifest with sha256 checksums). |
| **card / three-card star** | A plant drawn as flat pictures instead of real 3D leaves. A "star" is three upright pictures 60 degrees apart. |
| **lane** | `Experiments/JSNOWCells/saltline_lane.sh` + `run_saltline.sh` on the Mac: they wait for a request file and then build, install, drive, screenshot. |
| **GitHub Actions** | Free cloud computers that run the bake when certain files are pushed (section 9). |
| **MetalFX** | Apple's upscaler (draw small, enlarge). Measured slower and blurrier for SALTLINE; now off by default. |
| **MSAA** | Smooth edges by drawing several samples per pixel. Costs GPU time. Off by default. |
| **GPU busy %** | How busy the phone's graphics chip is. Careful: it has a floor of about 4.4 to 5 ms per frame that does not depend on what is drawn (the chip slows its clock when work is light). See 11.3. |
| **fps** | Frames per second. The target is 120 (the iPhone 17 Pro Max screen's maximum). |

---

## 2. What Andrew wants (his targets) and where things honestly stand

**Targets he set (none of them fully met yet):**
- 120 fps on the iPhone 17 Pro Max.
- Graphics he described as "photorealistic", "better than Forza Horizon", matching his reference pictures
  (the latest target frame: sunset sea on the left, palms, jungle and rock on the right, wet road, chevron signs,
  galvanised guardrails, glossy black car with water drops, tyre spray, red tail-light streaks in the wet road).
- GPU use under 20% (he said 15 to 18% if possible), low heat, 5 hours without overheating.
- Storage in Telegram only, at most 10 GB, with birds, animals and other life in the world.
- His order on 22 December: **graphics first, GPU cost later.** And: **the opening view first, then the whole road.**

**Honest standing on 22 December, 09:15 IST:**
- 120 fps: yes, measured (119 to 120 fps) for SALTLINE at full screen resolution.
- GPU: 5.8 to 6.2 ms per frame, 69 to 74% "busy" (but see 11.3: the meter has a floor near 60%). Not under 20%.
- Heat: phone reported heat 0 (normal) in the last runs; it reached 2 ("serious") overnight while charging and
  running tests back to back.
- Graphics: big improvements (section 10.6), but Andrew judges it not yet photoreal. The opening frame is the current focus.
- Storage: SALTLINE currently streams from GitHub, not Telegram. Telegram streaming exists in HALLOW (engine v1/v2) but
  is not wired for SALTLINE yet.
- Animals: gulls and crows exist; no other animals yet.

---

## 3. Rules you must follow (carried over from `CLAUDE.md` and Andrew's own instructions)

- **No unlicensed game files.** Only LibreQuake, open samples (Sponza, Poly Haven assets, Khronos samples) and games whose
  rights holder agreed. The unverified "GTA V Lite" copy in Telegram and any repack stay untouched.
- **Never bypass DRM, anti-cheat or iOS security.**
- **Never type Andrew's passwords, Apple ID sign-ins or codes.** He types them himself. Never print or copy the
  Telegram `api_id` / `api_hash` (in `Experiments/JSNOWCells/Data/TelegramConfig.plist`, which is not in git).
- **Never invent results.** Report what was measured, with the numbers. If something failed, say so.
- **One heavy build and one iPhone operator at a time.** Check `Reports/local/saltline-lane/RUNNING` before starting one.
- Keep original inputs, save data, explicit errors and measured evidence. Do not delete other people's work.
- No paid services and no new accounts. No real car brands or logos (the car is an original "SALTLINE GT3", black).
- Do not create extra GitHub accounts. The cloud must never sign in to his Telegram.

---

## 4. Machines, accounts and how they are connected

**The Mac** (`/Users/syedkhaja/game`, user `syedkhaja`): macOS, Intel x86-64, 2 cores, 8 GB RAM, Xcode.
- It builds the app and installs it on the iPhone over the cable or Wi-Fi (same network).
- Signing is a free Apple "Personal Team" (team `5D24ZUVL72`): an installed app stops opening after 7 days and must be
  rebuilt/re-signed. The lane does this automatically on each build.
- Keep it on the charger and awake. The disk filled up twice (8 Dec; 22 Dec night, 196 MB left); check free space
  (`df -h`) before big work. On 22 Dec it had 12 GB free after cleaning.
- Git remotes on the Mac: `thanush` = `github.com/Thanush77/game` (the main one), `backup`, `backup2`.

**The iPhone 17 Pro Max** (device id `00008150-0011394A0E61401C`).
- **It must be unlocked with the screen on** (Settings, Display, Auto-Lock: Never) for the lane to launch the game.
  On 22 Dec the launches at 08:42 and 09:00 IST failed with "device was not, or could not be, unlocked".
- If Andrew uses the same phone for a call, the game cannot be launched.

**GitHub** `Thanush77/game` (public). Branches that matter:
- `saltline-bake`: **all the work**, including this handover. Pushing special files here starts cloud bakes (section 9).
- `game` (the default branch) and `claude/saltline-car-game`: the same work (kept equal to `saltline-bake` at handover).
- `saltline-stream`, `saltline-stream-<run id>`: published baked levels (orphan branches, only level files).
- Older: `claude/hallow-infrastructure`, `codex/hallow-mission-20261023`, `codex/jsnow-neural-world-20261203`.

**Telegram**: Andrew's own account; HALLOW keeps game files in Saved Messages. HALLOW's own Telegram client is TDLib.
SALTLINE's web version (SaltlineKit) has its own separate Telegram session so HALLOW's session is never touched.

**Claude's cloud workspace**: where most code was written and pushed from; it cannot download GitHub Actions artifacts
(blocked), so it reads results from what workflows commit back to the branch (`Experiments/SaltlineBake/area-results/`).

**Warning found on 9 Dec**: picture files (PNG/JPEG data) sent from the cloud workspace to the Mac through its outputs
folder can arrive altered. Send them inside a `.tar` and check sha256 after copying.

---

## 5. What happened, day by day (5 to 22 December)

- **3 to 5 Dec, engine v1 on LibreQuake.** A reader that opens LibreQuake's PAK/BSP files directly; stored views
  rendered ahead of time; the real LibreQuake game rules run on the phone at 120 steps a second; doors, lifts, buttons
  drawn live; engine put inside HALLOW. Final phone benchmark: every test 119.9 to 120.0 fps (details 6.2).
- **5 Dec.** HALLOW v3 with the engine signed. First 5-hour run stopped at 140 minutes because the Mac ran out of
  battery and slept (phone lost USB power). For those 140 minutes: 119.9 fps, 7.9% GPU busy, heat normal.
- **7 to 8 Dec.** "Brutal" stress level runs 1 and 2 (118.3 and 118.6 fps). Any-game import path: `scene_bake.py`
  turns any glTF 3D area into a playable stream; tested on Sponza (120 fps on the phone). Witcher 3 *reader code*
  (installer and bundle readers) written but never used on Witcher 3 files (rules: only with permission).
- **9 Dec.** Engine v2 "surface light" (free roaming anywhere), free play, game controllers, saves to Telegram,
  MetalFX. Hand-off written (`Docs/HANDOFF-20261209.md`), then Claude continued ("it's only you").
- **10 Dec.** Surface light ran on the iPhone for the first time: Sponza 119.9 fps, GPU 5.55 ms (66% busy), heat
  normal. Found that the GPU meter has a floor (11.3).
- **9 to 12 Dec (another agent, Codex).** GTA-related interface and research docs (`Docs/HALLOW-GTA-*.md`,
  `Docs/JSNOW-GTA-*.md`), and many `Docs/JSNOW-*.md` notes about Windows program behaviour. None of it runs a closed
  game. Treat it as research; the rules in section 3 apply.
- **18 to 21 Dec, SALTLINE as a web game** (`Experiments/SaltlineGame`, three.js): a 15 km then 3 km coast road,
  path-traced "hero" pictures, a car from the free "Car Concept" model (CC BY 4.0, logos removed), Poly Haven plants
  and rocks (CC0). `SaltlineKit` adds the web game to the installed HALLOW app as a separate framework.
- **21 Dec.** SALTLINE moves into JSNOW: Blender on GitHub Actions builds a playable kilometre (route 5400 to 6400 m),
  bakes its light, publishes it; the iPhone app gets a **drive mode** (`-drive`): car with wheels that spin and steer,
  suspension, arrows, pedals, 360-degree swipe camera, sky backdrop, birds.
- **21 to 22 Dec overnight.** Andrew left the Mac and phone with Claude (22:48 to 09:30 IST). Many look and speed
  fixes; the phone ran out of battery at 23:02 and the Mac was off from about 03:00 to 05:55. Log:
  `Docs/SALTLINE-OVERNIGHT-20261222.md`.
- **22 Dec morning.** New target frame from Andrew. Graphics pass (section 10.6). Full screen resolution measured
  cheaper than MetalFX and made the default. 08:34 IST: the kilometre set aside; only the opening view is worked on
  (`Docs/SALTLINE-OPENING-FRAME.md`). 09:06 IST: this handover requested.

---

## 6. The JSNOW engine, explained simply

### 6.1 The idea
A normal game engine works out light and shadows **every frame** on the phone. That is what makes phones hot.
JSNOW does the light **once, on a computer**, saves it in files, and the phone only **looks it up**. The phone still
has to draw every triangle and every leaf 120 times a second, so drawing is not free (that is why GPU is not 2%).

### 6.2 Engine v1: stored views (LibreQuake)
- What: pictures recorded from many places along a route, plus depth; the phone shows the nearest ones, blended.
- Limit: the camera must stay near the recorded route.
- Measured on the iPhone (5 Dec, `phone-20261205-005515`): 119.9 to 120.0 fps in every test.
  Hall 0.88 ms per frame (11%) at full resolution, 0.15 ms (2%) at half; level `lq_e3m1` 1.83 ms (22%) full,
  0.57 ms (7%) half; with 300 characters 2.11 ms (25%) full, 1.20 ms (14%) half. Picture error 4.43 against a limit of 6.
- Files: `Experiments/JSNOWCells` (app), LibreQuake rules in `pg_sim.cpp`, history in `Docs/jsnow-neural-ledger/progress.md`.

### 6.3 Engine v2: surface light (Sponza, SALTLINE)
- What: the level's own triangles are drawn on the phone; each tile carries a **light atlas** (a picture wrapped on
  the surfaces) baked by path tracing: `rgb` = all the bounced light, `a` = how much sun reaches it (stored as a
  distance to the shadow edge, so shadow edges stay sharp at any texel size).
- Baked by `Experiments/ProvingGround/world/surface_bake.py` (Mitsuba path tracer, xatlas layout, Open Image Denoise).
- Drawn by `Experiments/JSNOWCells/Sources/Surface.swift` (`SurfaceWorld`, shader `s_frag`).
- Measured on the iPhone (10 Dec): Sponza 119.9 fps, GPU 5.55 ms, 66.4% busy, heat normal, 29 of 29 regions.
  A ramp test drew the whole level 32 times per frame and still held 120 fps.

### 6.4 SALTLINE drive mode (the car game inside JSNOW)
- Launch argument `-drive` turns the test app into the car game. Code: `Experiments/JSNOWCells/Sources/Drive.swift`.
- What it draws each frame, in order: sky backdrop (a 360-degree picture of the far world baked in Blender, plus a live
  sun glow, haze and far-shore lights), the level (solid surfaces first, then cut-out leaves), the car's shadow, the car
  mirrored in the wet road, the car (paint with clear coat, glass, lamps, wheels each turning on their own), lamp halos
  and their red streaks in the wet road, tyre spray, birds, then a camera pass (bloom, film grade, vignette, grain, a
  little motion blur at speed).
- The car: arcade physics with steering, throttle, brake, springs (nose dips on braking, squats on power, rolls in
  corners). Controls: left/right arrow buttons, GAS and BRAKE pedals, swipe the empty screen to look round (360 degrees).
- Self-driving for tests: `-autodrive` drives the route; `-crawl KMH` sets the speed (90 by default, **0 parks the car**);
  `-start N` sets the starting route point (5 m apart; parked it starts at 14, i.e. 70 m in).

### 6.5 How the source becomes the app
`Experiments/JSNOWCells/assemble_sources.py` joins the files in `Sources/` into `Sources/CellsApp.swift` (the file
Xcode compiles). The Metal shaders are text inside the Swift files and are compiled on the phone when the app starts,
so Xcode cannot see shader errors: `metal_check.py` compiles every shader with `xcrun -sdk iphoneos metal` first.
**Never delete** the tracked `CellsApp.swift`, `pg_sim.cpp` or `pg_sim.h`.

### 6.6 Launch arguments you will use
| argument | meaning |
|---|---|
| `-drive -pack NAME-streamed -only` | play the SALTLINE level `NAME` (for example `saltline0122f5d`) |
| `-http URL` | the phone downloads the level's regions itself from that address (GitHub raw) and checks each sha256 |
| `-cache-mb 9000` | how much the phone may keep |
| `-link 400` | how far ahead to fetch, in metres |
| `-autodrive`, `-crawl KMH`, `-start N` | self-driving speed and start (6.4) |
| `-reach 350`, `-plant-reach 110`, `-stone-reach M` | how far the world, small plants and stones are drawn (metres) |
| `-screen-scale S` | draw at S times the screen's resolution (1 = full, the default for drive) |
| `-metalfx`, `-render-scale R` | use MetalFX upscaling from R of the size instead (measured slower) |
| `-msaa 2` or `-msaa 4` | smooth edges (costs GPU time) |
| `-split` | split the frame in two command buffers (measured slower; off by default) |
| `-no-post` | no camera pass (no bloom or grade) |

---

## 7. LibreQuake, Sponza and the other tests (what they proved)

- **LibreQuake** proved the whole chain on a real playable game: files read directly, views baked, real rules on the
  phone, 120 fps, low GPU at half resolution, 140 minutes of continuous play. It used simple Quake-style shapes, which
  is why its GPU numbers were low (2 to 14% at half resolution).
- **Sponza** proved engine v2 (free roaming) on the phone at 120 fps.
- **City block test** (synthetic 300 m, 9 Dec) proved city-sized baking works (about 5 minutes of light bake in the cloud).
- **Brutal runs** (8 Dec): stress level with many characters, 118.3 to 118.6 fps, 53.5 to 60% GPU busy.
- Results files: `Docs/jsnow-neural-ledger/progress.md` (3 to 10 Dec), `Docs/HANDOFF-20261209.md` section 10.

---

## 8. HALLOW, Telegram and SaltlineKit

- HALLOW's code: `Experiments/JSNOWCells/Sources/Telegram.swift` (TDLib client, Saved Messages as storage, at most
  1 GB kept on the phone), `OpenWorld.swift`, `Actors.swift`, `Import.swift`. Contract for any game:
  `Docs/HALLOW-GAME-INTERFACE.md`. Saves go to the phone every 15 s and to Telegram every 5 minutes.
- `Experiments/SaltlineKit` (21 Dec): adds the SALTLINE web car game to the already installed "HALLOW GTA Test" app
  (`local.HaloCubeNode`) as a separate framework with its own Telegram session. Read its `README.md` for re-signing.
- `PCGameRuntime.xcodeproj` cannot be rebuilt on this Mac: its `ThirdParty/` folder is gone (noted 21 Dec).

---

## 9. SALTLINE: how a level is made (the cloud bake), step by step

All bake code is in `Experiments/SaltlineBake`. The game world (road shape, terrain, coast) is defined in
`Experiments/SaltlineGame/game/world.js`, shared by the web game and the bake.

**Step 1, export (workflow `saltline-area.yml`).** Edit the first line of `Experiments/SaltlineBake/AREA` and push to
`saltline-bake`. Format: `S0 S1 - export`, for example `5400 5800 - export` (route metres from S0 to S1).
1. `export_section.mjs` writes `section.json`: terrain grid, plants and rocks (`items`), palms, guardrail posts,
   camera, sun (`elev`, `azim`), route.
2. `fetch_assets.py` downloads the Poly Haven models (list `MOD`) and the sky picture.
3. `bake.py` runs Blender 4.2.3 with the parts in `parts/` in order: `p10_ground`, `p15_ocean`, `p20_road`,
   `p30_scatter`, `p35_palms`, `p40_car`, `p50_sky`, `p55_far`, `p60_grade`, `p90_area`.
   `p90_area.py` makes the playable area: a 360-degree backdrop picture of everything far away (`sky.jpg`, `sky.json`),
   rocks as real meshes, plants as three-card stars (each card rendered from Blender with ambient occlusion),
   streetlights, chevron signs, guardrails, and exports glTF.
4. The export is kept as an artifact (`saltline-area-gltf`, 5 days). It takes about 35 to 45 minutes.

**Step 2, light (workflow `saltline-area-fast.yml`).** Write `RUN_ID [RAYS]` (the export run's id; rays per texel,
64 by default) into `Experiments/SaltlineBake/AREA_FAST` and push. It imports the export (`scene_bake.py import`),
cuts tiles, bakes light in 16 parallel parts (`surface_bake.py light --part I/16`), then finishes: makes the stream
and publishes it to the branches `saltline-stream` and `saltline-stream-<run id>`.

**Step 3, finish only (workflow `saltline-finish.yml`).** If the finish job failed but the light parts exist, write
`FAST_ID EXPORT_ID` into `Experiments/SaltlineBake/FINISH` and push.

**Watching runs**: `gh run list --repo Thanush77/game --branch saltline-bake` or the Actions tab on GitHub.
Results and previews are committed to `Experiments/SaltlineBake/area-results/`.

**Known bake problems**: a large level's preview step ran the runner out of memory (exit 143): previews now run after
publishing and may fail; a variable named `R` (the route) was overwritten once (now `rad_`); some scanned rocks
cannot be simplified enough and fall back to cards.

---

## 10. SALTLINE on the iPhone: the Mac lane, step by step

### 10.1 Starting the lane
Double-click `~/game/SALTLINE-lane.command` in Finder. It runs `Experiments/JSNOWCells/saltline_lane.sh`, which watches
`Reports/local/saltline-lane/REQUEST`.

### 10.2 Asking for a run
Write one word into `Reports/local/saltline-lane/REQUEST`:
- `auto`: build, check shaders, sign, install, copy the level, let the car drive (or park) by itself, take 7 screenshots,
  measure, run each line of `VARIANTS`, then leave the game open for the player.
- `build`: build and install only. `play`: open the game for the player. `compile`: compile only.

### 10.3 What `run_saltline.sh` does
1. If `Reports/local/saltline-lane/STREAM_SHA` holds a commit id, it fetches that level's small files from GitHub raw
   into `Reports/local/saltline-small/saltline<first 7 of the id>.stream`.
2. Waits up to 30 minutes for the phone.
3. `metal_check.py` (shader check), `xcodebuild`, signing, install.
4. Copies the level to the phone as `Documents/games/saltline<sha7>.stream` (skipped if unchanged).
5. Launches with the arguments in the `ARGS=` line (currently the parked opening frame: `-crawl 0`, full resolution),
   waits 150 s, copies `drive-status.json`, `error.txt` and `drive-shot-0..6.png`.
6. For each line in `VARIANTS`: launches again with those extra arguments for 72 s, saves `drive-status-vN.json` and
   `drive-shot-3-vN.png`.
7. Opens the game for the player.
Results go to `Reports/local/saltline-phone/<date-time>/`. The log is `Reports/local/saltline-lane/last.log`.
Do not edit `run_saltline.sh` while it is running. If you edit it with `sed -i`, run `chmod +x` on it again.

### 10.4 Choosing which level the phone plays
Put the published stream's commit id (from the branch `saltline-stream-<run id>`) into
`Reports/local/saltline-lane/STREAM_SHA`. The level name becomes `saltline<first 7 characters>`.
The 1 km level is `0122f5dd5ae91832286aeb788cd0fbd1501d14a5` (level `saltline0122f5d`, 530 MB, 562 files).

### 10.5 Reading the results
`drive-status.json` holds `framesPerSecond`, `gpuMs`, `gpuBusyPercent`, `heat` (0 normal, 1 fair, 2 serious,
3 critical), `trianglesDrawn`, `drawable` (pixels), `routeIndex`, `speedKmh`. Screenshots are 2868 x 1320 PNGs.

### 10.6 Graphics work done on 21 and 22 December (all in `Drive.swift` and `Surface.swift`)
- Full screen resolution, no MetalFX (sharper and measured faster; 11.2).
- Sky: sunset glow round the sun, cooler higher up, calmer colour; layered haze on the far hills; far-shore lights.
- Wet road: mirror of the sky partly hidden where palms and trees stand; puddles as sharp mirrors; the sun's streak;
  the car and its red lamps mirrored in the road; the whole road wet in shade as in sun.
- Sea: travelling waves, the sun's glitter, a darker body, white water on breaking crests.
- Guardrails: galvanised zinc reflection with a thin sun line (no white glow).
- Leaves: lit from both sides, never black in deep shade, deep green, glow when backlit; palms coloured green.
- Car: gloss black clear coat; rain beads only on upward faces as small bright points; firmer contact shadow;
  fine grey tyre spray; camera shake; motion blur only at the edges at speed.
- Camera pass: golden-hour grade (warm highlights), contrast curve, bloom, vignette, grain.
- Bake side (in the opening-scene bake): no firs, tropical jungle plants, rock faces, waterline rocks, chevron signs on
  bends, sun at 5 degrees above the far hills, fuller grass verge kept behind the rail, no stones on the asphalt,
  ambient occlusion painted into plant cards.

---

## 11. Measured results and lessons

### 11.1 SALTLINE on the iPhone 17 Pro Max (22 Dec)
| setting | fps | GPU ms | GPU busy | pixels |
|---|---|---|---|---|
| overnight lean default (06:43) | 120 | 5.4 | 64% | 717x330 upscaled |
| MetalFX + split frame (08:22) | 117.9 | 6.75 | 79.6% | 717x330 to 1434x660 |
| MetalFX, no split | 120.0 | 5.52 | 66.2% | same |
| direct, 0.8 of the screen | 120.0 | 5.45 | 65.4% | 2294x1056 |
| **direct, full screen (now the default)** | 119.0 | 6.23 | 74.1% | 2868x1320 |
| MetalFX from 0.6 to full screen | 119.0 | 7.97 | 95.6% | 1720x792 to 2868x1320 |
| parked opening frame, full screen (08:36 build) | 120.0 | 5.80 | 69.5% | 2868x1320, heat 0 |

### 11.2 Lesson: resolution was the cheapest big win
Drawing the full screen directly cost only about 0.8 ms more than drawing a quarter of it, because of 11.3.

### 11.3 Lesson: the GPU meter has a floor
Turning features off one by one (haze, camera pass, plants, relief, car mirror, car, all leaves) left about 5.2 to
5.35 ms; drawing *nothing* (only the sky colour) still read 4.4 to 4.9 ms. So "GPU busy %" does not fall to 20%
by removing content; the chip lowers its clock when work is light, and part of the reading is waiting. Getting under
20% needs a different measurement or different frame pacing, not only lighter content. Not solved yet.

### 11.4 Other lessons
- The phone must be unlocked and on screen to launch the game (failures 10 Dec 13:05 and 22 Dec 08:42, 09:00).
- The Mac must be on its charger (5 Dec: battery died and ended a 5-hour test; 22 Dec: off from 03:00 to 05:55).
- Check disk space before big copies.
- Shader errors only show at run time on the phone: always run `metal_check.py` (the lane does).
- Picture files can be altered in transit from the cloud workspace: use tar archives and sha256.
- A cloud bake runner has limited memory: large previews can kill it.

---

## 12. Exact state at handover (22 December, about 09:15 IST)

> **Update, 22 December 10:00 IST.** At 09:29 Andrew dropped the single opening frame and asked for the graphics of the
> whole kilometre again, plus the car (wheels, physics). Bake run `50969955364` (`5400 6400 - export`, new jungle scenery)
> is running; engine changes for the look and the car are in git but **not yet compiled**, because the Mac went offline
> at about 09:30. Read `Docs/SALTLINE-GAPS.md` for the current list. Steps 1 to 3 of section 13 now use run `50969955364`
> and `AREA_FAST` = `50969955364` (64 rays).

- **Phone**: the JSNOWCells build from 09:03 IST is installed (full resolution, parked opening frame, all the look
  changes of 10.6). It plays the 1 km level `saltline0122f5d` (run 8 stream). The last launch attempts failed only
  because the phone was locked.
- **Mac lane**: `ARGS` in `run_saltline.sh` parks the car at the start (`-crawl 0`). No `VARIANTS` file.
  `STREAM_SHA` = `0122f5dd5ae91832286aeb788cd0fbd1501d14a5` (the kilometre).
- **Cloud bake in progress**: run `50959576951`, the opening scene only, `5400 5800 - export`, with all the new
  scenery (10.6, bake side). Started 08:33 IST; export usually takes 35 to 45 minutes.
- **The kilometre is set aside**: its stream and level are untouched, so nothing done on the opening scene can break it.
- **Andrew's target picture** is not in git (it was uploaded to the chat). The gap list against it, with numbers, is in
  `Docs/SALTLINE-OPENING-FRAME.md`.
- **Code**: everything is committed on `saltline-bake`, `game` and `claude/saltline-car-game` (same commit).
  Not in git on purpose: `Experiments/JSNOWCells/Data/` (big, regenerable, holds the Telegram config) and its backup
  `Data-before-saltline-20261221-204157/` (2.7 GB, includes the Telegram config and Quake data), `Reports/local/`.

---

## 13. What to do next, in order

1. When run `50959576951` succeeds: write `50959576951 192` into `Experiments/SaltlineBake/AREA_FAST`, push to
   `saltline-bake` (light with 192 rays per texel, better quality for this small piece).
2. When that fast run publishes: take the commit id of branch `saltline-stream-<fast run id>`, put it into
   `Reports/local/saltline-lane/STREAM_SHA` on the Mac.
3. Make sure the iPhone is unlocked with Auto-Lock off, then write `auto` into `Reports/local/saltline-lane/REQUEST`.
4. Compare `drive-shot-2.png` with Andrew's target picture, region by region (sky, sea, left verge, right verge, road,
   car). Measure mean brightness, contrast and colour per region (a 30-line Python script with Pillow and numpy is
   enough). Fix the biggest gap first. Repeat 3 and 4.
5. Show Andrew only a finished frame (his instruction: "the first image you give is the fully finished one").
6. When he approves the opening frame: apply the same settings to the whole kilometre (`AREA` = `5400 6400 - export`,
   then the fast bake), then work on GPU cost (11.3) and Telegram storage.

Still missing against his list: real 3D trees near the road (cards look flat), dramatic volumetric clouds, waves
breaking on the shore rocks, more animals, Telegram as the storage for SALTLINE, GPU under 20%, a 5-hour heat test.

---

## 14. Where to read more

| file | what it covers |
|---|---|
| `CLAUDE.md`, `AGENTS.md` | operator rules and ownership history |
| `Docs/HANDOFF-20261209.md` | the full 9 Dec hand-off: engine v1/v2, code map, formats, commands, results |
| `Docs/jsnow-neural-ledger/progress.md` | day-by-day measured history, 3 to 10 Dec (LibreQuake, Sponza) |
| `Docs/JSNOW-A-TO-Z.md`, `Docs/JSNOW-END-DOCUMENT.md`, `Docs/JSNOW-ONE-PLAN.md` | the engine plan |
| `Docs/HALLOW-GAME-INTERFACE.md` | what HALLOW takes from any game; game commands |
| `Docs/SALTLINE-OVERNIGHT-20261222.md` | the 21 to 22 Dec overnight log with measurements |
| `Docs/SALTLINE-OPENING-FRAME.md` | the opening-frame gap list and cost measurements |
| `Experiments/SaltlineBake/RUN.md`, `PARTS.md` | how the bake parts fit together |
| `Experiments/SaltlineKit/README.md` | the web car game inside the installed HALLOW |

---

## 15. 22 December evening to 23 December 06:30 IST: daylight, and looking before the phone

**What Andrew asked (22 December, 17:30 to 22:45 IST).** Real mid-day light, no dramatic orange. Use ready-made, licensed
assets rather than making things from nothing. Make it look right first, judged in frames, and only then put it on the
iPhone. Keep the lighting and the road as they are ("this road looks really nice"); improve everything else; the car last.
Graphics only until 06:30 on the 23rd; then he says what comes next. No promise of "GTA 6 level" was given.

**Three ways to see the picture, cheapest first.**
1. *Look frames* (about 10 minutes): push `Experiments/SaltlineBake/LOOK`. First line: four start metres and the sample count.
   Optional lines: `TURNS=a b c d` (camera turned left by that many degrees), `ORBITS=a b c d` (camera carried round the car,
   `LOOK_DIST=0.8` nearer), any `NAME=value` for the scene. Blender path-traces four frames in the cloud; they land in
   `Experiments/SaltlineBake/area-results/look-<n>/`. This is the ideal scene, not the game.
2. *Phone view* (2 to 8 minutes, in the cloud workspace): `python3 Experiments/SaltlineBake/phoneview/phone_view.py
   <commit of a saltline-stream-... branch> --views 0.05,0.35,0.65,0.85 [--turn 62] [--dump]`. It draws the published level's
   own tiles, pictures and baked light with the phone shader's formulas. No car, no camera glow. This is how the faults in
   section "23 December" of the gap list were found without a phone.
3. *The iPhone* through the Mac lane (section 10). Slowest, and the only one that counts as a result.

**A level is made in two cloud steps** (section 9), now chained: push `Experiments/SaltlineBake/AREA` (`5400 6400 - export`);
note the run id of workflow `saltline-area`; write that id into `Experiments/SaltlineBake/AUTO` and push. Workflow
`saltline-auto` waits for the export, runs the light bake on 16 machines and publishes branch `saltline-stream-<auto run id>`.
Export about 90 minutes, bake about 70.

**Levels** (all the 1 km route 5400 to 6400 m, daylight): see the table in `Docs/SALTLINE-GAPS.md`. Level 23
(`saltline-stream-51183945118`, commit `1e1debe6fbefd48cb4d749fea73adcdb84ba9260`) is the one to put on the phone: rail lit,
ground fixed, looked at in the phone view at 06:17 on the 23rd.

**On the Mac.** The lane's files are as in section 10, plus: `FULL_COPY` (the Mac fetches every region and copies the level
to the phone over the cable; the phone's own download was too slow), `TG_CHECK` (asks the Mac's Telegram session whether it is
signed in: it is; nothing has been uploaded), `EXTRA_ARGS` = `-loud -no-traffic -rt`. `run_saltline.sh` rebuilds its build
folder by itself when macOS's nightly clean-up has removed files from it (it did, at 03:15 on the 23rd).

**What is true and what is not, at 04:40 on the 23rd.**
- True, seen in rendered frames: the kilometre reads as a photographed coast road in daylight (look 16, views 2 to 4).
- True, seen in the phone view: level 21's data draws a coherent road, verge, jungle and sea; its rail was black and its
  ground one flat orange (causes found, fixed in levels 22 and 23).
- True, measured on the iPhone on the 22nd at 22:15: a 350 m level with uncompressed pictures filled the app's memory
  (2989 MB, 524 MB of room); 8.7 ms of GPU a frame with 1.77 million triangles.
- **Not seen on the iPhone at all:** any daylight level after level 19, the ASTC pictures, and every engine change of the
  night of the 22nd to the 23rd (shade, leaves, road sheen, soft shadows, rail, sky, camera). They compile; that is all.
- Not met: the box (120 fps under 20% GPU, cool), storage in Telegram, the car's handling ("spinning very oddly").

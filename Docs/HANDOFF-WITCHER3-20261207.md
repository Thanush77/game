# HALLOW / JSNOW — handoff for the Witcher 3 step (7 December 2026)

You are taking over engineering work on HALLOW: an iPhone app (iPhone 17 Pro Max) that plays PC games by drawing a pre-baked
picture of the world ("God's Eye" stored views and skins) over a light rules engine ("the skeleton") that runs on the phone.
Game data lives in the owner's private Telegram (Saved Messages); the phone keeps a cache of at most 1 GB.

Your job has three parts:
- A. Read the owner's own Witcher 3 copy into the formats below.
- B. Build Witcher 3's game logic as a phone skeleton.
- C. Finish the items still open from the last session.

Report every number exactly as measured. Never claim a result you did not measure.

## 0. Ground rules (do not skip)

- **Game copy.** Use only the owner's own, legally bought GOG copy of The Witcher 3 (DRM-free). No repacks, no other people's
  copies, no circumvention of any protection. Nothing extracted is published or shared. Each HALLOW user must bring their own
  copy. Follow CD PROJEKT RED's modding terms (REDkit EULA, fan-content guidelines).
- **Integrity.** Preserve original inputs and save data. Keep explicit errors.
- **One at a time.** Only one heavy build and one iPhone run at a time.
- **No pushes.** Do not push to git unless the owner asks. Local commits are fine.
- **Target.** Now 60 FPS (the owner lowered it from 120 on 7 Dec), highest resolution, no overheating, gameplay matching the PC.
  No cloud GPU may run the game.
- **Machines.**
  - The Mac (Intel, 2 cores, about 5.4 GB free disk) builds the app. Xcode 16.1, target "JSNOWCells", free Personal Team 5D24ZUVL72.
  - The iPhone is a network run destination.
  - Builds and runs use Xcode's Run button. Logs are the "CELLS …" lines in Xcode's console.
  - The phone also writes `Documents/ow-seconds.json` (one record per second).

## 1. Where things are (repository `~/game` on the Mac)

| What | Path |
|---|---|
| Phone app (HALLOW lean build) | `Experiments/JSNOWCells/` |
| Swift sources | `Sources/*.swift`. Only `Sources/CellsApp.swift` is compiled. Regenerate it with `cat Core.swift Normals.swift Prepare.swift App.swift TestApp.swift Actors.swift Telegram.swift OpenWorld.swift > CellsApp.swift` |
| Rules engines (C++) | `Experiments/ProvingGround/sim/pg_sim.cpp` (arena test game) and `ow_sim.cpp` (open world), API in `pg_sim.h`. The app compiles `JSNOWCells/Sources/pg_sim.cpp`, which is `cat pg_sim.cpp ow_sim.cpp`. Build flags `-ffp-contract=off -std=c++17`. Deterministic. |
| Desktop runner for the open-world rules | `ProvingGround/sim/ow_bench.cpp` |
| Open-world generator and God's Eye bake | `ProvingGround/world/ow_world.py`, `ow_bake.py` (Mitsuba 3 `llvm_ad_rgb`, Open Image Denoise via pyoidn 2.5.1) |
| Skins (moving things as baked pictures) | `ProvingGround/assets/bake_skins.py`, `build_actors.py`, `bake_cart.py` (horse-drawn wagon) |
| Stored-view package and streaming | `JSNOWScene/bake.py` (format, shader in numpy), `JSNOWCells/regions.py` (split into Telegram regions, simulate) |
| Game data bundled for upload | `JSNOWCells/Data/` (`openworld.stream/`, `sponza.stream/`, `launch-args.txt`) |
| Plan and log | `Docs/JSNOW-ONE-PLAN.md`, `Docs/jsnow-neural-ledger/progress.md`. Add tonight's results there; the ledger was not updated. |

Launch modes go in `Data/launch-args.txt`, which is read because Xcode ignores scheme arguments:
- `-hallow2 -autoplay -ow -reupload`: send the open world to Telegram again (from temporary copies), then play it from Telegram.
- `-hallow2 -autoplay -ow`: play what is already in Telegram.
- `-hallow2 -ow`: idle on the HALLOW screen.

## 2. Measured on 7 December (open-world "Witcher-profile" test, run 1, iPhone 17 Pro Max)

**The route.** 5-minute scripted route, native resolution, cold cache of 150 MB, played from Telegram:
- a gallop at 11 m/s round a 3 km road through farmland, forest, a swamp and a village;
- dismount, then free roaming on foot across the market square;
- a 6 s dialogue close-up with a merchant, drawn as a full mesh.

**The day.** Clock runs from 08:00 to 23:00, with a storm (rain, lightning, wind) from 1:20 to 2:30, mist at dusk and night at the end.

**Summary line (exact):** fps 111.3, late frames 4.12%, worst frame 125 ms, GPU 3.481 ms mean (p95 4.224, max 8.27), GPU busy 38.7%,
CPU 4.6%, stored views per pixel 5.8, heat 0 to 0, app memory 984 MB.
- **Streaming:** 177 regions (401.6 MB) through the 150 MB cache, 112 evicted, Telegram 184 downloads / 435.7 MB.
- **Rules:** 4,674 people and animals spawned (about 15 a second, about 170 around the player at once), 690 sword swings,
  293 melee hits, 206 parries, 156 crossbow bolts, 13 Igni, 13 Aard, 318 kills. Rules took 0.284 ms a step (max 1.59).
- **Sound:** 1,918 sounds played.

**Not proven by run 1:**
1. **Smoothness.** The stutters line up with sound playback: `AVAudioPlayerNode.stop()` ran on the main thread.
   Fixed in source, not yet run: voices keep playing and new sounds use `.interrupts`. The per-second JSON is now written off the main thread.
2. **Real network streaming.** TDLib served the files from the phone's own copy; 435.7 MB arrived with only 1.6 s waiting.
   Fixed in source, not yet run: uploads now go from temporary copies that are deleted after sending.
   The desktop simulation (`regions.py simulate`) says the gallop needs about 2.5 MB/s or more for few stalls.
3. **Picture.** The package look-up compared with a direct path trace from 6 novel views gave a mean error of 7.65/255
   (worst 12.83; the gate is 6). The world must be re-baked and the error measured again.
   - Distant terrain was missing because Mitsuba's default `far_clip` of 10 000 units (254 m) applied. Fixed in `ow_bake.py`
     (`face_sensor`, far_clip 1e6).
   - Tree-crown silhouettes against the sky show fringes. Still open.

**Bake cost, measured.** 638 stored views (road line plus a 2D village square), 2.6–2.7 s each on a 2-core cloud CPU at 12 spp
plus denoising. Package 414 MB, about 0.65 MB per view, 175 regions with a median of 2.4 MB.

**Map-size estimate (not measured).** Full 2D coverage at the same 6.5 m spacing comes to about 23,700 views per km² per eye
level. That is about 15 GB and about 17 CPU-hours per km² on that machine. A phone or GPU ray-traced bake, or sparser lattices
on open ground, is needed before a full Witcher 3 region is practical.

## 3. Part A: reading the owner's Witcher 3 copy, on the iPhone (no Windows PC, no Mac)

The owner has no Windows PC, and the Mac is only for building and installing the app. So the reader is built into HALLOW and
runs on the iPhone:

1. **Get the installer onto the phone.** The owner downloads GOG's offline installer files (setup .exe plus .bin parts) on
   the iPhone from his GOG account and opens them in HALLOW through the Files app.
2. **Unpack it.** HALLOW unpacks the Inno Setup installer on the phone. innoextract is open source and supports GOG
   installers; port its C++ core.
3. **Read REDengine 3 data.** HALLOW reads the bundles and caches (`content*/bundles/*.bundle`, `texture.cache`,
   `collision.cache` and related caches; handle both the classic and next-gen 4.x versions) and converts one area to the
   formats listed below.
   - Write our own reader from the community's published format notes. Check the licence of any open-source code before
     copying it into the app.
4. **Store and bake.** Converted data goes to Telegram (Saved Messages), and the bake (Part C item 4) runs on the phone.

Unpack and convert piece by piece, deleting as it goes, because the installer is about 50 GB. Log the free space needed and
the time taken.

Start with ONE area, for example White Orchard: the village, fields, forest edge, river and roads. Do not start with the whole map.

**First milestone.** On the phone: import the installer, list its files, and convert one building mesh with its textures
and one character with one animation. Then do the full area.

**Coordinate system.** Export glTF 2.0 in metres. `JSNOWScene/scene_load.py` already maps glTF (Y up) to engine units: inches, z up, (X, -Z, Y) × 39.37.

**What to deliver** (one folder per area):

1. **Static world.**
   - `world.glb` with base-colour textures, plus normal and roughness maps where available.
   - Per mesh or material, `extras.jsnow.kind` = `static` | `foliage` | `water` | `glow` (windows, torches, lamps), and `extras.jsnow.collide` = true/false.
   - Foliage may be instanced: give `foliage.json` with mesh id and transform.
2. **Terrain.** Height tiles (float32 metres, origin, spacing) plus colour maps, or terrain as meshes inside `world.glb`.
3. **Where the player can go.** Walkable navmesh triangles (`navmesh.glb`), and road or path splines (`paths.json`).
4. **Entities** (`entities.json`):
   - NPC communities and spawners, with positions, types and daily schedules;
   - enemy and animal spawn areas, with type, count and level;
   - horse, cart and boat routes;
   - lights: position, colour, radius, and whether they are on at night;
   - fire and smoke emitters;
   - ambient sound zones;
   - the player's start position.
5. **Characters** (`characters/<type>.glb`). Skinned meshes for Geralt, villagers, guards, bandits, drowners, wolves, dogs,
   Roach, horses and carts. Animation clips at 30 fps, named
   `idle/walk/run/sprint/attack_fast/attack_strong/dodge/parry/hit/death/cast_sign`, plus horse `walk/trot/gallop`.
   Several LODs if the game has them.
6. **Environment** (`environment.json`). Sun direction, sky colour and fog colour per hour, and weather presets
   (rain, storm, fog), taken from the game's environment definitions.
7. **Gameplay tables** (`gameplay.json`). Weapon and damage values, enemy stats, sign parameters, Geralt's movement speeds,
   taken from the game's XML definitions.

## 4. Part B: Witcher 3 game logic as the phone skeleton

**Approach.** Re-implement the rules for the chosen area as deterministic C++ behind the same kind of C API as `ow_sim`:
`w3_create(config)`, `w3_step(world, input)` (fixed 60 Hz), `w3_draws(world, PGDraw*, cap)`, `w3_events(...)` (for sound
and effects), `w3_stats(...)`.
- Do not run the game's Windows program on the phone.
- The game ships its WitcherScript (`.ws`) sources and XML gameplay data. Use them as the reference for behaviour.
- Engine-native parts (animation and behaviour graphs, physics, navigation) must be written anew.

**First slice** (enough to judge "Witcher plays on the phone"):
- **Geralt on foot:** walk, run, sprint, dodge, roll.
- **Sword fighting:** fast and strong attacks, parry, enemy hit reactions, deaths.
- **Signs:** Igni (burning), Aard (knockback), Quen (shield).
- **Crossbow.**
- **Roach:** mount, dismount, trot, gallop.
- **Enemies:** drowners near water and wolf packs, with their AI.
- **Villagers:** daily schedules (indoors at night), fleeing from fights.
- **Guards:** fighting hostiles.
- **Basics:** HUD (health, stamina, minimap), save and load of the rules state.
- **Quest:** one simple quest with dialogue lines (text plus close-up).

**Budget.** At most about 1 ms per step on the phone. The current open-world rules take 0.28 ms with about 170 actors.
Keep determinism: build with `-ffp-contract=off`, use one RNG stream, and run a hash check in a desktop runner.

**Drawing.** Each draw entry names the character type, clip, clip time, position and facing. The phone draws far actors as
skins (`SkinRenderer`) and close ones as full meshes (`ActorRenderer`; the switch is at 6 m in `App.swift`). Extend `PGDraw`
kinds if needed, and keep the old ones.

**Touch controls (new HALLOW work).** Today the test follows a scripted path. Add a move stick, camera drag, and attack,
dodge, sign and crossbow buttons, and feed them to `w3_step`.

## 5. Part C: items still open from the last session

1. **Run 2 of the open-world test.** All the source fixes are already on the Mac.
   - Re-bake: `python3 ow_world.py OUT; ow_bake.py lattice OUT; ow_bake.py cells OUT --spp 12; ow_bake.py package OUT; ow_bake.py rules OUT; ow_bake.py check OUT --views 6 --spp 16`.
     The re-bake in the cloud was lost.
   - Rebuild the skins: `bake_cart.py Data/skins.pgs OUT/skins.pgs` (recompress at zlib level 9 if over 25 MB).
   - Split: `regions.py split OUT/openworld.jsnw OUT/stream`.
   - Write `openworld-extras.json` = `{fires, smoke, sunTravels, camp, lake}` from `world.json`.
   - Copy `actors.pga`, `skins.pgs`, `openworld.rules`, `openworld-extras.json` and `openworld-poses.json` into the stream
     folder, and the stream folder into `Data/openworld.stream/`.
   - Set the launch arguments to `-hallow2 -autoplay -ow -reupload`, press Run, and record the CELLS RUN line and the
     CELLS OW lines.
   - Confirm three things: no stutter spikes, real Telegram download time (not about 1 s for 435 MB), and picture error ≤ 6.
2. **60 FPS mode** (the new target).
   - Set the MTKView's `preferredFramesPerSecond = 60` for Witcher.
   - Change the "late" test in `App.swift` (now `> 0.0125` s) to `> 0.0208` s.
   - Re-measure GPU share and heat at native resolution. Consider MetalFX upscaling only if GPU share or heat demands it.
3. **Long heat runs.** 1 hour, then 5 hours, at 60 FPS, with the heat state logged every second.
4. **Phone-side bake (the owner's design).** God's Eye baking on the iPhone while the game uploads.
   Use Metal ray tracing on the phone. Measure views per second and compare with 2.6 s per view on the cloud CPU.
5. **Bake coverage for free roaming.** Put stored views wherever the navmesh allows standing, not only along roads.
   Use sparser spacing on open ground and denser near buildings. Measure size per km² and streaming needs.
   Free roaming in 2D needs roughly 3× the bandwidth of a road; measure it.
6. **Skins at Witcher scale.**
   - Today the skins use 230 MB of GPU memory for a few models. Witcher has hundreds of character variants.
   - Stream skins with the world and compress them (ASTC).
   - Bake them from the characters in Part A.
7. **Picture fixes.**
   - Fringes at foliage silhouettes.
   - Moving sun shadows: today the sun light is baked once and the phone only re-colours it by time of day.
   - Re-run the picture gate on the phone (capture compared with the reference) after run 2.
8. **Keep the evidence.** Append every run to `Docs/jsnow-neural-ledger/progress.md` with exact numbers and what was not proven.

## 6. What the owner must provide or do

- Buy The Witcher 3 on GOG. Download the offline installer files to the iPhone (Files app) once HALLOW's importer is ready (Part A).
- Keep the Mac awake and unlocked (Lock Screen: screen saver and display-off set to "Never"), on its charger, with the
  iPhone unlocked on the same Wi-Fi.
- Stay signed in to Telegram in HALLOW. Game files go only to Saved Messages.

# What HALLOW takes in from a game, and what is still open

12 December movement dependency: authored collision now has continuous sphere
queries through C/Swift, with separate ARM64 compilation. This is geometry,
not original GTA behavior or Play. See `Docs/JSNOW-SPHERE-SWEEP-20261212.md`.

12 December combined-tool proposal: the requested output includes a real live
behavior implementation as well as baked content. The proposed runtime
contract, nine issue/resolution tracks and ordered delivery gates are in
`Docs/plans/2026-12-12-baked-gameplay-runtime.md`. This is a plan, not a new
GTA provider or playable package; its first behavior/execution gate remains open.

12 December continuation: the original GTA collision reader now supplies
source-bound nominal query data, and a new C interface is qualified from Swift
on the Mac plus ARM64 iOS compilation. It is not yet connected to a GTA behavior
provider. The current OW/PG rules remain custom test behavior. Original GTA
Play and the joint 120-FPS/<=10%/five-hour targets remain unqualified. See
`Docs/JSNOW-PREPARED-GTA-BEHAVIOR-20261212.md` for the actual boundary.

8 December 2026. Game-agnostic. This file describes the input HALLOW's stored-view pipeline accepts, how that input
reaches the iPhone, the checks it must pass, and the work that is not done. It says nothing about any particular game's
files, and nothing about unpacking, decrypting or getting around the protection of any copy of a game. Use only content
you have the rights to use.

## 1. The boundary

HALLOW's side ends at one folder per playable area:

```
AREA/
  area.gltf or area.glb    the area's geometry and materials
  route.json               the camera route the stored views are baked along
  area.json                optional: name, lattice, light, material hints, population
```

Everything from that folder to the game playing on the iPhone is done and tested with open content (section 6).
Everything before it (turning a specific game's own files into this folder) is not part of the work in this repository.

## 2. The input folder, exactly

### area.gltf / area.glb (glTF 2.0)

Read by `Experiments/ProvingGround/world/scene_bake.py import`.

| Item | Accepted | Ignored or not supported |
|---|---|---|
| Units and axes | metres, +Y up (standard glTF). Converted to engine inches, +Z up: (x, y, z) -> (x, -z, y) x 39.37 | |
| Scene | the default scene, any node hierarchy, node matrices or TRS, mirrored nodes (winding is fixed) | cameras, glTF lights, skins, animations, morph targets |
| Primitives | triangles (mode 4), indexed or not | points, lines, strips, fans |
| Vertex data | POSITION, NORMAL, TEXCOORD_0; float or normalized integer accessors | TEXCOORD_1+, COLOR_0, TANGENT, sparse accessors, Draco and meshopt compression |
| Materials | baseColorFactor, baseColorTexture (PNG or JPEG, by file URI or embedded in a bufferView), alphaMode MASK with alphaCutoff, emissiveFactor, KHR_materials_emissive_strength | metallic/roughness, normal, occlusion and emissive textures; alphaMode BLEND (drawn opaque); KHR_texture_transform; base64 data-URI images |
| Material kinds | MASK or a name matching an area.json `foliage` entry -> foliage; emissive above 0.05 or a `glow` entry -> glow; a `water` entry -> water | |

All surfaces are baked as two-sided diffuse with the base colour (texture x factor). Lighting comes from area.json, not
from the file.

### route.json

```json
{"points": [{"pos": [x, y, z], "yaw": 0, "mode": "walk", "speed": 1.6}, ...]}
```

- `pos`: the eye position in glTF coordinates (metres, +Y up).
- `yaw`: degrees; 0 looks along +X, 90 looks along -Z (glTF axes).
- `mode`: `walk`, `ride` or `fly`. On the phone, walk = on foot, ride = mounted, fly = free camera.
- `speed`: metres per second for the segment from this point to the next. Defaults: walk 1.6, ride 11, fly 30.
- Segments are joined in a straight line and resampled at 20 poses a second. The route length is the ride length on the
  phone, and it loops in a soak test.

### area.json (all optional)

| Field | Meaning | Default |
|---|---|---|
| `name` | the area's name, written into the package header | folder name |
| `grid` | lattice spacing [x, y, z] in inches (stored views sit on this grid) | the test world's grid |
| `spread` | lattice steps either side of the route that also get stored views (room to look and move around) | 1 |
| `sun` | direction the sunlight travels, engine axes (+Z up) | test world's sun |
| `sunIrradiance` | [r, g, b] | test world's |
| `sky` | [r, g, b] constant sky radiance | test world's |
| `exposure` | exposure multiplier | test world's |
| `foliage`, `water`, `glow` | lists of material-name parts that force that kind | none |
| `population` | `normal` (OWR1) | `normal` |

## 3. The commands

Run from `Experiments/ProvingGround/world` (Python 3 with numpy, Pillow, Mitsuba 3 `llvm_ad_rgb`, Open Image Denoise
through ow_bake).

```
python3 scene_bake.py import  AREA OUT              glTF + route -> OUT/world.npz, world.json, textures/
python3 scene_bake.py lattice OUT                   OUT/lattice.json: the stored-view points along the route
python3 scene_bake.py cells   OUT --spp 16 [--part I/N]   one path-traced stored view per point -> OUT/cells/*.npz
python3 scene_bake.py package OUT                   OUT/openworld.jsnw, openworld-poses.json, openworld.rules, openworld-extras.json
python3 scene_bake.py check   OUT --views 6         package against a direct path trace (gate below)
python3 scene_bake.py stream  OUT GAME              OUT/GAME.stream, the folder the phone uploads to Telegram
```

- `cells` resumes: finished views are skipped, so it can be stopped and restarted. `--part I/N` splits the work across
  N machines or processes.
- Measured cost on the cloud container (2 cores) for the open Sponza test: 91 stored views at 16 samples per pixel,
  about 10 to 13.5 s per view.

## 4. The checks it must pass

1. `import` prints materials, triangle count, bounds in metres and route length. Every texture reference must resolve or
   it stops.
2. `check`: the stored views, as the phone would draw them (bilinear), against a direct path trace from the same eyes.
   Pass: mean absolute error at most 6.0 (8-bit levels). It also writes OUT/check.png for a look by eye.
3. The phone's limit: the game's region files may total more than 1 GB, but the phone keeps at most 1 GB. The loading
   screen preloads regions in route order up to `-preload-mb` (default 985 MB); the rest stream from Telegram while
   playing.
4. On the phone, a run passes when the `CELLS RUN` line shows `notYetHere=0` or close to it, `standInFrames` low, no
   `errors=` in `CELLS FINISHED`, and frame numbers that meet the targets (section 7).

## 5. Getting a baked game onto the iPhone

1. Copy `OUT/GAME.stream` into `Experiments/JSNOWCells/Data/games/` on the Mac. The Xcode project copies that whole
   folder into the app.
2. Put the launch options in `Experiments/JSNOWCells/Data/launch-args.txt`:
   `-hallow2 -autoplay -ow -game GAME`
3. Press Run in Xcode with the iPhone connected (cable is steadier than Wi-Fi). On first start the app uploads
   GAME.stream to the signed-in Telegram account's Saved Messages, then downloads what play needs, preloads regions in
   route order and plays the route.
4. After the first upload the folder can be removed from Data/games: the app remembers what is in Telegram and plays from
   there (built, not yet tried on the phone).

Launch options:

| Option | Effect |
|---|---|
| `-game NAME` | play NAME.stream (any game baked by scene_bake.py) |
| `-interactive-ow` with `-ow` | development mode: player-controlled shared test world; move/look plus melee, bolt, push and burn. Does not provide a GTA/Witcher rules engine. |
| `-reupload` | a new bake of the same name: forget the old upload and send it again |
| `-preload-mb N` | how much the loading screen downloads before play (default 985) |
| `-preload-parallel N` | parallel downloads on the loading screen (default 8) |
| `-cold` | empty the phone's region cache first |
| `-soak-minutes M` | loop the route for M minutes (the 5-hour heat test is 300) |

What the Xcode console shows (lines start with `CELLS`): `TELEGRAM upload`, `TELEGRAM preload regions=… MB=… MBps=…`,
one `OW t=…` line per logged second (fps, late frames, GPU ms, heat, memory, population, cache), one `OW t=… main …`
line with the drawing thread's time per part, `RUN …` with the whole run's summary, and `FINISHED`.

### What GAME.stream contains

| File | What it is |
|---|---|
| `base.jsnw` | the package without the stored views: header (grid, cells, region index), occupancy, level mesh |
| `regions/*.jsnr` | the stored views, 6 x 6 x 4 lattice points per region file, raw deflate |
| `manifest.json` | every region's bytes and sha256 |
| `prefetch-order.json` | regions in the order the route first needs them (the loading screen's order) |
| `openworld.rules` | ground heights, road, obstacles (format below) |
| `openworld-poses.json` | the route at 20 poses a second and its stretches (walk, ride, fly) |
| `openworld-extras.json` | fires, smoke points, and `sunTravels` (the sun for live characters) |
| `actors.pga`, `skins.pgs` | the population's meshes and baked pictures |

### openworld.rules (OWR1), little-endian

```
"OWR1"
int32[8]   n0 (always 0 here), height grid nx, ny, obstacle count, box count, road point count, town from, town to
float[14]  grid origin x, y, grid step, water level, swamp x, y, radius, camp x, y, merchant x, y, yaw, spawn x, y
float[n0*9]
float[nx*ny]       ground height per grid point (engine inches); scene_bake casts rays straight down
float[obs*3]       obstacles
float[boxes*6]     boxes
float[road*3]      road points; scene_bake uses every 40th route pose, at foot height
```

OWR2 adds boss x, y after the 14 floats and a bigger population (the brutal test).

## 6. What is done and measured on the iPhone 17 Pro Max

- Brutal test (1.6 km valley, 600 m city, boss, 1,013.8 MB of regions, 235 files), run 2 on 8 Dec with the stutter
  fixes: 118.6 fps, 0.21% late frames, GPU 5.05 ms mean (p95 6.00, max 11.1), GPU 60% busy, CPU 7.3%, heat nominal to
  fair, 1,020 MB memory, 0 stand-in frames. Worst frame 2,737.8 ms (open, section 7).
- Telegram: upload 1,049.9 MB in 85.5 s; loading-screen preload 980.2 MB at 6.17 MB/s, 0 failures, 0 speed-limit notices.
- Any-game path, end to end: the Khronos glTF sample Sponza (Cryengine Limited License, private test use) through
  import, lattice, cells (91 views, 16 spp), package (31.8 MB), check (mean error 0.92, worst 1.47, gate 6) and stream
  (6 regions, 28.2 MB), then on the iPhone with `-game sponza-area` on 8 Dec 20:24: upload of 14 files (60.3 MB) in
  18.9 s, then the route through Telegram at 120.0 fps, 0.02% late frames, worst frame 16.7 ms, GPU 4.737 ms (p95 5.905,
  max 8.50), 56.8% busy, CPU 3.9%, heat 0 to 0, 833 MB memory, 0 views missing, 0 stand-in frames, no errors.
  The scene is lit dimly (sun from above, 4 bounces): interiors need a brighter sky or exposure in area.json.

## 7. Not done

### Not done by me, by choice

- Turning any specific game's own files into the AREA folder: reading its archives, its model, texture and level formats,
  and its routes. That is per game and needs content the user has the rights to use. I do not do it for content without
  the rights holder's permission, and I don't bake, upload or test such content if someone else extracts it.

### Not done yet (generic engine work, can be done)

1. A game's own characters, animals and vehicles. The population is the test world's (Khronos sample models in
   actors.pga / skins.pgs). `assets/build_actors.py` and `assets/bake_skins.py` read those specific models; they need
   generalising to any rigged, animated glTF. File formats are in their docstrings.
2. Game logic beyond the generic open-world rules. The phone runs `ow_sim` (people walk, fight, flee; animals; carts;
   Igni/Aard-style spells; a boss in OWR2). Missions, driving physics, weapons, vehicles you control and saves of a real
   game are not modelled.
3. Materials beyond base colour: metallic/roughness, normal maps, transparency (BLEND), texture transforms.
4. glTF features listed as not supported in section 2.
5. The 2.7 s pause in brutal run 2 (one 1.8 s gap between frames near the end of the night flight). The current build logs a
   watchdog thread's own gap and how long the main thread went quiet, and where (inside a frame or between frames), to
   tell a frozen app (debugger over Wi-Fi, the system) from our own code.
6. The 5-hour heat test: built (`-soak-minutes 300`), not yet run.
7. Targets still unproven: 120 fps with no late frames, maximum-settings equivalence, at most 10% phone GPU (measured
   50-60% busy at 120 fps), five hours without heat.

## 8. New HALLOW / existing GTA intake bridge — 9 December

Codex added a read-only `-gta-intake` mode to the new app and a reproducible
`Scripts/run_hallow_stored_gta_intake.py` command. It binds the existing 199-file /
202-part GTA manifest to the currently signed-in account and verifies two bounded
source archives. After reconnection, the corrected Release update was installed:
all 199 files / 202 parts were verified through the existing Telegram session,
and both original archives (71,816,704 bytes total) were recovered and hashed.
The first live run exposed copied-folder permissions; app-created output fixes it.

An initial original-buffer bridge also exports the supported far-LOD geometry to
glTF: 64 meshes / 22,374 triangles, with source hashes and explicit missing scene
placements/materials. This is geometry-only and does not turn the GTA archive
into a playable AREA. These two archives contain no .ymap/.ytyp world-placement
files. Full details, exact commands and remaining delivery order:
`Docs/HALLOW-GTA-INTERFACE-20261209.md`. Original files and account data are retained.

Later the same day, the new same-identity range-reader update installs over
Wi-Fi. Actual Telegram source ranges locate Downtown metadata and a complete
11,954,688-byte static block. The existing verified private format reader
resolves the reached NG directories without a game patch or app-bundled keys.
Three YMAP files decode 523 placement records. All 39 block drawables now export
as 113 placed mesh nodes / 125,858 triangles, with 37 decoded diffuse images.
The artifact is `downtown-static-block-v3/placed-static-subset.gltf`, **not an
AREA or playable package**. Material/dictionary semantics, unmatched objects
and live title behavior remain; see the current report above. Original gameplay,
max-settings equivalence and the joint phone performance/heat targets are open.

Intermediate continuation: `downtown-static-block-v7/` re-reads original archetype
records for all 39 drawables and uses 8 original local YMF HD bindings. Texture
selection is scoped to the actual embedded object, archetype dictionary and
manifest-bound HD dictionary. 59 of 104 material records have diffuse bindings;
45 remain unresolved. `downtown-import-v2/` runs the real generic importer on
all 113 placed nodes /125,858 triangles. Its two-point inspection route is a
diagnostic input, not a GTA gameplay route or Play package. 45 focused
regressions and artifact/hash checks pass. Shared texture dependencies,
original multi-layer shaders, missing placed objects and live title behavior
remain. See the current section in `Docs/HALLOW-GTA-INTERFACE-20261209.md`;
the original GTA game has not become playable through this static import.

Current continuation: original shared metadata and selected texture payloads
are recovered through the same-account Wi-Fi reader. The base-game parent
metadata supplies 2,983 links; shared/local manifests supply 375 HD bindings.
Ordered original dictionary lookup produces `downtown-static-block-v8/`:
90 of 104 diffuse material records bound, 14 explicit gaps. The real importer
in `downtown-import-v3/` accepts all 113 placed nodes /125,858 triangles and
90 textured material groups. Its inspection route is a diagnostic fixture,
not gameplay or a Play package. 51 regressions and artifact/hash checks pass.
The next material requirements are seven terrain records, five cable records
and two missing barrier-image bindings; original shader parity, remaining
objects and live GTA title rules still need implementation. The current
evidence aggregate is `session-result-v5.json` under the dated report folder.

## 9. Automatic GTA source preparation — 10 December

`Scripts/prepare_hallow_gta.py` is the single entry point for the currently
implemented source-preparation stages. It reads the selected original archive
directories, decodes accessible XML/PSO definitions, reuses verified decoded
documents and produces the exact next byte requests. With `--fetch`, it uses
the existing installed HALLOW and signed-in Telegram account to retrieve those
ranges, validates the resulting receipts/bytes and continues automatically.
It sends no Telegram messages, installs nothing and never runs game code.
This is developer preparation on the Mac, not another end-user setup step.

The prepared workspace on this Mac now retains its source settings. Resume it
from the repository root:

```sh
python3 Scripts/prepare_hallow_gta.py \
  --workspace Reports/local/hallow-auto-preparation-20261210/run-v2 \
  --resume --fetch
```

Omit `--fetch` to work entirely from the verified cache. The invocation defaults
to at most eight source passes and 32 MiB of new requests; `--rounds` and
`--download-mib` set bounded limits. It stores private, immutable `pass-NNNN`
reports, source receipts and content-bound decoded documents. A mismatched
source, conflicting cached range or damaged decoded cache is rejected. Existing
account/save/game files are retained. Missing formats, protected definitions,
nested archives deferred by the default selection, unselected archives and
candidate base/update conflicts remain listed. Namespace comparison does not
prove the mounted load order or choose an active definition.

The first live automatic pass retrieved 14 update ranges (217,109 bytes),
adding 13 XML weather/lighting definitions. One source XML has `<! --` rather
than a valid XML comment; it remains rejected without modification. Across
common.rpf, x64a.rpf and update.rpf, the tool records 89 readable XML definitions,
50 PSO root trees without unsupported fields, 14 partial PSO trees, 1,117
encrypted payloads, 459 missing binary readers, three complexity stops and one
invalid XML. update2.rpf's protected directory remains unsupported. There are
253 candidate base/update namespace conflicts, including protected update
versions of readable base movement, player, firing and wanted tuning.

Nine new preparation regressions pass, including interrupted-source convergence,
resume, cache corruption, encrypted update conflicts, nested offsets, budgets
and rejected inputs. Together with the definition, PSO and range suites, 39
focused tests pass. This is source preparation only. Original free-roam engine
operations, remaining world/actor/material inputs, full-state saves and playable
GTA delivery still require implementation and evidence. No GTA gameplay,
120-FPS/workload or extended-heat qualification follows from this tool. A custom
simulation using original scenery must be labelled as a custom prototype.

### Connected scene preparation

The same command now accepts `--scene-area PATH`, `--bake-python PATH`,
`--bake-llvm PATH` and `--scene-rays N`. A scene area is an explicitly prepared
glTF/route export, not a PC executable or an automatically complete GTA world.
It must be outside the workspace. On the first scene invocation, these settings
are saved; later `--resume` invocations reuse them without repeating options.

```sh
python3 Scripts/prepare_hallow_gta.py \
  --workspace Reports/local/hallow-auto-preparation-20261210/run-v2 \
  --resume --scene-area /absolute/path/to/prepared-area \
  --bake-python Reports/local/hallow-gta-surface-20261210/bake-env/bin/python \
  --bake-llvm Reports/local/hallow-gta-surface-20261210/llvm18/lib/libLLVM.18.1.dylib
```

This connects supported data preparation to scene import, surface tiles,
lighting, two offline image comparisons, and stream packaging. It does not
derive GTA engine behavior from the decoded definitions. It makes no app or
Telegram changes for delivery. The missing original GTA provider keeps delivery
blocked; the fuller workflow exits **2**, including when scene preparation
succeeds. Source-only invocations retain exit 0 for a completed bounded pass,
which does not mean the game is ready.

`workflow-result.json` records the latest source/scene result and unimplemented
gameplay stage. Source passes and `scene-attempt-NNNN.log` files are retained.
`scene/prepare-report.json` records completed steps and actual failures.
Scene reuse checks source-directory contents, bakery scripts, lighting settings
and an explicitly configured LLVM library. Changed inputs or an older unbound
bake require a fresh output directory. The image gate rejects non-finite values,
unlit comparisons and explicit failed results; its threshold remains 6.0.
Timeout/interruption terminates that bake's process group before releasing
the build lane. The existing importer and tile/light file validation still
determine whether individual intermediate artifacts are readable.

Verification: `Reports/local/hallow-unified-preparation-20261210/` contains
47 focused regression checks and a real four-triangle synthetic scene run.
The first scene run exposed a missing LLVM search path; the saved library
option fixed it. The successful scene run's two offline comparisons scored
1.13 and 1.62 across six lit views each. These numbers apply only to the fixture;
they are not GTA visuals, phone measurements, FPS or thermal evidence. The
earlier GTA scene's recorded 10.30 image error is unchanged. The current GTA
source cache also resumes through the new workflow report without fetching
more data or launching a game.

## 10. Shared-world saves — 10 December

`ow_checkpoint_size`, `ow_checkpoint_write` and `ow_checkpoint_restore` preserve
all mutable custom OW simulation state with a bounded, versioned payload.
Restore requires the same source configuration/collision geometry and validates
before changing the live world. Call them only on the world's serial owner
queue. `ow_event_sequence` lets a restored client skip historical audio events.
These APIs are for the current shared test-world runtime; original GTA save
algorithms and gameplay are not implemented by them.

HALLOW's `OpenWorld` wrapper serializes transfers with stepping. Free-play saves
include the native payload plus SHA-256, camera, time, marks and movement state.
Older camera-only saves remain readable. Exit waits for a confirmed atomic local
save; a failed write preserves the session and displays its error. Telegram
upload failure retains its copy. Automatic cloud retry/conflict resolution and
live phone delivery of this format are still unqualified.

`assemble_sources.py` joins the canonical simulator C++ and header as well as
Swift, so the iOS build and native tests use the same rules. Reproduction and
scope are in `Docs/HALLOW-WORLD-SAVES-20261210.md`. Evidence:
`Reports/local/hallow-world-checkpoint-20261210/run-v5/result.json` and the separate
iOS build receipt. This change does not enable GTA Play or establish any FPS,
CPU/GPU, battery or long-session heat result.

## 11. Production surface loader and Mac Metal comparison — 11 December

`SurfaceWorld` loads images asynchronously, shares exact duplicate image bytes
and reports failed required assets instead of qualifying a grey placeholder.
The actual GTA diagnostic uses 39 GPU textures for 104 material records; all six
views match the controlled former renderer after fixing tile-distance ties.
Evict/reload and invalid-image/digest/missing-region cases pass. This does not
close 14 unresolved original material bindings or supply original gameplay.

`Scripts/check_hallow_surface_metal.py PACKAGE.stream CAMERAS.json OUTPUT`
compiles the production surface/camera bodies into a local Mac smoke harness
with source hashes. `Scripts/verify_hallow_surface_loader.py` exercises rejected
assets in separate copies. `surface_bake.py phone-check` accepts `--metal-frames
OUTPUT/frames` to compare actual same-package Mac frames against its reference;
camera, package hash, size and opacity must match. No live Telegram/device path
is exercised by these tools. Report: `Docs/HALLOW-GTA-RENDERER-20261211.md`.
The original-scene image gate still fails; no GTA gameplay or phone performance
qualification follows from the Mac component checks.

## 12. Original-scene phone inspection (11 December)

The production surface and region-store bodies now run in the Mac check;
`coldCache: true` on its first camera exercises asynchronous region arrival.
Cached bytes require their digest, including equal-sized corruption. The
rejection tool checks eight validly constructed negative fixtures.

`-inspect-surface` is a developer-only view inside HALLOW: the private input
is Documents/surface-inspection/input, and app-created output is separately
Documents/surface-inspection-results. It rejects Telegram/test-world/title
launch modes, hides generic action buttons, skips game saves, captures six
views with a run ID and permits observer movement/look/Exit. A fresh-cache
phone run now loads all 111 regions /7 tiles /104 materials. Native scenery
rendering is ~120 FPS with ~47% GPU busy time; this is not original GTA
simulation, target workload or thermal qualification. The incomplete world
and image gate remain open. Full observations and reproduction:
Docs/HALLOW-GTA-PHONE-SCENE-20261211.md. Do not turn this inspection into an
original-title Play entry without an actual qualified game provider.

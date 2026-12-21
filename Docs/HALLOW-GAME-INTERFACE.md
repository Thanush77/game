# What HALLOW takes in from a game, and what is still open

9 December 2026. Game-agnostic. This file describes the input HALLOW's bake pipelines accept, how that input reaches the
iPhone, the checks it must pass, and the work that is not done. It says nothing about any particular game's files, and
nothing about unpacking, decrypting or getting around the protection of any copy of a game. Use only content you have
the rights to use.

## 1. The boundary

HALLOW's side ends at one folder per playable area:

```
AREA/
  area.gltf or area.glb    the area's geometry and materials
  route.json               the camera route (the judged ride; also where play starts)
  area.json                optional: name, light, material hints, surface-light settings
```

Everything from that folder to the game playing on the iPhone is done. Everything before it (turning a specific game's
own files into this folder) is not part of the work in this repository.

Two ways to bake an area:

| | Surface light (recommended) | Stored views (first engine) |
|---|---|---|
| Where the camera can go | anywhere (free play) | along the route, about one lattice step either side |
| Storage grows with | the area of the surfaces | the space the camera moves through |
| Light per pixel on the phone | one light-atlas look-up | up to six stored views |
| Textures | the area's own, at up to `textureMax` | baked into the views |
| Script | `surface_bake.py` | `scene_bake.py lattice / cells / package` |

## 2. The input folder, exactly

### area.gltf / area.glb (glTF 2.0)

Read by `Experiments/ProvingGround/world/scene_bake.py import` (both ways start here).

| Item | Accepted | Ignored or not supported |
|---|---|---|
| Units and axes | metres, +Y up (standard glTF). Converted to engine inches, +Z up: (x, y, z) -> (x, -z, y) x 39.37 | |
| Scene | the default scene, any node hierarchy, node matrices or TRS, mirrored nodes (winding is fixed) | cameras, glTF lights, skins, animations, morph targets |
| Primitives | triangles (mode 4), indexed or not | points, lines, strips, fans |
| Vertex data | POSITION, NORMAL, TEXCOORD_0; float or normalized integer accessors | TEXCOORD_1+, COLOR_0, TANGENT, sparse accessors, Draco and meshopt compression |
| Materials | baseColorFactor, baseColorTexture (PNG or JPEG, by file URI or embedded in a bufferView), alphaMode MASK with alphaCutoff, emissiveFactor, KHR_materials_emissive_strength | metallic/roughness, normal, occlusion and emissive textures; alphaMode BLEND (drawn opaque); KHR_texture_transform; base64 data-URI images |
| Material kinds | MASK or a name matching an area.json `foliage` entry -> foliage (sways in the wind); emissive above 0.05 or a `glow` entry -> glow (lit at night); a `water` entry -> water (reflects the sky) | |

All surfaces are baked as two-sided diffuse with the base colour (texture x factor). Lighting comes from area.json, not
from the file. Texture coordinates are used as glTF defines them (v runs down the image).

### route.json

```json
{"points": [{"pos": [x, y, z], "yaw": 0, "mode": "walk", "speed": 1.6}, ...]}
```

- `pos`: the eye position in glTF coordinates (metres, +Y up).
- `yaw`: degrees; 0 looks along +X, 90 looks along -Z (glTF axes).
- `mode`: `walk`, `ride` or `fly`. On the phone, walk = on foot, ride = mounted, fly = free camera.
- `speed`: metres per second for the segment from this point to the next. Defaults: walk 1.6, ride 11, fly 30.
- Segments are joined in a straight line and resampled at 20 poses a second. The route is the judged ride; free play
  starts where the route starts (or where the last save was).

### area.json (all optional)

| Field | Meaning | Default |
|---|---|---|
| `name` | the area's name, written into the package header | folder name |
| `sun` | direction the sunlight travels, engine axes (+Z up) | test world's sun |
| `sunIrradiance` | [r, g, b] | test world's |
| `sky` | [r, g, b] constant sky radiance | test world's |
| `exposure` | exposure multiplier (interiors usually need more than open land) | test world's |
| `foliage`, `water`, `glow` | lists of material-name parts that force that kind | none |
| `population` | `normal` (OWR1) | `normal` |
| `tileM` | surface light: tile size in metres (the unit of streaming) | 48 |
| `texelCm` | surface light: light-atlas texel size (8 for rooms, 20-25 for a city) | 8 |
| `textureMax` | surface light: largest texture side sent to the phone | 1024 |
| `grid` | stored views: lattice spacing [x, y, z] in inches | the test world's grid |
| `spread` | stored views: lattice steps either side of the route | 1 |

## 3. The commands

Run from `Experiments/ProvingGround/world` (Python 3 with numpy, Pillow, Mitsuba 3 `llvm_ad_rgb`, Open Image Denoise
(`pyoidn`) and, for surface light, `xatlas`).

Surface light:

```
python3 scene_bake.py   import AREA OUT              glTF + route -> OUT/world.npz, world.json, textures/
python3 surface_bake.py tiles  OUT                   split into tiles; lay out each tile's light atlas (xatlas)
python3 surface_bake.py light  OUT [--rays 64] [--part I/N]   path-trace each tile's light atlas and light probes (resumable)
python3 surface_bake.py check  OUT --views 6         light atlas x albedo against a direct path trace
python3 surface_bake.py stream OUT GAME              OUT/GAME.stream: what the phone uploads to Telegram
python3 surface_bake.py phone-check OUT GAME         the uploaded folder alone, drawn with the phone shader's formula
```

Stored views:

```
python3 scene_bake.py lattice OUT | cells OUT --spp 16 [--part I/N] | package OUT | check OUT --views 6 | stream OUT GAME
```

- `light` and `cells` resume: finished tiles or views are skipped. `--part I/N` splits the work across N machines.
- Measured on the cloud container (2 cores), the open Sponza test (8,108 m2 of surfaces, 262,267 triangles):
  - surface light: 4 tiles, 1.34 million light texels at 8 cm, 64 rays each: about 4 minutes; stream 19.3 MB
    (tiles and the area's own textures at 1024);
  - stored views: 91 views at 16 samples per pixel, 10 to 13.5 s each (15 to 20 minutes); stream 28.2 MB, and the
    camera must stay near the route.

## 4. The checks it must pass

1. `import` prints materials, triangle count, bounds in metres and route length. Every texture reference must resolve or
   it stops.
2. `check` (both ways): the bake as the phone draws it against a direct path trace from the same eyes. Pass: mean
   absolute error at most 6.0 (8-bit levels). Pictures in OUT/check.png or OUT/surface/check.png.
3. `phone-check` (surface light): reads only OUT/GAME.stream and draws it with the phone shader's formula (texture as
   sent, light atlas, sun, tone curve). Pass: mean at most 6.0. This catches anything lost between the bake and the phone.
4. The phone's limit: a game's files may total far more than 1 GB, but the phone keeps at most 1 GB. The loading screen
   preloads in order (nearest the start first) up to `-preload-mb` (default 985 MB); the rest streams from Telegram while
   playing, nearest first and 4 s ahead of the camera.
5. On the phone, a run passes when `CELLS RUN` shows `notYetHere=0` or close, no `errors=` in `CELLS FINISHED`, and for
   surface light `CELLS SURFACE … framesMissingTiles` stays near 0 and `tileErrors=0`.

Sponza results (9 Dec): surface `check` mean 1.50 (worst 2.67), `phone-check` mean 1.58 (worst 2.68); stored-view
`check` mean 0.92 (worst 1.47). Re-baked the same evening with distance-coded sun shadows: `check` mean 1.30 (worst 2.36),
`phone-check` mean 1.38 (worst 2.34), 19.5 MB. Two of the six check views are almost black (one eye inside a wall, one
dark corner) and score about 0, which flatters the mean: over the four lit views `check` went from 2.23 to 1.93 and
`phone-check` from 2.36 to 2.06. Both checks now report this as `meanLitMAE` and must pass it too.

Scale test (9 Dec, cloud, 2 CPU cores): a synthetic 300 m x 300 m city block (49 buildings 8-40 m tall, 690 triangles,
262,604 m2 of surface) at 25 cm texels in 48 m tiles: 49 tiles, 6.82 million texels, light 4 min 56 s, stream 18.5 MB,
`check` mean 1.28 (worst 1.99), `phone-check` mean 1.45 (worst 1.74). With plain sun reach the same bake took 4 min 29 s
and scored 1.67 (2.76) and 1.88 (2.98), with stair-stepped shadow edges. Storage and bake time grow with the area of the
surfaces, not the ground: this block is plain boxes, and a real city has far more surface per square kilometre.

## 5. Getting a baked game onto the iPhone

1. Copy `OUT/GAME.stream` into `Experiments/JSNOWCells/Data/games/` on the Mac, with `actors.pga` and `skins.pgs`
   (the population) beside its files. The Xcode project copies that whole folder into the app.
2. Put the launch options in `Experiments/JSNOWCells/Data/launch-args.txt`: `-hallow2 -autoplay -ow -game GAME`
3. Press Run in Xcode with the iPhone connected (cable is steadier than Wi-Fi). On first start the app uploads
   GAME.stream to the signed-in Telegram account's Saved Messages, preloads, plays the judged route and then, for a
   surface-light game, carries on as free play.
4. After the first upload the folder can be removed from Data/games. A phone that has never seen the game (another phone,
   or after a reinstall) finds it again in Saved Messages by the files' captions ("HALLOW · name") and plays it.

Launch options:

| Option | Effect |
|---|---|
| `-game NAME` | play NAME.stream (any game baked by either script) |
| `-free` | skip the judged ride and start free play at once (surface light) |
| `-render-scale S` | MetalFX: draw at S x the screen's resolution and sharpen up (default 0.7, surface light) |
| `-no-metalfx` | draw at the screen's own resolution |
| `-reupload` | a new bake of the same name: forget the old upload and send it again |
| `-preload-mb N`, `-preload-parallel N` | loading-screen budget (default 985 MB) and parallel downloads (default 8) |
| `-cold` | empty the phone's cache first |
| `-soak-minutes M` | loop the route for M minutes (the 5-hour heat test is 300) |
| `-gpu-probe` | measuring only: leave out one part of the frame at a time (10 s each) and log `CELLS PROBE` lines |
| `-gpu-ramp` | measuring only: draw the level 1, 2, 4 ... 128 times a frame (10 s each) to find the real GPU headroom |

Free play: left thumb or a controller's left stick moves, right thumb or right stick looks, a controller's left stick
press or left trigger sprints, A jumps (Xbox, PlayStation and MFi controllers). The level's own triangles stop the player;
floors carry them, with steps up to 0.45 m. Day and night run a 15-minute cycle with the weather of the test world. The
game saves on the phone every 15 s and to Telegram every 5 minutes and on exit (`GAME.save/SECONDS.json`); the newest save,
from either place, is where play resumes. Scorch marks that fire leaves on the ground are kept in the save.

What the Xcode console shows (lines start with `CELLS`): `TELEGRAM upload`, `TELEGRAM preload …`, `TELEGRAM index rebuilt`,
`SURFACE level tiles=… materials=…`, `METALFX spatial W x H -> W x H`, one `OW t=…` line per logged second (fps, late
frames, GPU ms, heat, memory, population), one `OW t=… main …` line with the drawing thread's parts and the watchdog
(`watchdogGapMs`, `mainHangMs`, `hangIn`), `SURFACE t=… tilesLoaded tilesDrawn triangles framesMissingTiles tileErrors
drawn metalfx free eye`, `RUN …`, `FINISHED`, then `FREE start …` when free play begins.

### What GAME.stream contains (surface light)

| File | What it is |
|---|---|
| `base.jsnw` | header with `surface` (tiles, materials, sun, sky, exposure) and the region list; the level's triangles for the rules |
| `regions/tX_Y.jsnr` | one tile (`JSNT`): vertices (float32 position, normal, texture uv, light uv; 40 bytes), uint32 indices, draws per material (opaque first), light atlas (RGBA16F), probes (float16) |
| `regions/matNNN.jsnr` | one material's texture: JPEG, or PNG with the alpha cut-out |
| `manifest.json` | every region's bytes and sha256 |
| `prefetch-order.json` | tiles nearest the start first, each followed by its materials |
| `openworld.rules`, `openworld-poses.json`, `openworld-extras.json` | rules (below), the route, fires/smoke/sun for live characters |
| `actors.pga`, `skins.pgs` | the population's meshes and baked pictures |

A stored-view stream has `base.jsnw` with the views' index, `regions/*.jsnr` holding stored views (6 x 6 x 4 lattice
points each), and the same other files.

### Tile file (JSNT), little-endian

```
"JSNT" | uint32 version 1 | uint32 header length | header JSON | blobs (raw deflate)
header: name, bounds [[x,y,z],[x,y,z]], vertices {count, stride 40, blob [offset, length, inflated]},
        indices {count, blob}, draws [{material, first, count}], light {width, height, format rgba16f, blob},
        probes {count, layout "float16 x y z sun, +x -x +y -y +z -z rgb", blob}
```

Light atlas texel: rgb = irradiance that is not the sun's own direct light (sky and every bounce), a = sun reach.
Phone colour = tone(albedo / pi x (rgb x sky(t) + sunIrradiance x sun(t) x max(0, n.l) x sun) x exposure).

When the surface header has `"sunCode": "distance"` (every bake since 9 Dec evening), a is the signed distance to the
nearest shadow edge, measured from up to 4 x 4 sun rays per texel: 0.5 on the edge, 1 at two texels or more into the
sunlight, 0 as far into the shade. The phone takes sun = smoothstep(0.5 - w, 0.5 + w, a) with w = max(fwidth(a), 0.06),
so shadow edges stay straight and sharp at any texel size instead of breaking into texel-sized stairs. Without
`sunCode`, a is plain reach (0 to 1) and is used as it is.

Split light (9 Dec night, `compact_light.py`; `surface_bake.py stream` writes it by default, `--light rgba16f` for the old
format): the tile's `light` section is `{format "split-rgb9e5-r8", width, height, indirect {width, height, format rgb9e5,
blob}, sun {width, height, format r8, blob}}`. Indirect light (rgb) is RGB9E5 (Metal `.rgb9e5Float`), the sun term is
8-bit (`.r8Unorm`, a x 255), both sampled with the same light uv: 8 -> 5 bytes a texel on the GPU. The phone reads both
formats per tile; the surface header carries `lightFormat`, and the console line `CELLS SURFACE level ... light=` shows it.
`compact_light.py convert SRC.stream DST.stream` converts a finished game without re-baking (always to a new game name);
`compare` gives the atlas-level error; `verify` checks every region against the manifest. `--half` (indirect at half
resolution, 8 -> 2 bytes) needs atlases with at least 4 texels between charts; the 9 Dec bakes have 2 and failed it.

### openworld.rules (OWR1), little-endian

```
"OWR1"
int32[8]   n0 (always 0 here), height grid nx, ny, obstacle count, box count, road point count, town from, town to
float[14]  grid origin x, y, grid step, water level, swamp x, y, radius, camp x, y, merchant x, y, yaw, spawn x, y
float[n0*9]
float[nx*ny]       ground height per grid point (engine inches): rays straight down from 2 m above the highest walked point
float[obs*3]       obstacles
float[boxes*6]     boxes
float[road*3]      road points; every 40th route pose, at foot height
```

OWR2 adds boss x, y after the 14 floats and a bigger population (the brutal test).

## 6. What is done and measured on the iPhone 17 Pro Max

- Brutal test (stored views; 1.6 km valley, 600 m city, boss, 1,013.8 MB of regions, 235 files), run 2 on 8 Dec:
  118.6 fps, 0.21% late frames, GPU 5.05 ms mean (p95 6.00, max 11.1), GPU 60% busy, CPU 7.3%, heat nominal to fair,
  1,020 MB memory, 0 stand-in frames. Worst frame 2,737.8 ms (open, section 7).
- Telegram: upload 1,049.9 MB in 85.5 s; loading-screen preload 980.2 MB at 6.17 MB/s, 0 failures.
- Stored-view Sponza through Telegram (8 Dec 20:24): 120.0 fps, 0.02% late, worst 16.7 ms, GPU 4.737 ms, 56.8% busy,
  heat nominal throughout, no errors. (That bake had its textures upside down; fixed on 9 Dec.)

## 7. Not done

### Not done by me, by choice

- Turning any specific game's own files into the AREA folder: reading its archives, its model, texture and level formats,
  and its routes. That is per game and needs content the user has the rights to use. I do not do it for content without
  the rights holder's permission, and I don't bake, upload or test such content if someone else extracts it.

### Built on 9 December, not yet run on the phone

Surface light (drawing, streaming of tiles and materials, collisions), free play, game controllers, contact shadows and
probe light for the live characters, scorch marks, saves in Telegram, finding a game again in Saved Messages from another
phone, MetalFX upscaling. All are in the app source and wait for one build and one phone run.

### Not done yet (generic engine work)

1. A game's own characters, animals and vehicles. The population is the test world's (Khronos sample models).
   `assets/build_actors.py` and `assets/bake_skins.py` need generalising to any rigged, animated glTF.
2. Third-person camera with a player body (free play is first person).
3. Game logic beyond the generic open-world rules (`ow_sim`): missions, driving, weapons, a real game's saves.
4. Materials beyond base colour: metallic/roughness, normal maps, transparency (BLEND), texture transforms.
5. A dedicated TV picture. iOS mirrors the phone to a TV over USB-C or AirPlay as it is; a separate full-resolution TV
   picture with the phone as the controller is not built.
6. The 2.7 s pause in brutal run 2. The app logs a watchdog thread's own gap and how long the main thread went quiet,
   and where, to tell a frozen app (debugger over Wi-Fi, the system) from our own code. Needs a run on the cable.
7. The 5-hour heat test: built (`-soak-minutes 300`), not yet run.
8. Targets still unproven: 120 fps with no late frames in free play, maximum-settings equivalence, at most 10% phone GPU
   (stored views measured 50-60% busy at 120 fps; surface light with MetalFX not yet measured), five hours without heat.


## One tool: hallow_game.py (9 Dec night)

`Experiments/ProvingGround/world/hallow_game.py`: `prepare AREA OUT GAME [--rays N] [--part I/N] [--half]` runs import,
tiles, light (resumable, splittable), check, stream (split light), phone-check and verify, and stops at the first failure
(picture gate meanLitMAE <= 6.0). `install OUT/GAME.stream [--replace]` copies a verified game into the app, sets
`launch-args.txt` and runs `preflight`. `preflight` checks every shipped game against its manifest, the launch game's
files and header, that CellsApp.swift is assembled, free disk (5 GB minimum) and open build lanes. Run it before every Run.
area.json `atlasPadding` (default 2) sets texels between light charts; 4 or more allows `--half` / `stream --light split-half`.

## Measured on the iPhone, 10 Dec 2026 (surface light, Sponza)

First phone run: 119.9 fps, 0.05% late frames, GPU 5.55 ms (66% busy), CPU 6.6%, heat 0, 829 MB, no tile errors, save
written to Telegram. The GPU ms does not move when parts of the frame are left out (`-gpu-probe`): the GPU lowers its clock
when work is light. Real headroom (`-gpu-ramp`): 32 full copies of the level per frame still run at 120 fps (GPU 6.3-7.0 ms);
128 copies run at about 30 fps. Details: jsnow-neural-ledger/progress.md, 10 Dec.

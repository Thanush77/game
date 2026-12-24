# SALTLINE: gap list against the target frame (full kilometre)

22 December 2026, from 09:29 IST. Andrew's direction: no single frame any more; work on the graphics of the whole
kilometre, inside the box (120 fps, low GPU, low heat), and on the car ("the wheels are spinning like shit"; "everything
real car games need"). Target: his frame `77db66bd-image.png` (sunset sea on the left, palms, jungle and rock on the right,
wet road, chevron signs, galvanised rails, gloss black car with droplets, spray, red streaks in the wet road).

Nothing in this file is a result until a line says "measured on the phone".

## Update: 22 December, 11:45 IST (what is measured, what is only built)

Andrew's direction since 11:20: better than his target picture, every tiny detail, and the level of realism of the
dash-camera clip he sent (a camera inside the car, power lines, signs, patched road, traffic, big clouds), on our own
coast, not that highway. The atlas PDF (36 workstreams, 406 tasks) is the checklist.

**Measured on the iPhone (build of 11:28, level run 12, 2868 x 1320, HTTP test path):**

| region | target mean / p95 | ours at 8 s | note |
|---|---|---|---|
| sky | 0.37 / 0.79 | 0.46 / 0.59 | still too bright and too flat: no bright cloud edges (run 15 brings a photographed cumulus sky) |
| jungle, right | 0.085 / 0.24 | 0.084 / 0.24 | tone matches; the detail does not yet (real leaves come with run 14) |
| road, near | 0.19 / 0.49 | 0.23 / 0.83 | in range (a puddle carrying the sun's path is in this frame) |
| road, far | 0.31 / 0.67 | 0.35 / 0.61 | in range |
| sea | 0.46 / 0.81 | 0.51 / 0.87 | in range (was 0.33) |
| left verge | 0.30 | 0.27 | in range |
| rail, right | 0.25 | 0.18 | a little dark |

- The wet road mirrors the palms, the jungle and the sky's glow (the cube of the car's surroundings); water stands in the
  wheel ruts and at the edges, not in sheets. Seen in frames.
- Instruments as in a finished game (map with the car on it, clock and metres to go, real frame rate, camera button,
  glass controls with icons): seen in `hud-shot.jpg` (the frame with the instruments drawn over it, written once a run).
- Sound, tyre tracks, the timed sprint: compiled and running without a crash; the sound has not been heard by me, the
  tracks are not visible in the frames taken so far, the sprint needs a hand on the phone.
- Frame rate 118 to 120; GPU time 7.7 ms a frame at 11:08 and 10.5 ms in one reading at 11:33 (denser level, more
  shading, spray). **The 20% box is not met** (this is 90% and more by our meter). `-copies 2` reads 14.9 ms, so the
  level's own drawing is roughly 5 to 7 ms of it. Cost work comes after the picture.
- Lap means of GPU time (`gpuMsLaps`) are not in yet: every run since they were added ended early.

**Why runs end early:** the iPhone is also the phone Andrew chats from. When he opens another app the game stops (its
status clock stops with it, no crash report is written). Frames at odd side angles are his finger on the screen. A run
is only a measurement if `laps` reaches 2.

**Built, not yet seen on the phone:** the dash camera inside the car and its lens look (`-cam 4`), the nose camera's
lens, power lines (need run 15's poles), speed and gear moved under the steering arrows.

**Levels:** run 12 is on the phone (jungle wall, palms both sides, chevrons, clean asphalt). Run 14 (worn and mended
road, rail reflectors, speed and bend signs, kilometre stones, four boats, banana and taro as real leaves) is exported
and in its light bake. Run 15 (photographed cumulus sky `kloppenheim_06_puresky` with no painted cloud or second sun,
power-line poles, mended squares, oil stains, blown leaves, more rock) is started. Run 13 was cancelled (run 14 holds
all of it).

**Storage:** Telegram-only storage is written and compiles; the test app has never been signed in to Telegram, and
Andrew signs in himself. Until a level is worth keeping, tests use the HTTP path (`NO_TELEGRAM` in the lane folder).

**Open, in order:** dash-camera frame; lap means with a quiet phone; run 14 on the phone; run 15 on the phone (sky,
wires); other cars on the road; guardrail bolts and weathering; a town on the far shore that is more than dots;
GPU cost.

## Where the last real frame stood (iPhone, 09:03 build, level run 8; region means 0-1)

| region | target mean / saturation | ours | what is wrong |
|---|---|---|---|
| sky | 0.31 / 0.52 | 0.35 / 0.69 | too orange and too saturated; target has grey-blue cloud above the glow |
| sea, left verge | 0.35 / 0.40 | 0.38 / 0.46 | close; a cyan spark on the sea (colour fold-over in the camera pass) |
| right verge | 0.17 / 0.59 | 0.13 / 0.68 | flat cut-out fir trees 30 m back, lime where lit; target: jungle from the rail up, rock, palms |
| road | 0.26 / 0.40 (p95 0.64) | 0.20 / 0.57 (p95 0.36) | an even orange wash; target: dark wet asphalt, bright mirror patches, visible grain |
| car | 0.18 / 0.31 | 0.32 / 0.38 | too bright, mirrors only the sky (reads as plastic); parked at the road's cut end |

## What was changed for it

In the level (cloud bake, run 12 of `saltline-area.yml`, started 09:42 IST):
- jungle wall on the hillside from the rail up: calathea and anthurium (big leaves), ferns, shrubs, pachira, island trees
  5 to 15 m tall, tree_small_02, palms on both sides; rock faces in the slope; rocks on the waterline;
- no firs, no streetlights (the target has none);
- chevron signs on the outside of the two bends (the road's tightest bend is 430 m round), 12 signs;
- every plant and rock face kept behind the rail by its own width (plants had been landing on the shoulder);
- no stones on the asphalt; a few small ones on the shoulder;
- plant cards: three per plant 60 degrees apart, each with its own picture, ambient occlusion painted in;
- sun at 5 degrees (above the far hills).

In the engine (written, in git, **not yet compiled or run on the phone**: the Mac was offline from about 09:30 IST):
- plants on cards lit as rounded crowns: a sunlit side and a shaded side (`Surface.swift`, `m.card`);
- wet asphalt: soft sheen broken by the stones, sharp mirror where water stands, more standing water; grain of asphalt and
  soil near the camera;
- air glowing toward the low sun (haze thicker that way); shafts of light from the sun in the camera pass;
- cooler, less saturated upper sky; less saturated grade; colours clamped before the grade (the cyan spark);
- reflective chevron signs;
- car: mirrors its real surroundings (a 256 cube of the level and sky round the car, one face a frame); tree shade passes
  along the body nose to tail; long low-sun shadow on the road; darker gloss;
- wheels: each its own speed (wheelspin from a standing start, anti-lock under hard braking); drawn turn per frame eased
  under a fifth of a radian so a 120 Hz screen never shows them standing still or running backwards; spokes blurred at speed;
- drivetrain: six gears, revs, automatic box with kick-down and cruising up-shifts, traction control, engine braking,
  a nod of the nose on each gear change; rev bar under the speed.
  Checked in a Python copy of the car model (`/tmp/carsim.py`, not kept): 0-100 km/h 4.1 s, 0-200 9.1 s, top speed 311 km/h
  at the limiter, gears change at 87, 122, 160, 202, 245 km/h, no hunting between gears, steady at 90 km/h in third.

## Still open

- Build and run all of the above on the phone; fix what does not compile or look right; real frames and numbers.
- Headroom inside the box: `-copies 4` and `-copies 8` (the level drawn 4 and 8 times a frame) once the build runs.
- Real 3D trunks and branches near the road (cards stay flat close up); waves breaking on the shore rocks; more animals;
  engine sound; skid marks; Telegram as SALTLINE's storage; a five-hour heat run.

## Update: 22 December, 13:00 IST (what was found and changed since 11:45)

Andrew's bar, restated by him at 11:57 to 12:39: GTA 6 / Forza Horizon 6 level or better, inside the box, everything worked on
at once (car, wheels, physics, road, trees, light, sky, sun), no excuses, engine upgraded when the phone is short of speed.

Found on the phone and in the cloud previews:
- **Two suns**: the old backdrop held a painted sun disc 5 degrees off the lighting sun (the disc stood 2.5 km from one point,
  the picture was taken from another). Worse, the sky photograph itself was turned the wrong way (wrong sign and half a turn
  in `p50_sky.py`): its own sun stood about 125 degrees from the game's sun. Hidden until today by the painted disc.
  Fixed: `mp.inputs['Rotation'] = (0.5 - u) * 2pi - atan2(sun.y, sun.x)`; the sun is found within 13 degrees of the horizon.
- **Far world**: was a flat brown wall 9 degrees tall with a cliff where two rules met, and 700 lamps over the water that read
  as glitter. Now ranges one behind another fading into the sky's own colour (read from a soft copy of the sky at 3 degrees up),
  islets in the bay, no lamps, the sea a ring of faces out to 45 km (one 90 km face did not draw). Preview: `far_preview.py`,
  workflow `saltline-far.yml` (push `Experiments/SaltlineBake/FAR`), results in `area-results/far-N/`.
- **The far world shook**: turning shake on the chase camera (0.13 degrees at 5 to 8 Hz) and the car's raw forces moving the
  eye. Removed; forces eased; look point on the camera's own heading.
- **Plants as paper cut-outs** (12:03 build): the wet-leaf shine used the made-up round normal of cards. Cards now get a faint
  shine only.
- **Plants on cards** are the main reason the verge reads as flat. `parts/p37_plantmesh.py` carries scanned plants as real
  geometry in three ways (as scanned, edges collapsed, twig faces with the wood collapsed apart); close preview
  `models_preview.py` / `saltline-models.yml` (push `MODELS`), results in `area-results/models-N/`. Level build 16 places them
  (3c in `p90_area.py`): trees to 34 m, small plants to 18 m, grass to 7.6 m, 1.5 M + 2.2 M triangles; trees keep their cards
  as far stand-ins (`_lod_` in the name; the game draws geometry within 110 m, cards beyond).
- **Light**: the bake used one flat sky colour. Build 16 writes `sky_light.exr` (the far world in linear light) and
  `scene_bake.py sky_emitter` uses it, its orientation settled by trial in the bake, scaled to the old sky's ground light.
- **Backdrop**: a band (-15 to +75 degrees) at 8192 x 2048, exposed for the sky (-1.3 EV); `sky.json "band"`; the game reads
  it (`skyRow`, `skyMap.z = 2`).
- **Research (12:34)**: Forza's sky is photographed and lights the world; GTA 6 is lit wholly by ray-traced global
  illumination; scanned surfaces carry normal and roughness maps (ours carried colour only); iPhone ports of large games
  render below screen size and upscale.

Measured on the iPhone 17 Pro Max today (self-driving test, level run 12 unless said): 12:03 build 109 fps, 8.6 ms, laps of
10.97 and 12.18 ms; `-no-aa` 81.8 fps 14.76 ms; 12:17 build 117 fps 9.09 ms, lap 10.76 ms; `-metalfx -render-scale 0.7`
108.7 fps 7.68 ms at 2007 x 924; level run 14 (12:28) 93.9 fps 11.84 ms, 2.35 GB. The 20 % box is not met and 120 fps is
not held. The game no longer dies at 20 seconds (memory governor).

In progress at 13:00: level build 16 exporting; three parallel lanes (car and physics; scanned normal and roughness detail on
surfaces; engine speed and memory); a ray-traced road reflection test (`-rt`, class `RoadRays`) on the phone to measure
rather than assume its cost.

## Resume here (written 22 December, 14:25 IST)

Running unattended in GitHub Actions:
- Export, level 17: run 51006614482. Its bake chain: run 51014945844, publishes `saltline-stream-51014945844`.
- Export, level 18: run 51013547704 (progress on `saltline-progress-51013547704`). Its bake chain: run 51015001698, publishes `saltline-stream-51015001698`.
- Level 16's export (50999204656) was cancelled after 78 minutes; the cause of the slowness is not known.

Next: check those four runs; put the newest published level on the phone (its commit id into `Reports/local/saltline-lane/STREAM_SHA`, then `auto`).
Read the lane run `saltline-phone/20261222-141709`: first look at the raised tail (rear tyres should now show).
Then compare with the target: road mirror too pale, pale trunk cards, far-shore dots, car paint.

## Resume here (written 22 December, 21:20 IST): daylight

- Andrew asked for realistic daylight, no dramatic orange. Done in the bake (mid-day sky photograph `kloofendal_48d_partly_cloudy_puresky`,
  sun at the photograph's own 47.9 degrees, neutral sun and sky, no tint) and in the engine (sky.json `day`; no sunset glow or grade,
  lamps and headlight pool off, clear air, launch flag `-exposure-scale X`). Compiles; not yet seen on the phone.
- Daylight test piece, 350 m (5400-5750): export run 51079777211, level `saltline-stream-51079873068`, commit
  `503ec3e928bc04359c84018cd907a5a3c59405dd`. Its backdrop was saved too dark (PANO_EXPOSURE -1.6); the engine lifts it (skyMap third value 3).
  The next export saves it at -0.2 and marks sky.json `exposed` (third value 4).
- Level 18 (1 km, sunset, `saltline-stream-51015001698`) ran on the phone: real plants and photographed sky look right, but memory is
  tight (3.35 GB) and the road tiles stop loading part-way (the car drives over the sea). Pictures are 1120 MB decoded: the ASTC path
  (applied to surface_bake.py and the fast workflow, not yet run) is the fix to try before any 1 km level.
- The Mac went off the bridge at 21:17 IST before the daylight level could be put on the phone. Next: STREAM_SHA to the commit above,
  VARIANTS `-loud -no-traffic -rt -exposure-scale 1.5`, then `auto`; judge exposure, sky, road wetness (0.55 in daylight).
- Export timings (350 m): backdrop 8.5 min, ground 14 min, cards 28 min of 55. The cards do not depend on the stretch: cache them.

## Night of 22 to 23 December: look first, phone later (written 00:20 IST)

Andrew's order (22:15 to 22:45 IST): make the kilometre look right first, judged in rendered frames, no phone until he says;
keep the lighting; improve everything else; the car last; graphics only until 06:30, then he says what is next. He liked the
dry road ("this road looks really nice"). Storage: his Mac has a signed-in Telegram session from October (checked with lane
file TG_CHECK: signed in); nothing has been uploaded.

Two ways of looking without a phone, both new tonight:
- **Look frames** (`.github/workflows/saltline-look.yml`, trigger `Experiments/SaltlineBake/LOOK`: four start metres, samples,
  optional `TURNS=` line): Blender path-traces the scene from the chase camera, about 10 minutes a round. Frames in
  `Experiments/SaltlineBake/area-results/look-<n>/`. The scene is the ideal one (full scanned models, light through leaves).
- **Phone view** (`Experiments/SaltlineBake/phoneview/phone_view.py STREAM_COMMIT`): draws a PUBLISHED level's own files (tiles,
  pictures, baked light, backdrop) with the phone shader's diffuse formula, here in the cloud workspace. No car, reflections or
  camera grade. This is the check that the exported level is right.

Done in the scene tonight (looks 1 to 10): daylight; dry road with a few puddles; one plant of a model file at each place (the
whole file was set out at every place: a shrub stood in the road); nothing set out on the road; light through leaves; ground
beside the road at real size (soil, gravel by distance from the road); thick grass verge; waterline; road furniture and wires
in the frames; daylight car materials; W-beam section for the rail.
Done for the level's data: light comes through leaves in the light bake (LEAF_THROUGH); ASTC pictures with plain copies for
the phone view; engine: drying road in daylight.

Running: export 51128979606 (1 km, daylight, state of look 7) and its bake chain (workflow saltline-auto); level build 21
should follow with the W-beam rail, leaf greens and no damp patches baked into the road.
Known gaps: the game's trees (quads mode) look like dry shards beside the rendered ones; banana and taro pictures are made
here, not scanned; the car is the Khronos CarConcept with box-made wing and lamps; the 1 km level ran the phone out of memory
at build 18 (ASTC not yet seen on a phone).

## 23 December, 02:30 to 04:00 IST: the published kilometre looked at through its own phone data

Levels 20 and 21 (the first two daylight kilometres) were published at 02:35 and 03:28 and drawn here with
`phone_view.py` (the level's own tiles, pictures and baked light; no phone). Nothing below has been seen on the iPhone.

| level | stream branch | commit | what it is |
|---|---|---|---|
| 20 | `saltline-stream-51130634573` | `e1aebb89d366e698361bfb04664b36771efa0797` | daylight km, state of look 7 (old flat rail, damp patches baked into the road); 1463 MB, 1014 files |
| 21 | `saltline-stream-51148996180` | `37f00c62412c410e7c0001b04dd144e559878c37` | look 12: W-beam rail, thick verge, leaf greens; 1521 MB |
| 22 | `saltline-stream-51183095595` | `260f8a4fac564db711efeeb600cbbfe082adf2c1` | 21 plus the rail's light fixed (seen in the phone view at 05:45: no rail texel unlit, median light 0.19 where level 21 had 0.004), the wing, paint; 1596 MB |
| 23 | `saltline-stream-51183945118` | `1e1debe6fbefd48cb4d749fea73adcdb84ba9260` | 22 plus the ground fixed (seen in the phone view at 06:17: earth, grass and a green hill where levels 19 to 22 had flat orange), grey-brown gravel, mottled shoulder; 1603 MB. **The level to put on the phone.** |

**Found by looking, with the cause of each:**

1. *Shade was black beside a sunlit road* (jungle wall, trunks, rock under overhangs). The baked light there is a fifth of the
   open sky's and less; the phone's curve took that to black. Engine (daylight only): light below the open sky's own is drawn up
   toward it (`e0 * pow(ind / e0, 0.6)`), as a camera with shadow recovery records shade.
2. *Leaves were one flat saturated green.* The evening shader pushed their colour up; at mid-day a leaf's waxy face mirrors the
   sky. Engine: in daylight the picture's own colour, plus a sheen as bright as the light that reaches the leaf.
3. *The dry road was one dark grey from bonnet to horizon* while the rendered road pales toward the distance. Dry asphalt
   mirrors the sky at a glancing angle; the phone only mirrored where the road was wet. Engine: a sky sheen on the dry road
   (`0.03 + 0.3 * (1 - n.v)^4` of the blurred backdrop). In the phone view the road now reads as in the look frames.
4. *Palm shade on the road was hard blots* the size of the light's texels. Engine: on road and ground in daylight the
   shadow's edge is 0.16 of the sun code wide instead of 0.06 (soft dapples).
5. *The W-beam rail of level 21 was black.* The atlas gives each fold of the beam its own chart, half a texel wide; the light
   bake only lit texels whose centre a triangle holds, so those charts got no light at all. `surface_bake.py rasterise`: a
   triangle under 1.5 texels across now gives the texels it touches the light of its nearest point. In level 22 onward.
6. *The ground was one flat orange from the rail to the hill top* (levels 19 to 21, so every daylight level so far).
   `p90_area.py` cuts the land into 64 m squares as new meshes; the corners' distance from the road (`road_d`, which the
   ground's material lays soil and gravel by) was not carried over, so every square was baked as "at the rail's foot": pure
   gravel, whose stones average to its mean colour (orange) at 3 cm a texel. All the work on the ground beside the road never
   reached a level. Carried over now; gravel grey-brown; earth in patches a stride wide (what survives 3 cm a texel). Level 23.
7. *The shoulder was a smooth pink-beige band*: same averaging. Mottled now (level 23, and in look 14).
8. The sky backdrop got extra contrast and colour from the evening code, the sea and wet road a warm tint, the camera a
   strong S-curve, heavy bloom and vignette: all neutral or lighter in daylight now.
9. Rail in daylight: weathered zinc (mostly matt, a dull mirror) instead of a bright evening mirror.

All engine changes compile on the Mac (lane `compile`, last 03:57). `phone_view.py` draws 1, 2, 3 and 4 the same way
(`--old-shade` for the earlier drawing; `--dump` saves a view before the tone curve).

**The Mac lane broke at 03:46 and is mended.** macOS's nightly clean-up removes temporary files unread for three days; it took
the TDLib package's Info.plist out of the lane's build folder (`$TMPDIR/jsnow-cells-dd`) and builds failed with "There is no
Info.plist found". `run_saltline.sh` now throws the build folder away when that file is missing and builds afresh (packages
fetched again; needs the network). Compiled again at 03:57.

**Still short of the rendered frames, in order of how much of the screen it is:** the car (last, by Andrew's order); the
game's trees and plants are cards and quads, the rendered ones full models; the phone's curve is ACES where the frames are
AgX (whites match; the frames hold shade and colour more gently); the sea, reflections and the camera's glow are not in the
phone view at all and have only been reasoned about; memory on the phone with a 1.5 GB level is untested since level 18
ran out (pictures are ASTC now).

### Measured on the iPhone, 22 December 22:15 to 22:19 IST (the run started just before "stop everything"; read on the 23rd)

Level 19 (350 m, daylight, pictures still JPEG), copied whole over the cable (`FULL_COPY`; it worked: the level's folder is on
the phone). Two status snapshots, both in the first second of the run (no frames were saved; the run was stopped):

| | run | variant `-exposure-scale 1.5` |
|---|---|---|
| tiles loaded / drawn | 76 / 43 | 62 / 29 |
| triangles drawn | 1.77 million, 1287 draw calls | 1.56 million, 1080 |
| app memory | 2989 MB, 524 MB of room, `memoryTight` 1 | 2729 MB, 1519 MB of room, 0.42 |
| of which the level | pictures 983 MB (224, none compressed), tiles on the GPU 584 MB | 753 MB, 461 MB |
| GPU time a frame | 8.7 ms | 10.2 ms |

So a 350 m level already filled the app's memory (the limit is about 3.5 GB; some 1.4 GB is not the level at all), and the
pictures were the largest part. From level 20 on the pictures are ASTC (about a sixth of that). **Not yet seen on the phone.**
The iPhone's crash list shows a memory kill (`JetsamEvent`) at 19:56 on the 22nd: the level-18 run.

### Next for memory and download (found 23 December, not done)

A road tile's light atlas is 2400 to 2800 texels a side (17 to 29 MB on the GPU) and **nine tenths of it is empty**: each of
the tile's thousands of leaf cards is its own chart a texel or two across, and the padding between charts is most of the
atlas (measured on level 21: foliage 4% of the texels, everything else 4%). A leaf card needs one texel of light, not a
chart: give every small foliage chart a single texel (all its corners read the same texel centre, so no padding is needed)
and light it at the card's middle. That should bring a road tile's light under 4 MB and cut the tiles' download (825 MB of
the level's 1.5 GB) by a large part. It needs `surface_bake.py tiles` and `light` changed together and a bake to try it on.
The grass itself (22 tufts a metre each side) is also most of a road tile's 250,000 to 350,000 triangles.

### State at 06:20 IST, 23 December (the hour Andrew set)

- Level 23 is the candidate. `Reports/local/saltline-lane/STREAM_SHA` on the Mac holds its commit; `VARIANTS` is
  `-loud -no-traffic -rt -reach 300` (a second run that keeps less of the level in memory, to see what memory does).
  No phone run was started.
- The Mac has 2.1 GB free; the level is 1.6 GB and `FULL_COPY` fetches it to the Mac first. The old copy of level 19
  (`Reports/local/saltline-small/saltline503ec3e.stream`, most of that folder's 1 GB) can go, with Andrew's leave.
- In git but in no level yet: rock faces moved back from the road in the rendered frames (the game's build already did),
  matt ground behind the rail, the car's splitter as a thin lip and smaller wing end plates (they reach the phone's car
  with the next export), the rail's daylight brightness (engine).
- The car in the phone's level 23 still carries the plank-like splitter and the large end plates.

## 23 December, 07:00 to 08:20 IST: level 23 on the iPhone, and Andrew's order after it

**Measured on the iPhone (level 23, full kilometre, daylight, quick build, 2868 x 1320, autodrive):**

| run | fps | GPU ms a frame | triangles | memory MB / room |
|---|---|---|---|---|
| 07:15, `-rt` | 54 (lap mean GPU 27.7 ms) | 23.8 | 1.77 M, 1721 draws | 2680 / 874 |
| 07:26, `-rt`, road and sea fixed | 53 | 24.6 | 1.97 M, 2099 draws | 2889 / 483 |
| 07:30, no `-rt` (lap means) | | 20.4, 22.2 | | |
| variant `-rt` (at 72 s) | 27 | 57.4 | 1.74 M | |
| variant `-metalfx -render-scale 0.6` | 59 | 17.6 | 2.00 M | |
| variant `-no-mirror-cube` | 62 | 16.1 | 1.73 M | |
| variant `-metalfx -render-scale 0.5 -plant-reach 40 -no-mirror-cube` | 115 | 8.4 | | |

(The variants were read 72 s into separate drives on a phone that was getting hot in Andrew's hand: they rank the costs, they
are not exact.) The level loads whole with no picture errors; ASTC works (223 pictures in 164 MB, where level 19's took
983 MB). The cost is the scenery's triangles (1.7 to 2 million on screen, mostly grass and leaf cards) and the traced road
mirror; halving the resolution alone does not bring it under 16 ms. **The box is far off with the scenery drawn as geometry.**

First frames showed the road under white sheets of sky and a white sea (the daylight damp margin made nearly the whole road a
mirror; the sea mirrored the horizon's haze whole). Fixed and seen fixed in the 07:26 frame. Still wrong in that frame: the
car's rear wheels stand out too wide, and it carries the plank splitter (the phone's car comes from the export).

**Andrew's order (07:41 to 07:51, voice):** no more phone runs until he says. Finish the graphics fully in the cloud first,
"bigger, massive", at a level "nobody has done on an iPhone", then find how to bring it to the phone "without losing even 1%",
inside the box. Lane files on the Mac: `VARIANTS` removed, `EXTRA_ARGS` = `-loud -no-traffic` (no traced mirror).

**The way to the phone later (first test done in the cloud, look 20):** the phone shows the cloud's own path-traced picture.
A *capture* is the scene path-traced as a band right round a point on the road, with the place in the world of every pixel
(`CAPTURES=`, `OFFSETS=` lines in `LOOK`; `bake.py` CAPTURE). Three captures 2.5 m apart at 2048 x 512 were turned into
meshes and drawn from a fourth viewpoint (`Experiments/SaltlineBake/capture/reproj.py`): road, rails, palms and jungle land in the right place; against the true path-traced view the mean error on covered
scenery is 10 to 11 of 255. Not good enough yet: 15% of the scenery is holes (cuts at leaf edges), the two captures fight
where they overlap, and 2048 pixels round is a quarter of the sharpness the phone needs.


## 23 December, 08:20–10:30 IST: cloud rounds, and Andrew's order for the day

**Andrew, 10:00–10:15 (voice):** until 16:30 nothing but upgrading, at full speed, three lines at once and none waiting on another:
(1) the graphics in the cloud ("add everything that would be there in real life", a picture "even a 5090 RTX should choke on"),
(2) the car (suspension, steering, tyres, animation, mud, "exactly what real cars do"), (3) the engine (where the heat comes from,
under 20% GPU, and the phone showing the cloud's picture, "100% on my phone also"). After 16:30 the only thing is the phone run,
inside the box. No phone runs before that. He asked for many workers at once and said tokens do not matter.

**What was done 08:20–10:30 (all in git, none of it seen on a phone):**
- Frames only: the jungle at full height and the coast in full (`LOOK_RICH`), leaf litter (`p39_litter.py`), the car at speed with
  motion blur (`LOOK_SPEED`), full-size frames (2868 x 1320). Sent to Andrew: 6050 m, the shore, the car at 90 km/h.
- Sea shallows: four tries failed (looks 21, 23, 25, 28, 29: the sea stayed one flat sheet; the land was found only on the road's
  own strip). `p57_shallows.py` now finds the land after everything is built; its first form used the scene's own ray cast, which
  asks every plant for every ray: looks 30 and 31 ran over an hour and were stopped. It now builds one tree of the big meshes.
- Look 27 died of memory (exit 143) with Poly Haven's whole cliffs: removed; small scans are fetched at 1k.
- Car steering (Drive.swift): lock falls with speed, the arrow eases in, pure pursuit by bend angle; checked in `carsim/`
  (a tap gives 3–5 degrees of heading, was 9–14); COMPILED OK on the Mac; not driven on a phone.
- `saltline-look.yml`: each worker pushes a look file of its own (`looks/<name>.look`), `VIEWS=n` renders fewer frames.
- People's things along the road (`parts/p41_life.py`, places from `export_section.mjs` `life`): a tea stall at a lay-by where the
  rail stops (5813–5839 m), a shed at 5560, a fishing landing at 6010 (steps down the bank, hut, boats, plank pier, buoy), barriers
  at 6133 where the rail is gone, a bench at 6262, cabinets on the poles, manholes; 17 scanned props, 5 scanned surfaces.

**Workers running from 10:15 (each in its own clone, own files):** sea and shore (`p15`, `p57`, `p58_*`), plants and ground (`p10`,
`p30`–`p39`, plant passes of the export), sky/air/far land (`p50`, `p55`, `p60`), the car's look (`p40_car.py`), the car's physics
(`Drive.swift`, `carsim/`), the live car's shading on the phone (`Surface.swift` car parts), the engine/box (playback of cloud-rendered
views for one stretch, new Swift files behind `-playback`, `Docs/SALTLINE-BOX.md`).

**Plan to 16:30:** a new phone level (level 24) from the scene as it stands at about 13:30 (export ~90 min, light bake ~70 min).
The Mac has 0.5 GB free and level 23's copy is 1.36 GB: the old levels' copies have to go before level 24 is fetched.
**Not promised:** the box. Scenery as geometry measured 54 fps and 24 ms this morning; only playback of cloud views can show the
cloud's picture inside the box, and the cloud cannot render a whole kilometre of views before 16:30.

## 23 December, 11:10–15:25 IST

- **11:10** Andrew stopped everything; six old folders (before 5 December) went to branch `old-before-dec5` (code and notes only) and off the Mac.
- **13:31** restart with all workers. **14:09** Andrew: graphics, physics and experience until 16:30, "the location should feel live, not
  only car"; the phone part after that.
- **Level build 24** (scene of 13:33): export run 51282209368 done 14:47 (people's things survive it), light bake run 51286054609.
  Everything made after 13:33 is in cloud frames only.
- **Cloud frames now have** (looks 63–86): jungle with lit shade and layered leaves (`p36`–`p38`, light bounces), breakers with gaps and lace
  (`p57`), one slab of air (`AIR_ONE`), a neutral brighter grade (LOOK_EV 0.1, LOOK_OPEN 0.8), road wear (`p20`), the car's panel gaps,
  vents, lamps, driver (`p40`, `car/details.py`), weathered buildings (`p41`), people, traffic, a scooter, flags (`p42_alive.py`).
- **Film:** push `Experiments/SaltlineBake/FILM` ("S0 frames machines samples"): `saltline-film.yml` builds the scene once per machine;
  `sea_time`, `wind_time`, `alive_time` move the world. Film 3 = 96 frames at 956x440, 12 machines, 27 minutes. All parts share one
  namespace: a part that defines a time function must keep its data in a closure (p42 broke on overwritten names).
- **Engine (compiled, never run on a phone):** car physics and shading frozen at aab778c; `Alive.swift` (place sound, gusts, surf, cloud
  shadows, leaves; `-no-alive*`), estimated 0.25–0.45 ms; `Playback.swift` (`-playback`): ten views, 5955–5982 m, branch
  saltline-playback-51282660590, 31 MB, on the Mac. Offline: mean error 9.5 of 255 at twice the real spacing, no holes, fine detail
  0.59 of the true frame. Predicted 1.5–4 ms against a box of 1.67 ms. A view takes 42–66 machine minutes: a kilometre is about 295
  machine hours.
- **For the phone run:** remove `-no-traffic` and FASTBUILD for real numbers; `-playback -start-m 610 -crawl 10` to see the stretch.
- **Still wrong in the frames:** vehicles are simple up close, swell bands a little regular, no spray on rocks, buildings few.

## 23 December, 16:25 IST: ready for the phone run (waiting for Andrew's word)

- **Level 24** published: branch `saltline-stream-51286054609`, sha `047c416d09d73730f74a2d3260d53266566ffd5d` (729 region files, about
  1.5 GB). The run is marked failed only because the optional picture check after publishing ran out of memory.
- Mac lane set: STREAM_SHA level 24, EXTRA_ARGS `-loud` (traffic on), FASTBUILD off (renamed FASTBUILD.off), the playback views copied
  into the level's folder. Nothing was started.
- Final frames: look 89 (2868x1320, 48 samples), film 5 (1434x660, 96 frames). The auto rickshaw is out at Andrew's request.

## 23 December, 16:48 to 17:50 IST: two phone runs (level 24)

**16:48, the level drawn live, optimised build, self-driving:** about 66 fps, GPU 21.8 ms, 1.93 M triangles, 2002 draws, memory 2518 MB (855 room), heat 1, no asset errors. Without leaves 10.9 ms, without small plants 15.4, without haze 17.5, nothing drawn 3.5. Against the cloud's frame at the same bend: road equal (138 / 140), jungle too dark (29 / 58).

**17:36, first run of the cloud playback on the phone** (`-loud -no-traffic -playback -start-m 610 -crawl 10`, ten views, 5955 to 5982 m; output `saltline-phone/20261223-173617`):

- It works: 1224 frames drawn from the views, 0 load errors, 0 frames waiting.
- GPU 5.6 ms on those frames (worst 8.65), full 2868 x 1320. The live level at the end of the same run: 18.4 ms. So about 3.3 times cheaper, inside 120 fps on average (8.33 ms), but the worst frame is over, and it is 3.4 times over the box (1.67 ms). The offline prediction (1.5 to 4 ms) was too low.
- Heat 0, memory 2542 MB (829 room; the level is still loaded beside the views).
- Faults in the frames: long streaks in the near foliage (top right) and beside the wires and palm in the sky (one sheet, nothing stored behind it); the jungle is nearly black (grey 11 to 18 of 255; the views were rendered from the 13:40 scene); the road is lighter than the level's (156 / 114), so the change-over shows.
- Not to be rendered for the whole kilometre (about 15 h) before these are fixed.

**Jungle fix (Surface.swift), first seen in the same run:** the live level's jungle is bright and green now (grey 37 to 53 in the right-hand region); the palms and some bushes are now a little too yellow. The number plate still breaks up.

**Lane:** by USB, devicectl lists the iPhone as `iPhone.coredevice.local` with state `connected`, not by its hardware number as `available (paired)`; `run_saltline.sh` accepts both.

## 23 December, 17:53 to 19:25 IST: playback, second version (not yet run on the phone)

Andrew at 17:53: go on until the phone shows what the cloud's picture shows. What was different and what was done:

- **Camera.** The game looked through 94 degrees, the approved picture through 74. The game's chase camera is now the picture's
  (`Drive.swift`, `filmCam`; `-wide-camera` for the old one), and the views are taken along the same line (`PLAYBACK_CAM=film`).
- **Scene.** New views from the final scene at the place of the approved jungle-bend picture: 6060 to 6090 m, eleven views 3 m apart
  (run 51331784049), about 30 to 45 minutes of a machine each.
- **Streaks.** `playback/layers.c`, `layers.py`: each view is cut into flat pieces; a square with a depth edge in it is drawn twice, cut
  out by the pixel; what lies behind has its own picture. The nearer surface wins between two views.
- **Car.** Rendered by the cloud too, cut out, with its shadow, at the same places (run 51332450105); laid on the live car's place.
- **Triangles** a frame: 250,960 against 692,000.
- **Checked against three frames the maths had not seen** (halfway between views): mean error 7.3 to 7.9 of 255, median 3 to 4, 0.01% of pixels
  or less without a picture. Of the picture 4 to 6% is seen by neither view and is filled in: near leaves at the very edge are where it shows.
- **Size:** 60 MB for 30 m, about 2 GB a kilometre as packed now: to be made smaller before the kilometre.
- **Not in yet:** other cars on the road come from the engine's own model; the sea and leaves stand still in the pictures; brake lights;
  steered front wheels.
- The Mac holds the files (`saltline-small/saltline047c416.stream/playback`); `EXTRA_ARGS` = `-loud -no-traffic -playback -start-m 768 -crawl 4`.
- Rendering now: run 51347654502, 6093 to 6159 m.

## 23 December, 20:26 to 21:55 IST: playback v2 on the phone; the graphics night begins

Phone (level 24, playback v2, 30 m of views): 20:26 run 3,770 view frames with the cloud's car, about 120 fps, GPU median 4.81 ms,
95 % 5.15 ms, no heat, 0 errors. 20:44 run (steady clock, loop at 45 km/h): 119.99 fps, GPU median 5.18 ms, 425 MB of memory left;
its status ends at 11.7 s, cause unknown. The box (1.67 ms a frame) is NOT met. The wiggle Andrew saw is not yet confirmed fixed by eye.

Andrew, 20:26 to 21:45: no people, no other vehicles, no dirt; graphics in the cloud with full effort until 08:30 on 24 December,
then only the phone, looking exactly like the cloud; several agents from 21:45.

Cloud rounds, all seen in rendered frames (`area-results/look-93` to `look-98`): clean road and whole lines, no sea stripes; every
modelled plant with real curved, veined, torn leaves (`p34_jungle.py`); the sea from a wave spectrum with breakers, foam picture
and spray (`sea_core.py`, `p57s_seacore.py`); palm crowns leaf by leaf (`p35_palms.py`); guard rail in 4 m lengths with laps and
bolts; big rocks and trunks checked corner by corner against the rail (`p30_scatter.py`).
Not seen yet when written: the scan's crack lifted fully, the sea sheet held off the land, the midnight-blue car.

The kilometre: run 51378662206 (`saltline-km.yml`, 60 jobs, 334 views, labels 5400 to 6399 every 3 m, 32 samples), scene of commit
7a97f01a. Next: put its number in `KMPACK` (phone files, one machine a job; tried on the seam check, under a minute), then in
`Reports/local/saltline-lane/PLAYBACK_KM` on the Mac: `run_saltline.sh` fetches and copies it (`fetch_playback.sh`, untested on the Mac).
Later pictures of the same world (the car's): a KM file with `REF=7a97f01a...`.

23:55 IST: version 2 of the scene (new islands, house, shed, tank, power line, boats; midnight-blue car with a rebuilt tail), seen in
`look-104` views 2, 3 and 4; view 1 (the shed) was not back yet. Version 1's kilometre (run 51378662206) was stopped with 6 of 60 parts published
and is only a backup. Version 2: views run 51405502225 (scene commit 306de03c), the car every 9 m run 51405889627. When both are done,
`KMPACK`: first line 51405502225, then `PB_BASE=5400` and `CARRUN=51405889627`; phone files go to `saltline-kmp-5140550222551405889627-<job>`,
and that long number goes into the Mac's `PLAYBACK_KM`. (`KM` now holds the car's plan: same sections and stretches, so km.py's list fits.)
Engine (Playback.swift, Drive.swift): cheaper pass, `-playback-cost`, new car physics: COMPILED OK on the Mac at 22:43, not run on the phone.

24 December, 01:40 IST: first parts of version 2 looked at (views 5538 to 5553, the car at 5673): no faults seen. 14 to 15 minutes a view,
8 a car place; both runs should end about 06:00. Packed here: 53,000 to 59,000 front and 11,000 back pieces a view. The offline model of the phone, halfway
between two views (5545.5), looks like the cloud's picture; leaf edges a little rough up close. Morning, first phone run: EXTRA_ARGS
`-loud -playback -start-m 115 -crawl 90` (the kilometre from its beginning; check the start metre), then once more with `-playback-cost`.

24 December, 08:30 IST: version 2 of the kilometre complete and on the Mac: 334 views (labels 5400 to 6399), the car at 114 places, 1.48 GB, no gaps
(pack number 51405502225514058896275148473026151484801902, in `PLAYBACK_KM`). The last 80 metres were rendered again (runs 51484730261 and 51484801902):
shrub scans hold several plants side by side, one stood on the asphalt; `p30_scatter.py` now checks every plant's foot. App compiled 08:22.
Not yet on the phone. First run: lane `auto` with EXTRA_ARGS `-loud -playback -start-m 125 -crawl 90`, then with `-playback-cost`.

24 December, 09:00 IST: the cloud's car is alive (Playback.swift `pk_*`, `pu_*`; Drive.swift `flame`, `stand`; `-playback-stiff-car` for the old
stiff picture): the body pitches, rolls and heaves on the springs while the tyres stay down, the rear tread rolls and blurs, lamps and rain lamp follow the
brakes, exhaust flames with a crack in the sound, tyre smoke, sparks and glow now drawn with the cloud's car too (they were left out until now), the road's
slope no longer counted twice, a filler under the wing, struts, arches and mirrors. The shader code was run on the CPU against real files (clip
sent to Andrew); known there: small tears at the wing's struts when the car leans far. `-rhythm`: self-drive with hard starts and stops.
COMPILED OK on the Mac 08:57. NOT run on the phone. Order there: `-rhythm`, then `-playback-cost`, then Andrew drives (lane word `play`).

24 December, 10:15 IST, "cost" (memory and a true measure of the GPU; written on the computer, not yet compiled or run):
- **Memory.** Two things were held for nothing: the old level's light-rays mesh (9.6 M triangles, 347 MB unpacked in the app and 347 MB again in a Metal buffer, never drawn
  by this kind of level) and the level's tiles, pictures and detail layers (1,155 MB). With `-playback` neither is loaded; the car stands on `ground-047c416.sgr` (9 MB, in the
  app's Data folder: heights every 12.5 cm along the road, the same as the level's triangles to a millimetre at 999 of 1000 places tried). `-keep-level`: all as before;
  `-ground-tiles`: the tiles near the car instead of the file. The start no longer sums 1.3 GB of regions.
- **One pass.** What is drawn over the pictures goes into their own pass (`-pb-two-passes`: as before); 16-bit corners; the screen's pictures are closed to all but the GPU except
  for a screenshot's frame (`-screen-open`); depth in tile memory; pictures are written into textures that have been let go, and announced to the GPU off the main thread (`-pb-no-residency`).
- **The true cost.** `-playback-cost` now draws the default 1, 4 and 8 times in one frame: with 8 the chip runs at full clock, so (8 times minus 4 times) / 4 is what one drawing
  costs there. `-gpu-measure` (on with it): vertex and fragment stage apart, and a small fixed piece of work after every twelfth frame that tells the clock (`playback.gpu`).
- `-metal-link`: the screen calls for each frame and brings the picture to draw into (no waiting on the drawing thread; for the 118 instead of 120). Off until measured.

## 24 December: how the car drives, sounds and feels (Drive.swift; round 1 pushed 10:02, sound and hands after it)

Thumb steering by side force, with a light help that lines the car up with the road when no arrow is held; a foot instead of a switch on gas and brake; gears that
do not hunt (74 to 162 changes a minute with a thumb on and off the gas before, none now); the rail without sticking at any of 13 angles and speeds; stronger dampers;
a chase camera reckoned from the car's own place that nothing shakes (at 250 km/h it shook on purpose by 0.8 pixel at 5 m, on the shoulder by 5; now under 0.05);
the join of the road's end to its start keeps the car's place, angle, speed, springs and camera; laps instead of a stop at the line; a new synthesised car sound; new
haptics. `-old-feel` for the morning's, one part at a time with the flags in `SALTLINE-CAR.md`, which is up to date again and holds the table of numbers.
Tests: `Experiments/JSNOWCells/tools/drive_test.py` and `drive_sound.py` run the phone's own Swift, made into C++. The arrows and pedals are now touch pieces a thumb can roll across (App.swift, `-old-buttons`). `-old-feel` gives the morning's car to the last bit (60 drives compared).
**Measured on the computer only:** the driver in the lane
tests is a simulated person, the sound was judged by spectrum and peaks and heard by nobody, haptics and the wiring in `DriveMode.advance` have not run at all.
Looked for and not found: single-precision numbers in the drawing path move a still point 8 m away by at most 0.04 pixel, 3 m away by 0.2, so they are not the wiggle.

24 December, 10:30 IST, "cost" (the wiggling; measured with the phone's drawing run on the computer on the real views round 5538 to 5583, NOT on the phone):
- **Standing, all of the motion was the made wind**: palm crowns swayed 5 to 9 pixels, their trunks with them (the views mark a whole palm as leaves), and the sky beside a
  leaf flickered as the edge uncovered it. Open sky and clouds do not move. Now, over half a second: near leaves 0.75 to 0.19 px in the middle, 2.8 to 0.6 at 95 %; sky
  beside leaves 1.6 to 0.4 at 95 %; road 0. While driving there is no wind and the water slides a third as far. `-old-wind`: as before.
- **Driving**: two views mixed into one frame disagree by (middle / 90 %) 0.06 / 0.3 px in the sky, 0.2 / 0.8 far land, 0.6 / 2 sea, 0.4 / 1.7 far leaves, 0.6 / 3 near leaves,
  0.4 / 2 rail, 0.26 / 1.5 road, wherever between them the camera stands. That is not changed: no shift is baked. Changed is how sharpness rose and fell with every picture
  passed (road 30 %, now 19 %): the view ahead is read with two samples, and the mix is done by 0.45 of the way (then one view alone, so less work too). `-pb-mix-old`.
- **Left**: ragged edges and loose dots round palm leaves within about 12 m while driving. They are in the pieces. `PB_CLEAN=1` for layers.py (one pack of the kilometre again, 1.4 GB
  to copy) takes away part of them: leaf error against a true picture 16.8 to 16.4 of 255, 6 % fewer pieces. Finer pieces do not help (tried to 2 px).
- Float precision of the drawing is not a cause (0.02 px). Missed frames (118 of 120) may be: each moves the picture by 10 cm at 45 km/h. `-metal-link` is for that, untried.

24 December, 10:50 IST, the car's shadow (Shadow.swift, hooks in Playback.swift; NOT seen on a phone): no longer a multiplied picture. The car's own shape (5,080
triangles and four wheels, made from car.bin with the cloud's wing) is thrown along the sun onto the road into a 1280 x 832 texel picture for every frame, with
the springs' lean and the road's rise; one square on the road then takes from each pixel only the light that the car keeps from it. The cloud's grade is undone
exactly (Khronos PBR Neutral, power 0.8), so the arithmetic is in light: of an open road's light the sun gives 85, 82, 76 % (red, green, blue), the sky 8, 10, 13 %,
its mirror picture in the asphalt 6, 7, 9 %, the ground round about 1.3 %. How much sun a pixel holds is read from its colour, so a palm's shadow is not darkened twice.
Checked on the computer against the cloud's pictures with and without the car: six level places (5538 to 5583) 2.2 of 255 wrong on average inside the shadow, median 1,
95 % under 6; three places on the hill, two of them under palms (6237, 6255, 6291) 2.9 to 3.9, 95 % under 8 to 11; the shadow seen from the side (look 106,
view 2) within 2 to 8 levels at eight of ten points, although nothing was fitted there. Sun 124.0 / 47.9 degrees, disc 0.6 degrees, the cloud's car stands 16.6 cm ahead of car.json's: all found again by the fit.
Flags: `-playback-old-shadow` (also a way in `-playback-cost`), `-shadow-no-mirror`, `-shadow-coarse`. Found on the way: the cloud stood its car level, so on the hill
(up to 5 %) its rear tyres hang up to 6 cm over the road; the car now stands along the road (`-playback-level-car` for before). Crows on the verge have a small shadow
(`-no-bird-shadow`). Not done: the shadow does not climb the rail (the rail is left as it is where it stands well in front of the ground, else darkened as if it were ground);
the car's own paint still goes from sun to palm shade over the 9 m between two of its pictures (few of the 114 places are in shade). The tools: Experiments/SaltlineBake/shadow/.
24 December, 12:35 IST, since then: the shadow is thrown again only when the car turns or leans, climbs the right-hand rail, and the car darkens under the palms in step with the road
(shade.sls, `-playback-no-car-shade`); its cost on the phone is not measured yet (`-playback-cost`). The first version looked right on the phone (run 20261224-102412). Black corners beside the lane, the lap line, the car on
the hill, stutters, branches before the lens: Docs/SALTLINE-GLITCHES.md, with what was seen where. Films for looking closer: `-film`, `-film-at` (Film.swift). NOT measured: whether the shadow's edge shimmers at speed.

24 December, 11:00 IST, "cost" (from the two phone runs of 10:24 and 10:35, and the grey patch on the road):
- **What the GPU numbers allow.** (1) Can be claimed: the plain figure is 4.2 to 4.4 ms a frame at 120 fps, 50 % busy, with the chip at 26 to 31 % of its best speed in that run, no heat.
  (2) Can be claimed: at the high clock (70 to 89 % of the best) one drawing of the frame costs 1.4 to 1.7 ms: 0.35 vertex and 1.1 fragment by the stamps between the stages (4 times), 1.7 ms by
  the frame rate with 8 times (about 74 frames a second). That is 17 to 20 % of 8.33 ms: at the edge of the box's 1.67 ms, not clearly inside it.
  (3) Cannot be claimed: that iOS shows under 20 % (it shows 50 and more, for it slows the chip down), or that the "best speed" is the chip's own maximum (it is the best this app saw).
  (4) The 21 ms of the 8-times ways are no cost: three frames are on their way at once and their times lie over one another; later ways also ran on a chip already slowed (89 down to 70 %).
  (5) Cheapest way seen: the car's OLD shadow (8 times: 109 frames a second against 74 with the new one, so the new shadow costs about 0.5 ms a drawing). One view or both, one sample or two: no
  difference that can be told (6.72 against 6.70 ms at 4 times), so this morning's hope that the shorter mix is cheaper did not come true.
- **The grey patch.** No vignette (2 % over the whole picture at most): the road itself is brighter or darker by up to a sixth by the angle to eye and sun, so the view ahead shows it darker, with
  a border where that picture ends. The sheen was fitted (eleven pairs of views, 73,000 places; 4 % of difference became 1.5 % on stretches left out of the fit), and both views are brought to the
  angle of the moment; the rim is twice as wide. `-pb-no-sheen`.
- **Stubs of white line, grey blots between far palms.** What lies behind was laid over what the same view sees in front, on 8 to 9 % of all pixels. Now never: at a view's own place the drawing's
  error falls from 1.0 to 0.55 of 255. No new pack needed. `-pb-back-over`.
- The heights' file was not found: the Xcode project copies only named items of Data into the app. It goes into Data/games now.

24 December, 11:20 IST, the cloud's car in whole surfaces (carpic; `playback/recar.py`, README 'The car in surfaces'): each of the 114 pictures of the car is parted into
wing, body, wheels, mirrors and sides, each complete behind the next, as a mesh in the car's own axes. What the wing hides comes from new cloud pictures without it
(run 51508477864), the sides (seen when it turns by more than a degree) from two pictures of the ring. New files k*-c.astc and k*.m; k*.astc is needed only for
`-playback-old-car`. Between two places each car is drawn whole and then the two are mixed. Flames and lamps' halos hang on the shown body. Side mirrors: they went behind
the wing when the nose dived and the camera sank under braking: the nose now goes down by at most 1.3 degrees (`-deep-dive` for 2.6) and the camera rises instead (DriveEye).
Tried on the computer with the real shader code: standing as taken, all 114 places differ from the cloud's picture by 0.21 to 0.73 of 255 on average (lamps left out; most of it the quietened grilles and wheels). The mirrors are whole in 50 cases (five places, ten attitudes).
First pack seen on the phone at 10:41 (wing, struts, body clean); the pack of 11:20 (mirrors, sides, wheels, grilles) not yet. Known: turned by 14 degrees and more without
the ring's pictures, the edges round the door glass are rough; the sides' light is the one of metre 5741, matched in brightness only; the front wheels do not steer in the picture.
## 24 December, 11:10 IST: a beginning, laps and an end (Saltline.swift, Life.swift; compiled in the cloud, not yet seen on the phone)

- **Screens** (list and state: `SALTLINE-FINISH-LIST.md`; mock-ups looked at in 2868 x 1320): start screen over a cloud picture made for it (look 107, view 2; the name's line
  is the picture's horizon, runs behind the palms and the car's wing, and fills while the coast loads), countdown, instruments, pause (also by itself on a call or when the app is
  left), settings kept on the phone (steering by arrows, slide or tilt; strengths, sizes, sides, sound, vibration, km/h or mph, frame rate), results after three laps.
  While a menu is open the game is frozen and the GPU draws nothing.
- **Laps.** The lap line is the place where the kilometre begins again; three sectors, difference to the best lap, best lap and best three laps kept. A lap after "back on the road"
  or from a start further on does not count. The last frame before the line dissolves into the new place over 0.4 s (one copy a frame for the last few frames before the line).
- **Life.** Gulls low over the beach, one crossing the road now and then, frigate birds, butterflies, falling leaves: ribbons with soft edges, tested behind the pictures' own depth
  (in the pictures' pass, before that depth is dropped). Looked at on the computer over two real views with the phone's own shader. Road leaves smaller and duller, with a shadow.
- **Flags:** `-no-menu`, `-old-hud` (instruments of this morning, no menus), `-no-laps`, `-no-dissolve`, `-no-film` (the camera round the car behind the results), `-no-life`, `-old-birds`, `-fps`, `-ui-shots` (with -autodrive: every screen as
  ui-*.jpg). No menus with -autodrive, -playback-cost, -gpu-measure.
- **Compile check for everyone:** `.github/workflows/saltline-swift.yml` (see its head). Name, icon and dark launch screen are written into the built app by `run_saltline.sh`.
- **Not measured:** what the instruments, the creatures and the dissolve cost on the phone; the tilt steering's direction; the sounds' loudness.

## 24 December, 11:25 IST: soft edges, the pictures' pack 2 (layers.py PB_SOFT, PB_CLUMP; looked at on the computer only)
- **What was wrong up close:** a piece with an edge in it was cut at half a pixel, so its rim kept colours mixed from both sides (black and white specks); grass and leaves were cut into pieces of many depths
  that slid apart between two views (torn fronds, blocks); what lies behind was drawn over what is seen in front (the stubs of white line; that one is mended for the old pack too, `-pb-back-over` shows it).
- **Now:** alpha says how much of a pixel the nearer thing covers and the colour is that thing's alone; the phone lays the nearer halves over what lies behind them (`pf_edge_f`, in the ring `rg_edge_f`).
  Neighbouring plant pixels take one depth (PB_CLUMP="8 0.25"), so a tuft moves as one. index.json says `"soft": 1`; packs without it play as before.
- **Pack number:** 51405502225514847302612 (into PLAYBACK_KM), branches saltline-kmp-51405502225514847302612-0 to -59. It holds the 334 views only, about 3.55 MB each, 1.2 GB; the car and all else are taken over
  from the pack that lies there (`km.py keep`, hard links). The old pack stays beside it (playback-before-...): back is the old number.
- **Measured (computer, views 5553, 5808, 6360):** at 5553 and 6360 27 % fewer front pieces and 30 % fewer behind them. Leaving every second view out (6 m apart), specks fall (6360: 3.06 to 2.42 % of pixels, the true picture has
  1.58; 5553: 3.87 to 3.18, true 2.32), but the mean difference from the true view is 8 to 13 % larger: a tuft with one depth is a little out of place. The flicker per 10 cm is NOT better (5553: 5.49 before, 5.66 now).
- **Finished 12:50, checked 13:20:** all 60 branches; joined as the Mac does it: 334 views, 0 to 999 m, no gap over 3 m, 1,146 MB; every file's size and piece count is right; 16 places from 31 to 997 m drawn from
  the phone's own files on the computer, looked at small: clean. The shrub over the right-hand lane at 456 to 460 m and its shadow are out (glitch's fill, limited to where they were: branch
  saltline-km-51484730261-91; jobs 20 to 28 cut again by `REDO=` in KMPACK). Beside it a few dark dots stay on the asphalt.
- **Left:** pale specks among the shore weeds against the surf, single dots along trunks before the sea, a soft grey patch between palm fronds where no view has seen the sky; the two views still disagree by 0.26 px on the road
  and 0.6 px on leaves. Nothing of this has been timed or seen on the phone: the soft edges blend, so the GPU time must be measured again (`-gpu-measure`).

24 December, 12:20 IST: right round the car (Playback.swift "Right round the car", Drive.swift, `playback/ring.py`, README "The ring"). A swipe carries the camera all
the way round; the scenery comes from cloud pictures that look every way (stage 1: road metre 5436 to 5532; stage 2, six ways every 6 m over the kilometre, run 51523992546,
is rendering), the car from pictures every 5 degrees. Where there are none the small soft turn of the morning stays, and the limit opens and closes softly. `-no-ring`
turns it off. Measured on the phone at 11:15 (first version, 72 m): 318 frames round the car, 119.99 fps, GPU median 5.3 ms over the whole run, no load errors, 53 MB. Everything after that
(soft edges, the road before the camera's feet, one brightness for the road from every side: 5.2 % of difference in the middle became 1.3 % on places left out of the fit) has only been seen in
the computer's model of the phone's drawing, which showed the same faults as the phone's film at the film's own camera poses. Known: jagged rail and petals right beside the camera at about 25
degrees, blocks at the jungle's far top edge. One frame of the film's 706 was drawn without the cloud's pictures as the camera came back
behind the car (13 degrees off); now the ring's pictures take such a frame.

24 December, 15:15 IST, the car and the chase camera after Andrew's drive by hand (Drive.swift; table and causes: `SALTLINE-CAR.md`, "After Andrew's first drive by hand"). Full help
holds the car's line in every bend up to 322 km/h without an arrow, a tap is one move of 0.6 to 0.9 s, no snap at a walk; the camera hangs behind the car itself, as far as the
pictures go, and no longer jumps at their end; no hop at the lap line, no car sunk into the last hill; `-crawl 300` keeps its lane. `-noon-car` (all of it), `-noon-camera`.
Measured on the computer with his own buttons (`tools/drive_replay.py`), not yet on the phone. Open: `Playback.hold` still reckons its limit with the 9 cm jump from picture to
picture (a foot point held between two pictures whose edges stand 9 degrees askew); only a swipe sees it now.

24 December, evening, the car against real GT3 cars (`SALTLINE-COMPARE.md`, `tools/drive_compare.py`): body three times as stiff (less nod, lean and sinking), brakes strong enough above 200 km/h,
grip of a dry road, 0-100 in 3.3 s, softer pedal release, shorter gear cut, engine sound by the engine's real pull, the car's size on the screen changes by 7 % with speed (14 % before). `-soft-car`: the
car as before; `-noon-camera`: the camera as at noon. Measured on the computer only. Most real figures there are unverified general knowledge, marked as such.

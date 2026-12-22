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

# SALTLINE: gap list against the target frame (full kilometre)

22 December 2026, from 09:29 IST. Andrew's direction: no single frame any more; work on the graphics of the whole
kilometre, inside the box (120 fps, low GPU, low heat), and on the car ("the wheels are spinning like shit"; "everything
real car games need"). Target: his frame `77db66bd-image.png` (sunset sea on the left, palms, jungle and rock on the right,
wet road, chevron signs, galvanised rails, gloss black car with droplets, spray, red streaks in the wet road).

Nothing in this file is a result until a line says "measured on the phone".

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

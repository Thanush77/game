# SALTLINE overnight, 21–22 December 2026

Andrew left the Mac and the iPhone with Claude from 22:48 IST on 21 December until 09:30 IST on 22 December. He asked for a photoreal 1 km driving game in his own engine (JSNOW), on his iPhone 17 Pro Max, inside his box:

- GPU use under 20% (he later said aim for 15–18%);
- 120 fps;
- low heat;
- storage within 10 GB, with room for birds, animals and other life.

This file records what was built and what was measured. It records nothing that was not measured.

## The game on the phone (Experiments/JSNOWCells, `-drive`)

**Controls**
- Left and right arrow buttons ease the steering in, like a wheel turned by hand.
- GAS and BRAKE pedals are 96 pt.
- Swipe the empty screen to look round the car (360°).

**Car (`Drive.swift`)**
- Wheels are their own parts:
  - they spin with the distance driven;
  - the front pair turns with the steering;
  - the brake calipers turn with the steering but do not spin.
  - New packs get this from `car_pack.py`; `car_wheels.py` splits a car that was packed earlier.
- The body sits on springs:
  - the nose dives under braking and the tail squats under power;
  - it rolls out of corners;
  - it heaves over bumps in the road.
- The brake lights flare when braking.
- Headlights and tail lights have a soft halo, brightest seen head-on.
- Paint is deep black under a clear coat.
- Below its horizon line the car mirrors the road, not the sky.
- On a wet road the car is mirrored in the asphalt. It is drawn upside down under the road, behind it in depth, and stretched a little.

**World (`Surface.swift`)**
- Solid surfaces are drawn before the cut-out leaves, each with its own pipeline. Apple GPUs keep hidden-surface removal for solid surfaces only when their shader has no discard.
- Ground and road get relief from their own colour pictures (surface-gradient bump, fading out by 60 m). Stones and damp mud catch the low sun as glints.
- Road:
  - wet, with puddles (noise in world space) that are flat, dark and a sharper mirror;
  - the sun's streak across it.
- Sea: six travelling waves and the sun's glitter path.
- Haze: distant ground takes the backdrop's horizon colour in its own direction, so the level meets the backdrop.
- Leaves:
  - glow when backlit by the low sun;
  - vary a little in colour from plant to plant;
  - sway with the wind (time now flows in SALTLINE).

**Life**
- Gulls in seven groups wheel over the coast, flapping and gliding.
- Crows on the verges hop about and take off away from the road as the car comes, then are placed again further ahead.
- No animals. No photoreal animal model that can be reused freely was at hand; none is faked.

**Camera pass (after MetalFX)**
- Bloom from a quarter-size and an eighth-size blur.
- Golden-hour grade: gentle S-curve, warm highlights, cool shadows.
- Soft vignette and fine grain.
- The sunset glow round the sun in the backdrop is warmer.

**Measurement**
- An auto drive cycles probe phases, 7 s each, and writes the GPU milliseconds of each to `drive-status.json` as `gpuMsByPart`:
  - everything;
  - no plants;
  - no car;
  - plants within 120 m;
  - no backdrop;
  - no plants beyond 60 m;
  - no bloom;
  - no birds or lamp halos.
- New launch arguments:
  - `-screen-scale S` draws the frame at S of the screen's resolution;
  - the last `-render-scale` given now wins;
  - `-no-post` turns the camera pass off;
  - `-http URL` makes the phone fetch the level's regions from a web folder and check each against the level's sha256 list.

## Level (cloud bake, `.github/workflows/saltline-*.yml`, `Experiments/SaltlineBake/parts/p90_area.py`)

**High-detail export (from run 3 on)**
- Ground: 2048 px per 64 m square near the road, about 3 cm a pixel.
- Road: 2 cm a pixel.
- Roadside gravel is grey.
- Plant cards are 1024 px.
- Palms are real meshes again: 194 copies.

**Stones (from run 4 on)**
- `rock_07` stones and coastal rock formations are real scanned meshes, simplified (`rock_07` from 14 844 to 700 triangles; coast rocks to 5 000).
- 4 640 stones and pebbles lie on the shoulders and the asphalt's edge, each standing on the baked ground.
- The `boulder_01` scan would not simplify below about 26 000 triangles, so it stays a card (run 6).

**Plant files (runs 5 to 7)**
- A scanned model file holds several plants side by side. `fir_tree_01` is three firs in one 18.8 m row, and `grass_medium_01` is 17 tufts.
- Each plant is now its own card.
- Run 7: each placed item becomes all of its file's plants, scattered over the patch the file covered. Density stays as before, in natural clumps, each plant on the ground.

**Publishing**
- The stream is published to the orphan branch `saltline-stream`, and from now on also to `saltline-stream-<run id>`.
- `run_saltline.sh` reads the commit named in `Reports/local/saltline-lane/STREAM_SHA`.
  - Only the level's small files (about 15 MB) come to the Mac and the phone.
  - The phone fetches the regions itself.
  - So a level larger than the Mac's free space (1.5 GB) still plays.

**Bake problems hit**
- A fast run's finish ran a runner out of memory in its preview renders (exit 143).
  - The previews now run after publishing and may fail.
  - `saltline-finish.yml` redoes only the finish from a fast run's light.

## Mac lane (`run_saltline.sh`)

- Every Metal shader in the sources is compiled with `xcrun metal` before building (`metal_check.py`). They are built on the phone at run time, so Xcode never sees them.
- The lane waits up to 30 minutes for the phone.
- After the main auto run, the lane measures each line of `Reports/local/saltline-lane/VARIANTS` as its own 72 s drive.

## Measured on the phone, morning of 22 December (iPhone 17 Pro Max, Wi-Fi, charging, thermal state 2 "serious" throughout)

Level: export run 8, published as `saltline-stream-50898204359`, commit 0122f5d. It is 530 MB, with 562 files. The phone fetched its regions from GitHub with `-http`. A phone capture is 1434×660, scaled by MetalFX to 2868×1320.

| Setting | fps | GPU ms | GPU busy | Triangles drawn |
|---|---|---|---|---|
| Whole level, 700 m drawn, all plants (06:22) | 72.9 | 14.8 | 108% | 1.68 M |
| 450 m, small plants to 90 m (06:31) | 82.1 | 14.1 | 116% | 1.10 M |
| 350 m, small plants to 60 m, stones to 100 m (06:43, lean default) | 120.0 | 5.4 | 64% | 0.29 M |
| Lean + 4x multisampling (06:43) | 105.8 | 11.3 | 120% | 0.62 M |
| Lean, 06:54 (phone hotter, battery 60%) | 120.0 | 8.4 | 101% | 0.28 M |
| Lean + 2x multisampling (06:54) | 103.8 | 11.3 | 118% | — |

Before the whole level was on the phone, five settings (half the pixels, render scale 0.4–0.67, bloom off, 4x multisampling) all read 62–69% busy. That reading tracked triangles and tiles, not pixels. On a hot phone the GPU's clock is lowered, so the same frame reads busier.

Under 20% GPU at 120 fps was **not** reached. The lean default holds 120 fps on a phone at thermal state 2. Its busy reading was 64% at 06:43 and 101% at 06:54, the second with the phone hotter and draining.

## What stopped the work

At 23:02 IST the phone, at 5% battery, dropped off the network, and it was not reached again until the morning.

The Mac switched off at about 03:00 IST and came back at about 05:55. Its disk was down to 196 MB free; deleting Claude's own copies of the old level (about 475 MB) left 12 GB free.

The lane was restarted at 05:59, and the measurements above followed.

## Not done

- **Storage in Telegram:** not done this night. The level is on the phone (Documents) and comes from GitHub.
- **GPU under 20% at 120 fps:** not measured after the changes above. Before them it was 63–66% at 1434×660 with MetalFX.

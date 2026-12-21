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

## What stopped the work

At 23:02 IST the phone, at 5% battery, dropped off the network. It did not come back while this file was written. From then on nothing could be measured on it. Every build after that was compiled and checked on the Mac but not run.

## Not done

- **Storage in Telegram:** not done this night. The level is on the phone (Documents) and comes from GitHub.
- **GPU under 20% at 120 fps:** not measured after the changes above. Before them it was 63–66% at 1434×660 with MetalFX.

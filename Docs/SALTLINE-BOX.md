# SALTLINE and the box: where the GPU's time goes, when the phone heats, and the way in (playback)

Written 23 December 2026, 10:40 IST. Every number here was measured on Andrew's iPhone 17 Pro Max unless it says
"estimate". Nothing in the playback part has run on a phone yet: it runs first at 16:30 today.

## 1. The box in numbers

| | |
|---|---|
| frame rate | 120 a second: 8.33 ms a frame |
| GPU | under 20% busy by the game's own meter (`gpuBusyPercent` in `drive-status.json` = GPU ms a frame x frames a second / 10): **1.67 ms of GPU a frame at 120** |
| picture | the screen's own 2868 x 1320 |
| heat | `heat` 0 (normal) and staying there for hours |
| storage | Telegram |

## 2. What has been measured

| what was drawn | frames/s | GPU ms a frame | busy | heat |
|---|---|---|---|---|
| LibreQuake, stored views, half the screen's resolution, 140 minutes (5 Dec) | 119.9 | 0.66 | 7.9% | normal throughout |
| Sponza, surface light (10 Dec) | 119.9 | 5.55 | 66% | normal (minutes) |
| SALTLINE sunset, parked opening frame, full screen (22 Dec) | 120 | 5.80 | 69.5% | 0 |
| SALTLINE sunset kilometre, driving (22 Dec 11:08 to 12:28) | 94 to 120 | 7.7 to 11.8 | 90% and over | 0 |
| SALTLINE daylight kilometre, level 23, driving (23 Dec 07:15, `-rt`) | 54 | 23.8 (lap mean 27.7) | GPU never idle | the phone grew hot in the hand within about ten minutes |
| the same without the traced mirror (lap means) | | 20.4, 22.2 | never idle | |
| variant `-no-mirror-cube` | 62 | 16.1 | never idle | hot |
| variant `-metalfx -render-scale 0.6` | 59 | 17.6 | never idle | hot |
| variant `-metalfx -render-scale 0.5 -plant-reach 40 -no-mirror-cube` | 115 | 8.4 | about 97% | hot |
| variant `-rt` again, read 72 s into a drive on the hot phone | 27 | 57.4 | never idle | hot: the same frame took 2.4 times as long as it did cold |

(The variants were single readings on a phone that was already hot: they rank the costs, they are not exact.)

## 3. Where the milliseconds go (daylight kilometre, 23.8 ms)

Read from the differences between the runs above:

- **The car's mirror cube** (one side of a small cube of the surroundings drawn every other frame, the level drawn again
  into it): 23.8 to 16.1 ms, **about 7 ms**.
- **The traced mirror on the road** (`-rt`): 3 to 5 ms cold.
- **Pixels** (everything that grows with resolution): 0.6 of the screen each way took 6 ms off, so about 9 ms of the frame
  is paid per pixel at full size; the rest is not.
- **Scenery triangles**: 1.7 to 2.0 million on screen in 1700 to 2100 draws, mostly grass and leaf cards. They do not shrink
  with resolution. Plants only to 40 m, no cube and a quarter of the pixels together still read 8.4 ms.
- **A floor that is not content** (found 22 December, HANDOVER 11.3): with features turned off one by one the reading
  stayed at 5.2 to 5.35 ms, and a frame of nothing but the sky's colour still read **4.4 to 4.9 ms**. LibreQuake's frames,
  drawn straight into the screen's own pass at half resolution, read 0.66 ms. So the way a SALTLINE frame is made (drawn into
  a picture of its own, copied to the screen, the SwiftUI instruments laid over it) reads about 4.5 ms by itself. This was
  never taken apart. It matters more than anything in the list above: **no content at all would have read under 20% in
  that frame path.**

What cannot fit in 1.67 ms, whatever is done to it: the level drawn as geometry (5 to 7 ms on the simpler sunset level, 16
and more in daylight), the mirror cube, the traced mirror. MetalFX does not help either: from 0.6 of the screen it read 7.97 ms where the frame drawn at
full size read 6.23 (22 December).

## 4. When the phone heats

What is known, not more:

- 8% busy: cool for 140 minutes (LibreQuake), the only long run there is.
- 66 to 74% busy at 120 frames: `heat` 0 over runs of a few minutes. No long run.
- GPU never idle (every frame longer than 8.3 ms, this morning's daylight runs): hot to the hand in about ten minutes of
  driving, and the phone then slows itself: the same frame took 57 ms where it had taken 24. Once it is hot every reading is
  wrong, so a run for numbers must start from a cool phone.
- Where between 8% and 70% the phone starts to warm over hours has not been measured. That is the five-hour run, and it can
  only be done on the phone.

Heat follows the work the chip does, not the meter: a frame that takes 4 ms because the chip has slowed its clock for light
work heats less than one that takes 4 ms flat out. Both `gpuBusyPercent` and `heat` are written to `drive-status.json`; the
box needs both.

## 5. The way in: playback

The phone does not draw the scenery at all. The cloud path-traces the view from points along the driving line, every few
metres, each with the depth of what every pixel shows. For a frame the phone draws:

1. **view A**, the one just behind its camera, as a sheet of 640 x 270 squares set out in space by its depth (it covers the
   whole screen: every pixel is one picture read);
2. **view B**, the one just ahead, mixed over A by how near the camera has come to it (so the picture sharpens toward each
   view and nothing pops when the camera passes it); where a sheet is stretched between a near thing and what is behind it,
   A's depth is left far and B's own piece is not drawn, so each fills what the other cannot see;
3. the car, its shadow, tyre tracks, birds, spray, the instruments: live, as now.

No level is drawn in such a frame: not in the frame, not in the car's cube (the cube keeps its last sides), no camera pass
(the view is the finished picture already). The frame goes straight into the screen's own pass, as LibreQuake's did.

**Budget (estimate, to be replaced by the 16:30 reading):** two picture reads a pixel over 3.8 million pixels, 0.35 million
small triangles for each sheet, the car. LibreQuake's frame was one stored-view read a pixel at a quarter of these pixels and
read 0.66 ms, so two sheets at full size should come to roughly 2 to 5 times that plus the car: **between 1.5 and 4 ms**
if the 4.5 ms floor of section 3 really came from the frame path that playback no longer takes. If the floor is still there,
the reading will be near 5 ms whatever is drawn, and the next step is to find the floor (section 6), not to cut content.
`-playback-one` draws view A alone (half the picture reads); `-screen-scale 0.8` cuts the pixels by a third.

**Memory:** a view is 2.8 MB of picture (ASTC 6 x 6, stays compressed on the GPU) and 0.35 MB of depth. Up to 11 are held:
under 40 MB. **Storage:** a view every 3 m is about 1 GB a kilometre.

**What playback cannot do (known before any phone run):**

- The camera must stay near the line the views were taken on (within 3.6 m sideways and 7 degrees of the road ahead). Off
  it, or with the camera swung round the car, the frame is the level's own, at the level's own cost.
- What no view saw (behind a palm trunk as the car pulls out sideways) is a stretched piece of picture.
- The car is not in the views' light: its shadow is the game's soft shadow, and nothing in the scenery mirrors it.
- Only the stretch that has views is shown this way: today that is one stretch, not the kilometre.

## 6. At 16:30: what to run and how to read it

Lane files: `EXTRA_ARGS` gets `-playback` (see the end of `Experiments/SaltlineBake/playback/README.md` for the exact
line and how the views reach the phone). `drive-status.json` then carries a `playback` block:

- `framesFromViews`, `framesFromLevel`, `framesWaitingForViews`, `lastReasonForLevel`: was the stretch really drawn from views;
- `gpuMsOnViewFrames`: the GPU's mean time on the frames drawn from views alone. **This times 12 is the stretch's busy
  percentage at 120 frames a second; the box is 1.67 ms.**

Read it on a cool phone, with an optimised build (remove the lane's `FASTBUILD` file: that build's frame rates mean
nothing). Then, if it is over 1.67 ms, in this order: `-playback-one`; `-playback-offscreen` (does the reading rise by the
old floor? then the floor was the frame path); `-screen-scale 0.8`; the instruments hidden.

## 7. Would splats be better than sheets? (Mobile-GS, arXiv 2603.11531, ICLR 2026, read 23 December)

- What it is: a scene as about half a million soft blobs fitted to pictures of it; no depth sorting on the phone (a weighted
  sum whose weight falls with distance), a small network for the view-dependent part. The authors report 116 to 127 frames a
  second at about 1600 x 1063 on a Snapdragon 8 Gen 3, **74 once the phone is warm**, 4.6 MB a scene.
- Our holes: yes, it would close them. Blobs fill space, so there is no sheet to stretch behind a trunk, and the camera could
  leave the line further.
- Our softness: no. Their pictures score 27 dB against the true ones (24.9 on the outdoor bicycle scene): softer than our sheets
  close to a view, and they name colour shifts and blur in fine texture themselves.
- The box: no sign of it. 74 warm frames at under half our pixels is a GPU that is never idle, not one at 20%.
- It has to be trained for 1.5 hours a scene on a desktop graphics card; we have none in the cloud.
- What to take from it, later: blobs for the few places where sheets fail (leaves and trunks near the rail), sheets for the rest.

## 8. The stretch that exists, and how true it is (offline, 23 December 15:00; nothing seen on a phone)

- Ten views, 3 m apart, **5955 to 5982 m (27 m of road)**, 3840 x 1620, 48 samples, the scene of 13:36. Branch
  `saltline-playback-51282660590`, commit `924c7d32c27f30ebae74ca70c9c4a7e8f2d5f296`; 31 MB for the phone. Twenty views were asked
  for; a view now takes 42 to 66 minutes of a cloud machine (24 this morning: the scene is heavier and the machines swap), so the
  second ten and the held-out frames were stopped at 14:51 to give the machines back.
- Leave-one-out (`playback/leaveout.py`): each inner view worked out from its neighbours 3 m behind and 3 m ahead, twice the real
  spacing, so an upper bound: mean error 9.5 of 255, median 3.9, 95th percentile 36; no holes; 1.7% of the frame still stretched
  picture; fine detail 0.59 of the true frame's. At the real spacing, half way between two views: 1.8% stretched on the line,
  4.9% with the camera 1.5 m to the left, 3.6% to the right. No true frame exists for those, so no error is given.
- What one sees: road, rail, sky and far land hold; the jungle and the grass at the rail smear in streaks; dots along the edge of
  near trunks; thin wires leave a fringe in the clouds; the picture is softer than the cloud's own.
- The cost of a whole kilometre at this quality: 334 views x about 53 minutes = about 295 machine hours, 15 hours on all twenty
  machines, about 1 GB.

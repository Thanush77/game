# n25-mirror: what the car mirrors (25 December 2026, evening)

Branch helper/n25-mirror: 461a4305 (the change), 9c986b11 (README), 511e12b8 (the smear made long instead of round, after the first film). Cloud check of 461a4305: SWIFT OK, 22 shaders, 0 failed; of 511e12b8 (five numbers of one shader line changed): NOT checked in the cloud (its run was cancelled at 21:2x while the Macs were short; the same line compiles in the CPU copy): the check of the merge must show it.
One film of the game itself (cloud Mac, 150 km/h, 461a4305 against -env-walls, sim-films-n25-mirror-macos-26): it runs, "near": "ready", 1485 frames, GPU 11.35 ms against 11.50 (cloud chip). NOT seen on the phone. The final smear (511e12b8) has been seen only in the CPU copy:
the phone's own shader lines (Real.swift between its marks, compiled as C++), the real car mesh and the real panoramas, 120 frames a second of game time. The numbers below are from it.

## What was wrong
1. Only one wall stood in the look-up: on the right, 6.5 m off, up to 3 to 7 m high. All else (palms, poles, all of the sea side, the crowns of the hill side) was taken for something 400 m off: it stood STILL on the paint, faded out in one panorama and in, somewhere else, in the next: every 6 m, 14 times a second at 300 km/h.
   Tried on panoramas 12 m apart against the true one between them, that wall was no better than none (error 16.7 against 16.8 of 255).
   Seen: n25-mirror-palm-in-windscreen.jpg, 250 km/h, 14 frames, left before, right after: before, the palm in the windscreen darkens and pales in one place; after, it slides along the glass.
2. Nothing was smeared: at 150 km/h what stands 7 m off jumps by some 12 pixels of the panorama a frame, so windows and paint showed another random patch of leaves in each frame.
3. Right already, left alone: the car's place for the look-up is that of the frame being drawn (moved frames too: solidCar comes after the choice of a moved frame); the palms' shadows on the car (read along the sun's ray from the same place: no steps; the map is 0.25 m, soft. A smear along the way was tried on the map:
   the change per frame falls only from 0.28 to 0.26 % at 250 km/h, so it is not built in; only about 1 % of the lane is in deep palm shade at all); the shadow the car throws and its contact shadow (Shadow.swift).

## What is new
- car-near.bin (4.6 MB, playback/near.py + near.c, 6 minutes on two cores, no cloud): how far off everything stands, for every 2 m of road and every direction, found from the panoramas alone (four of them must show the same colour there), made even within a slice and from slice to slice.
- Real.swift rz_meet: both panoramas are asked for that same place of the world. rz_fast: smeared by what the car drives in a 120th of a second (four looks instead of two, only where a thing moves by more than 1.5 pixels). Mirrors, glass, paint alike. offB: the road's right turns evenly.
- rz_fall: the light of all sides on a matt surface comes from nine numbers instead of two looks at the panoramas (mean error 0.6 %, worst 4 %).

## Measured (mean over the smooth paint and glass; of 255)
"jerk": how far a pixel's change is from an even change (second difference); "beat": how much the picture's sharpness swings every 6 m.
| camera | km/h | jerk before | after | beat before | after |
|---|---|---|---|---|---|
| left side | 60 | 1.15 | 0.73 | 5.9 % | 3.2 % |
| left side | 150 | 1.51 | 0.80 | 4.7 % | 1.8 % |
| left side | 250 | 1.71 | 0.85 | 4.7 % | 1.2 % |
| right side | 60 | 0.28 | 0.22 | 2.3 % | 1.4 % |
| right side | 150 | 0.39 | 0.29 | 3.3 % | 3.3 % |
| right side | 250 | 0.51 | 0.37 | 3.3 % | 3.6 % |
| behind | 60 | 0.056 | 0.063 | 3.3 % | 1.0 % |
| behind | 150 | 0.105 | 0.127 | 2.0 % | 0.6 % |
| behind | 250 | 0.166 | 0.182 | 2.0 % | 0.5 % |
(Behind, the jerk rises a little: there things stood still before and only faded; now they move.)
The first film, rear window from the side at 150 km/h, on the screen: change from frame to frame 13.1 -> 2.4, jerk 11.0 -> 1.2, but the trees in it had become one plain green (n25-mirror-film-rear-window.jpg): too much. So 511e12b8: soft along the way, hardly across it; leaves are seen again as streaks (n25-mirror-streaks.jpg: before, first try, now at 150, now at 250 km/h).
Half way between panoramas 12 m apart, against the true one there (four places; the map had seen that panorama too, so a little flattering): behind 2.50 -> 1.65, left 5.28 -> 4.53, right 5.48 -> 4.41.
Pictures: n25-mirror-before-after.jpg (one line of the car, frame below frame).

## Not better, not known
- Right side above 60 km/h: the beat did not fall (3 %). Thin trunks and wires can still be doubled a little where the map is wrong by some metres; at close quarters the leaves of the hill side do not fall together exactly (they cannot: each panorama sees other leaves).
- The road mirrored in the doors still swings by about 1 of 255 every 6 m (its sheen differs from place to place); as before.
- GPU on the phone: NOT measured. Counted, a pixel of paint: before 6 looks at the big panoramas; now 4 and one at a small map, 6 and one where things run fast. Glass: 2 before; now 2 to 4 and one. So paint about the same, glass more. Compare on the phone (below).

## To do when merging
- Copy Experiments/SaltlineBake/playback/car-near.bin to STREAM/playback-car/ (without it all is as before; status realCar.near says why). The store's list of files must be made anew.
- After new panoramas run near.py again.

## Flags
-env-walls: all as before. -env-still: the new look-up without the smear.

## On the phone
`-crawl 250 -film 3 -film-at 540:0:0,640:0:90` and the same with -env-walls: look at windscreen, roof and doors. GPU: VARIANTS plain and -env-walls at 250 km/h and swung to the side. status: realCar.near must say "ready".

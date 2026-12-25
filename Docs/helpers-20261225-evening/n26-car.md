# n26-car: what the car mirrors, and the car itself (26 December 2026)
Branch helper/n26-car. Part 1: 0aabafc8 (already merged, 02d7501c). Part 2: code and data together: ebce80da (holds saltline-bake of 02:06). Swift check of ebce80da: SWIFT OK, 22 shaders, 0 failed.

## 1. The reflections that jumped (Andrew, 23:59)
Why: every leaf was shown by two panoramas mixed, another pair every 6 m; how far off it stood came from a map that changed every 2 m, so it was pulled about (the "torn" side glass in 20261225-235804/film-2, frame 291, is this: rendered again
from the same camera, torn with the old look-up, whole with the new one); and at 300 km/h a trunk stood two of its widths further on in every frame. NOT the cause: the car is drawn afresh in every frame, moved ones too.
Now: world.py unrolls the kilometre once: left side, road, right side at 24 points a metre, joined where neighbouring panoramas agree; sky, sea and hills from pictures with nothing near in them (median of many panoramas). rz_world: the mirrored ray
meets the road or one of two slopes there. One source, so nothing fades or changes shape. Smeared along the road by 2.2 frames' way, from 100 km/h on from streaks (sharp across the road). Soft metal under the lacquer and the mirrors from it too.
Second difference from frame to frame (of 255, CPU copy of the shader, 48 frames; old -> new):
| | 60 km/h | 150 | 300 |
|---|---|---|---|
| from behind | 0.13 -> 0.06 | 0.25 -> 0.08 | 0.42 -> 0.13 |
| from the left, behind | 1.03 -> 0.51 | 1.38 -> 0.62 | 1.67 -> 0.71 |
Cloud film of the game at 150 km/h: lines of the panes over 60 frames are unbroken. Off: -env-panos. Data: car-world.bin (29.7 MB).

## 2. The car (cabin/dress.py works on car3.bin; the old files stay)
Found, biggest first:
- 40,000 to 50,000 corners looked into their own surface and had been baked with NO light: all tyres, the wing's underside, parts of the tail: ink black. Turned round, light worked out again for all corners outside the cabin.
- The joints' ribbons lay about 1 mm under the paint: broken lines. Laid on it.
- Every edge razor-sharp: 7,000 hard edges got strips of 1 to 3 mm whose normal runs from face to face.
- Lamps in front one white patch: five lenses in a dark case with a light line, seen in depth. Tail lamps brighter with a hot core. Openings black: six-sided mesh. Discs drilled (the holes turn with the wheel), tyre sides with rings and band, exhaust ends heat-stained.
- New parts: door handles, lid pins, aerial fin, towing strap in front. Paint: brighter blue toward the eye, same dark blue away from it.
- Wheels at speed were four hard copies (a fan of lines in films). From about 50 km/h on they are drawn once, their spokes as one half open shape turned about the axle, as dense as they cover each circle.
Not done: flakes and orange peel (finer than a pixel at the game's distances: would only shimmer), glass edge and thickness (tried, showed black shreds inside the panes, taken out).
Triangles: phone's list 216,027 (before 188,607; veils 8,000 of it not in the solid list); seen from behind 68,000 solid (before 60,600); wheels 37,000 once at speed (before 36,100 four times over): about 105,000 sent instead of 205,000.

## Files for STREAM/playback-car/ (from Experiments/SaltlineBake/playback/)
car-world.bin 29,744,788 (already there); car4.bin 11,471,304; car4.json 4,349; less4.bin 5,864,572; less4.json 217 bytes. car3.* and less.* stay for -car-old. All four 4-files must be there, else the old car is drawn. The store's list must be made anew.
status: realCar.car "4", realCar.less "ready", realCar.world "ready".
Flags: -wheels-four (fast wheels as before), -car-old (old mesh and its shading), -env-panos (old reflections).

## What was seen where
- Cloud films of the game (Xcode 26, cloud Mac): the new car straight ahead and swung to the side at 150 km/h, standing and swung all round (n26-car-film.jpg); status car 4, less ready, world ready. The black spikes beside a fast wheel in the first film (thinned triangles with one corner left out) are gone in the second.
- GPU there, same place, 150 km/h: 9.92 ms with the new car, 10.09 with -car-old (one run each, different length: about the same). On the phone: NOT seen, NOT measured (locked).
- CPU copy of the shader: n26-car-before-after.jpg (left before, right after; made before the wheels' veil).
For the phone: -crawl 0 -film 3 -film-at 430:0:240 ; -crawl 250 -film 3 -film-at 540:0:0,640:0:90 ; GPU with VARIANTS plain, -car-old, -wheels-four, -env-panos.
Tail in full shade is still a dark blue; a brighter one is one number: -car-shade 1.4.

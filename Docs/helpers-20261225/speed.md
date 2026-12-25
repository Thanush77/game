# speed: the picture while driving (25 December 2026)

Branch w25-speed (from ddab731e), pushed to swift-try/speed25. Nothing of this has been seen on the phone.

## What was wrong, and how it was found
1. Straight ahead the far road and its palms go sharp and dull with every picture passed. Film 205006/1 (197 km/h): the fine contrast in the middle of the frame swings by about 11 % (+6 to -4.5) at 18.1 to 18.3 times a second,
   which is 54.8 m/s over 3 m. The same on the CPU from the phone's own files: two pictures laid over one another lose 4 to 12.5 % of their contrast in the middle of the mix.
2. Swung round at speed the pictures did not blend, they switched. chooseShots replayed on the CPU, camera at 40, 90, 150 and -90 degrees over 1.2 s stretches: at 300 km/h in the worst 5 % of frames 56 to 87 % of the weight changes in ONE frame.
3. A picture faded in over 0.2 s from when it was first chosen: 17 m of road at 300 km/h.
4. Loading was first in, first out: what the camera swings to waited behind far-away pictures. Reckoned (three threads, the packs' real sizes, my own guess at the time for one picture): 300 km/h, held swung, reading four times slower than the
   guess: 31 % of the needed pictures late, and the circle shut 13 % of the time, which pulls the camera back. At the guessed speed it was about 1 %, so this bites when the phone is hot or busy.
5. The sea: live waves stopped in one frame above 11 m/s, and each time a camera swung at speed came back.
6. Boats and buoys near the shore were taken for water by the live sea: their hulls vanished when the car stopped.
7. Reflections: all 166 panoramas were held in the runs of 24 and 25 December (status files), so none is missing. But each was looked up as if taken where the car is: near things faded out at one place and in at the next, 14 times a second.
8. Lap line with the camera swinging: two cars through one another for 0.4 s (film 221306/2).

## What was changed
| commit | what | functions | flag for the old way |
|---|---|---|---|
| 9e523dca, 90e15ea9 | the mix keeps its sharpness; the blur pass now also runs from 11 to 72 km/h | pb_blur, drawOnce, chooseShots | -pb-no-even |
| af364c1d | swung at speed the pictures come and go evenly along the road (from 30 to 100 km/h it takes over); fade only for a picture that came late | chooseShots, load, loadRing, Held.born | -shots-nearest |
| e4a5bf67, a732b05f | nearest and looked-at first, at most 30 waiting; a late picture pulls the camera back only after 0.25 s; road sheet comes in from the camera's feet | swingRoom, encodeShots | -ring-fifo (the sheet: -shots-nearest) |
| f733384a | live sea at every speed as a level sheet with a depth test; boats stay | ws_vert, ws_frag, wt_water, wt_sea_only, wt_frag, choose, drawOnce, warmRest, SeaSheet.lay | -sea-slow-only, -sea-over-boats |
| 5eb310a4 | near reflections (road, jungle side) run along the paint | rz_way, rz_env2, RealCar.around, say; cabin/look.cpp | -env-fixed |
| a59f7ae0 | the lap dissolve is cut to 0.1 s where the two cars do not fit over one another | SLDissolve.draw | -no-dissolve-fit |

All on by default.

## Measured (on the CPU, not the phone)
- Sharpness: with 0.14 given back the contrast stays within 5 % of the single pictures (-4.5 to +3.2 %, three places of the road, two parts of the frame); without, it falls by up to 12.5 %.
- Most weight changed in one frame at 300 km/h, camera held swung: 63 to 92 % before, 13 to 18 % now. While it swings at 150 degrees a second, single frames still reach 44 to 56 % (a new direction comes in at the frame's edge); 95 % of frames stay under 24 %.
- That costs about a fifth more shading while swung at speed (2.28 to 2.73 pictures a pixel, 18 views).
- Loading, same reckoning as above: 31 % late becomes about 1 %; circle shut 13 % becomes about 1 % before the 0.25 s grace, which was not reckoned.
- Sea: 2.7 and 3.7 % of the frame in two views straight ahead; palms, signs and rail stay clean in front of it. The CPU picture used a rougher depth test than the phone's.
- Reflections: tried on panoramas 12 m apart against the one between: lane dashes fall in the right place, the jungle's top edge bends a little. By plain colour difference it is better near the horizon and on the jungle side, worse on the asphalt close to the car.
- Cloud check: Swift and Metal compile without errors up to 5eb310a4 on this branch, and for all of it, last commit included, in the main session's merge 9ecc6525 (swift-check-merge25). The branch's own check of the last commit was still waiting for a machine.

## Only the phone can show
GPU time of all this, above all: the pass from 11 to 72 km/h, the sea at speed, a second look-up on the car's paint.
- VARIANTS at -crawl 60, 150, 200, 300 without film: plain; then with `-pb-no-even`, `-sea-slow-only`, `-shots-nearest`, `-env-fixed` each. Compare gpuMsMedian, gpuMs95, ease, ring.tooLate.
- Films: `-crawl 200 -film 6 -film-at -200:0:0,-600:0:0` (sharpness, sea straight) and `-crawl 300 -film 6 -film-at -150:0:400,-400:0:-400,-700:0:400` (swinging, the lap line). seaSheet in the status must say "laid" above 0.
- Parked at a place with boats (metre 264 to 267 of the pictures): the hulls must stay.

## Left
- Going from the straight way of drawing to the swung one still changes the sharpness (full size to 0.88 and less, by ease): cost, the gpu helper's side.
- The panoramas hold a white van and a plane, seen in the reflections; his rule is no other cars. Needs new panoramas or painting them out.
- The far lane has pictures only every 12 m in many places; there each one is mixed over a longer way.

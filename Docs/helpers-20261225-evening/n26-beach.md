# n26-beach: the beach and the sea's edge (night of 25 to 26 December 2026)
Branch helper/n26-beach, last commit ff15ab87 (SWIFT OK, 22 shaders, 0 failed; merged with saltline-bake of 02:50). Flag -beach-old = the shore as before. Needs Experiments/SaltlineBake/playback/coast.bin (4,377,332 bytes) in STREAM/playback-car/; without it (or with round one's) the old sea is drawn. drive-status seaSheet must say "beach new".

## What was wrong
1. Blocks of water on the sand: the pictures' shore is a scanned slab of sand 3 to 4 m high that hides the water's edge, and there is none from y = 4000 on. Squares marked water, and squares among leaves that hold only sea, stand in the pictures' depth as near as the leaves; bright sand counted as wet. Mended by not using the pictures' shore at all, not by repairing those three rules one by one.
2. Poles and trunks cut at the horizon (690 m): NOT the sea. Marks 3 (struck out) in tags-8: the vote counts a round pole's sunlit and dark side as "another colour". Proof: n26-beach-poles-tags8.jpg (right-hand pair of columns: struck pieces left out). Handed to main, with a rule that was tried on numbers only.

## What was made
A beach of its own (coast.py; co_* in Playback.swift; Sea.swift): a waterline from 334 pictures' depths, sand running down to it, shelf and bar, swell that rises, breaks here and there with gaps, sheets of water running up with a lace rim, a dark wet band that mirrors the sky, weed line, driftwood, shells. Worked out in the world, so it stands still while the camera turns.
IT IS A CHANGE OF THE PLACE: the sand is wider and the water lies further out than in the pictures, all along the kilometre. Buoys and boats that lay there are gone.

## Measured (local renderer, 2868 wide, four swung views)
- Texture reads per frame pixel, sea and beach: 0.51-0.66 before, 0.53-0.67 now (equal in two views, about a quarter more in two). Arithmetic went up and is not counted.
- GPU milliseconds: NOT measured anywhere.
- Aliasing (one sample against nine), round one: like the old sea near the horizon, worse 28-60 lines under it (7.7 -> 11.1 and 5.1 -> 6.9 of 255: the foam's edges). Not measured again.
## Seen
- Local renderer: s 5454, 5587, 5637, 6077, 6127, 6180, 6237, always the sea side only.
- Cloud films (merge25): round one at 250 km/h, neighbouring frames steady, stones stay; round two standing at 17 and 690 m, 60 and 250 km/h: clean. Round three (ff15ab87) standing at 17, 150, 690 m and at 250 km/h: broken breakers, clean sand, stones stay. At 250 km/h that chip's black squares hide the middle distance: only the near part was judged.
- 690 m, standing, camera swinging, round three: at most 0.075 % of the picture (median 0.003 %) is like neither neighbouring frame within 9 pixels; no rocks come and go.
- Still broken there: a palm trunk at the left (sim-films-n26-beach-macos-26, 1/film-2 frame 270). Probably the struck marks again; not examined.
## Not done, or not known
- Never seen on the phone.
- Compared with photographs from memory only: the image search gave nothing.
- No caustics, no shade of palms thrown on the new sand (only shade that the pictures' own slab had is kept), no white water at rocks. No breaker really curls: it is white water on a rising crest.
- Small dark crumbs of leaves above the grass, and sticks standing in the water, are the pictures' remains.
## On the phone
A: -crawl 0 -film 3 -film-at 17:0:300,150:0:240,690:0:240 ; B: -crawl 250 -film 3 -film-at 130:0:0,250:50:0,640:0:0 ; C: B with -beach-old, for gpu_ms.

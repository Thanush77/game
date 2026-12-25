# n25-swap: looking round the car, one thing shown by one picture (25 December 2026, evening)

## What was wrong, with evidence
- The picture taken nearest to the CAMERA led. The camera runs five metres to and fro on its oval as he swipes, so within one swing a plant was led by three or four pictures taken metres apart, one after the other. Seen in the
  cloud film of 877 m (before) and in strips that follow one place of the world: a banana plant with three leaves becomes, 100 frames later, one with a single upright leaf; a trunk at 420 m changes its bark.
- Where two pictures' depths did not agree, their colours were still mixed: 1.1 to 1.9 % of the upper half of the frame showed two things at once, each half there.
- A picture was only asked when its way overlapped the frame far off; what it has close by came in some frames late (the trunk at 420 m, frames 49 to 52).

## What is changed (Playback.swift only, chooseShots and sh_*)
1. leadingPlace: the pictures taken round the CAR's nearest place lead, wherever the camera looks; another place only when it is nearer by 35 cm. In the far lane the far row's own places. All others only fill, best 0.15 of a leader's part.
2. Where two pictures disagree by more than 4 to 8 % about how far off a thing is, the one that counts more is shown alone, softly only where they count alike. Mixed only where they agree.
3. A leader counts by how near its picture's middle it has the thing: of two leaders each keeps its own part of the circle.
4. A leader's own part shuts the depth at once: less to shade.
5. A leader that comes into the frame as the camera turns is there whole; a change of leader (the car rolls on) still takes a quarter of a second (shotsGlide).
From about 65 km/h on (quick >= 0.5) and with the camera down the road nothing changes.
6. Between the road's own view and the first of the six ways the outer-edge pictures lead (35 degrees off the road), where one was taken within 3.4 m of the car.
One commit on helper/n25-swap (see git log; the RUN file is as it was). The same source was compiled and ran in the cloud film run (run 51807377678, commit c277db80). The Swift check passed the first version only (c55b3bf3: SWIFT OK, 22 shaders, 0 failed).
Not compiled with the Mac's older Xcode 16.1.

## Measured with the local renderer (the phone's own pictures, no wind, no waves, no car), before -> now, a whole swing
"Not there 24 frames later": share of the upper half that, moved by its own depth, is something else 24 frames (15 to 20 degrees) later. "Double": two things shown at once. "Shaded": pixels of pictures drawn, frames' worth.
- 877 m: not there 13.5 -> 9.9 %, double 1.6 -> 0.4 %, shaded 2.58 -> 1.96
- 690 m: not there 16.4 -> 13.5 %, double 2.1 -> 0.3 %, shaded 2.59 -> 1.90
- 250 m (views down the road missing here, and before step 6): 13.9 -> 12.2 %, 1.1 -> 0.3 %, 2.02 -> 1.74
- fine contrast 3 to 8 % higher. From one frame to the next (3 frames) hardly a change: the gain is over the whole swing, not in single frames.
- rolling at 20 km/h: "not there" unchanged (14.8 -> 14.6 %), double 1.7 -> 0.4 %, shaded 2.25 -> 1.62
- against ten true pictures left out (the outer-edge ones, the camera where they were taken): badly wrong pixels 34.8 -> 33.2 %, mean error 23.8 -> 24.9 of 255. As true as before, not truer.

## Cloud films (420, 690, 877 m, 240 degrees, now and -shots-near in one run)
- SEEN: the banana plant at 877 m keeps one shape from frame 72 to 148; before it became another plant at about frame 120.
- NOT better: the same measure over the films' pixels (all plants, poles, rails 4 to 45 m off): 420 m 20.9 -> 22.2 %, 690 m 27.4 -> 26.8 %, 877 m 23.5 -> 23.5 %. That run's chip loses cut-out squares wherever the road's own pictures (v*) are drawn, before
  as well as now; now they lead in a wider part of the swing (palms at 420 and 690 m, frames 310 to 348: worse there than before). The same pictures are whole in the local renderer. That the phone draws them whole is an assumption from its straight-ahead films.
- WORSE, and not the chip's: what is seen far from where its leader was taken is drawn out or bent more than before: a trunk at 877 m (frames 64 to 116), a tree's branches at 690 m (frame 100), the foot of a palm at 690 m (frame 348, already bent before).

## Flags
-shots-near: all as before. -shots-mixed: only the mixing of pictures that disagree as before.

## To film on the phone (it decides)
-crawl 0 -film 3 -film-at 420:0:240,690:0:240,877:0:240 and the same with -shots-near; then -crawl 20 -film 3 -film-at 550:0:240. Look at the palms on the sea side at 420 and 690 m (frames 300 to 350): if squares are missing there, use -shots-near.
Also the far lane (-film-at 877:3.4:240): only written, never seen. GPU ms of both.

## Left
A trunk drawn out at a leader's far side needs better depths (or outer-edge pictures every 6 m instead of 12), not another choice. Rolling, everything still changes hands every 3 m.

# n25-light: the picture as a whole (25 December 2026, evening)

Branch helper/n25-light (7 commits on 1c7fa752, Playback.swift only, no RUN file).

## Faults seen in tonight's phone pictures (20261225-184345), worst first
| # | Where | What | Why | State |
|---|---|---|---|---|
| 1 | palms, trunks, poles, left and right third, at speed | dotted hairs 20 to 25 pixels beside every trunk, crowns fallen into dots, hard trunk edges: in every second frame (film-0: 125, 127, not 124, 126) | the moved frame was looked up AND smeared in the old picture: the soft edge stayed where the trunk had been. The guard against it worked in screen pixels, half a cell where the frame has fewer columns | mended |
| 2 | whole frame | milky: sunlit asphalt 52 % grey, sky 68 %, inside of the jungle as light as its leaves, clouds flat | the pictures' own tone | mended (film) |
| 3 | trunks and crowns, drawn frames too | comb and weave of dots in the smear | one look in seven pixels, scattered by the whole distance; thin leaves missed by the five looks for something near | mended |
| 4 | sea, far | grey rectangles, strips | the live sea | "sea" |
| 5 | looking round | scenery soft | 66 to 100 % of the pixels stretched by plain mixing | better |
| 6 | right rim of the frame | black cells, 1 to 4 pixels wide | taken to be the small picture's last column, not covered (worked out from the picture, not proved) | written, to be looked at |
| 7 | jungle, right edge at speed (drive-shot-3) | shreds, blocky sky between leaves | pieces of the pictures behind near leaves; not the last step | left |
| 8 | sky round palms | tiny pastel specks (compressed leaf edges) | the pictures | left |
| 9 | car | black drawn-looking joints, very dark shaded side | the car | "mirror"/car |

## What was changed
- sm_move + sm_smear2: a moved frame is first made as if it had been drawn (colour, and how near each pixel is in its alpha), then smeared like a drawn one. Off: `-move-once`.
- sm_along: twice as many looks only where they cross edges, evenly laid. sm_four: near things by gather (four pixels a look). Off with the same flag.
- sm_keen: a moved frame keeps the drawn one's sharpness (question of "load").
- lk_frag: the film over scenery and car alike, one draw in the same pass, before the instruments; no texture, no extra pass. `-look X` (0: as before, 1: now).
- sm_lay: Catmull-Rom while looking round at rest or slowly; fades to plain mixing as the shutter opens. Off: `-lay-plain`.

## Measured on the CPU (the shaders rebuilt in C, five places, 70 cm on, against a frame really drawn there)
- Moved frames: pixels with hairs or dots 5.2 % -> 2.4 %; mean difference 4.8 -> 3.4 of 255.
- Smear of drawn frames against sixty looks: off by 2.7 -> 0.9 of 255; more than 6 off on 3.7 % -> 0.24 % of the pixels; 7.7 -> 10.5 looks a pixel.
- Sharpness, moved against drawn: before, left +17 to +22 %, right +10 to +13 % (the false detail of hairs and hard edges: the odd frames of film-0, the moved ones, are the SHARPER ones), middle -5 %. Now left +2 to +4, right +4 to +5, middle -2 to -3, road -4 to -7.
- Film on the phone's shots: asphalt 0.52 -> 0.50, sky 0.68 -> 0.65, jungle 0.20 -> 0.165, below 0.07 unchanged, white lines unchanged. Half precision is good for less than half a step of the screen.
- Looking round at 66 %: fine contrast 3.6 -> 4.2 (full size: 6.8).

## Seen in cloud films
- Commit 2e021be9 (all but sm_keen and the even looks): swung at 200 km/h and parked at 250, 690, 877 m: right, no new fault; frame to frame 0.5 to 0.8 % while swinging.
- GPU on the cloud Mac, swung at 200 km/h: 11.60 ms median new, 11.72 old. Another chip, and hardly any moved frames there: it says only that nothing is grossly dearer.

- Commit 9f5fe9d4 (the same code as the branch), straight ahead, 540 and 640 m, new against `-move-once -look 0` in one run (the films came out at 124 km/h, not the 280 asked for, so the smear is small): 768 and 772 moved frames; "alternating" left 1.5 -> 1.2 and 1.5 -> 1.4, right 2.3 -> 1.2 and 1.8 -> 1.3, middle 1.3 and 1.0 -> 0.7; GPU 10.72 ms median new, 10.64 old, at 95 % 15.7 and 14.4.
  This chip breaks the palms into squares straight ahead, so the hairs themselves cannot be judged in these films. No new fault seen.
- Swift compiles, 22 shaders, 0 failed.

## Not measured
Cost on the phone. My estimate from the number of looks: film about 0.1 to 0.15 ms every frame; smear and move 0.1 to 0.3 ms at speed. The total goes UP by that, not down.

## On the phone
- Films: `-crawl 300 -film 2` straight on, once plain, once `-move-once`, once `-look 0`; parked `-crawl 0 -film 2 -film-at 250:0:240,877:0:240` plain and `-lay-plain`.
- GPU without film: plain, `-move-once`, `-look 0`, each at 300 km/h.
- sharp.py on the straight film: "alternating" left was 8.4, right 3.7.

Pictures: reports25/n25-light/ (moved-frame-*: before, now, drawn frame with the old smear, reference; smear-before-after-*; look-*: before above or left, after below or right; cloud-parked-before-after).

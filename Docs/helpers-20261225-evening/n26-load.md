# n26-load: what he sees as "assets loading" (night of 25 to 26 December)

Nothing of this has been on the iPhone yet (it locked itself at midnight). "Seen" below means the cloud films or the local renderer (/tmp/n26-load: vv.py draws the phone's own v* pictures by the phone's rules).

## Causes, worst first, with evidence
1. The lap line. His own drive log: at 294 km/h he crosses it every 12.2 s, 8 times in 110 s. There a frozen last frame dissolved into another country in 0.4 s: shelter, palms and beach came out of nothing.
2. Every swipe at speed (log, 8 swipes): the scenery begins at 0.68 of the columns and falls to 0.32 to 0.58 within a second, though in most of them frames came on time (I take it that gpu_ms counts overlapping frames twice);
   moved frames stop, for the corners leave the old frame; at 109 s frames were 22 to 24 ms apart for half a second.
3. Things beside the road at the frame's edge. The picture ahead is taken in front of them and shows only the hills there, and was believed as much as the one behind: a hut (310 m), a sign and a yucca (663 m), the tank (879 m) turned to glass and back within
   every 3 m, 28 times a second at 300 km/h. Seen in the phone film of 18:43 (strip of the house at 310 m) and in the renderer.
4. The scenery snapped from 0.58 to 1.00 sharp in one frame when the pictures round the car gave way to the road's own: each swipe's end, and at 90 km/h after each start (log, 10 and 8 changes in two drives).
5. In the film of 18:43 every second (moved) frame had crumbs and white bars beside poles: already mended before this night by n25 (sm_move); not checked again on the phone.
NOT causes (looked for, 144 pairs of road pictures): the surfaces of bushes and crowns hardly change from one road picture to the next (1.1 of 255 a step; more than 24 on 0.2 to 0.4 % of the frame); far palms keep their fronds (seen at double size);
a true road picture drawn out of its two neighbours 6 m apart is wrong by guesses on 0.4 to 0.9 % of the picture: the v* need no vote.
Worst places for cause 3 (share of the frame that went to glass, only the 40 % of the kilometre whose pictures lie here): 750 m 1.7 %, 975 0.8, 894 0.7, 114 0.6, 660, 663, 315, 777, 768 0.5, 912 0.4; mean 0.10 %.

## Mended (helper/n26-load), flag = as before
- 1: `-no-join`. From 170 m before the end on the first picture stands beyond the last one's place as part of the world, turned the way the road runs, tilted by and by (the road climbs 4.75 % there), with its own live sea and beach (`-no-join-sea`), wind and clouds;
  what the last pictures show there steps back. No dissolve at the line any more (it held the picture for five frames), and the camera stays to the car as it was (`-no-join-hold`).
  SEEN in cloud films at 200 km/h: shelter, poles, road, rail, beach lie where they will be; the camera goes on by 0.32 m in the frame of the jump (0.25 in the others), 0.1 m sideways, 3 cm up; the car on the screen moves by 1.8 pixels of 1434 (4 before the last commit).
  NOT judged: the palms' crowns at the jump, for that chip drops cut-out squares, other ones before and after. A whole-picture change of 29 against 11 a frame remains there; I take most of it for those squares, but have not proven it.
- 2: `-no-lead`: a drawn frame reaches beyond its edges as far as the next one needs (4 to 17 % more area, reckoned), so every second one is moved. `-swipe-soft`: sharpness goes by late frames; 0.66 of the rows, at least 0.56 of the columns.
  SEEN at 290 km/h, 120 degrees: moved 241 -> 473, refused at the rim 472 -> 1, fine contrast 3 to 5 % up, drawn and moved frames 2 to 3 % apart, no new holes.
- 3: `-edge-glass`. The picture ahead counts only as much as it would at the place where the thing behind it lies in it (pk_keep). SEEN in the renderer; the cloud chip breaks cut-out squares there, so its film shows nothing about it.
- 4: `-no-soften`. Grows sharp over 1.3 s from as soft as it was (strength fitted to pictures scaled by 0.5 to 0.9). Written and compiled, not seen.
GPU, reckoned, not measured: 3 a tile read on the side blocks (under 0.1 ms); 1 up to a third of one view in the last 100 m, less what the view ahead no longer draws there; 2 should save (half the drawings).
Compiled with Xcode 26.6 only (SWIFT OK, 0 failed); the Mac's 16.1 is main's build.

## To film on the phone (the first one decides)
`-crawl 290 -film 1 -film-at 975:0:0` (and -no-join: is there a jerk, do the crowns jump?); `-crawl 290 -film 2 -film-at 640:0:120` (and -no-lead -swipe-soft); `-crawl 80 -film 2 -film-at 655:0:0` (and -edge-glass); drive-log sharp, dtmax, gpu_ms.

## Left
- At the lap line what the paint mirrors and the asphalt's fine grain change in one frame (0.4 s of dissolve hid it before). Beyond the end near leaves are drawn small without smaller pictures: they may glitter 100 to 40 m before it.
- A lap line crossed with the camera swung is still a dissolve.

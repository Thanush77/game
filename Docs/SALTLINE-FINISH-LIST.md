# STATE, 30 December, 02:00 (read this first)
ON THE PHONE: v94. Started at Andrew's word, 00:09.
- The grey block on the sea's horizon: the backdrop's far mountains end in an upright edge at (-14007, 8199) m. Air before it now (hz_frag, landEdge; only when that place is in the frame). SEEN on the phone, gone (run 20261230-005931).
- The dark crowns from 830 m on (v92): much less, NOT gone: brown scraps on the horizon, a blue rectangle in the sea. That stretch is kept out of the video.
- The box again (v94, 60 %, 20261230-012428 v1): 20 minutes, 119.6 frames/s, no reading under 107.8; 1.95 / 1.71 ms = 23 / 21 of a hundred; heat 2 at the start (it came warm from filming), 1 from 466 s on.
- Without the box, straight after it (same run, v2): 113.5 frames/s, down to 78.7, 214 of 2248 readings under 100; 5.03 / 3.68 ms = 60 / 44 of a hundred; heat 1, 2 from 437 s on.
THE VIDEO: first cut done, 118 s, the trailer its first 36 s; Andrew's voice is missing (his lines stand as subtitles). Experiments/SaltlineVideo.
FILMS for the video: 20261230-002958 (v93), -005931, -011433 (v94), full size of the picture (-screen-scale 1), 85 to 120 frames/s; cut on the Mac: Reports/local/saltline-video/cut.py, in/sheet.py makes picture sheets there (the Mac's upload is slow, some 200 KB/s). -weave at 28 km/h shows the steering; -look-deg D -look-hold holds a side.

# STATE, 29 December, 20:15 (before)
THE BOX IS DONE (v91, on the phone). Andrew, 20:07: the picture faults later. The 62 frames/s in the proof: he had a film running in a small window over the game.
PARKED, written but NEVER SEEN ON A PHONE (v92, sources only, not on the Mac): the two faults near the end of the road, traced pixel by pixel (tools/trace_pixel.py FRAME x,y ...; film 20261229-080223 v6-film-1, frame 220):
- dark torn crowns on the horizon from 830 m on: the last pictures' own headland, turned by the 8 degrees between the road's two ends (frame[1]), 1.5e-6 before the end of the depth, goes before what the first picture has behind its palms (8e-7). Now that goes first, from the horizon to 0.10 over it, left of a third of the picture (pj_backlast, PJ_LAND).
- the dark "roof" in the sea at the left: a hole, pf_mix's colour for what no picture ever saw (0.17 0.20 0.14). The live sea of the beginning ended at 0.97 of the first picture's width; ws_guess alone now reaches 2.2 (seaBeyond; -join-edge-old: as before).
- the grey blocks over the sea's horizon (400 m): not seen in the straight-ahead film of 300 to 398 m; to be looked for with the camera turned.
Phone tests only when Andrew says start.

# STATE, 29 December, 20:00 (before)
THE PROOF ON THE FINAL VERSION (v91, 60 of a hundred, run 20261229-192901 v1): 20 minutes by itself, camera untouched. After the first minute 118.8 frames/s on average; 84 of 2285 half-second readings under 115, 44 under 100, the lowest 61.5. Heat 0 for the first 17 minutes, 1 from 1008 s on. Battery reading 75 to 70 of a hundred (the phone reports steps of five: not a measure).
Work at full clock 1.26 ms (sums) / 1.85 ms (reads) = 15 / 22 of a hundred of the 8.33 ms. The two gauges lie far apart in this run (in this morning's proof of v86 1.91 / 1.64 = 23 / 20): their mean is 1.55 ms = 19 of a hundred, this morning's 1.78 = 21.
The low readings are nearly all two stretches of exactly 62 frames/s, at 604 to 606 s and 629 to 647 s, with the chip's work as before (7.8 to 9.4 ms): the calls came at 60 a second, the game was not too slow for them. Why is not known (a banner, the screen's own rate). One dear moment, 23 ms, at 926 s. Without them some 119.8 frames/s.
So for a claim: "under a quarter of the chip's full power", every single reading at this size being 15 to 23; not "under 20".
Andrew, 18:37: phone tests start only when he says start.

# STATE, 29 December, 18:10 (before)
ON THE PHONE: v91 = v87 + thirds' blocks under the horizon left out + ws_guess stopping early + no rests from carrying in the box. Usual size 60 of a hundred.
CLEAN COMPARISONS (camera untouched, 120 s each, sums / reads at full clock, share of late frames after 30 s):
- 65 %: v89 2.10 / 1.88, 17 to 24 % late; -third-all 2.06 / 1.86, 20 %. v90 2.15 / 1.62, 27 %; -third-all 1.99 / 1.78, 12 %. v91 2.07 / 1.84, 20 %, again 2.06 / 1.84, 20 %; -no-third 1.90 / 1.63, 5.5 %. So 65 % does not hold 120 frames/s (some 95 to 118).
- 62 %: v90 1.83 / 1.71, 5 % late; v91 1.85 / 1.70, 8 % late (109 to 119 frames/s).
WHAT DID NOT HELP, each measured: thirds tested by depth (v89), only the hidden pieces of the thirds sent (v90: they are 5,000 of 134,000, and 95 % are needed), ws_guess leaving at once (v91). askThirds as a whole does cost some 0.2 ms: which part of it is still not known. Leaving it out brings back the scraps behind poles and trunks.
The lane file CLOUD_APP is now CLOUD_APP.off: a program already on the Mac was waited for 25 minutes again. If it is put back: let the script take its own last build when the sources are the same.
NEXT: the 20-minute proof at 60 % on v91 (-film 0 -gpu-measure -proof-quiet, 1200 s).

# STATE, 29 December, 15:12 (before)
ON THE PHONE: v89 (60 of a hundred as the usual size). ITS PICTURE HAS NOT BEEN SEEN YET, and its numbers are spoiled: see below.
THE BOX (1.67 ms), means of sums / reads at full clock, own drive, nobody touching the camera unless said:
- v87 60 %: 1.76 / 1.61. 62 %: 1.94 / 1.68. 65 %: 1.90 / 1.71 and 1.85 / 1.87. 70 %: 2.60 / 2.02. So 60 is about at the box, 65 some 10 % over it. The same thing measured twice differs by up to 0.15 ms: nothing smaller counts as a gain.
- v87 62 % -no-third: 1.72 / 1.71, 0.2 % of frames late (with: 4 to 7 %). Asking the pictures before and after for what both only guess costs some 0.2 ms.
- 65 % films (20261229-125848 v4) against the full frame (20261229-080223 v6), 90 km/h: change from frame to frame 6.99 against 6.93; hardly to be told apart enlarged. -scale-crisp 0.85 makes edges hard; about 0.7 at most.
- -way-rate-most 4, -car-hold 7: no gain. By passes (-pass-clock): the shutter 13 %, the car with its shadow 11 %, the scenery (not marked: by what is left over) more than half.
- v88: thirds' blocks under the horizon left out: no gain to be measured (1.93 / 1.79 at 62 %).
- THE RESTS (carryBrakes) harm: v88 62 % with -no-brake 120 frames/s for 150 s, no frame late; with them 92 to 118. Off in the box since v89 (-brake: as before).
- v89: thirds tested by depth (askThirds, skyLift; -third-all: as before). NOT MEASURED: in 20261229-143024 v1 the camera was swung for two thirds of the drive, v2 was cut off, 3 to 5 did not run.
Reader: `python3 in/straight.py RUN...` (lane folder): how much of a drive looked straight ahead, and that part's work and late frames alone. Look there first: a hand on the phone spoils the means.
NEXT: 62 % / -third-all / -no-third / 62 % again, 120 s each, phone untouched; films at 300 and 900 m with and without -third-all; then the size, then 20 minutes of proof.

# STATE, 29 December, 11:25 (before)
ON THE PHONE: v86, THE BOX as the usual way: a frame of 60 of a hundred of the screen (1720 x 792), its fine contrast given back (-scale-crisp), every second frame carried along. -no-box: as before.
PROOF (run 20261229-105236, v1: 20 minutes by itself, charging): 119.3 frames/s on average after the first minute (101 of some 2300 readings under 115, 3 under 100), heat 0 to the end. Work at full clock 1.91 ms (sums) / 1.64 ms (reads) = 23 / 20 of a hundred of the 8.33 ms; the box is 1.67. Before (-no-box, 20261229-080223 v4): 4.28 / 3.25; v80 after 20 minutes: heat 2, 102 frames/s.
- 55 of a hundred (20261229-103927 v2, 2 minutes): 1.50 / 1.67, steady 120; softer. Drawn anew every fourth frame at 65: 1.51 / 1.33 but 97 to 120 frames/s.
- NOTE for any claim: iOS takes the chip's clock down to some 22 of a hundred, so a plain "GPU busy" gauge shows nearly 100. The 20 of a hundred are of the chip's full power.
- Picture, 60 against full, phone films at 90 km/h: change from frame to frame 7.06 against 6.93; enlarged, edges (rail, palm trunks, car) a little rougher.
- The cloud builds the app (workflow saltline-app, branch cloud-app; lane file CLOUD_APP): on the phone within a minute or two when a machine is free.
OPEN: a dip at about 40 s after starting (94 frames/s for a few seconds: iOS lowers the clock); dark torn patches behind the palms seaward of 900 m; the older points below.

# STATE, 28 December, 07:00 (before)
ON THE PHONE: v82. Signed until 3 January, 23:11.
- The screen itself calls for each frame (CAMetalDisplayLink, latency 2), the usual way now; -no-metal-link: as before.
- The usual drawing while it is on time; CARRYING (sw_guide, sw_lay, every second frame) by itself once some 5 of 100 frames come late (carryResting, carryOn), which is what a warm phone needs. Heat 2 after 15 to 30 minutes on the wire: v80 102 frames/s, v82 117 to 120 (20261228-044559 v1 against 20261228-055554 v1 and v2). -carry: always, -no-carry: never.
- Why not always: v79 did. After 20 to 80 s a COOL chip fell into a clock at which every second frame was late and stayed there, 80 frames/s to the end of the drive. My tests of 42 s had ended before that: never judge by less than 150 s again.
- Pictures round the car: 520 MB from the start (-ring-850: as before). With 850 iOS warned some 18 s into nearly every drive, and in about half of the drives the chip then stood still for 50 to 110 ms several times. Run 20261228-052250: five drives, four without a gap over 38 ms, one with two of 42.
TORN EDGES (v73), before and after on the phone at 900, 60, 400 m: runs 20261228-041504 v5 (-leads-by-place) and 20261228-031909 v6: tank, ladder, hut whole.
THE BOX (1.67 ms) IS NOT REACHED. Work at full clock (sums / reads, means): own drive and 90 km/h 4.4 to 5.0 / 3.2 to 4.3 ms; carrying 3.8 to 4.6 / 2.7 to 3.2.
OPEN: faint grey blocks just over the sea's horizon (400 m, seaward; some 15 of 255 darker). All pictures have the sky right there (hz3), the sea's passes stop below the horizon; not found where they come from. Counting the clean sky as known down to the sea (v81) did not mend it; laying the clean sky over all that is nearly like it did, but washed out the mountains' foot: dropped. Stepped edges at the tank's legs; a few specks on the sand; sharpness of the turned view (about 0.53).

# STATE, 28 December, 02:40 (before)
ON THE PHONE: v78, the usual way without -carry: 120 frames/s in every test (own drive, 45, 90 km/h), torn edges mended (v73). What was tried for the box tonight, all behind -carry (off):
- one drawn picture for four frames in one buffer (v74, v75): work at full clock 4.8 / 3.9 to 3.1 / 2.2 ms (sums / reads), but the chip takes its clock down to 0.32 to 0.41 and the one dear frame in four comes late: 120 at 90 km/h, 80 to 93 at 45 and in his own drive.
- the scenery between two frames in a buffer of its own (v76, -key-ahead): 74 to 89 frames/s: the clock goes by the shown frames only.
- the scenery in two strips and its smear in the next three frames' own buffers (v78, -carry): 3.2 to 3.7 / 3.7 to 4.5 ms, 97 to 120 frames/s: even, but the strips cost more than they save.
THE BOX (1.67 ms) IS NOT REACHED: the usual way costs 4.4 to 5.4 / 2.8 to 3.5 ms at 90 km/h, 3.4 / 3.2 at 45.

# STATE, 28 December, 00:32 (before)
Signed until 3 January, 23:11 (lane file RENEW, renew_signing.sh now; no Apple ID was asked for). Andrew sleeps until 08:30: "take care of everything".
TORN EDGES BESIDE EVERYTHING, cause found and mended (v73): only the pictures of the one place the CAR is nearest to led (leadingPlace, asked for within 0.2 m), so a picture taken 0.1 m from the camera lay under one taken 1.5 m away; and half the corner pictures (02, exactly 0.2 m off) just missed the 0.2. Now the one nearest to the CAMERA leads (chooseShots: leads1, byNear; -leads-by-place: as before). Seen in the cloud's films (sim-films-lead2: 900, 60, 560 m) and on the phone (20261227-234606 v9 against v10). How it was found: /tmp/warp.py lays ONE picture into the film's own camera: every single picture was clean, only their mixture was not.
The vote (cleannew) took 1.4 % of the new pictures' front pieces out; it was not the main cause.
THE BOX (v74, sw_guide, sw_lay): one drawn and smeared picture is carried along for three more frames. 90 km/h, heat 1 to 2, work at full clock by sums / by reads: -no-carry 4.8 / 3.9 ms, carried 3.0 / 2.0 ms; the chip runs at 0.41 of its clock instead of 0.69. The box is 1.67. With MTKView's own calls 85 frames/s (one frame in four is dear and came late), with CAMetalDisplayLink (latency 2) 120: now the usual way. Thin double lines beside near things in carried frames: v75 mends them (to be seen).
The cloud's simulator shows the driving view (two views down the road) broken in blocks: its own fault, not the phone's; its films are good for the swung camera only.

# STATE, 27 December, 11:45 (before)
v72 = v71 + the change of pictures over the whole 3 m at every speed (-pb-short: over the first 45 of 100, as before). Run 20261227-110342 at 45 km/h: the worst frames change 20 of 100 less (p95 1.47 to 1.17), work at full clock 3.0 to 3.8 by sums, 2.6 to 3.0 by reads; seen at 300 m: plants stand still, nothing pops there. If he still sees trees come in: ask for the place or a screen film.
v71: a late frame lowers the turned view's sharpness only when the chip is busy: 0.485 to 0.533 at heat 2, 120 frames/s (117 before). -ease-any: as before.
The box, straight ahead at 90 km/h, heat 2: full clock 8.4 / 4.25 ms, 111 frames/s (v69 6.7 / 4.7): no real step since v69. NEXT for the box: moved frame (3.2 ms), scenery of two views, shutter.

# STATE, 27 December, 10:35 (before)
The Mac had restarted at 08:34 (battery flat); the lane runs again (SALTLINE-lane.command). ON THE PHONE: v70, packs 2412272 and 2412273, tags-10 f4ad75eb. The Mac has about 11 GB free.
Seen on the phone (run 20261227-101753, circles at 900 935 960 985 / 61 400 480 560 m): trunks whole at the left edge at yaw 15 and 30 (his fault of 26 December), hut whole. LEFT: the tank (900 m, yaw 85): torn strip of its ladder beside it, crumbs between the legs; faint specks in the sky beside crowns; jungle streaky at the right edge at yaw 325; white scraps on the jungle rail.
Measured (run 20261227-100143, heat 0): own drive 120 frames/s, median 6.3, p95 10.9 ms. Turned 90 degrees at 90 km/h: 117 frames/s, full clock 3.0 / 2.5 ms (sums / reads), but only 0.485 of the full sharpness (0.66 with -pass-clock). Straight ahead at full clock NOT measured: variant 1 did not start (its numbers are those of the own drive). Passes straight ahead: drawn 5.5, moved 3.2, shutter 1.7, car 1.45; turned: scenery 3.7, car 3.3, moved 1.2, street 1.2.
NEXT: 1. change of pictures every 3 m straight ahead (popping trees; -pb-fade). 2. sharper when turned (ease lets go too much: median 5.2 ms). 3. the tank. 4. box: moved, scenery, car; measure straight ahead.

# STATE, 27 December, 08:05 (before)
The Mac is still off the bridge (since about 03:20). ALL pictures round the car are baked and packed: 2412272 = the two corners ahead (668, names 02), 2412273 = the last in-between ways (1350, names 01); with 2412271 every one of the 334 places has all fourteen ways, none missing. Marks appended to tags-10 (bin f4ad75eb, json f3178c13; everything behind struck out), on saltline-car-files-20261225; saltline_store RINGS, the list and check/sim/PACKS know both packs.
WHEN THE MAC ANSWERS: 1. v70: DONE / build.log; if it failed look at the line that begins with `; private var` after noTiles. 2. measure (-gpu-measure, -pass-clock, straight and -look-deg 90 -look-hold, against -road-late -car-each). 3. free room on the Mac, LOOK360_KM + " 2412272 2412273", tags-10 to playback-car, onto the phone. 4. films of whole circles, first 900 to 1000 m (his torn trunks, the tank). Not seen on the phone yet: none of this may be called done.

# STATE, 27 December, 03:35 (before)
Andrew, 01:47: the box and the open graphics faults, both, through the night; phone on the wire. The Mac dropped off the bridge at about 03:30, while v70 was being compiled (in/v2a.tar is v70).
THE BOX, measured on the phone at heat 2, 90 km/h straight ahead, work at the chip's full clock (-gpu-measure, by sums / by reads): before 12.5 / 8.6 ms and 84 frames/s, v69 6.7 / 4.7 ms and 112 frames/s (runs 20261227-025553 v3 and v2), the picture compared at the same place: fine detail of the road 2.76 against 2.87, of the car 15.5 against 15.8. The box is 1.67 ms: NOT reached.
Found by -pass-clock (what each pass costs, playback.passes): the street's grain (as_frag, two maps with a sixteen-fold long filter) was 3.5 to 4 of 14 ms in every frame; now it goes into the scenery's picture before the shutter. The car (four samples a pixel) is drawn in every second frame and shifted in the other (-car-each, -road-late: as before). The blocks of 32 (-tiles) gained nothing: off.
v70 (not yet on the phone): the same for the camera swung round; a third of the grain's long filter. Next dearest: sm_move (3.2 ms at 0.56 of the clock, moved frames), the smear (1.6 in every frame), scenery of two views (3).
05:50: the Mac still away. Pack 2412272 (run 52029268118) = the two corners alone (ONLY=02, runs 51984124164 and 52003880159, all baked). When 51956774857 has ended: pack 2412273, ONLY=01, runs "51956774857 52003858564", SKIP=2412271. Then the marks of both into tags-10.
BAKING: 52003858564 and 52003880159 bake again what 51956774857 and 51984124164 lost when they were stopped and started once more (their branches could not be written over); all four belong to one pack: RINGPACK 2412272 with the four run numbers, ONLY=01 for the first and 02 for the corners, SKIP=2412271. saltline_store.py on the Mac was out of date and is now the repository's.
Reader: `python3 in/box.py [RUN]` in the lane folder on the Mac prints fps, heat, full-clock work and passes of a run.

# STATE, 26 December, 23:20: THE BOX (read this first)
Andrew, 23:12 and 23:14: he is happy with the graphics as they are; stop everything else (baking, graphics, tests of them), work only on the box: 120 frames a second, under 20 % of the chip, little heat, with this same picture. Then the video with proof.
23:16 to 23:18: he first wanted baking all night and the box tomorrow, then changed his mind: work on the box. Both ring runs were restarted at 23:19 and run on in the cloud by themselves; nothing of them goes onto the phone until he asks. Before that: both ring runs were cancelled: 51956774857 (26 of 68 jobs done, their pictures stay on their branches; pack 2412271 has the first 654), 51984124164 (corners, 18 and 333.5 degrees). `gh run rerun ID --failed` goes on with them, only if he asks.
On the phone: v67, tags-9 14016faa, tags-10 with 2412271. Straight ahead the chip needs 5.5 ms cool, 8 to 12 ms warm; the box is 1.67 ms.

# STATE, 26 December, 00:50 (read this first)

STATE 26 December, 19:35. The Mac is off until Andrew is home. RUNNING IN THE CLOUD: ring run 51956774857 (68 jobs, 18 at once; approved by him at 19:19): six more ways half way between the six, 2000 pictures at most: jobs 0 to 33 every six metres (1002, about 4.5 hours), 34 to 67 the places between.
NEXT: (1) pack: RINGPACK first line 2412271, second line 51956774857, ONLY=01, PB_SOFT=1, PB_CLUMP as before (branches saltline-ringp-2412271-*); marks (tags.py pack ... 11: then tags-11 must be added to the app's list in openTags). (2) try them in the cloud's simulator (saltline-sim.yml, check/sim/PACKS) before the phone. (3) On the Mac: LOOK360_KM + 2412271, v65 (twelve ways, 5f090639), sky_layer.py again (now only toward the sea: a hole with clouds stood in the jungle), disk: about 1.5 GB more is needed. (4) Whole circles filmed at eight places and more, not two. (5) saltline_store.py RINGS, Telegram.
THEN, by his word of 19:19: THE BOX (120 pictures a second, under 20 % of the graphics chip, little heat), with a comparison and proof for the video.

STATE 26 December, 19:15. ON THE IPHONE: v64 with tags-9 md5 14f95672 (films 20261226-190901: whole circles at 690 and 128 m).
- THE CAUSE of cut trunks, half palms and smudges (Andrew's pictures of 18:39 to 18:44): the vote of 25 December had struck out 573,719 real pieces of the front layer; the removed bend signs left invisible plates that hid the palm behind them; and the layer behind things is a blurred guess. Put right: playback/sky_layer.py. Sources of the pictures themselves are clean.
- run_saltline.sh compared the car's folder by names and sizes only: no change of tags-9 had reached the phone since 14:19. Now the marks' contents count too.
- Largest change in one frame, whole circle: 2.1 % at 690 m, 1.2 % at 128 m. Camera even.
- Left: a hole with sky in the jungle at 690 m looking to 240 degrees, a gap in the rail at 125 degrees, small blurs beside the palm (85) and the hut (128 m, 85 degrees), near leaves smeared between two places.
- The driving pictures' marks (tags-10) come from the same vote and are unchanged: straight ahead it looks right.
- NOT YET in Telegram: tags-9.

STATE 26 December, 18:35. ON THE IPHONE: v64 (8edd6d9).
- Andrew, 17:33, on v61: the camera stuck and jumped while he swiped. True: Playback.rest and the snap while the finger was down. Gone: the camera follows the finger evenly (54 to 65 degrees a second over the whole circle, film 20261226-174537; -rests: as from 16:09 to 17:33). Only after the finger is off the screen and the car stands does it glide to where a picture was taken (-no-snap).
- Blinking while swiping: pictures come and go softly and are seven at most (-fills-hard, -shots-fixed 9: before). Whole circle at 325 m: largest change in one frame 8.5 % of the picture before, 1.4 % with five and softly. Five left larger holes than nine: seven is the middle, not yet filmed.
- Pale blocks in the jungle: holes where a bend sign was taken out, filled with the live sea's haze. Now the shade under the plants (co_round).
- Straight ahead at 40 km/h (film v4, v5 of 20261226-174537): no late loading; with and without the marks of 25 and 26 December the same.
- STILL SMUDGED: turned views between the six ways pictures were taken (47 degrees apart, up to 2 m from the nearest one): fences, near leaves, stones. Needs pictures: seven more ways (36 95.5 142.5 189.5 236.5 283.5 333), every six metres, 1169 pictures, 4.5 minutes each on a free machine, 18 at once: about 5 hours. Then pack, marks, phone. Andrew has been asked.

STATE 26 December, 17:20 (graphics only, by Andrew's order of 16:07 and 16:57). ON THE IPHONE: v60 (143f8f65), started with -look 0. BUILDING: v61 (eb1ece30).
- Taken out (Andrew, 16:43 and 16:57: "remove the new dark green", "before 25 dec everything was nice"): the darker leaves (LEAF_DARK 0; -leaves 0.3) and the film curve of 25 December (-look, now 0; -look 1).
- Sea: deeper blue far out, clearer turquoise, more of each wave breaks, higher waves near the sand; sand without the long smears. Seen in the local renderer (/tmp/sv/sv.py) and in the film 20261226-170910.
- 360 degrees, standing at 128 m, whole circle filmed on the phone (20261226-170910): whole plants at all fifteen angles looked at. Left: a road sign's grey back without its post at (135.2, 3645.6), a dark board beside the hut at 72 degrees.
- WHY IT LOOKED LIKE LATE LOADING (log 20261226-164206, his own drive): from 1.2 m to the left of the lane's middle the far row's older, smaller pictures took over at 58 % sharpness and went again (0 % of frames up to 0.4 m, 82 % at 1.2, 100 % at 1.4). v61: from 2.3 m on at speed (-beside-old: before); standing or slow from 1.0 to 1.3 m (-apart 0.4: before).
- v61, parked: the camera rests exactly where a picture was taken (DriveMode.snapEye, Playback.spot; -no-snap).
- With the camera turned at 180 to 260 km/h the sharpness still falls to 0.46: the picture must be put together from more views than the chip can draw 120 times a second.

STATE 26 December, 15:20. ON THE IPHONE: v56 (commit dcf0d94f) with the NEW DRIVING PICTURES (pack 518757438793, 334 pictures from the camera's own place), their guesses voted on (tags-10: 1,033,324 of 16 million pieces gone, 386,450 marked as wood), trunk marks renewed for 687 to 1000 m (tags-9), the nearer shoreline and live sea to the horizon (coast.bin 2bd92f2a), the pale blue rims off leaves and signs (pf_dry, -old-fringe).
SEEN ON THE PHONE at full size (films of 13:31 to 15:09): straight ahead at 128, 325, 690 m and at 38, 60, 110 km/h far better than the pack of 24 December; the palm at 691 m whole from every side to about 80 degrees; at 110 km/h no change of picture stands out in 711 frames (every outlier is a late frame).
IN TELEGRAM since 14:55: the whole new game, 14,413 files, 113 packs, 7.40 GB, checked.
NOT GOOD YET: (1) after 30 s of filming at 118 km/h the phone was warm (heat 1), 12 ms, about half the frames later than 9.5 ms; to be measured without filming. (2) the last 10 m before the line where the kilometre begins again: torn scraps of a palm at the left, straight ahead; with the camera turned the old dissolve (two cars for 0.4 s; -shot-join is in the code, off, not proven). (3) looking back past about 100 degrees: scraps beside palms, softer jungle. (4) small specks in the sky.
NOT TESTED: start from Telegram with this list on the phone (faster start). Helper "plants" (one sky for all): tears palms on the real shaders, NOT merged.
RUNNING: solid/c (run 51924260237, 32 stretches) -> new tags-9 for the whole kilometre.
STORE LIST: the Mac's 55 changed files of the car's places are now on the car-files branch; saltline_store.py names pack 2412269 too.

STATE 26 December, 05:55. PLACES EVERY 1.5 m, measured in the CPU renderer with the first pictures (film metres 5 to 40, four looks, 20 handovers before, 24 now): of the frame 11.0 % changes at a handover at 3 m, 6.3 % at 1.5 m (twice as many handovers); leaves keep their shape. Run 51858264627 is faster than thought: a job takes 1.5 h, all about 10:30.
Phone files so far: pack 2412270 (180 pictures, 30 places). When the run is through: RINGPACK with a NEW number (2412271), SKIP=2412270 added, ONLY=50, then PACKS line 2 + " 2412270 2412271", the vote (clean/**), and so on as below.

STATE 26 December, 04:15. ON THE IPHONE since 03:57: v34 (commit d67c594d) with all pictures, the new car (car4), beach round three, tags-8 second round. The iPhone is reachable but LOCKED: the game has not run on it since 00:02, no film, no number of tonight's work from the phone. The three helpers are finished (Docs/helpers-20261225-evening/n26-*.md).
TELEGRAM: 14,409 files, 7.30 GB, 111 packs in Saved Messages, all there with their sizes, one fetched back the same (04:01).
HALLOW: the card is ready ("look" 04:00: same version, rights fit); "install" needs the iPhone unlocked (it checks that HALLOW stays open, else puts the old one back).
RUNNING IN THE CLOUD since 04:01: run 51858264627, 1,992 pictures at places every 1.5 m (names end in 50), every other place first; first half about 9:00, all about 13:30. WHY: at every handover (each 3 m, below 65 km/h with the camera turned) 8 to 12 % of the frame changes at once, because 1.5 m beside its place a picture draws near leaves out and tears them. That is Andrew's "teleporting and shifting its position".
THEN: Experiments/SaltlineBake/RINGPACK (new number 2412270, runs 51858264627 51822168973 51732529053 ... as before), PACKS line 2, the vote again (clean/**), LOOK360_KM + " 2412270", compile (98ed9f61 or later takes them; -no-half), copy. NEEDS about 3 GB free on the Mac: it has 1.9 GB (ask Andrew what may go: the old GTA preparation, 15 GB, is not in git).
FIRST ON THE UNLOCKED PHONE: REQUEST = auto (EXTRA_ARGS are set), then VARIANTS.next -> VARIANTS, then HALLOW_CARD install.

STATE 26 December, 02:50 (saltline-bake, code v31 on the Mac; iPhone locked itself at 00:02, only Andrew can unlock it: nothing since then is seen on the phone)
MERGED since 01:00: beach round two (coast.bin 4,377,332 bytes, code and file belong together), swipe at speed (-no-lead, -swipe-soft = before), poles behind the bend signs whole again (tags-8 second round, 703 pictures; -no-veil), the picture down the road always among the nine.
FOUND: the yellow bend signs taken out on 25 December took the poles behind them along (pole ends in mid-air over the sea, 690 m; on the phone since 17:45). Not the sea's fault. clean.py: give_back, mark 4 = veil.
FOUND: with nine pictures round the car a wedge beside straight ahead was empty at some places (4.5 % of the frame at film metre 85 to 97). Mended.
SCAN of the whole kilometre in the CPU renderer (160 places, eight looks each): 0.16 % of the frame is empty on average, nearly all the verge at the car, which the app covers with its own pictures looking down; the bus shelter is whole from all sides.
CLOUD CHIP: white scraps along the rail before the jungle and black squares straight ahead are the cloud chip's fault: the phone is clean at the same places.
OPEN: a small kink in one palm's trunk at 690 m; handover from place to place every 3 m (1.6 % of the picture changes); all numbers on the phone (GPU, heat, late frames) for everything since 00:02. The Mac's disk has only 1.9 GB left.

DONE since 00:30, all merged in saltline-bake: tags-8 (the pictures' vote, 7 % of all pieces gone), new beach (coast.bin), reflections from one unrolled picture (car-world.bin), the fillers round the car by the car's place alone (jumps a degree of swipe 1.07 -> 0.012 % in the local renderer; -shots-choose: as before), a warm phone draws the smeared edges coarser (-no-warm-way). Data files are on the Mac (playback-car) and in the car-files branch; LOOK360_KM has 2412269.
ON THE MAC: v27 being compiled (without the warm way); next `bash /tmp/pack.sh vN` + put2 (see HANDOVER of the lane) for the newest.
TO DO: look at the cloud film sim-try/merge25 (125, 395, 690 m; 60 and 250 km/h); helpers' last hand-ins 02:30 and 05:00 (beach a57aef15a34998823, car a6a047cc7b6a4b4a0, load aaa4960325a354a90); when the phone is unlocked: install, films, GPU and heat; HALLOW card; Telegram: `plan` and `send` once more with a new list (new files); report by 7:25.

# STATE, 26 December, 00:30

Andrew, 23:48 to 23:59: massive upgrade on everything, this is the last one: beach above all, broken things like the bus shelter everywhere, image swapping and teleporting when he swipes, loading while driving, car, car's reflections (glitchy, laggy), road, leaves, shade; HALLOW, Telegram, the box. Asleep since 24:00, back at 7:30, full permission, no questions. Token resets 1:30 and 6:30.
THE PHONE IS LOCKED since about 00:02 (screen off): the lane's launches do not run. Only he can unlock it. Until then: cloud films.
Helpers running (he said yes): beach (n26-beach), car and reflections (n26-car), loading (n26-load); hand-ins 02:30 and 05:00. Brief /home/claude/w/BRIEF-N26.md.
FOUND: behind things a picture has not seen it guesses (dark squares), and the main picture's guess beat what a neighbour really saw: torn palms, squares on the beach, posts in the air. Mended by a vote of all pictures (playback/clean.py, workflow saltline-clean.yml, run 51832377564, branch saltline-clean-tags -> tags-8.bin/.json into playback-car and the car-files branch; the app loads tags-8 since commit "The pictures vote"). Seen in the local renderer at 5454 m only.
Outer edges every 6 m: pack 2412269 is on its branches, in PACKS; to do on the Mac: LOOK360_KM + " 2412269", tags-7 (new), tags-8 into playback-car, store list.
MEASURED on the phone: straight ahead at 294 km/h 8.4 ms cool, 12 ms at heat 1, 10 to 16 % of frames late then; swiping at 294 km/h 120 fps cool.

# STATE, 25 December, 23:30 

On the phone since 23:13: everything of the evening's helpers (light, sea, mirror, swap, load, store, birds, feel), commit 49d1924e. v24 (drive log with gpu_ms, heat, sharp, round, moved) is being compiled.
SEEN ON THE PHONE (Andrew swiped himself while it drove, 22:35): 120 fps at 294 km/h through whole turns of the camera, 7.5 ms, heat 0; shots 0 and 3: sea in one piece, car in the middle, no bend signs.
OPEN: in his own drive of 23:14 frames came late (12 to 23 ms, four in ten) at more than 120 km/h from about 200 s of play on, not in the first 200 s and not when standing and swiping. Heat was 0 a minute later. The new log columns must say why.
TELEGRAM: all 106 packs (6.98 GB) are in Andrew's Saved Messages since 22:03, one fetched back the same. car-near.bin came later: at the end of the night `plan` and `send` with a new list.
SAFETY COPY: ~/saltline-keep on the Mac since 22:10 (keys, lane files, HALLOW.app, the game's files as clones). Not in git and not in the copy: old GTA preparation, notes, reports under Reports/local.
IMAGE SWAPPING: the camera's way made smaller for the scenery was tried in the local renderer and is worse (broken poles, not steadier): dropped. The outer-edge pictures every 6 m (154, run 51822168973) are being rendered: pack 2412269, marks tags-8, signs.
Helpers were ended by Andrew's Stop at 22:33 and are not started again without his word; their work is merged.

# STATE, 25 December, 19:50 

ANDREW'S LIST OF 19:37 TO 19:47 (by voice; the phone is with the test since 18:43)
1. Loading: "when I drive I can see the trees, plants, assets still loading". Found on the phone: the pictures for looking round (twice as many since today) were read all the time while driving, three cores, 58 to 93 fps, the frame shrunk. Now far fewer while he looks ahead (easy, -ring-all) and a queue of their own.
2. Images swapping while he swipes round, "for everything, not only plants: the same tree with three or four images building up and one disappearing. I don't want that at all."
3. The sea looks fake (rectangles far out): one colour for the live sea (SEA_LOOSE, -sea-loose).
4. The birds look fake: none until there are real ones (-birds).
5. Camera: leaps left and right as a swipe begins in the left lane (gently, w * (1 - openNow)); the car in the middle of the screen, it stood too close to the pedals (DriveEye.middle, -car-right).
6. Speed 120 again. 7. The yellow scrap at 250 m. 8. GPU under 20 %, long heat and battery test. 9. His ears and eyes: noise, street, reflections, leaves. 10. Driving feel and engine sound against Forza.
TONIGHT (his words: 11 and 12 "you can do overnight"; "whatever we are adding, we need to make it real"; "run the comparison of what ours and what normal would be")
11. SALTLINE inside HALLOW; Telegram streaming (he signs in himself). 12. The safety copy, checked, then the game folders deleted. Signing before 28 December 09:42.
13. Make his claims true, with numbers from the phone: 120 fps at full size, cool over a long drive, GPU share, more than the phone's storage through Telegram. And the comparison on the same phone: the same road drawn the normal way (live) beside ours, fps, GPU and heat.

# STATE, 25 December, 18:00

READY ON THE MAC (compiled 16:39, commit 17950c99; tags-7 in playback-car): as at 15:40 below, and without the yellow bend signs. When Andrew frees the phone: REQUEST = auto. First look at the films, only then hand it over.
- Bend signs: every cloud machine counted them from its own first place (+10 m, then every 20 m), so they stood somewhere else in every group of pictures: double, half see-through, gone while the camera turned. Taken out of 968 pictures (playback/signs.py, signs.json: from which metre each picture's machine counted; mark 3 in tags-7; workflow saltline-signs.yml). 721 of 721 plates found by shape are covered. Cloud films at 220, 250, 300, 701, 760 m: gone. LEFT: yellow scraps behind leaves at 250 m for 3 of 360 frames of a swing, and two tiny ones far off at 701 m.
- Car files in git: branch saltline-car-files-20261225 (all files the same as on the Mac); the store list renewed (13,920 files, 6.97 GB; checked on the Mac 17:56: all there and right).

# STATE, 25 December, 15:40

READY ON THE MAC (compiled 15:2x, commit 8675ccdf, all packs to 2412268, tags-5, tags-6, asphalt.bin without the rectangular repairs): when Andrew frees the phone: REQUEST = auto. First look at the films (flash2.py), only then hand it over.
Since 14:35: 989 of the 996 pictures are in (one place, about 6105, still rendering in run 51732529053); every second frame is moved at all speeds to 324 km/h (-half-to 0.17: as before; compare on the phone); no rectangular repairs in the asphalt.
To judge on the phone: noise in the car, road, blinking straight ahead at speed (the cloud's chip cannot show the straight view), GPU ms and heat.

# STATE, 25 December, 14:35. Limit: today 20:30. The phone is away; Andrew gives it after 18:30 or 20:30

New tool: films WITHOUT the iPhone. `git push -f origin HEAD:refs/heads/sim-try/<name>`: the whole game runs as a program on a cloud Mac with its own clock (1/120 s a frame) and films itself; what to film: Experiments/JSNOWCells/check/sim/RUN; films on branch sim-films-<name>-macos-15 / -26. Its graphics chip breaks cut-out squares (squares missing round palms, shards at rails): this morning's version, clean on the iPhone, shows the same there. Not for speed or heat.

Seen in cloud films, NOT yet on the iPhone:
- Black sea (fault of the 10:42 build): gone, also swung at 300 km/h.
- Leaves darker (Andrew, 13:18; lf_dark, -leaves X).
- Rail with a gap, poles cut in two while the camera turns: each direction is asked for at 4.5 and 9 m too, and a pixel is only closed when nothing can come nearer at 3.6, 6.7 and 12 m (sh_lack). Whole at 877 m.
- Asphalt with stones, cracks, repairs, worn paint (Asphalt.swift, asphalt.bin).
Written, not seen or heard:
- Clouds' shadows off the street; road sheet to 50 m; road metre 6072 laid anew (on the Mac; the copy in git's car files is the old one).
- Tyre and wind hiss down by 13 to 20 dB, gear whine out (-old-hum).
- Far lane's pictures come in over a third of a second (beside()).
- Moved frames at more than 73 km/h: -half-to 0.7 (checked on the CPU only; to be measured on the phone).
Under way: 996 pictures at half-way places (run 51732529053): pack 2412267 (first part, done), 2412268 (the rest); marks tags-5, tags-6 into playback-car; LOOK360_KM.
Phone test: EXTRA_ARGS and VARIANTS lie ready; then a second run `-crawl 0 -film 3 -film-at 877:0:240,515:0:240,420:0:240`.
Open: heat over a long drive; car-files branch and store list (needs Andrew's yes for the upload); HALLOW title card; Telegram; restore_mac.sh save and the folder; signing until 28 December 09:42.

# STATE, 25 December, 10:40 . Limit: today 20:30; the engine is worked on at the same time (Andrew, 09:57)

Seen on the phone (runs 20261225-084436, -091627, -095304):
- 300 km/h 82 -> 117 -> 120 fps (6.1 ms), 150 km/h 120 fps, 300 km/h with the camera held sideways 120 fps (7.5 ms); start with wheelspin, marks, smoke; new engine sound; clean panoramas; new sea (waves.bin); no wind in the plants; crowns no longer pop between the road's pictures.

Written, being compiled or waiting for the next build:
- Andrew 09:28 / 09:41: no wind; a very soft breath at the thin ends only below 32 km/h (pw_soft).
- 09:44: parked and swiping, a plant "is one image and becomes another": no picture's part changes faster than in a quarter of a second (shotsGlide, -shots-snap).
- 09:57: "trees load later at speed": nothing comes late from the disk (tooLate 0). Flashes of one to three frames in bends (rail and plants gone) came from this morning's own saving (one look per part of the frame): two looks again, and the camera stays within the road's own pictures (inside()). /tmp/ph/flash2.py finds such flashes in a film.
- Dark specks round leaves before the sea: the live sea goes into every picture by itself (seaApart, -sea-over-mix).
- "Unwanted sound from nowhere": exhaust cracks thrown by chance, birds, insects, palm wind, pole thumps out (w25-noise; -old-noise, -sound-log).
- Engine: every second frame the scenery is moved by its depth, not drawn anew (sm_smear with SMV; -full-rate).
- Outer-edge pictures, pack 2412266 (180), and tags-4.

Not a fault: pink flowers over the shoulder at y 4230: a branch of the scene itself hangs there (cloud picture v609600).
Open: heat over a long drive; the car-files branch lacks the clean panoramas, less.*, waves.bin, sound.bin, tags-4 (then the store list anew); HALLOW title card; Telegram; restore_mac.sh save and the folder; signing until 28 December 09:42.

# NEW LIMIT: 25 December, 20:30 IST (Andrew, 07:59)

- 07:50 "Ok": the folder `game` (with `game 2`) may be deleted, but only after the new version is on the phone AND restore_mac.sh save has made its copy.
- Second round of helpers since 07:52: review, sound, launch, gpu2, mirror (branches w25-<name>, reports /home/claude/w/reports25).
- Cloud: ring run 51707057103 (outer edges, 180 pictures); panorama run 51708904332 (all 166 again with ALIVE=0: the old ones hold other cars and people).
- Order: phone back -> install and film the version compiled at 07:49 -> correct what the films show -> second version (round two, clean reflections, outer edges) by about 15:00 -> measuring, long heat and battery test, corrections until 19:30 -> honest report by 20:30.

# STATE, 25 December, 07:50 (read this first)

- All five helpers are done and merged into saltline-bake (4d079128; reports in Docs/helpers-20261225). The cloud check is clean (Swift, 21 shaders, the store's own test). It is compiling on the Mac now (run 20261225-073835).
- NOTHING of it has been seen on the phone. When Andrew says the phone is connected: REQUEST = auto. EXTRA_ARGS (two parked films) and VARIANTS (150 and 300 km/h, parked with and without the GPU savings) lie ready. Then the films and measurements that the reports ask for.
- On the Mac and not yet on the phone: far lane's own pictures (packs 2412264, 2412265), tags-3, the new sea map, the driver with the corrected shoulders (car3).
- Cloud: ring run 51707057103 (the frame's outer edges while the camera is swung, 180 pictures); afterwards a RINGPACK without ONLY, tags-4, then the list of files again (saltline_store.py cloud).
- Newest HALLOW.app copies: Reports/local/jsnow-native-recovery-20261212 (12 December). The three app builds of 21 December (saltline-v1, saltline-v3, resigned-v1) were deleted on 25 December at 06:05.
- Before the folder `game` is deleted: restore_mac.sh save (keys, lane, HALLOW.app, the game's files), and Andrew's word on what is not in git.
- Signing ends 28 December, 09:42: renew_signing.sh.

# STATE, 25 December, 06:55 (read this first)

- The disk problem is over: about 5.5 GB free. THE NEW VERSION (n19) IS COMPILED on the Mac (06:21, "COMPILED OK"); it waits for the phone (away until about 08:15 IST). Then REQUEST = auto.
- Everything the game needs is in git now: code and docs (checked file by file against the Mac by hash), picture packs (saltline-kmp-*, saltline-ringp-*), and the files round the car: branch `saltline-car-files-20261225`.
- Not in git: old demo data (Experiments/JSNOWCells/Data-before-saltline-20261221-204157, about 2 GB), GTA preparation (Reports/local/jsnow-gta-intake-20261109, 16 GB) and saves, Telegram sign-ins and TelegramConfig.plist (must never go to git), about 2,000 notes and scripts from Reports/local and "game 2" (packed in the lane folder: notes-from-mac.tar.gz, game2-code.tar.gz; not yet checked for keys, so not published).
- Andrew wants the folders `game` and `game 2` deleted from the Mac for good. Only after the new version is on the phone and after his word on the things that are not in git.
- Five helpers at work (brief /home/claude/w/BRIEF-25.md): speed, gpu, drive, scenery, wrap; branches swift-try/<name>25, reports /home/claude/w/reports25.

# STATE, 25 December, 06:00 (read this first)

- The Mac's disk stayed full (tried 05:33, 05:42, 05:51, 05:58: not even a 64-byte file). No newer version could be built before the limit. The version of 04:36 is on the phone.
- Cloud: run 51569409643 finished, all far-lane places rendered; the last ones are pack 2412265 (ONLY=35, SKIP 2412260 and 2412264). With room: LOOK360_KM += 2412264 2412265.
- EXTRA_ARGS on the Mac is still the older line of four films; outputs/saltline-src/EXTRA_ARGS has the two parked films: send it before REQUEST.

# STATE, 25 December, 05:12 (read this first)

- ON THE PHONE since 04:36 (run 20261225-042218, sources n18 + the new road sheet + the 16 missing places, pack 2412261). SEEN in its films: water tower and poles stay whole when the camera swings; 119.99 fps, GPU 6.6 ms median, 7.4 ms at 95 %, heat 0, scenery at 0.73 of its size, parked. LEFT in the films: dark squares on the sea at the water tower.
- NOT ON THE PHONE: n19 (sea squares, sharper picture, every place loaded when the camera is swung at speed, the lane's new Drive.swift). Compiles in the cloud, with the optimiser too. On the Mac it failed three times (04:40, 04:48, 05:01): "No space left on device" at 04:40 and 05:01, no message at 04:48.
- The Mac needs room (about 5 GB). Asked Andrew at 05:02 for his yes to delete old SALTLINE files (last three runs' films, four old saltline-playback-* sets, playback-before-20261224-082236, handover.tar; about 0.7 GB). NOTHING is deleted without his yes.
- As soon as there is room: REQUEST = auto. EXTRA_ARGS (two parked films) and VARIANTS (150 km/h, no film, measured) lie ready in the lane.
- Far lane's own pictures (pack 2412264, 1.13 GB) stay out until there is room. Jobs 45 and 46 of run 51569409643 are not packed yet.

# READY TO GO ON THE PHONE, 25 December, 02:40 (waits only for room on the Mac's disk)

- Packs 2412261 (the 16 missing places of the near lane; proved on this side at the water tower: pole whole, grass and sea clean) and 2412262 (701 pictures of the far lane): add both to the Mac's LOOK360_KM.
- New road sheet from all of them (/tmp/road/out2 here, parts in outputs/saltline-src): over playback-car/road.bin and road.json. After the join: `playback/tags.py STREAM OUT`, copy tags.* to playback-car.
- Sources: n19 (Swift and Metal compile in the cloud). Then EXTRA_ARGS with few films, VARIANTS away.
- Pack 2412263 (cut 03:50): more of the far lane; add it to LOOK360_KM too. The last six jobs of run 51569409643 (39, 41, 42, 44, 45, 46) end about 04:40: pack 2412264 with SKIP=2412260, 2412262, 2412263.
- The shell on the Mac (device_bash) is stuck since the disk filled up; files can still be sent and fetched, nothing deleted. It needs Andrew's yes and a restart of the Claude app there.

# STATE, 25 December, 00:40 (read this first)

Done and SEEN in films from the phone (runs 20261224-205006, -221306, -223939, -225629):
- [x] Blinking while driving straight: one way of drawing kept, 3 changes in a run instead of about 50 (film at 200 km/h, 119.99 fps).
- [x] Grey plates and patches on the road when the camera is swung (his pictures of 20:57): the road is one sheet of its own (`Road.swift`, `playback/road.py`: 1 km from above, 6 mm a pixel).
- [x] Grey wall at the frame's edge: pictures are chosen until every part of the frame is seen; the drive begins 18 m past the first picture, and backwards ends there.
- [x] The sea when he stops: live (`Sea.swift`, `playback/sea.py`): waves, breakers, foam, glitter. Left over: dark squares here and there (written: filler over water is water; not yet run).
- [x] Clouds' shadows over land, road, sea and car. [x] Palms' and poles' shadows on the car (it had been given none).
- [x] 120 fps parked: 119.99 fps, GPU 6.8 ms median, 7.6 ms at 95 % while filming, scenery at 0.66 of its size (ease). The version of 22:39 had fallen to 52 fps.
Written, not seen on the phone yet:
- [ ] n19 (commit 8e334bc1; cloud check: Swift and Metal compile): poles and palms no longer half see-through; at speed with the camera swung every place's pictures are loaded, not every second.
- [ ] Wind twice as strong with whole crowns (in the films it moves; strength not yet judged by measure).
Open:
- [ ] Water tower, palms fall into squares when swiping: sixteen places of the near lane never had pictures (5808 to 6312). Being made: ring run 51637550746, then a pack.
- [ ] Rest of the far lane: ring run 51569409643, then a pack with SKIP.
- [ ] THE MAC'S DISK IS FULL (32 MB at 23:20, from the evening's films and downloads): no build possible, its shell does not answer. Asked Andrew at 23:20 whether the old films (film-*.mov in Reports/local/saltline-phone, 2.3 GB, not the two newest runs) may go. Nothing is deleted without his yes.
- [ ] Final long test; check against Forza Horizon.

# Added on 24 December, 20:44 (his picture from the phone, 0 km/h, lap 2, seen from the car's right side; limit 25 December, 06:30 IST) - FIRST

- [ ] The ocean side when he stops: grey slabs, shattered blocks along the beach, the lifeguard's tower in pieces. It must look right, with live moving waves. Very detailed and hard work wanted.
- [ ] More shadows, and shadows falling on the car too (palms, poles, wires), and seen in its paint.
- [ ] The car shows no reflections at high speed. Likely: panoramas (one every 6 m, 14 a second at 300 km/h) come too late. All 166 in memory from the start (117 MB).

# Added on 24 December, 20:36 (Andrew leaves it alone from now; limit 25 December, 06:30 IST; restarts are set for 00:33 and 05:33)

- [ ] The driver's hands and the front wheels moved by themselves. They may move only when HE steers (left and right arrows), and then hands, steering wheel and tyres together, correctly.
- [ ] At every speed (slow, middle, full) plants still load in, some things vanish and come back, smudges, and trees and everything blink. Find it in his own drives' logs, not only in my tests.

# Added on 24 December, 20:32 and 20:33 (limit 25 December, 06:30 IST)

- [ ] Parked, facing the jungle, swiping: the same plants vanish for a moment and come back. Cause found: the nearest picture's stretched filler beats what the others really see (the share goes with the twelfth power while the car stands, the filler counts a thousandth). Filler must never beat a picture that sees the place.
- [ ] The beach stands still when he stops. Measured: the water moved by less than a pixel. Written (pb_sea: waves roll to the shore, swells), to be filmed.
- [ ] "A random, full blown wind shaking the trees." Measured in the film of 20:08: palms move 2 to 4 pixels. Much stronger, in gusts, every tree its own way, shadows with it.
- [x] (film 19:53, 119.99 fps, GPU 5.8 ms) Real cabin, real driver, hands on the wheel, live reflections, rigid car, live wheels: on by default.
- [ ] Swinging round while driving: ghost lines on the road before the camera (every second place only was in memory). Written, to be filmed.

# Added on 24 December, 17:09 to 17:11 (his three pictures from the phone; limit now 25 December, 06:30 IST: he made it sooner at 17:38)

- [x] (film 17:33) The car's shadow is gone while it stands and the camera goes round it. Cause: the all-round pictures' road lies up to a third nearer in the depth test than the shadow; written, to be filmed.
- [x] (film 17:33: whole, 119.99 fps; left over: the lifeguard's tower near metre 800 of the pictures, small white tears on the rail, the beach's lower edge) 360 degree scenery: plants, trunks and rail pulled and streaked, square patches at the jungle's foot and at the sea's edge (standing at 0 km/h). The new drawing (-ring-new) cures most of it but is too slow yet.
- [x] (film 17:33) The front wheels must be SEEN turning left and right when he presses an arrow, standing and driving; written, to be filmed.
- [ ] (17:38, again) Nothing may stretch while moving, turning or swiping: scenery and the car's interior. New drawing is on; still to cure: the lifeguard's tower, white tears on the rail, the beach's lower edge; more pictures from the cloud (far lane, places between).
- [ ] My own check of everything against Forza Horizon (look, driving feel, camera, sound, light, small details), what is missing goes on this list by itself.
- [ ] The interior glitches: it is a picture laid on the windows. It must be a real cabin behind real glass (seats, cage, dash, steering wheel).
- [ ] A realistic driver (race suit, gloves, helmet with visor, natural posture) in place of the dummy.
- [ ] When he stops, everything is alive: real wind (changing direction, strength and gusts, every plant and tree in its own way), the waves; and nothing glitches or shakes anywhere, whatever he looks at. Wind written (pw_wind), to be filmed.
- [ ] Reflections on the car (paint, glass, mirrors, wheels): from the real surroundings at that place of the road, smooth, never fake, never flickering. Way: panoramas of the road made of the cloud's own all-round pictures (148 places), mixed along the road, mirrored live by the car's real shape.
- [ ] More shadows wherever they belong: under and inside the car, driver and seats, wheels in their arches, rail and posts, leaves; shade that moves when the wind moves the trees.
- [ ] The driver's hands turn the steering wheel left and right with the arrows, together with the front wheels.

# Added on 24 December, 15:21 (limit now 25 December, 08:30 IST)

Andrew, after trying the 360 degree view and the pedals on the phone:
- [ ] 360 degree view: lines of the scenery are stretched (ring: slanted pieces). [x] The wing and the rear glass break into pieces from the side (solid car, Body.swift).
- [x] (films of 16:14 and 17:02: whole and rigid, size changes 5 % instead of 20 %) The car stretches when he accelerates and brakes: it must be one rigid body on its springs with four rigid wheels (real mesh, the cloud's pictures laid on it); the camera must not pump its size.
- [x] Comparison test with real GT3 cars and with how racing games do it: Docs/SALTLINE-COMPARE.md; correct what differs.
- [ ] 360 degree scenery, new drawing (-ring-new): looks right in the films of 17:02, but 108 to 116 fps and stops of 40 to 70 ms: OFF until 120 fps hold.
- [ ] Far lane: 334 road views and 1,336 all-round pictures are being made in the cloud over the night (saltline-bake 145f4cf2); then LOOK360_KM.
- [ ] No step is called done before its film from the iPhone was looked at.
- [x] Opened by its icon the game ran on in the GPU measuring mode (51 to 66 fps, ways of drawing in turn): the flags of a test are now left out (App.swift, LaunchArgs).
- [x] Trees blink, car shakes at speed: even mix, shutter blur, slow change of the car's pictures (on the phone since 15:06, films from a drive at 295 km/h to be looked at).

# SALTLINE: what is still missing before it is a finished game

24 December 2026, from the phone's own screenshots of 09:28 (`drive-shot-0..6.png`, `hud-shot.jpg`), the code (App, Drive, Playback, Alive) and what finished
driving games on phones and consoles have. Ranked by how much a player notices. Who: the agent's name, or **finish** (this list's own author), or **later**.
State: open / code (written, not run on a phone) / done (seen on the phone).


## State of 22:55, 26 December
On the phone (run 20261226-221648): v67 + one clean sky (playback-car/sky.bin, sky_pano.py), tags-9 14016faa (sky_layer.py with yaw in radians, sky_strike.py), pack 2412271 (654 of the six in-between ways, mostly 5436 to 5970; tags in tags-10, everything behind struck out).
Looked at on the phone, eight whole circles: no scraps behind palms, hut and tank, no pale blocks in the jungle, the torn rail at 61 m whole. Biggest change in one frame while turning 3.6 % (480 m); 7.3 % at 61 m is the first half second after the jump there.
NEXT: 1. run 51956774857 goes on (jobs 18 to 67, until about 04:00): RINGPACK second pack 2412272 with SKIP=2412271, tags appended to tags-10 as before, saltline_store RINGS, LOOK360_KM (needs about 1.5 GB on the Mac and the phone).
2. Turned round while driving (Andrew's own swipes at 89 km/h): sharpness 42 to 50 %, chip 7 to 13 ms. 3. Straight ahead warm: 8 to 12 ms of 8.3: 92 to 120 frames/s. THE BOX is far from met. -proof is in the build, not yet measured with.
4. Small: dark scraps behind the rail at 560 m looking 205, black dots in the rail, frayed edge of the tank and the palms, white backs of the triangle signs at 560 m.

## State of 26 December, 12:15 (deadline 17:30)

ON THE PHONE since 12:03: v52. Black bars in the water gone; the rule sn_* of the morning (holes and white scraps in every crown) off; slow driving shows the ring again where the driving pictures stand beside the camera (they do until the new pack is in); trunks behind poles (sh_who); Telegram order; old levels leave the phone.
TELEGRAM: the whole game (7.30 GB) came from Andrew's Saved Messages to the phone, 11:02 to 11:29; drivable from 11:14 (one of the first packs waited behind later ones: mended in Store.swift, tested in the cloud, not yet on the phone).
ANDREW'S PALM, 12:04 (metre 691, picture r1612900 has part of the trunk at the leaf's distance): v53, compiling since 12:12, needs tags-9.bin/.json from branch saltline-solid-tags (workflow saltline-solid.yml, run 51910526987): put them into playback-car (car-files branch, store list, Mac), then film 690:0:120 at -film-scale 1 and compare with -no-front.
NEXT: KM run 51889670094 done -> KMPACK (Docs/KMPACK-20261226.txt) -> `tags.py pack kmp-518757438793 OUT 10` (tags-10) -> store VIEWS, PLAYBACK_KM -> compare at full size, standing and slow, with the pack of 24 December -> Telegram send. Then footage and numbers for the video.
HELPERS plants, beach, load: stopped at 12:04 by the Stop button. Commit 2fd8b6b6 (h-load: lap line with the camera turned) is not looked at yet.

## State of 26 December, 09:15 (deadline today 17:30; free machines only, no paid ones)

PHONE, 08:50 (v43, films 20261226-085032): car standing turned 135 degrees at 325, 250, 690 m. The camera now stays between the rails (2.8 m to the side of the car, 4.2 m from it; before: up to 8.8 m off the road's middle, over the rail): rail, verge and flowers are whole.
STILL WRONG THERE: a palm without a trunk at 325 m, black bars in the water at 250 m. Cause: the nearest picture was taken where a pole hides the trunk, says "sea" for certain and outvotes the two beside it that see the trunk (drawn here with r1576000 to r2576300).
v44 (NOT YET ON THE PHONE): sn_* in Playback.swift: what any picture surely sees a ninth nearer than the frame shows stands before it (-no-front: before). Drawn in the container at 4 places x 4 looks: trunks back, no ghosts seen. Cost on the phone not measured.
TELEGRAM (NOT YET TESTED ANYWHERE): the game starts after the first 2.2 GB of 7.1 GB; the pictures round the car then come in the order of the road from where the car is, while it is driven. Store.swift, StoreScreen.swift, Playback.swift (ringAbsent); test: check/store_test.swift on swift-try/store.
  To play from Telegram: Andrew signs in himself (Settings, Files, TELEGRAM). Newer files must be sent once more after the new driving pictures are in.
CLOUD: KM run 51889670094 makes the 208 missing driving pictures (126 are on the branches of 51875743879). Then Experiments/SaltlineBake/KMPACK: first line 51875743879, PACK=3, MORERUN=51889670094, the 40 jobs of the first run.
MAC AND PHONE: off since 09:10, Andrew on his way to the office; the compile of v44 begun at 09:00 was probably cut off: start it again.

## State, 26 December, 07:10 (read first)
Andrew, 06:24: still sees assets loading, images swapping, "a lot of glitches" on the left, the rail and the beach "really bad", "so dead". He gave the whole day. No helpers (he stopped them).
- **Cause of the jumps at speed (measured):** since the car was brought to the middle (25 December, evening) the camera stands 0.72 m right of the line the 334 driving pictures were taken from, 4.5 cm higher, turned 2.1 degrees. At each change of pictures (every 3 m) 4 to 5 % of the frame jumps; with the eye on the line 2.6 % at most, and one picture alone (nothing can change) gives 2 to 2.5 (CPU, two places, /tmp/hold: seq.py, hold.c jump()). Two earlier measures of the same night were wrong: they counted movement and rewarded blur.
- **Being made again:** KM run 51875743879 (40 jobs, 334 pictures, PLAYBACK_SIDE/UP/TURN, NO_SIGNS). Then: copy /tmp/hold/KMPACK.next to KMPACK (run id, PACK=3, the same JOB lines), push -> branches saltline-kmp-518757438793-*; VIEWS in saltline_store.py, PLAYBACK_KM on the Mac; the vote's tags for v* pictures must be made again (the piece counts change, old ones are then not taken). The ring run 51858264627 was cancelled for it (its pictures so far are on their branches); the rest again tonight.
- **Beach:** the waterline lay 180 m from the road behind 110 to 190 m of bare sand; now 70 to 110 m (coast.py LINE, FAR = before). Pale blue patches on the sand: squares with a blade and old water in them were laid over the new beach (pf_edge_c), and grey foam was taken for neither water nor sand (co_foam). -edge-water: as before. 33 birds (-few-birds: 9). Seen in the local renderer only.
- v38 = df8cea18 compiled on the Mac, v39 (birds) compiling. Not on the phone yet.

## Where it stands, 24 December 18:30 (Andrew switches the Mac and the phone off for a while)

- **The car lit live** (`Real.swift`, flag `-car-real`, off until its phone film has been looked at). Checked so far only on this side (`SaltlineBake/cabin/look.py` runs the phone's own shader lines): blue paint with stripes, glass over a real cabin, a real driver, reflections from panoramas of the road. The phone has NOT shown it yet: in the 18:22 film it fell back to the older car, cause unknown; the next build writes the reason into drive-status.json (`playback.realCar.says`).
- The 18:29 build failed on a line left over in Body.swift; put right since. **Next step: build and film** (EXTRA_ARGS is set: `-car-real -show-steer -crawl 50 -film 6 -film-at 60:0:0,110:0:420,170:0:-300:40,-260:0:0`; REQUEST `auto`), read `realCar.says`, look at the film, compare fps and GPU, then make it the default.
- Files: `cabin/driver.py, man.py` (driver), `cabin/export.py` (car3.bin/json), `cabin/rt.c` (rays), `playback/envs.py` (panoramas to .rze). On the Mac: `STREAM/playback-car` (52 of 167 panoramas).
- In the cloud, going on by themselves: panoramas (run 51582018433), the far lane's pictures (run 51569409643), for the beach's edge and the rail.
- The 18:22 run: GPU 5.3 ms median, 6.6 ms at 95 %, memory 1.95 GB, heat 0 (older car).

## A. The player notices at once

| # | what is missing or wrong | who | state |
|---|---|---|---|
| 1 | The game has no beginning. A touch on the icon shows black, then the car on the road. No title, no START, nothing says SALTLINE. | finish | code |
| 2 | A half-loaded world can be seen: dark frames until the first two pictures are in memory, "loading the road..." as text over it. | finish | code |
| 3 | The sprint never ends. The clock's line is 1,000 m from the start, but the car is sent back to the first picture before it gets there (the painted stretch is 999 m long): no finish, no best time, no result, ever. | finish | code |
| 4 | "SELF-DRIVING TEST" and "116 fps" stand on the screen. | finish | code |
| 5 | The brake circle covers the car's right rear corner; four grey discs of 94 to 98 points and an unrelated map box: looks like a test build. | finish | code |
| 6 | The seam: at the end of the kilometre the whole coast changes in one frame. | finish (dissolve, lap line) | code |
| 7 | Swiping round the car stops after a few degrees (before: showed the old level). | look360 | open |
| 8 | The birds. Crows are flat black scribbles with hair-thin wings, unlit, 60 pixels wide in the middle of the sea view (shots 1 and 4). | finish | code |
| 9 | No way to stop: no pause, no restart, no way back to the start. A call, a notification pulled down or the home gesture leaves the car driving by itself. | finish | code |
| 10 | The car's picture: slices missing at the wing's struts and round the mirrors, mirrors cut off from the body, both rear tyres one flat grey. | carpic | open |
| 11 | Black and white specks where leaves, wires and the shore meet the sky or sea; they change from frame to frame. | cost (wiggling), look360's packing | open |
| 12 | White line stubs and a white block alone on the road where a line is cut between two pictures (shots 1 and 3, bottom left). | cost / playback packing | open |
| 13 | The car's shadow does not follow the shade: in the shade of a palm the car keeps its full sun shadow. | shadow | open |

## B. The player notices in the first ten minutes

| # | what is missing | who | state |
|---|---|---|---|
| 14 | Results at the end: laps, best lap, sectors, top speed, a new record said out loud. | finish | code |
| 15 | Laps with three sectors and the difference to the best lap while driving. | finish | code |
| 16 | Countdown and a start that feels like one (lights, engine, the throttle held at the line). | finish | code |
| 17 | Settings: sound, vibration, steering kind and sensitivity, camera sensitivity, size and strength of the controls, sides swapped, km/h or mph, frame rate. Kept on the phone. | finish | code |
| 18 | Steering is on or off (two arrows). Every phone racer also offers a sliding pad and tilting the phone. | finish | code |
| 19 | Nothing answers a touch on the controls (no press state). | finish | code |
| 20 | First time: nothing says what the controls do, that the empty screen turns the camera, that holding the brake at a standstill reverses. | finish | code |
| 21 | One camera only, and its button ("CHASE") does nothing while the cloud's pictures are shown: a dead button. | finish hides it; look360 for more cameras | open |
| 22 | A real sound mix: engine in the open against engine under load, gear change, wind, rail. | physics | open |
| 23 | Against the rail or turned round: no word how to get back. | finish (hint after 1.5 s) | code |
| 24 | The world stands still in detail: only the sea and leaves nearest the camera move. Boats do not move at all. | later (their picture is painted; see the note on boats) | open |
| 25 | The mirrored "far world" behind the car is an empty green slope (look 105, view 3): seen as soon as the camera goes round. | look360 | open |

## C. The player notices sooner or later

| # | what is missing | who | state |
|---|---|---|---|
| 26 | A hot phone, an empty battery, Low Power Mode (which holds every app at 60 frames a second): said in plain words, once, not in the way. | finish | code |
| 27 | Errors in plain words. A fault shows as green debug text ("ERROR SALTLINE: ..."). | finish | code |
| 28 | Controller: works for driving (left stick, triggers), but no button pauses, and the touch controls stay on the screen. | finish | code |
| 29 | Left-handed layout. | finish | code |
| 30 | Reduce Motion, Bold Text, VoiceOver names for the buttons. | finish | code |
| 31 | The app's name under the icon is "JSNOW Cells" and it has no icon. | finish (written into the app by run_saltline.sh) | code |
| 32 | The black flash between iOS's launch screen and the first picture. | finish (start picture is there from the first frame) | open |
| 33 | A photo mode: the car stands still, nothing on the screen, a finger turns the camera, SAVE puts the picture into Photos (pause menu, PHOTO). A film camera at the end of a run. | finish; film camera later | code / open |
| 34 | A second place or time of day to drive. One kilometre is seen in 40 seconds. | later (cloud: 334 views, about 5 hours on 20 machines each) | open |
| 35 | Something to drive against: the best lap as a ghost. (The user's rule: no other cars. A line of light or the time difference only.) | finish: time difference | code |

## Notes

- The painted stretch: labels 5400 to 6399, 334 pictures. The car is carried from the last to the first at the same speed and place across the road.
  That place is now the lap line, so the cut in the scenery and the lap's end are one thing, and the last frame dissolves into the next.
- Boats are part of the painted pictures. Moving them needs their own cut-outs from the cloud (like the car's); not cheap, not today.

# gpu: GPU load and heat, 25 December 2026

Branch w25-gpu, commits 1438abd9, ead83649, fabdebc2, f22ad626, 53a11f0f, c48c2175 (cloud check c48c2175: Swift OK, 21 Metal shaders, 0 failed).
NOTHING HERE HAS RUN ON THE PHONE. "Counted" = worked out here from the phone's own picture files. "Estimate" = by hand from the shader lines.

## 1. What was wrong with the picture we had of the load
- "Scenery at 0.73" is really 0.73 x 0.88 = 0.64 of the screen each way looking down the road, 0.73 x 0.80 = 0.58 swung round (`shotRoom`): 41 % and 34 % of the screen's pixels.
- The 6.6 ms (80 % busy) is not work alone: the chip slows its clock when it can. Measured in run 20261224-103547: one frame 4.4 ms at about 0.31 of full clock (so about 1.4 ms of work);
  the same frame eight times over: 21.2 ms at 0.89 (about 2.4 ms each). So the plain ms and `gpuBusyPercent` can stay high after real savings. Compare ms x clockShare, heat, and the step `ease()` settles on.
  The under-20 % box (1.67 ms on the plain meter) may therefore not be reached by cutting work alone. Not promised.
- Of 8.3 pictures a frame the nearest one settles most of the frame; the rest are asked about the part it does not see, and there five of them are mixed evenly (share 0.003 each).

## 2. The passes of a parked frame (road view 1842 x 848, swung 1674 x 770; screen 2868 x 1320)
Work: estimate, thousand million shader steps a frame. The ranking matters, the numbers are rough.

| pass | target, load / store | what is drawn | before | after |
|---|---|---|---|---|
| car seen from the sun (Real.shadow) | 1024 x 1024 depth16, clear / store | up to 217,000 triangles, every frame | 0.03 | 0 standing |
| car (Body.draw, Real) | whole screen, 4 samples, memoryless; colour resolved and stored, 15 MB | 217,000 triangles, heavy shader, over perhaps a tenth of the screen | 0.5 to 0.7 | about 0 standing; target only as large as the car when driving |
| car's shadow, thrown | 896 x 576, 4 samples | already kept from before | 0 | 0 |
| scenery: pieces | BGRA8 stored; RGBA16F + RGBA8 + RG16F memoryless; depth32F stored, 5 to 6 MB | counted, 48 views: 2.92 frames' worth shaded (plain 0.42, cut 0.41, behind 1.37, edges 0.71) | 0.2 | 0.17 (2.37; behind 0.83) |
| scenery: taking each picture into the mean (sh_lay) | same | 8.3 full frames | 0.4 | 0.15 to 0.2 |
| scenery: live sea (wt_frag) | same | whole frame; eight waves on water | 0.1 to 0.25 with sea in view | a little less |
| laying it into the screen (pb_blur) | screen; reads colour and depth | parked too: five depth reads a pixel, then one sample | 0.4 | 0.02, depth not written |
| palms' shadows in the wind (py_frag) | screen | the road, 22 m back to 46 m ahead: wind worked out for every pixel | up to 0.5 | about 0.15 |
| car's shadow laid, car laid in, birds, instruments | screen | small | 0.05 to 0.1 | same |

Down the road at speed (two pictures, shutter): the old phone figures stand (5.3 to 5.5 ms median). There only the smaller car target helps. The shutter reads up to 12 samples a pixel at full size; not touched.
Phone figure to keep in mind: the car's new shadow against the old one was 1.1 ms a frame at full clock (21.2 against 12.3 ms, eight times over). Since then the thrown map is kept; not measured again.

## 3. What I changed
On by themselves (same picture). `-gpu-old` puts them all back.

| saving | off with | proof so far |
|---|---|---|
| parked: scenery laid in with one sample, depth not stored | -no-gpu-plain | the two shaders are the same at zero shutter (read, not run) |
| each picture taken into the mean only inside its box | -no-gpu-box | 249 pictures from 30 views: no drawn pixel outside its box; box 0.78 of the frame on average, 0.84 with wind |
| what lies behind things: far behind in the depth test, nearest first | -no-gpu-behind | behind 1.37 to 0.83 frames; depth trick: no pixel off by more than 1 of 255; order: mean 0.003 of 255, single pixels up to 73 where two pieces lie equally deep |
| standing car and its sun map kept until something changes | -no-gpu-car | written only. Limits: 1/20 pixel, 0.5 % of the sun |
| car's target as large as the car | -no-gpu-tight | written only |
| wind in shadows only where a shadow is within 2.1 m | -no-gpu-shade | road map: 33 % of the road is asked, 16 to 52 % by hundred metres |
| no flag: sh_lay skips pixels a picture does not show; sea asks nothing off the water; waves' constants | (none) | same arithmetic (read, not run) |

Off by themselves (they change something):
- `-gpu-hold 2`: camera and car at rest, sea and wind drawn 60 times a second instead of 120; car and instruments still 120. Halves the scenery passes. The biggest single step left when parked.
- `-gpu-rank`: the next nearest picture alone where the nearest sees nothing. Counted 2.37 to 1.99 frames. Jungle clearly sharper, BUT a palm trunk at metre 5900, looking back, falls into pieces. I do not recommend it as it is.

Found besides: blocks at the frame's edge were left out as if the wind moved nothing by more than 20 cm. By the wind's own formula a crown 7 m up goes 0.6 m (95 %) to 1.6 m, at 9 m up to 2.5 m: leaves swinging in over the edge
were missing. Put right in `Frame.shows` (`-old-cull`: before). It sends a few more pieces.

## 4. What to run (cool phone, optimised build, charger off; VARIANTS waits 72 s a line)
First these three. Each goes through 14 ways in one launch (3.4 s each), scenery step fixed at 0.73:

    -film 0 -crawl 0 -park-at 560 -look-deg 0 -gpu-cost
    -film 0 -crawl 0 -park-at 560 -look-deg 90 -gpu-cost
    -film 0 -crawl 0 -park-at 560 -look-deg -90 -gpu-cost

Read `playback.cost` (gpuMsMean, not the median: with -gpu-hold frames take turns) and `playback.gpu.ways` (clockShareBySums). Work of a frame = gpuMsMean x clockShareBySums / 4 for the "4 times" ways.
A saving is real if its way is at least 3 % under "4 times: as before". Success for all together: "all that keep the picture" at 65 % of "as before" or less; "everything" at 50 % or less.
If a way has under 60 frames, the run was read too early: take that line again.

Then one line each, as it is played (each saving taken out of the new state):

    -film 0 -crawl 0 -park-at 560 -gpu-measure -ease-at 3
    -film 0 -crawl 0 -park-at 560 -gpu-measure -ease-at 3 -gpu-old
    -film 0 -crawl 0 -park-at 560 -gpu-measure -ease-at 3 -no-gpu-plain
    -film 0 -crawl 0 -park-at 560 -gpu-measure -ease-at 3 -no-gpu-box
    -film 0 -crawl 0 -park-at 560 -gpu-measure -ease-at 3 -no-gpu-behind
    -film 0 -crawl 0 -park-at 560 -gpu-measure -ease-at 3 -no-gpu-car
    -film 0 -crawl 0 -park-at 560 -gpu-measure -ease-at 3 -no-gpu-tight
    -film 0 -crawl 0 -park-at 560 -gpu-measure -ease-at 3 -no-gpu-shade
    -film 0 -crawl 0 -park-at 560 -gpu-measure -ease-at 3 -gpu-hold 2
    -film 0 -crawl 0 -park-at 560 -gpu-measure -ease-at 3 -gpu-rank
    -film 0 -crawl 0 -park-at 560
    -film 0 -crawl 150 -gpu-measure
    -film 0 -crawl 150 -gpu-measure -gpu-old

Success: `gpuMsOnViewFrames` x `gpu.clockShareBySums` of line 1 at 65 % of line 2 or less; lines 3 to 8 each above line 1; line 9 clearly under line 1; 119.9 fps and heat 0 in all. In the line without -ease-at, `playback.ease` should climb
from 0.73 towards 1: a sharper picture for the same load. `playback.less`: carKept should be most frames, boxShare about 0.8, sceneryKept about half with -gpu-hold 2.
(`realCar.frames` and `solidCar.frames` now count only frames in which the car was really drawn: low numbers while parked are right.)

Films that must be looked at before this counts as done: `-crawl 0 -film 3 -film-at 923:0:-100,560:0:-100` with and without `-gpu-old`: the car's edge (new target), its shadow while a cloud passes, palms at the frame's top edge.
Then the same film with `-gpu-hold 2` for sea and leaves while the camera is still.

## 5. For merging with "speed"
Playback.swift, functions touched: Way, setWays, new setGpuWays, turnWays, choose (one line), chooseShots (one line: the least share), arrange (new nearFirst), loadRing (one argument), warmRest, warmShots, Frame, new Bend and Reach, encode, new rests,
drawOnce, ease, encodeShots, readSun, swayShade, status; shaders pf_back, sh_lay, sh_back_f, wt_frag, pb_sea, py_frag, new pb_lay, pf_farback, sh_far_f. Also Body.swift (draw, solidCar, laySolid, bz_lay), Real.swift (shadow, new same / sameShade),
Sea.swift (one argument), Drive.swift (-park-at, -look-deg), Saltline.swift (one line).

## 6. Left
- sh_lay on pixels that are already settled: each picture in its own depth range would need no reset, but the road's sheet uses that depth. Not tried.
- Pictures that add nothing (one or two of eight: the steep ones over the road's sheet) are still sent.
- The car while driving is probably the largest cost left: 217,000 triangles, four samples.
- The shutter at full size; the scenery at speed.
- Reprojecting the last frame while the camera moves: not written; leaves and wires would smear, which Andrew has ruled out.

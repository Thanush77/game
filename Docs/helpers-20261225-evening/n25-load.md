# n25-load: reading and preparing the pictures (25 December, evening)

NOTHING of this has been on the phone. The answer to "is it 120 now" is not known.

## What was wrong
- For looking round, 234 pictures and about 320 MB a second were fetched at 300 km/h (counted by simulating swingRoom over 24 s with the real places; sizes from pictures' pixels and pieces; the half-way places are reckoned, not listed). Beside them the road's own.
- The car's own pictures along the road (334) were still read and held, though the car is lit live and never looks at them: by my estimate 0.35 of the road's 1.52 GB. With them the road needs 2.4 GB free at the start (1.52 + 0.9) and no longer got it: tonight's status says wholeRoad false, so the road was streamed as well.
- Each picture: files mapped and unmapped, .q copied twice, two new buffers, keys sorted by comparing, the GPU's list of memory renewed. Which of these cost the frames is NOT proven: playback.loading now says it on the phone.
- The search "is there a picture for every way" by number (k-2..k+2) had no margin: with 12 m between places it finds just the one nearest. If that one is late the circle shuts. In the simulation, with all pictures in time, it never shut (0 of 2,000 places); now 13 m to either side.
- Not my subject, told main: at 300 km/h every second frame is softer (left side 8.4 % tonight, 0.8 to 1.0 % at 09:53). Probably the moved frames; test with -half-to 0.17.

## What changed
- Read with one pread into memory that stays, sorted digit by digit, laid into a buffer an earlier picture left; the GPU's list only when something is new. -old-load; -check-load sorts both ways and compares.
- The car's own pictures are not read while the car is lit live. -car-pictures.
- Looking ahead above 80 km/h: easy begins after half a second, ends at once; of the far lane only its own view of the road, every 12 m.
- Camera swung above 160 km/h: every 6 m, not 3 (-ring-dense).
- At most 150 MB a second looking ahead, 300 swung (-ring-rate N); what is wanted within 0.35 s goes first in any case.
- The scenery's sharpness glides at a third of the speed unless frames are late (-ease-quick).
- Own mistake, found in the cloud films and put right: the status took one lock twice and the game stood still. Do not take the commits before the last one by themselves.
- No files prepared ahead: sorting is fast enough, so no 600 MB, no cloud job, nothing to copy.

## Counted (simulation, looking round only)
| at 300 km/h | pictures/s | MB/s |
|---|---|---|
| before | 234 | 320 |
| main's easy | 92 | 112 |
| this branch | 76 | 101 |
| swung, main's easy build | 316 | 383 |
| swung, this branch | 104 | 122 |

Sorting, C on this machine, 148 + 138 real pictures, same order in all: round the car 1.92 -> 0.80 ms, the road's own 3.13 -> 1.43 ms.

## Seen in the cloud (run 51808885967, commit ae2db4da; a Mac, not the phone)
- 2,164 pictures sorted by the old and the new Swift: 0 different. No loading errors, no picture without marks, no frame with one view late in either launch; 6 frames waited for views in the second launch.
- wholeRoad true, road 1,146 MB (with the car's pictures 1,516), car drawn in every frame. But this Mac is told a fixed 3,000 MB are free: whether it holds on the phone shows in playback.wholeRoad and playback.loading.roomAtStart.
- Work per picture on that Mac, new way: 3.3 ms of one core (reading 1.07, sorting 0.95, texture 1.12). The old way was not measured: the bench (check/load_bench.py, only on swift-try/n25-load) was still queued at 21:31; its answer will be bench.txt on branch swift-check-n25-load.
- The films were at 80 to 160 km/h, not 300. The swung one shows no hole on its contact sheet; the straight ones have that chip's usual missing squares.
- This Mac kept no GPU memory list (toldTheGPU 0), so that part has run nowhere yet. Buffers and textures: 4,759 made for 2,164 pictures, start included; how well they are used again on a long drive is open.
- The final commit was compiled only with Xcode 26 (the film build), not with the Mac's 16.1.

## To do on the phone
1. `-crawl 300 -film 0`, a minute, cool phone: fps, gpuMsMedian, heat, ease, playback.wholeRoad, playback.loading (cpuMsEach, made, toldTheGPU, movingMBASecond), memoryRoomMB.
2. The same with `-old-load -car-pictures` (main's easy build), and with `-no-ring` (tonight's 120).
3. `-crawl 300 -film 1 -film-at 640:0:240`: first moments of a swing at speed; memoryRoomMB after ten minutes (whole road and up to 1.4 GB round the car).
4. `-crawl 300 -film 1 -film-at 300:0:0` with and without `-half-to 0.17`.

## Left
- chooseShots (swap's) reckons with 3 m between places though at speed 6 or 12 m apart are held: the parts change faster than need be, held back by the glide of a quarter second.

# n25-sea: the sea (25 December 2026, 21:30 IST). Branch helper/n25-sea, base 1c7fa752

## What was wrong, and how it is known
1. ROAD VIEW AT SPEED: the live sea was not there at all on the open water. Cloud film with the sheet painted magenta (-sea-probe, not in the branch): it shows only in squares beside leaves; everywhere else the pictures' own water came out, still and flat. That is the rectangles of the phone film (live patches in still water); the changes of 19:40 (one colour, 10 % nearer) did not touch it, and 12 times nearer did not either, so it is not the depth test. Laid over the mix of the two views (-sea-over-mix) it shows everywhere. WHY it does not show when laid into each view by itself is NOT known (last writer an opaque piece: hidden; a piece whose shader reads the colour: shown).
2. LOOK ROUND: the hard dark stripes before the horizon were the clouds' shadows on the water: 200 m patches are 1 to 5 lines high from 500 m on. Put into the local renderer they give the film's stripes; without them they are gone.
3. The far waves lay along the wind: seen along them long stripes, seen across them nothing. The tile was read sharper than a pixel shows (0.62).
4. Frozen dark green breakers near the shore: taken for a boat's hull (too dark), and in the look round for land (they stand up to a metre over the sea).

## Changed (all in wt_*, sw_*, ws_*, one line of sh_lay, Sea.swift's comment)
- 3fb64292 ws_over: the sheet once more over the mix, only where both views show sea (half faded trunks and signs stay whole). -sea-apart-only: off.
- b7cc4742 no clouds' shadows on the live sea.
- 4f46ff74, 78a5a7aa, 3a7edfd5 far crests short and across the look, less and less of them, soft haze in the sky's own colour at the horizon; each size of wave read only while it is wider than a pixel is deep; a moving edge at the sand; colour a little fuller; a green breaker is no hull.
- 652a7424 glitter: sparks under the sun only. 5c720ff9 breakers in the look round are water (SEA_HIGH in sh_lay). b49b365a a pixel with a little leaf in it is water, 20 m out and more.
- -sea-before switches all shader changes off (not ws_over; for the whole old state give -sea-before -sea-apart-only).

## Measured
- Texture reads per sea pixel and layer (counted by geometry, 4 cameras at 2868 x 1320): 9.2 to 9.7 before, 5.6 to 6.9 now; beyond 500 m 9 before, 2.6 now. At speed there are now 3 layers in place of 2: about 17 reads against 19 where all three are drawn; the sea can cover 5 % of the road view, 10 to 17 % looking round. GPU milliseconds on the phone: NOT measured. The local software renderer was too noisy to say more than "not slower".
- Aliasing (one sample a pixel against four), 0 to 12 lines under the horizon: 8.4 -> 3.7 and 9.1 -> 3.3 looking round, 3.6 -> 2.4 in the road view; 12 to 40 lines: 10.8 -> 6.7, 11.5 -> 6.3, road view 6.0 -> 7.3 (worse there: the sparks). Before the clouds' shadows were found, so without them on both sides.
## Seen in cloud films
- 200 km/h, 250, 640, 800 m: one live sea from shore to horizon, no rectangles, signs, trunks and buoys whole (film of 38a9e9c2 = 3fb64292). Standing and swung at 250 m: no stripes, soft horizon (film of d06b7820).
## Only written, or open
- The moving edge at the sand and the breakers seen in still pictures only; b49b365a (specks at leaves) cannot be judged in the cloud, its chip breaks leaf squares.
- Swung view at 690 m with the last version not filmed (the film ends before the sea comes in).
- Every second frame at speed is a moved one: the waves step 60 times a second there, as before.
- Ghost outlines of rocks behind the rail while swinging (250 m) are the pictures', not the sea: swap's.
- The commit after the film (preloading of ws_over, comments) had no film.
## On the phone
A: -crawl 200 -film 3 -film-at 250:0:0,640:0:0,800:0:0 ; B: the same with -sea-before -sea-apart-only ; C: -crawl 0 -film 3 -film-at 250:0:240,690:0:240,877:0:240. Compare gpuMs of A and B. If ws_over costs too much: the two single layers might go (-sea-over-mix lays it once), but then half faded leaves and signs before the sea are cut out.
Pictures: n25-sea-film-before-after.jpg (cloud films), n25-sea-before-after.jpg (local, old above new).
Compile state: b7cc4742 passed the Swift check (SWIFT OK, 22 shaders, 0 failed); 3fb64292 was built and filmed by the cloud Mac; the last commit 8f278788 waits in the queue of swift-try/n25-sea (21:30). -sea-before was never compiled by Metal, only in the local GLSL translation: try it once before relying on it.
Tool: /tmp/n25-sea/sea.py takes the sea's shader text out of Playback.swift and draws it over film frames (WebGL in the local Chrome, 2 s a frame); needs `cloud` 0.8 for the old look.

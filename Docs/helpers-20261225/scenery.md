# Scenery pictures (w25-scenery, 25 December 2026, 07:27)

Branch w25-scenery, pushed to swift-try/scenery25. Cloud check of 556c880e: Swift OK, 21 Metal shaders, 0 failed. NOTHING of this has been on the phone.
All numbers below come from a CPU copy of the phone's drawing (playback/check/shots.py: chooseShots, sh_*, wt_frag, from the phone's own files; without waves, wind and the road's sheet). It reproduces the dark squares of the film.

## 1. The films, flaw by flaw
Film times are fractions of film-0 / film-1 of 20261225-042218 (road metre 6314.8, swing 0 to about 113 degrees); film-0..2 of 20261224-225629 show the same flaws. film-2 and 3 of the first run and film-4, 5 of the second cannot be read (cut off, disk full).

| flaw | where | cause |
|---|---|---|
| Dark squares on the sea | all of film-0, film-1; also looking ahead (225629 film-0) | Pieces of water at an edge (kind 1) got the clouds' shadow piece by piece (sh_edge_f), on top of the live sea's own. In 042218 also: none of the 152 pictures of pack 2412261 had marks (status: tags 1952 = tags.json alone), so whole squares of sea counted as land |
| Lighter squares, far out | same | a guess beyond the map's edge took the map's last colour; a guess levelled to the sea lay at the same depth as the water really seen |
| Squares in the live sea itself | right part of the map, y 4370 to 4550 | the sea map was made before the tower's pictures came |
| Pole, trunks half see-through or gone; sea-coloured patch on the rail at the pole; smeared flowers | film-1, pole, left trunks | the nearest picture looks past what stands just outside its frame and hides it; where it does not look, 3 to 5 others counted alike and were mixed |
| White tears on the near rail (jungle side) | film-0 at 0.25 | the same mix of four pictures |
| Splinters between tank and palms, tower's edge | film-0, 0.5 to 0.8 (swing 60 to 80) | NOT CURED: no picture shows that place. See 4 |
| Palm crowns at the frame's outer edge fall apart | same swings | same cause, NOT CURED |
| Beach's lower edge | under the rail | turquoise specks between the grass: holes in the grass pictures; not changed |

## 2. Does the waiting version (n19, 8e334bc1) cure the sea squares? No.
The rule "filler over water is water" was already in n18, the version that was filmed (same line in n18.tar); 8e334bc1 changed only sharpness and shares. Measured, share of the open sea that lies in squares (18 frames: metres 6314.8, 6290, 5820; swing 40, 75, 110; two cloud states):
film 7.8 %, n19 9.4 %, now 0.02 %. (Against a sea worked out from the map and a fit of the far sea, off by more than 14 of 255; the same new map in all three.)

## 3. What was changed
- 27309bda sea: water's edge pieces shaded once; guesses a little under the sea's level; wt_far = the far sea's own colour (fit, 3 to 6 of 255 off in the middle); marks are taken by the number of pieces, playback.tagsMissing in drive-status.json. Off: -sea-squares
- 5bc4cbec where the nearest picture does not look, the next nearest alone. Off: -even-rest
- e16b14c1 sh_seen: a picture that could not have seen a thing does not hide it. Pole at 6314.8 whole at all 8 swings looked at from 64 to 120 degrees (before: pale or missing in most). Off: -all-say
- ab7ee064 sea.py is one tool now; new map. 556c880e ring.py join takes pictures from any place. Rest: README, check/shots.py, road.py keeps 130 pictures.
Pictures laid over each pixel (CPU count): 2.04 before, 1.62 now; sh_lay itself does a little more. GPU time not measured.
Change from step to step while swinging: a little larger than before (5.5 against 4.7 of 255, things are crisper), no single step stands out.
Leaving a picture out and drawing it from the others: rule 5bc4cbec alone gives the same mean error as before (10.7 against 10.6 of 255). It looks better (no double things); it is not nearer to the truth by that measure.
Tried and dropped: the panoramas in place of guesses (error 22 against 14); a new road sheet with the 135 new pictures of the far lane's road (differs by 2 of 255, no sharper): the present road sheet stays.

## 4. Files in /tmp/w25-scenery/out (not on the Mac, not in git)
- tags-3.bin (5.9 MB), tags-3.json: 401 pictures. Packs 2412264 and 2412265 hold 1,078 pictures: 677 already had right marks in tags-1 and tags-2, 40 (all of 2412265) had none, 359 were cut anew in 2412264 and their marks in tags-1 no longer fit (the app silently dropped them), 2 differ.
  Put it on the phone WITH these packs. Without the packs only with this branch's Swift: n19 would lose the marks of 359 far-lane pictures.
- sea.bin (12.6 MB), sea.json: over the present ones in playback-car.
- RING-edges.txt: the new cloud pictures wanted, as a RING file: 8 machines, 180 pictures (12 places round the tower every 6 m, the rest every 12 m), from where the camera stands at swing 60 to 90, looking 35 degrees to either side of ahead. Why: at 75 degrees the outer quarter of the frame is guessed for 4.0 % (sea side) and 4.3 % (jungle side), the rest for about 2 %; at the tower 7 %.
  First line alone (24 pictures) is enough for a trial. Then a RINGPACK without ONLY, ring.py join of this branch, tags-4 for them. Not started; not tested that bake.py takes these lines (only read).

## 5. Films that would prove it
Parked at metre 878 as in 20261225-042218, swung to the sea side, and 923:0:-100 of the lane's EXTRA_ARGS. Look at: sea without squares, pole whole, rail whole at the pole. Then the same with -sea-squares -even-rest -all-say. drive-status.json: tagsMissing should be 0. GPU: same place, both ways, no film.

## 6. Left
Tower splinters and outer crowns (needs the pictures), specks in the grass under the rail, wet edge pieces in the drawing used at speed (pf_edge_f) still get the clouds piece by piece.

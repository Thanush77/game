# The HALLOW film, cut 5 (30 December, 18:00). Andrew, 17:47-17:52, after seeing the first 47 s of cut 4:
"its the worst video ... no need of so much gameplay clips ... what happend to the visual explanation of app ... read how to make an amazing video like pro and start";
"please shoot the video of game from scratch again bro its not nice ... get some skills, learn and make"; "the full video should be a ... master piece".
So: NOT gameplay with big words. The explaining 3D scenes lead; the app itself is shown (X14, the game's own screens); the game is shot again as cinematic,
path-traced pictures (cine.py, branch explain-cineN; label them CINEMATIC, never "gameplay"); real phone gameplay only inside the 3D phones and ~3 s, labelled.
No more previews: the next thing sent is the whole film. Phone tests only if he says "start" (asked him).
What was read (launch films): hook in the first 3-5 s; the problem before the product; hook -> problem -> solution -> how it works (one flow, the real interface) -> few feature beats with proof -> what next -> call to act; 60-120 s; about 240 words; restraint in type.

## Timeline (film seconds; Titan: film = track - 57.10; bars every 3 s at 4.56 + 3k; hardest blow 129.90 -> 72.80; last blow 154.66 -> 97.56)
0.00 X9 (speed 1.29) w2 0.2 | 3.56 X10 (break 4.56) w3 3.65, h1 6.2 | 9.56 X1 c1 9.8 | 13.31 X2 c2 13.66 c3 14.91 c4 16.26 | 17.81 X7 (4.5 s) g1 18.2 g2 19.55 |
22.31 X14 app (7.5) a5a 22.6 a5b 24.2 a5c 26.9 a5d 28.4; words in post: 1 OPEN HALLOW / 2 PICK YOUR GAME / 3 PLAY | 29.81 X3 (7.5) q2 29.95 m2 32.55 m3 35.4 |
37.31 HOW? (3.0, type on black) y6 37.5 | 40.31 X5 (7.2, speed 1) y7 40.4 d2 42.75 d3 45.1 | 47.51 X6 (6.4 + 1.0 held) e1 47.8 e2 49.5 f6 51.9 |
54.91 X13 (4.6) b1 55.1 b2 57.85 | 59.51 X4 (7.79) s1 60.3 s2 61.4 | 67.30 X11 (5.5) p1 67.6 | 72.80 cinematic shot 1 (to 76.56) | 76.56 shot 2 | 79.56 shot 3 |
82.56 real gameplay 3.0 s, labelled; n3 82.9 | 85.56 X12 (8.2) n4 85.9 n5 89.5 n8 91.7 | 93.76 so how does it really work (3.8) j1 94.1 | 97.56 end card: PART 2, the six things HALLOW does, credits; k2 98.0 y9 99.6 | end 106.
Heat (true): HALLOW's drive went from level 2 to 1; the normal way's from 1 to 2 (proof-v1.csv, proof-v2.csv). Line f6. Never "stayed cool the whole time".
Type: fewer words, smaller, white with one blue accent; captions for the spoken lines; no yellow slams over pictures.
## State at 18:00
ex/f has X1-X7, X9, X10, X13 final. explain-finD (X11, 165 frames) is ready to fetch. X12: explain-finC (1280x720) + explain-finC2 (frames 0-33, 120-144 again, without dark squares; these replace finC's).
Looks running: explain-cine1 (shots A-E, 3 frames each), explain-look9 (X14). Voice run: h1, h1b, a5a-a5e, k3, t1 -> branches voice-chatterbox-9, -13 -> /home/claude/w/voice/ne9, ne13; pick3.py.
Then: cine final ("S0 SHOT k,99,N 1600 670 22", 30 frames a second, shots of 114 frames), X14 final (225 frames, 1600x900), full5.py + mix5.py (from full4.py / mix4.py), parts, join, look at all of it, save over "HALLOW full film.mp4", send.

## State, 30 December, 18:55
Parts made (c5pA..H.mp4; join5.sh joins them with full5.wav): A 0-22.31, B 22.31-29.81 (the app, X14 final), C 29.81-37.31, D1 37.31-47.51, D2 47.51-59.65,
D3 59.65-72.80, F 82.56-85.56 (the 3 s of real gameplay), G 85.56-93.76 (X12 final, finC + finC2), H 93.76-106. Still to come: E 72.80-82.56, the four cinema
shots (run cineF: C 113 frames, B 46, D 46, A 91; cine5.json). Voice: the app's three steps are ONE sentence ("Open it, pick your game, and play.", cb12) cut at
its two pauses (voice/cut/a5a..c.flac), because "Open Hallo" was heard as "Hello"/"Halo"; h1 = cb12. Heat line: "cooled down while playing" only (tile 4:
"The phone cooled down / while playing, on the measured drive"). Music credit: Titan alone (credits5.json).
Careful: a push that touches Experiments/SaltlineVideo/voice/ starts the voice run (its path filter is the whole folder); one such run was cancelled at 18:24.

## Cut 5 is whole, 30 December, 19:23
/mnt/user-data/outputs/video/HALLOW full film.mp4 = trailer/full5.mp4: 106.0 s, 1920x1080, 60 a second, 150 MB; sound -14.1 LUFS, true peak -1.3 dBTP. Sent to Andrew.
Opening now: "What if I told you... this game is running on a phone?" (x0, 0.2) "Watch this." (q5, 3.72), glass at 4.56; X9 plays at its own speed (the phone is
shown on "...running on a phone"). The pictures on the 3D phones (s_*.jpg) are the real phone recording. X4 starts at 59.80. The cinema shots cut hard.
Checked by looking at pictures taken from the finished file (every second, every join, the opening five a second); the sound only by its numbers, not by ear.
pick5.py = voice/pick3.py as used for this cut (kept outside voice/ so that a push does not start the voice run).

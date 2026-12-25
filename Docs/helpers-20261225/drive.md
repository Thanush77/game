# drive: how it drives, beside Forza Horizon 6 (25 December 2026)

Branch w25-drive, pushed to swift-try/drive25, start ddab731e. Cloud check of 2952b743: Swift OK, 21 shaders, 0 failed. NOTHING here has been seen, heard or felt on the phone.

| commit | what |
|---|---|
| 61486e59 | cabin/driver.py: the shoulder follows when the arm is too short |
| cf7a8b6c | DriveShown (steering as seen), DriveLean (weight as seen), -arrows, status and black box |
| 092edc61 | revs at the line, change down heard, brakes, gearbox, echo; haptics end at nought |
| 2952b743 | speed digits, ABS/TC lamps, camera's way home, -lens-open, tools/drive_seen.py |

## CAR FILE TO COPY TO THE MAC
reports25/drive-car3/car3.bin (10,833,912 bytes) and car3.json, BOTH together (the counts changed), over STREAM/playback-car/. Not in git. Without them all else works; only the hand fault stays.

## 1. Hands, steering wheel, front tyres
- Code: in the player's drive the shown angle came from his asking only, already at the start commit. It is now a class of its own that is never given the car's real steering, so help, camber, tyre pull, slide and reversing cannot show. Tyres (CarBody.steer), rim and arms (RealCar.wheelTurn) take that one angle in the same frame.
- Checked on the real road (drive_seen.py, phone's Swift as C++): full, light and no help; 60/150/300 km/h; one side on the stones; road leaning 3 degrees; tail knocked out; braking to a stand and backwards at 29 km/h; standing. The car itself steered by up to 5.2 degrees; seen: exactly 0.
- Andrew's three logged drives put through it: the car steered up to 5.3 degrees by itself, seen 0.
- Fixed: (a) after letting go, a tail of 0.05 to 0.14 degrees was still there half a second later: now straight after 267 ms (617 before) and then still; half the turn after 117 ms (150). (b) The hand that climbs over the top came off the rim beyond 45 degrees of wheel: 35 mm off on average at full lock (its middle 70 mm). Arm too short. New car3.bin: 0.1 mm. Picture: drive-hands-before-after.jpg (each pair: before, after). (c) Stick: its dead zone made a jump; tilt steering: dead zone 1.1 -> 2 degrees. (d) The self-driving test car no longer shows its own steering in films.
- On the phone: EXTRA_ARGS "-arrows -crawl 0 -film 8 -film-at 60:0:300" (standing) and "-arrows -crawl 120 -film 8 -film-at 110:0:300,400:0:-300" (driving). -arrows: left 0.6 s, nothing 2.4 s, right 0.6 s, nothing 2.4 s; only then may anything move. drive-status.json "steering": aloneDeg must be 0. His own drive: drive-log.csv, last column shown_deg, against buttons.

## 2. Beside Forza Horizon 6, ranked by what a player notices
No Forza was run or measured here, and little usable was found: forza.net's feature list (steering animation up to 540 degrees, new recordings, turbo and backfires, more detailed surface sound, echo worked out from the world), a Steam thread of players. The rest (K) is general knowledge.
1. Engine and tyre sound: Forza has recordings, ours is made by arithmetic. OPEN.
2. Steering: in Forza an arrow turns the car; with our full help it moves the car across the road and the bends drive themselves (K). OPEN, on purpose; "light" or "off" in the settings is nearer.
3. Weight: ours hardly moved. WRITTEN. (Players in that thread complain that FH6 itself has too little weight transfer and camera inertia.)
4. Feeling of speed: Forza opens the lens and shakes (K). Ours opens 1.3 degrees, no shake (his rule), shutter blur. -lens-open 2.2 WRITTEN, off, to be compared.
5. Sound of the place: WRITTEN (echo from the trees' side).
6. GAS did nothing in the countdown; a change down was silent; brakes and gearbox had no sound. WRITTEN.
7. Launch: traction control leaves no wheelspin, squeal or smoke. OPEN.
8. Camera after a look aside: 3.6 s and 301 m at 300 km/h; now 2.2 s and 187 m. WRITTEN.
9. Instruments: flickering last digit, no ABS/TC lamps. WRITTEN.
10. One camera only (the pictures allow no other). OPEN.
11. Steering wheel turns 112 degrees each way, Forza up to 540 in all. OPEN (hands would have to change grip).
12. Rumble: a last weak hum stayed 1.5 s: fixed; hum at the line WRITTEN.
13. Tyre heat, wear, damage: none. OPEN.

## 3. Numbers (phone's Swift as C++, not the phone)
0-100 3.30 s; 0-200 8.73; 200-300 14.2; top 322 km/h; 100-0 25.9 m; 200-0 90.3; 300-0 173.8; side g 1.44 / 1.77 / 2.13 at 100 / 200 / 300; understeer 0.5 to 0.7 degrees per g; half an arrow to 90 % of the turn 158 to 258 ms. The car's physics were left as they were.
Camera: half of a sudden turn after 250 ms, nine tenths after 608, never past it.
Body as seen (degrees, before -> now): full gas 0.31 -> 0.74; brakes from 200 0.68 -> 1.03; full bend at 120 0.85 -> 1.22, at 250 1.16 -> 1.22. No more tremble on the road's waves (0.001). Lowest corner comes down 27 mm at most, 29 mm of air over the front tyres.
Line: 6,800 rpm, three quarters after 208 ms, car moves 0 mm. Sound: all peaks and steps inside limits.
Tests: tools/drive_test.py ALL IN, drive_sound.py ALL IN, drive_seen.py ALL IN.

## Flags that switch off
-stiff-look (weight), -old-blip (line revs and change down), -no-echo, -no-clack, -no-brake-sound, -slow-return. To try: -lens-open 2.2. No flag: digits, lamps, dead zones, end of the hum.

## Only his ears, hands and eyes can tell
The echo, brakes and clack (levels are my guess); the rumble at the line; whether the added weight reads as weight and not as the "stretching" he disliked: compare with -stiff-look. The quicker camera return at 300 km/h asks for the side pictures sooner: watch for holes.
Films: "-rhythm -film 8 -film-at 60" with and without -stiff-look; "-crawl 250 -film 6 -film-at -500" with and without -lens-open 2.2; hud-shot.jpg for the lamps.
The camera's return is not in the ported classes: its times come from its lines copied by hand.

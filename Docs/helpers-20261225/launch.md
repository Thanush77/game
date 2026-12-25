# launch: what a player of Forza Horizon 6 would miss first (25 December 2026)

Branch w25-launch, pushed to swift-try/launch25, start 22d48235. NOTHING here has been seen, heard or felt on the phone. No Forza was run or measured here.

| commit | what |
|---|---|
| c6334b08 | wheelspin at the start (DriveCar), Smoke.swift (smoke, marks), -launch, tools/drive_smoke.py |
| 4a28bf51 | countdown camera and knocks, last lap, finish; buttons' place, size, touch area; the steering help explained |
| 83e962f8 | the cloud's screen test knows the new members |
| e6c7406d | types written out, long sums split (Xcode 16.1) |
| 0a52b87c | speed clear of the car, lamps, limits for the start in drive_test.py |

New file: Sources/Smoke.swift, after Sea in assemble_sources.py. Copy both to the Mac, or it does not build.
Cloud check of 0a52b87c (the last): Swift OK, 22 shaders, 0 failed. That is Xcode 26.6; the Mac's 16.1 has not compiled it.

## 1. The start
What was wrong: the traction control kept the rear tyres 0.1 m/s ahead of the road (0.00 s of rubbing). The marks were drawn over the car, "water" tracks were laid all the time on a dry road, dust rose from the shoulder.
Measured (phone's Swift as C++), full gas from a stand; second number: gas held during the countdown:

| help | tyres ahead of the road, m/s | rubbing, s | 0-100, s |
|---|---|---|---|
| full | 2.0 / 2.8 | 0.56 / 1.02 | 3.26 / 3.22 (3.34 before) |
| light | 3.2 / 4.6 | 1.23 / 1.26 | 3.26 / 3.25 |
| off | 4.6 / 6.9 | 1.32 / 1.33 | 3.29 / 3.28 |

- With an arrow held at the start and no help the tail goes out 5.7 degrees (7.4 with the old feel). No spins in the random drives.
- Smoke: puffs that keep their place in the world, go with the leaves' wind, lit by sun, palm shadows and clouds, thinning where they meet the road and before the camera. Those the car hides are drawn before it, the others after it. At most 48; the last is gone 2.5 s (full help) to 3.2 s after the start.
- Marks: under the car's shadow and the car, 150 s (all three laps), fading at their end. Hard braking: a faint grey line only.
- Cost, reckoned and not measured: nothing without smoke; with it, squares of 1.2 (full) to 1.6 screens at most, one texture look each, for about a second. The phone's number is needed.
- Looked at here: my numpy copy of the shader's light laid into one phone frame, from behind only. Front/behind sorting, marks, side views were not looked at.
- Sliding: with stability control and anti-lock on (all three help settings) the tyres hardly ever slide: tail knocked out at 120 km/h rubs 1.5 m/s for 0.07 s, full brakes under 1 m/s. So smoke while driving will be rare. Weaker helps for "off" were tried and changed almost nothing.
- Squeal: only the number handed to the sound is new (0.5 at full help). drive_sound.py now says OUT: flat_out step 0.365, limit 0.35 (0.345 at the start commit). It stays the same whatever the squeal is; most likely the moment of a gear change's crack moved. For the sound helper. Not repaired.

## 2. First and last seconds
Played through by the cloud's screen test (numbers only): the camera comes from 36 degrees beside the tail and is behind the car before GO (finger on the picture: it is his); a knock on each count, a strong one at GO; "LAST LAP"; over the last line the whole time with FINISH or NEW BEST TIME, the clock stands, the car rolls out on 42 % brakes for 2.5 s, then the results. Lap times agree with the expected ones to 0.01 s.
No car or line on the road marks the finish. OPEN.

## 3. Buttons
Arrows 80x78 -> 88x88 points, their middle 63 -> 98 points (10 -> 16 mm) above the edge; gas 88x138, brake 88x92. Touch reaches to the screen's edges, 36 points above, 30 inward. 7 points of play between two buttons; a tick as one goes down; pressed, it shrinks a little. The home bar now asks for a second swipe (it was never held back before).
The pictures of the screens were looked at. Where thumbs really lie is my estimate, not measured.

## 4. Steering help
Default unchanged (full). A sentence under the choice says what it does; the pause menu shows it under SETTINGS; the first hint says "Hold to move across the road" with full help. "Strength" shows only with pad and tilt.
A simulated driver (0.2 s late, sees 10 cm wrong) on the game's own road, 40 s, three seeds, gas held: farthest off its line full 0.36 m, light 1.39, off 2.79; rail touches 0 / 0 / 0.67 a run; stones 0 / 0 / 3.3 s. Up to 280 km/h light stays within 1.02 m with 2.2 presses a second. Light is good to drive by these numbers; whether it feels good only he can say.

## Tests
drive_test.py quick, drive_seen.py, drive_smoke.py: ALL IN. drive_sound.py: OUT (above).

## Flags
Off: -old-launch, -no-smoke (nothing), -old-smoke (as before, with dust), -no-intro, -old-finish, -old-touch. No flag: settings text, home bar, lamps.

## Films to take
- "-launch -film 8 -film-at 0" (idle first, then held at the line); again with -lane-help 0
- "-launch -film 8 -film-at 0:0:300": swung round the car: smoke behind and before it, marks under it
- GPU: VARIANTS "-launch" with and without -no-smoke, no film; drive-status.json playback.tyres (says: ready, mostPuffs)
- The countdown, finish, buttons and knocks need his hand.

## Left
Real slides; something at the finish line; gas is on or off. The swing-in needs the side pictures at the start: if they are late it stays a small turn; watch for holes.

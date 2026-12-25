# Sound that could be a real car (helper "sound", 25 December 2026)

Nobody has heard this yet. I cannot hear; everything below is measured from pictures and numbers. Andrew's ear decides: listen to `sound/example-old.wav` and `sound/example-new.wav` one after the other.

## What was wrong with the sound until now (measured on the phone's own code, run here)
- At 7,000 and 7,700 rpm the loudest note was order 1.5 (half of the firing note), 3 dB above order 3. A flat-six fires three times a turn, so order 3 has to lead; led by 1.5 it sounds like three cylinders, an octave too low.
- Dull: in the example drive 75 % of the energy lay in 120-500 Hz, 17 % in 500-2,000 Hz.
- Too clean: tone 22 dB over noise at high revs, neighbouring cycles 99 to 100 % alike. A machine, not an engine.
- The squeal was two sine-like notes; the engine never sounded different from the seat; the echo of the place never changed.

## What I judged it by
Known physics (firing order 3 leads, 1.5 and its odd multiples lower, brightness rising with revs and load, shocks, noise, uneven cycles, ragged overrun). There was NO recording of a GT3 car to compare with: the container has none with a clear licence. The 40 engine clips of ESC-50 on GitHub (CC BY-NC; various engines, mostly not cars) were used only to see how brightness and peaks lie in real recordings; nothing of them is in the game.

## What I made: way (a), no recording at all
Way (b), CC0 recordings: I found no set on GitHub with revs and load kept apart and a clear licence. engine-sim is MIT; only its idea was used, none of its code.
- `Experiments/SaltlineBake/sound/engine.c`: a 4.2-litre flat-six on paper, 144,000 steps a second: six cylinders, valves, the gas in every intake and exhaust pipe (so hard pushes steepen into shocks), silencers, open ends, jet noise, valves landing, uneven burning, late burning on the overrun, afterfire.
- `tyre.c`: rubber that sticks and lets go under a falling friction, four tyres: chirp, howl, tearing.
- `bake.py`: 28 revs (850 to 8,500) x 3 loads x 2 places (behind the car, in the seat), 10 cracks, 7 road, wind and tyre loops: `sound.bin`, 18.3 MB. About 4 minutes of CPU, 9 minutes on the busy machine.
- `DriveBaked` in Drive.swift lays the loops over each other in step with the crank. `DriveVoice` still adds gear whine, rail, blows, brakes, water and echo. New there: the echo changes with the place on the road, and each rail throws the sound back sooner and louder the nearer it is.
- The file is read on another thread. Until it is there, or when it is missing or damaged, the old voice plays.

## Old and new, measured
| | old | new |
|---|---|---|
| order 1.5 against order 3, full gas, 7,000 / 7,700 rpm | +3 / +3 dB | -26 / -15 dB |
| centre of the spectrum, full gas, 3,000 / 5,000 / 7,700 rpm | 204 / 363 / 573 Hz | 190 / 597 / 1,281 Hz |
| tone over noise, 0.2 s windows, 7,000 / 7,700 rpm | 22 / 22 dB | 10 / 8 dB |
| likeness of neighbouring cycles, 7,700 rpm / overrun at 6,500 | 0.99 / 0.82 | 0.88 / 0.57 |
| cost of one core here (C++ made from the Swift), plain driving / everything at once | 1.2 % / 1.8 % | 1.1 % / 1.4 % |

- Revs swept 1,500 to 7,700 (behind the car): no step above 3.3 dB between fifths of a second in any band (in the seat 4.6), so no kept loop stands out. (Measured before the last fresh bake, whose only change is new random numbers.)
- `tools/drive_sound.py`: ALL IN, behind the car and in the seat. For the new sound I raised that test's "step" limit from 0.35 to 0.55, because its pushes are steeper; the largest from behind in the example is 0.48. The click test is printed, not limited.
- The old voice (`-old-sound`) is the same to the last bit as before in the one scene compared (gas taps).
- Found in the pictures and mended: a faint squeal at a standstill, jumps of brightness between kept revs, cracks too dull and too quiet.

## Only written, not proven
Everything on the phone: loading time, cost, clicks when the sound restarts, the balance with sea and wind. The Swift compiles in the cloud (commit 26fc2bb0, Xcode 26.6: SWIFT OK, 21 shaders). The Mac's Xcode 16.1 has not tried it; I wrote types out and split long sums for it, but its first build is the test.

## For the main session
1. Copy `/home/claude/w/reports25/sound/sound.bin` to `STREAM/playback-car/sound.bin` (sha256 1112fd29...8fb7). run_saltline.sh copies the folder and now notices a changed sound.bin.
2. It is a new file of the game: it also has to go into the Telegram store's list and the car-files branch, or a fresh phone will have the old sound.
3. Merge w25-sound: 6eee882f (engine, bake, player), e207686f (types for Xcode 16.1, example drive), 26fc2bb0 (cracks, standstill, even brightness, docs, copy check). Sources touched: Drive.swift only.

Flags: `-old-sound` (the voice until today), `-older-sound` (the one before it; this was `-old-sound` until now), `-no-echo`. `-old-feel` gives the oldest voice, as before.
To take: one self-drive with `-loud` and one with `-loud -old-sound`; `-cam 4` for the seat. In the log: `CELLS SOUND baked engine: 18.3 MB in ... ms`, and every 30 s `CELLS SOUND baked costs ... %` (must stay under 2). "no sound.bin" means the copy failed.

## Left
- Andrew's ear: engine against tyres and wind, how loud the cracks are, whether high revs are too harsh on the phone's own speaker.
- Part gas (about 4,000 rpm, a third of the gas) is still dull above 1 kHz.
- The seat sound plays only with `-cam 4`; the game with the cloud's pictures stays behind the car.
- The engine stopping and starting at a standstill is still a fade, not a starter.

# The sound that comes from nowhere (helper "noise", 25 December 2026)

Branch w25-noise, pushed to swift-try/noise25, start 4f78738b. Nothing here has been heard, by me or on the phone. "Measured" means: the phone's own Swift sound code, run here over a simulated drive of 2.5 minutes on the game's own road. Which sound Andrew means is a guess until he says.

| commit | what |
|---|---|
| 2fed301f | a switch for every part of the sound; tools/drive_noise.py: each part alone over a whole drive |
| 7cedbadc | the fixes, the flags, the log |

Cloud check of 7cedbadc: Swift OK (Xcode 26.6), 22 shaders, 0 failed. The Mac's Xcode 16.1 has not compiled it. SCREENSLINE

## Most likely culprit: the exhaust's cracks
Until now, with the gas off above 4,600 revs, a crack was thrown by chance up to five times a second, for as long as it lasted, and at every change down. The gas is a button: holding a speed means letting go all the time.
- Simulated drive: 127 cracks, 18 of them in 12 s at a steady 60 km/h. Many were 2 to 8 dB louder than the engine with the gas off.
- His own drive of this morning (20261225-084436/last-drive-log.csv, 58 s): about 8 by chance and 8 at gear changes, worked out from the log's revs and gas. The log does not record cracks.

## All sounds, before and now (dB(A) of full scale, mean/loudest)
| sound | what starts it | before | now |
|---|---|---|---|
| cracks | gas off, chance; every gear change | 127; -15 at the loudest | 12: at changes up under full gas, and one or two after a real lift (over 1 s of pull at high revs, then none for 8 s); -24 at the loudest, always under the engine |
| engine, standing | runs | gone at a stroke after 14 s | idles on, eased to 60 % |
| surf, parked | by itself, breaks every 8 to 12 s | -32/-21 (idling engine -45 to -48) | -42/-38, swells and ebbs over seconds |
| wind in the palms, parked | gusts | -33/-24 | -62, steady |
| birds, gulls, insects | chance; pure tones | loudest -33 / -39 / -45 | none |
| pole thumps | each pole of the old level's list | loudest -24 | none |
| rush off the rail at 300 | speed | -31, chopped every 4 m | -41, even |
| squeal in fast bends | side force, without a slide | loudest -21 | -36; real slides, wheelspin and anti-lock as before |
| echo at 300 | engine | -29, uneven | -32, steadier |
| water hiss | speed, on a road dry in the pictures | -48 | none |
| clack of a gear | gear change | loudest -37 | -41 |
| road, wind round the car, gears' whine, brakes | speed, pedal | as measured in noise/table.txt | unchanged |
| rail scrape, blow, bump, stones | contact only | none in the drive | unchanged |

Looked for and not found: seams in the loops (the step at each seam is within the loop's own), bangs baked into the engine's loops, squeal, road or wind at a standstill, bumps on the flat road (springs reach 34 mm, the sound starts at 52). The gears' whine stays 7 dB or more under what surrounds it.
The baked wind loop itself swells by up to 14 dB within its 5 s; at 300 km/h it lies about 10 dB under the engine. Left as it is.

## Found by reading the code, mended, not measured on the phone
- Left to the start screen at speed, or results without the camera going round: the rail's rush went on.
- While the app loaded, the engine could be heard for a moment before the start screen turned it down.
- After a call, a headset or coming back to the app the sound started in the middle; now from nothing. After a restart or a menu the car comes up over 0.4 s.
- Free driving: a tone at every lap, though nothing on the road marks the line. Now only for a best lap.
- The sea stayed put when the camera was swung round; now it turns with the view, slowly.
The engine's own sound is untouched. With -old-noise the sound code gives the same samples as the start commit, to the last bit.

## Flags
- -old-noise: as this morning.
- -sound-only NAME[,NAME], -sound-without NAME[,NAME]: engine cracks whine clack road squeal wind water rail bump brakes echo shore leaves insects birds gulls rush poles stones cars beeps; groups tyres, gears, sea, forest, coast, car. Not for -older-sound.
- -sound-log: each single sound with its moment and cause, "CELLS SOUND-LOG 12.34 s crack 0.18: change up at full gas, 7295 rpm". Without the flag too, the last 40 and the number of each stand in drive-status.json, "sound". Quiet loops (sea, road, echo) are not in it.

## To do on the phone
1. Let him drive the new build. If he still hears it: when, and like what?
2. Then read "sound" in drive-status.json for that moment, and try -sound-without cracks, then -sound-without coast.
3. If it now seems too bare when parked: the sea is the part to raise (AliveVoice, "roar").

To listen here: noise/old.wav and noise/new.wav, the same drive (idling 0 to 20 s, 60 km/h from 23, 150 from 38, 300 from about 70, braking 87, parked 91 to 131). For those the places of the poles and the distance to the sea (30 m) are supposed.

## Left
- tools/drive_port.py did not run any more at the start commit (Playback.rimWide in the camera); mended in 2fed301f, so drive_test.py runs again: ALL IN. drive_sound.py, drive_noise.py: ALL IN.
- drive_noise.py repeats a few lines of DriveMode and Alive.step in Python; whoever changes those must change both.
- Flames at the exhaust are now seen only when it cracks, so much more seldom.

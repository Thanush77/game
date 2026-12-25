# SALTLINE: the car (how it drives, sounds and feels in the hands)

State on 24 December 2026, morning's second round. All of it is in `Experiments/JSNOWCells/Sources/Drive.swift`: `DriveCar` (tyres, engine, gears,
rails, springs), `DriveHands` (arrows to wheel), `DriveEye` (chase camera), `DriveVoice` (sound), `DriveHaptics`, and `DriveMode.advance`, which ties them
together.

## After Andrew's first drive by hand (24 December, 15:30; `-noon-car`: all of it as at noon)

His words: "the car is shaking, it's wiggling", "the camera is following the road, not the car". His black box (`tools/data/drive-20261224.csv.gz`, made with the build of 11:22)
showed what it was:

| what shook | why | now |
|---|---|---|
| car and road jump by up to 25 pixels, 30 times a second, when the car is 3 m left of its lane's middle | the camera ran against the end of the cloud's pictures, reckoned from one picture to the next with a jump of 9 cm | `DriveEye` keeps within the pictures itself, by the road's smoothed direction |
| the car slides 200 pixels across the screen and back in each bend | the car went 4 m to the outside, the camera could follow for 2.2 m | the car keeps its line; the camera goes with the car up to 3.4 m to the left, 1.7 m to the right |
| the car hops by 45 pixels at every lap line | up the last hill the car was drawn 18 cm deep in the road and was lifted out behind the line | it follows the climb without lag (also: the car no longer sinks into the hill) |
| car and world twitch at each tap, two to three a second | the help turned the car back after each tap while the bend pushed it out again | a tap is one move of 0.6 to 0.9 s to a new place; between taps nothing has to be done |
| one tap at 20 km/h: front wheels 29 degrees one way, 20 the other | the arrow asked for all the tyres' side force at a walk | 14 degrees, at most 26 degrees a second (was 47), built up over 0.2 s |

- **Full help** holds a place across the road, through any bend at any speed: no arrow at all for ten laps at 322 km/h, never more than 0.4 m off its line. An arrow moves that place, at up to 5 m/s
  (4 at 290 km/h and more). Held long enough the car goes over the stones up to a hand's breadth from the steel; let go there it comes back onto the asphalt.
- **Grip.** The tightest bend (radius 413 m) asks 2.0 g at 324 km/h; the tyres gave 1.9 to 2.1. The wing now presses as a GT3 car's does (clA 3.0, was 1.9): 2.1 g measured there (see the correction below). Were a bend ever too tight,
  the foot comes off the gas gently before it. Top speed 322 km/h.
- **Light**: the car takes four fifths of a bend by itself, the thumb the rest. **Off**: the free car. Both without the snap at a walk. At 300 km/h both still ask for much: his full-help taps
  played into them end on the rails 30 to 38 times in ten laps.
- **Camera**: behind the car, by the car's own place and heading, a third of a second behind it, critically damped; what looks into the bend is the road's bend, not the car's twitch. The pictures
  let it turn by 3 degrees from the road only: turned further, the car turns on the screen, unless there are pictures from every side (the ring) and the car is slow: then the camera goes all the way with it.
- **Self-drive** (`-crawl 300`): keeps its line to 0.1 m by the full help (the pursuit of a point ahead weaved by 0.6 m).
- **Test**: `python3 tools/drive_replay.py tools/data/drive-20261224.csv.gz openworld-poses.json index.json`: his drive again, as at noon and now, with every help; an error when a number leaves its limits.

| his drive again (his log agrees with the noon column) | noon | now | now, no arrow |
|---|---|---|---|
| the car across the screen, over 3 Hz: rms / one in a hundred, pixels | 1.5 / 5.2 | 0.26 / 1.2 | 0.01 / 0.05 |
| the car turning on the screen | 1.3 / 4.2 | 0.7 / 2.6 | 0.09 / 0.5 |
| the world across (the camera turns) | 0.39 / 1.3 | 0.18 / 0.7 | 0.06 / 0.3 |
| the car up and down at the lap line, pixels | 46 | 8 | 8 |
| goes aside in a second with the thumb off, m (median) | 0.16 | 0.08 | 0.05 |
| turns away from a held arrow, s | 0.17 | 0 | 0 |
| hardest blow at a rail (1: 5 m/s) | 0.40 | 0.08 | 0 |
| arrow presses someone needs who taps when 0.7 m off | 114 | 0 | |

**Evening of 24 December:** springs, grip, brakes, drag and pedals set against real GT3 cars: `SALTLINE-COMPARE.md` (`-soft-car`: as before). Correction to the grip above: 2.5 g at 324 km/h was a
reckoning for all four tyres at once; measured, the car of the afternoon gave 2.08 g at 322, the car of the evening 2.22. The bend asks 2.0, so the margin was thin, and is 11 % now.

Not changed by this: late frames. In his log 0.5 % of the lines had a frame of another length than 1/120 s (the longest 30 ms); at 324 km/h each is a jump of 0.75 m of road.


## How it is tested

The first five classes are written in plain Swift, and `Experiments/JSNOWCells/tools/swift_cc.py` turns them, as they stand, into C++. So the tests run the
phone's own code, not a copy that can drift (the old copy by hand is gone). `DriveMode.advance` itself and the haptics can only be tried on the phone.

- `python3 tools/drive_test.py`: about 60 scripted runs (taps, holds, lane change, slalom, bends driven by a simulated person with two buttons, a tail thrown out,
  pedals, gears, 13 rail crashes, springs, camera, 300 random drives). Prints the morning's feel beside today's; an error when a number leaves its limits.
- `python3 tools/drive_people.py`: beginners, random thumbs on a road with bends and rails, counted for each steering help and for the morning's car.
- **The black box:** the phone writes the last drive to `Documents/drive-log.csv` (60 lines a second; `DriveLog`, `-no-log`), `run_saltline.sh` fetches it as
  `last-drive-log.csv` before it installs or starts anything; `python3 tools/drive_log.py FILE picture.png` lists the moments that look wrong.
- `python3 tools/drive_sound.py FOLDER [sound.bin] [inside]`: ten scenes as WAV files, with loudness, peaks and spectrum shares; without `sound.bin` the voice made on the spot.

## What it does

1. **Steering**, with a help the player chooses in the settings (Steering help). FULL (to start with): an arrow says how fast to move across the road. The car takes
   an angle to the road that brings it over at up to 5.2 m/s, follows the bend with it, runs along the road again as soon as the thumb is lifted, and comes in slowly at
   a rail. LIGHT: an arrow asks for a share of the side force the tyres can give, less of it at speed; let go, the car lines up with the road gently. OFF: the plain
   share of the side force. In all three the side force builds up at a hand's pace, whatever asks for it, and a tail that steps out is caught.
2. **Pedals.** On/off buttons become a foot: half at once, the rest squeezed. Traction control and anti-lock work close under the tyre's peak. The last metre a
   second before standing the brake is eased. Reverse, to 29 km/h: the brake pressed anew at a stand, or kept down for 1.5 s; a car braked to a stop stays there. Both pedals: the brake wins.
3. **Gears.** Up at 7700, down under the brakes one at a time; a lifted throttle keeps its gear, a throttle on and off to hold a speed changes nothing.
4. **The rail.** A corner of the car is stopped just at the steel, slides along it, and pays for it (friction 0.4). Nose against the steel with the gas on, the car
   works itself round along the road. `scrape` (0 to 1) drives sparks, sound and hands.
5. **The body.** Dampers 1.4 times stronger: one small swing. The road's crests and dips press and lift it. What goes to the cloud's picture of the car is brought
   softly inside what that picture can show (pitch 0.0425, roll 0.0455, heave 0.038 before its own factors).
6. **The camera.** Reckoned from the car's own place, critically damped, nothing shakes it (until this morning it shook on purpose from 144 km/h, on the
   shoulder and at a knock), and it no longer sinks behind on the hill.
7. **The joined road.** Car, springs and camera are carried from the last picture to the first as they stand to the road. Laps run on without a stop.
8. **Sound** (since 25 December). Engine, tyres and wind are worked out beforehand (`Experiments/SaltlineBake/sound`: `engine.c`, `tyre.c`, `bake.py`; arithmetic only, no recording) and lie in `playback-car/sound.bin` (18 MB); `DriveBaked` lays
   the loops over each other in step with the crank; `DriveVoice` adds whine, rail, blows, brakes and the echo. Without the file, or with `-old-sound`, `DriveVoice` makes everything as before: six cylinders into two pipes that ring, intake, gear whine, cracks on the overrun, road, wind, squeal near the limit, steel on the rail, blows, bumps.
   The sea, palms and birds are `Alive.swift`'s.
9. **Hands.** A tick up a gear, two light ones down, a hum near the tyres' limit that flutters in a slide, blow and grind on the rail, anti-lock pulse, stones.

## Flags

`-noon-car`: steering, wing, camera and body as at noon of 24 December (`-noon-camera`: the camera only). `-old-feel`: everything as on that morning. One part only: `-old-steer`, `-old-feet`, `-old-gears`, `-old-rail`, `-old-springs`, `-old-camera`,
`-old-sound` (the voice made on the spot; the one before it: `-older-sound`), `-old-haptics`, `-old-buttons` (App.swift: arrows and pedals as two touch pieces a thumb can roll across, let go when the system takes the touch). `-lane-help X` (1 full, 0.5 light; `-no-lane-help`; instead of the setting), `-sprint` (a stop at the line and back to the start, as before, instead of laps),
`-no-assist` / `-no-tc` / `-no-abs` / `-no-esc` / `-tc X` / `-abs X` / `-esc X`, `-no-haptics`, `-silent`, `-loud` (sound in the self-drive), `-rhythm`.

## The numbers (`drive_test.py`, the game's daylight road)

| | morning | now |
|---|---|---|
| **steering by two arrows** | | |
| touch to 0.1 g at 60 km/h, ms | 25 | 17 |
| touch to 0.1 g at 120 km/h, ms | 33 | 33 |
| touch to 0.1 g at 200 km/h, ms | 50 | 58 |
| a 0.1 s tap at 60 km/h leaves the car turned, degrees | 0.97 | 0.00 |
| a 0.1 s tap at 120 km/h leaves the car turned, degrees | 0.83 | -0.00 |
| a 0.1 s tap at 200 km/h leaves the car turned, degrees | 0.60 | -0.00 |
| a 0.1 s tap at 60 km/h moves it over by, m | 1.11 | 0.22 |
| a 0.1 s tap at 120 km/h moves it over by, m | 1.84 | 0.22 |
| a 0.1 s tap at 200 km/h moves it over by, m | 2.20 | 0.22 |
| a 0.25 s tap at 120 km/h moves it over by, m | 9.01 | 0.91 |
| let go after 0.5 s at 60: swings back and forth | 0 | 1 |
| let go after 0.5 s at 120: swings back and forth | 1 | 1 |
| let go after 0.5 s at 200: swings back and forth | 1 | 1 |
| someone holding the lane through the bends at 60: most off, m | 0.35 | 0.30 |
| someone holding the lane through the bends at 120: most off, m | 0.68 | 0.34 |
| someone holding the lane through the bends at 200: most off, m | 1.47 | 0.79 |
| hands off in the bends at 90: s until out of the lane | 3.32 | 20.00 |
| hands off in the bends at 150: s until out of the lane | 2.00 | 11.96 |
| lane change (3.6 m) at 60: s until there and steady | 2.66 | 1.57 |
| lane change at 60: too far by, m | 0.76 | 0.49 |
| lane change (3.6 m) at 120: s until there and steady | 2.58 | 1.55 |
| lane change at 120: too far by, m | 1.17 | 0.54 |
| lane change (3.6 m) at 200: s until there and steady | 2.52 | 2.65 |
| lane change at 200: too far by, m | 1.31 | 0.67 |
| slalom 1.5 m either side at 60: off its line, m rms | 0.33 | 0.52 |
| slalom 1.5 m either side at 120: off its line, m rms | 0.59 | 0.42 |
| tail thrown out at 80, hands off: s until straight | 0.42 | 0.78 |
| tail thrown out at 150, hands off: s until straight | 0.42 | 0.33 |
| drives itself at 90: farthest off the line, m | 0.03 | 0.02 |
| drives itself at 200: farthest off the line, m | 0.42 | 0.19 |
| 0.8 s of full arrow at 12 km/h turns it, degrees | 15.76 | 12.95 |
| 60 frames a second instead of 120: ends elsewhere by, m | 1.94 | 0.15 |
| every fifth frame late: ends elsewhere by, m | 0.02 | 0.01 |
| **pedals** | | |
| 0 to 100 km/h, s | 3.75 | 3.74 |
| 0 to 200 km/h, s | 9.17 | 9.13 |
| 100 to 0, m | 33.89 | 30.03 |
| 200 to 0, m | 122.96 | 108.31 |
| a wheel locks at most by, % | 5 | 11 |
| the last metre a second before standing, most g | 1.37 | 1.00 |
| off the gas at 100, g | 0.13 | 0.18 |
| brake held at a stand for 3 s: km/h | -26.11 | -28.83 |
| **gears** | | |
| gas on and off to hold 80: gear changes a minute | 74 | 0 |
| gas on and off to hold 120: gear changes a minute | 82 | 0 |
| gas on and off to hold 180: gear changes a minute | 162 | 0 |
| second to third at full gas: ms until the revs are there | 117 | 75 |
| the nose drops by, degrees | 0.45 | 0.34 |
| **the rail (13 crashes, 20 to 250 km/h, 4 to 90 degrees)** | | |
| past the steel at most, mm | 40 | 40 |
| a jump beyond its own motion, mm | 0.00 | 0.00 |
| most turn in one frame, degrees | 3.39 | 3.15 |
| thrown back at most, m/s | 1.34 | 0.38 |
| 8 s later, gas a third down: farthest from along the road, degrees | 129.19 | 8.66 |
| 120 km/h at 10 degrees: speed 5 s later on a third of the gas | 132 | 137 |
| arrow held into the rail at 200, no help, full gas 6 s: km/h | 217 | 200 |
| into it 2.5 s, 0.3 s away: then stands off the steel by, m | 0.46 | 0.49 |
| **the body** | | |
| pushed up 20 mm: it goes past by, % | 17 | 5 |
| most nod in all, degrees | 1.36 | 1.43 |
| most lean, degrees | 2.17 | 1.26 |
| most rise or fall, mm | 34 | 40 |
| a made-up crest of 1.1 km radius at 250: load left, % | 100 | 63 |
| nods over a good road at 100 km/h, degrees | 0.28 | 0.09 |
| **the camera** | | |
| 0 km/h, straight: pixels | 0.000 | 0.000 |
| 60 km/h, straight: pixels | 0.033 | 0.022 |
| 120 km/h, straight: pixels | 0.018 | 0.022 |
| 250 km/h, straight: pixels | 0.811 | 0.024 |
| 120 km/h, shoulder: pixels | 5.076 | 0.046 |
| 120 km/h, gears: pixels | 0.748 | 0.057 |
| 120 km/h, rail: pixels | 0.450 | 0.044 |
| 120 km/h, straight: microradians | 2.4 | 0.1 |
| 120 km/h, straight: micrometres | 36.4 | 56.5 |
| sinks on the hill at 200 km/h, cm | 91 | 0 |
| swings past after a bend, degrees | 0.23 | 0.38 |
| **at a stand** | | |
| arrows pressed for 10 s: moves by, mm | 0.00 | 0.00 |
| braked to a stop, brake kept on for 1.3 s: moves by, mm | 1168.34 | 0.00 |
| brake pressed at a stand: s until it goes back at 1 m/s | 0.82 | 0.51 |
| **beginners, 288 random drives of 10 s with everything pressed anyhow (drive_people.py)** | | |
| against a rail, a minute | 14.2 | 4.3 |
| hard (over 2.5 m/s), a minute | 10.6 | 0.6 |
| spins | 0.0 | 0.0 |
| pressed through a rail | 5.0 | 0.0 |
| stuck with the gas held | 2.0 | 0.0 |
| snaps round, % of the drives | 0.0 | 0.0 |
| turns on after the thumb is lifted, % | 0.0 | 0.0 |
| wrong numbers | 0.0 | 0.0 |
| **random drives** | | |
| 300 of 8 s: most slip off the rails, degrees (over 30 a spin; 1000: a wrong number, or through a rail) | 9.1 | 12.5 |

## Not like a real car

No damage, tyre heat or wear, brake fade, handbrake or manual gears; the squeal and the engine are made up, not recorded from a car; the real kilometre is almost
flat but for its last hill, so crests are felt little (0.08 g at 250 km/h).

## What to look for on the phone

1. Touch an arrow for a moment at any speed: the car moves over by a hand's breadth or two and runs straight again. Hold it: it corners, without wobble at the end.
   If it feels as if somebody else steers: settings, Steering help, LIGHT or OFF.
2. Hold 120 with taps of the gas: no gear changes. 3. Scrape along the rail, pull off it; drive into it square at walking pace and give gas.
4. The road's end: nothing but the scenery may change. 5. Standing still, and at 200 km/h: the picture must not tremble.
6. Sound with and without `-old-sound`: is the engine too loud beside the sea, does anything click. 7. Hands: is the hum near the limit welcome or a bother.

## Live car shading (how the phone draws the car), 23 December

Where it lives: `Experiments/JSNOWCells/Sources/Drive.swift`, class `DriveRenderer` (the car's shader `car_shade`, the lamps' halos,
the shadows, `encodeCar`). The car on the phone is the level's own export: 214,000 triangles, 32 materials (`saltline.stream/car/`).
Compared: the iPhone frame of 07:26 (level 23, 2868 x 1320) against the path-traced frame of the same car (look 24, view 3).
Nothing below has been seen on a phone yet: it compiles, the formulas were run in `Experiments/SaltlineBake/phoneview/car_view.py`
(a stand-in body under the level's own sun, sky and backdrop; pictures in `phoneview/car/`), and every item has a switch.

| # | What the phone showed | In the cloud frame | Cause in the code | What was done | Switch (launch option) |
|---|---|---|---|---|---|
| 1 | The red bar across the tail burnt out to white-pink; amber lamps glowing yellow at noon | Dim red bars, dull amber lenses | Every lamp was drawn at nine times its own light at any hour (`emit * 9`) | In daylight a lamp is a lit lens at a set brightness on the screen (tail 0.36, headlight 0.5, signal 0.2 of full white before the tone curve); tail lamps and the bar rise to 3.4 as the brakes come on | `-no-car-lamps` |
| 2 | Red and white halos lying over the rear screen and the bumper | No halos (the lamps are lit lenses) | The halo sprites kept their dusk strength; the light bar's halo was a white one | Halos at a tenth in daylight, full only with the brakes; the bar's halo red and smaller; no headlight pool on a sunlit road | `-no-car-lamps` |
| 3 | White specks over the deck and roof | Clean dry paint | Rain beads were always on (`carWet` never set) | No beads in daylight | `-no-car-dry` |
| 4 | A smeared second car and red streaks under the car on a dry road | Nothing: dry asphalt | The wet-road picture of the car (62,000 triangles drawn again) and the lamp streaks ran at any hour | Not drawn in daylight | `-no-car-dry` |
| 5 | A soft grey patch under the car; the car seems to hover; no shadow thrown to the side | A dark, sharp shadow of the car's own shape, lying away from the sun | Only soft squares were drawn (under the body, at the tyres, one long soft square away from a low sun) | The car's own shape is laid flat on the road along the sun's rays (outer shapes only: about 85,000 triangles, trivial pixels), 70% dark in daylight, less in tree shade; the soft patches stay as the body's hiding of the sky | `-no-car-shadow` |
| 6 | Fast wheels: three fainter copies of the rims and discs (155,000 triangles more at speed) | Spokes run together into a grey disc one can half see through | Copies drawn behind in their turn | The wheel is drawn once: most of the spokes' pixels are left out in a fine fixed pattern, and one flat disc in the rim's mouth (two triangles a wheel, measured from the rim's own corners when the car loads) gives them back evenly round the wheel: thick at the hub and the lip, thin between, the brake standing still behind it; lettering and disc face run to even rings | `-no-wheel-smear` (brings the copies back) |
| 7 | Sparkling, noisy mirror pictures in the lower body (with the cube of the surroundings) | Smooth, dark paint | The coat read the 256-pixel cube at its sharpest level | With a cube the coat reads it one level down. (The base coat's sun lobe was tried weaker and put back: the path-traced car of look 33 carries the same broad sheen in the sun.) | `-no-car-coat` |
| 8 | With no cube of the surroundings (`-no-mirror-cube`, which the box needs: the cube cost about 8 ms) the flanks mirror sky down to the horizon | Dark band of verge, palms and trees between the road's grey and the sky | Only the backdrop and a flat road colour were mirrored | A dark, broken band above the horizon in what the flanks mirror, sliding as the car drives (made up, not the real trees) | `-no-car-treeline` |
| 9 | Solid black glass | Tinted glass: the red seats and the wheel show through it (look 33, front and side) | The glass was drawn as a solid dark mirror | The glass is drawn last and laid over the cabin: half of what is behind comes through, less where one looks flat along it; what it mirrors stays at full strength; the cabin is lit as under a roof (0.6 of the sun, half of the sky) | `-no-car-glass` (solid glass again; the cabin's 19,000 triangles are then not drawn from outside, unless `-car-interior`) |
| 10 | Rear tyres standing out past the body | Inside the arches | When the car is loaded the rear wheels' corners were still moved 4 cm outward (their centres had been put back at 08:35, the corners not) | Left where the model has them | (none: a fault put right) |
| 11 | The whole tail and the shaded flank one black mass | Also dark (the cloud's car has the same fault) | The shaded side got a fixed trace of light from below; the paint under its coat was plain black | In daylight the bright road lights the car from below and shows in its lower body (road reflectance 0.12, was 0.07), and the paint has a dark grey flake layer: a soft 5% mirror of what lies round it, nearly without the sky's blue. In `car_real.py` form can be read across the tail | `-no-car-coat` |

`-no-car-fx` switches everything above off at once. The options are handed on from the test runner by one line in `Telegram.swift`.

**What it costs (estimates, not measured: no phone run was allowed).** At speed in daylight the car was 214,000 + 62,000 (road
picture) + 155,000 (wheel copies) = about 431,000 triangles a frame; now 214,000 + 85,000 (shadow shape, position-only vertices,
a constant written to alpha) = about 300,000, and the three blended wheel layers are gone; the glass is one blended layer over
the windows. With `-no-car-glass` the cabin is left out: about 280,000. The shadow's second step is one square.
The lamps, paint and roadside band are a few more instructions in the car's own pixels.

**Not done, and why.** Reflections of the real palms and rail on the paint need the cube (8 ms this morning) or the playback view
as the mirror's source; the band of item 8 stands in. The car's shadow has a hard edge (the frame's own smoothing softens it;
a real noon shadow of a car is nearly as sharp). The shadow uses the frame's alpha as scratch: with `-msaa` leaf edges inside
the square could darken a little.

**To look at first on the phone:** (1) the shadow: one even dark shape, no double-dark patches, no dark square, nothing on the
car itself; (1b) the glass: the seats behind it, no road seen through the car's floor; (2) the tail lamps at rest and under braking; (3) the wheels above about 60 km/h (a fine stipple is expected, a
visible screen-door pattern is not: then `-no-wheel-smear`); (4) the flanks with `-no-mirror-cube`; (5) the log line
`CELLS DRIVE carfx Fx(...)`.

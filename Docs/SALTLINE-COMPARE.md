# SALTLINE: our car beside real GT3 cars and beside how racing games do it

24 December 2026, evening. Ours is measured with `python3 tools/drive_compare.py` (the phone's own Swift made into C++; nothing here is measured on the phone).
"Before" is the car of that afternoon (`-soft-car` brings its springs, grip, brakes, drag and pedals back; `-noon-camera` its camera distance and lens).

**Where the real figures come from.** [1] to [8]: a page that was read (list at the end). **K**: my own general knowledge, not looked up and not verified; treat it as a rough range.
Real GT3 teams publish hardly any measured braking, side g or body angles, so most of those lines are K. A line marked right by a K figure means "plausible", not "proven".

## The car

| | real GT3 car | source | ours before | ours now | |
|---|---|---|---|---|---|
| weight; power | 1250 kg without driver; 416 kW | [1][2] | 1320 kg with driver; about 410 kW | same | right |
| gearbox | six gears, paddles | [1][2] | six, by itself | same | right (by itself, for the thumb) |
| 0 to 100 km/h | about 3.5 s | [3] | 3.7 s | 3.3 s | right |
| 0 to 200 km/h | 9 to 10 s | K | 9.1 s | 8.7 s | right, a little quick |
| 200 to 300 km/h | 13 to 17 s | K | 12.7 s | 14.2 s | was a little quick, now right |
| 5 s from a stand | about 135 km/h | K | 132 | 140 | right: the 131 of the phone's rhythm run was no fault |
| top speed | 290 to 310 km/h | [3] | 322 | 322 | **too fast, left on purpose**: he likes it |
| 100 to 0 | 25 to 30 m | K | 29.6 m | 25.9 m | right |
| 200 to 0 | 80 to 95 m; a tuned GT86 with racing anti-lock needed 92.8 m | K, [4] | 103 m | 90 m | **was wrong**, corrected: the brakes were too weak above 200 for the tyres |
| 300 to 0 | 160 to 185 m | K | 205 m | 174 m | was wrong, corrected |
| side g at 100 | 1.3 to 1.5 (slicks on a club racer: 1.2 to 1.4) | K, [5] | 1.30 | 1.44 | right |
| side g at 200 | 1.7 to 2.0 | K | 1.62 | 1.77 | was low, now right |
| side g at 300 | 2.0 to 2.5 | K | 1.99 | 2.13 | right |
| tyre: slip angle at the peak | 5.6 to 6.7 degrees (a measured racing tyre) | [6] | 7.2 front, 6.2 rear (set in the code) | same | right |
| tyre: grip lost when the load doubles | 12 % (1.10 to 0.97) | [6] | 12 % (set in the code) | same | right |
| understeer | mild, 0 to 1 degree per g | K | 0.6 to 0.8 | 0.5 to 0.7 | right |
| turn-in: 90 % of the turn after | 0.1 to 0.25 s | K | 0.17 to 0.23 s | 0.16 to 0.26 s | right; at 300 at the slow end |
| lean | 1.5 degrees per g for racing cars in general; GT3 less | [7], K | 1.57, shown 1.3 times larger | 0.58, shown as it is | **was wrong**, corrected |
| nose down under the brakes | 0.3 to 0.6 degrees per g | K | 0.99 | 0.34 | **was wrong**, corrected |
| bounces a second | 5 and more with much downforce, 1.6 to 2 without | [7] | 1.9 | 3.2 | was wrong; between the two on purpose, or he would feel every wave as shaking |
| the wing presses the body down at 320 | 10 to 25 mm | K | 48 mm | 19 mm | **was wrong**, corrected |
| gear change up: push gone for | 50 to 80 ms | K | 83 ms | 67 ms | corrected |
| nod at a gear change | hardly seen | K | 0.24 degrees | 0.10 | corrected |
| off the gas at 100; 300 | 0.15 to 0.25; 0.35 to 0.5 g | K | 0.18; 0.26 | 0.18; 0.28 | at 300 **still too little**: a real wing drags more, but then the car would not reach 322 |
| off the brakes: push gone after | 0.15 to 0.3 s | K | 0.09 s | 0.15 s | was a snap, corrected |
| anti-lock holds the wheels at | 5 to 10 % slip | [4] | 4 front, 9 rear | 5 front, 9 rear | right |
| traction control | adjustable, holds the rear tyres under their peak | [1][2], K | 3.7 % slip | 3.5 % | right |
| weight moves in bends | outer wheels carry it, inner ones lose it | K | by the springs, wheel by wheel | same, quicker | right |

## How racing games do it

| | how others do it | source | ours | |
|---|---|---|---|---|
| chase camera: lag | hangs on a spring and follows a little late | [8] | critically damped spring, a third of a second | right |
| lens | opens as the speed rises, no more than stays calm at 300 | [8][9] | 1.3 degrees with speed, slowly, 0.1 with the gas (before: 1.6 and 0.3) | corrected |
| the car's size on the screen | many let it move back with speed | [8][10] | standing to 320: 7 % smaller (before 14 %); under the brakes 3.5 % larger | corrected; less than others on purpose, he took it for stretching |
| shake at speed | used for the feeling of speed, tiring when overdone | [11] | none | **left out on purpose**: "nothing may wiggle or shake" |
| arrows to wheel | pressed keys turn the wheel at a set pace, back to the middle faster | [12] | the same; a tap is one smooth move to a new line | right |
| less lock at speed | a factor that falls in a straight line between two speeds | [12] | goes by the grip at each speed | right, finer |
| help against a slide | the wheel is turned toward where the car goes | [12] | the same, and gentle braking of single wheels | right |
| vibration | goes with a cause and with the sound, not too often, can be turned off | [13] | gear, blow, rail, stones, anti-lock, near the limit; a switch in the settings | right on paper; whether the hum near the limit is too much only his hands can tell |
| engine sound | follows revs and load | [14] | revs; load was the pedal, now the engine's real pull: a lift, a gear change and the easing before a bend are heard as they happen (traction control is not) | corrected |

## Still wrong or open

1. Too little drag at 300 with the foot off, and a top speed 10 to 30 km/h above a real one: one cannot be mended without the other. His choice.
2. No tyre heat, wear, brake fade or damage.
3. Engine and tyre sounds are made up, not recorded.
4. At 300 the turn builds up in 0.26 s: a real car may be quicker. Quicker would bring back the twitches.
5. Nothing in this table has been felt on the phone yet.

## Pages read

[1] [Porsche newsroom, 911 GT3 R](https://newsroom.porsche.com/en/2022/motorsports/porsche-911-gt3-r-generation-992-customer-racing-car-premiere-29201.html).
[2] [stuttcars.com, 911 GT3 R 992.1](https://www.stuttcars.com/porsche-911-gt3-r-992-1-2023-2025-specifications-performance/).
[3] [worldofspeed.org, GT3 guide](https://worldofspeed.org/explained/gt3-race-car-diagram/) (a hobby page; gives "about" figures).
[4] [HP Academy, is motorsport ABS worth it](https://www.hpacademy.com/technical-articles/is-motorsport-abs-worth-it/) (a GT86, one driver).
[5] [Rennlist, max g's for GT3 Cup](https://rennlist.com/forums/racing-and-drivers-education-forum/227024-data-max-g-s-for-gt3-cup-aim-pista.html) (a forum; an older car with little downforce).
[6] [Wikipedia, tire load sensitivity](https://en.wikipedia.org/wiki/Tire_load_sensitivity) (after Milliken and Milliken).
[7] [Suspension Secrets, spring and roll bar rates](https://suspensionsecrets.co.uk/calculating-ideal-spring-and-roll-bar-rates).
[8] [gamedesign.gg, racing game design](https://gamedesign.gg/articles/racing-game-design/).
[9] [BeamNG, enhanced chase camera](https://www.beamng.com/resources/enhanced-chase-camera-fix-adaptive-height-refined-fov.37135/) (a player's add-on).
[10] [ModDB, positioning the camera](https://www.moddb.com/news/positioning-the-camera).
[11] [Operation Sports, why speed is hard to capture](https://www.operationsports.com/why-is-speed-so-hard-to-capture-in-racing-games/).
[12] [ikt32, a BeamNG steering script](https://gist.github.com/ikt32/207027cc29f1869a43f6ccef054e3845).
[13] [Apple, playing haptics](https://developer.apple.com/design/human-interface-guidelines/playing-haptics.md).
[14] [gamedesign.gg](https://gamedesign.gg/articles/racing-game-design/) for the revs; the load is K.

These were read through a tool that sums a page up, not word for word. No big studio's own description of its camera or car model was found: the game half of the table stands on articles,
add-ons and one open script.

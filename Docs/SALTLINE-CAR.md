# SALTLINE: the car (physics, movement, what the hands feel)

State on 23 December 2026, 11:15 IST. Everything here is in `Experiments/JSNOWCells/Sources/Drive.swift` (classes `DriveCar`,
`DriveMode`, `DriveHaptics`, and the spray / dirt parts of `DriveRenderer`) and was tried in the line-for-line Python copy
(`Experiments/SaltlineBake/carsim`). It compiles on the Mac lane (COMPILED OK; the last of it at 11:07 IST). **None of it has been seen or felt
on a phone yet**: the list at the end says what to look for in the first run.

## 1. What a real car does that ours did not (biggest first), and what was done

| # | A real car | Ours on 23 Dec, 10:00 | Now |
|---|---|---|---|
| 1 | Sits on four springs: dives under brakes, squats under power, leans in a corner, floats over the road's waves, each wheel on its own piece of road | Three separate springs fed by rule of thumb (3.1 deg of roll and 2.4 deg of dive for each g, too soft for this car); wheels moved only by the ground's twist | One sprung body (1180 kg) on four corners: spring, damper, front anti-roll bar, bump rubber, tyre rate; driven by the road under each wheel, the car's acceleration, the wing's downforce and the engine's torque |
| 2 | Tyres of a GT3 road car: 1.3 to 1.5 g, 0-100 in about 3.3 s | Grip 1.26 (and the level's "wet 0.8" in daylight took a fifth off): 0.85 g, 0-100 in 5.2 s, 100-0 in 39 m on the phone | Grip 1.5, stiffer tyres, bigger brakes; in daylight the tyres run nearly dry (0.3): 1.19 g at 100 km/h, 0-100 in 3.7 s, 100-0 in 29 m |
| 3 | A loaded tyre stands flatter; the outer ones in a corner, the fronts under brakes | Not drawn | Each wheel drawn lower by its own load (6 mm at the outer front at 1 g) |
| 4 | Throws up dust on a gravel shoulder, smoke when a tyre slides or spins on a dry road, and gets dirty | Water spray on a wet road only | Dust (brown) or smoke (grey) at each wheel, hanging where it was raised; a film of dirt that builds on the sills, tail and wheels while on the shoulder and stays |
| 5 | The driver feels it: gear changes, anti-lock, the shoulder's stones, a slide, the rail | Nothing | `DriveHaptics` (the phone's Taptic Engine): tick per gear, knock on the rail, anti-lock pulse, rumble on stones / slide / wheelspin / rail |
| 6 | Brakes harder at the front in a bend (brake-force distribution) | Fixed 62 / 38 | Rear share falls with side force: braking hard in a 150 km/h bend the tail steps out 2.6 deg (8 deg without, with the new tyres) |
| 7 | Anti-lock works each wheel on its own | All four in step | The two sides out of step |
| 8 | The camera of a driver looks into the bend; the road comes through at speed and on stones | Camera led by slip angle only; shake only on a knock | Looks up to 5 deg into the bend (by yaw rate); 2 mm of road at 150 km/h and up, 9 mm on the shoulder |
| 9 | Steel on steel throws sparks; a blow rocks the body | The rail only slowed the car and shook the camera | Sparks from the corner that touches, thrown back along the flank; the body rocks toward the rail and back (a blow from another car dips the nose) |
| 10 | A gear change nods the car: drive cut, nose down, drive back | A kick of the nose upward, added by hand | The springs' own: the nose drops a third of a degree for the tenth of a second without drive and comes back |

Already there before today and kept: six gears with rev-matched down-changes, launch with clutch slip, traction control,
anti-lock, stability control, limited-slip differential, aero drag and downforce, engine braking, Ackermann steering
(inner front wheel turns more), each wheel's own speed (inner slower, locking under anti-lock, spinning up at a standing
start), brake discs that glow, tyre marks, the rail and gravel shoulder, the steering a thumb can use (23 Dec, 08:35).

## 2. Still not like a real car (not done, in order of what one would notice)

1. The handling model is two axles (each axle's two tyres share their load by rule: outer more, inner less, and a tyre gives
   less for each newton the more it carries). It is not four separately simulated tyres with their own slip ratio; wheel speeds
   are drawn from the car's speed and what the electronics allow, not integrated from torque.
2. The springs do not feed the grip: over a crest the car does not go light (the road here has none), and the load moves
   between the axles by the car's acceleration at once, not through the springs' own half second.
3. No damage (the rail leaves no mark on the car), no flame from the exhaust on the overrun.
4. No handbrake, no manual gears, no brake fade, no tyre heat or wear.
5. No driver, no steering wheel turning inside the car.
6. The dust trail lies straight behind the car (it does not curve with the road behind) and is drawn with the car, not left in
   the world: right for a second of trail on this road (radius 400 m and more), wrong after a spin.

## 3. The numbers (Python copy, `python3 tests.py`, `python3 stress.py`)

Dry road (wet = 0), before -> now:

| | before | now | a GT3-class road car |
|---|---|---|---|
| 0-100 km/h | 4.17 s | 3.39 s | about 3.2 s |
| 0-200 km/h | 9.2 s | 8.3 s | |
| 100-0 km/h | 32.2 m (1.22 g) | 27.3 m (1.43 g) | 30 to 34 m (ours stops shorter: wide slick-like tyres and a wing) |
| 200-0 km/h | 117 m | 100 m | |
| most side force, arrow held, 60 / 100 / 150 km/h | 0.92 / 0.94 / 0.97 g | 1.21 / 1.24 / 1.29 g | 1.3 to 1.6 g |
| lane change at 100 km/h (arrow left 0.4 s, right 0.4 s) | 2.16 m sideways, heading 0.2 deg left over, slip 2.6 deg | 2.48 m, 0.2 deg, slip 1.7 deg | |
| lift off in a 150 km/h bend, worst slip | 3.2 deg | 2.9 deg (stable) | |
| brake hard in a 150 km/h bend, worst slip | 3.0 deg | 2.6 deg (stable) | |
| full power out of a 40 km/h bend, worst slip | 2.3 deg | 2.7 deg (stable) | |
| self-driving kilometre at 90 km/h: worst off the line, most side force | 0.14 m, 0.15 g | 0.07 m, 0.15 g | |
| self-driving kilometre at 200 km/h | 1.05 m, 0.75 g | 0.61 m, 0.75 g | |
| a 0.25 s tap of the arrow, 20 to 200 km/h | turns 2.7 to 5.2 deg | 2.9 to 4.9 deg | |

In the game's daylight the tyres now run at wet = 0.3 (the road is drying; before, the level's 0.8 was used): 0-100 in
3.67 s (was 5.22), 100-0 in 29.1 m (was 38.8), 1.19 g at 100 km/h (was 0.85).

The body on its springs: 1.56 deg of roll for each g (1644 N moved to the outer front wheel, 1109 N to the outer rear: 60 %
at the front, as the handling model assumes); 0.99 deg of dive at 1 g of braking (nose 24 mm down, tail 22 mm up); most
squat in a standing start 0.89 deg; most dive braking from 160 km/h 1.50 deg; 34 mm lower at 250 km/h; a 20 mm step
settles with 17 % overshoot at 1.6 Hz, the same at 120 and 480 steps a second. Over the road's long waves the body rises
and falls 5 mm and nods 0.17 deg at 90 km/h, 2.4 mm at 150, under 1 mm at 250; one side on the shoulder at 90 km/h it
sways 0.24 to 0.41 deg.

What a thumb can do to it (`stress.py`: 400 drives of 8 s each, random arrows and pedals changed every 0.15 to 2 s, started
at 30 to 250 km/h, a quarter of them with wheels on the gravel; dry, damp 0.3 and wet 0.85; at 20, 30, 60 and 120 frames a
second): no run reaches 30 degrees between where the car points and where it goes (a spin). The worst is 17.5 deg (before:
20.7), reversing at full lock at 29 km/h.

## 4. Launch flags

`-no-haptics` (no Taptic Engine); `-no-assist` (no stability help, as before). The self-driving test has no haptics.

## 5. What to look for in the first phone run (nothing here is verified on a phone)

1. Brake hard from speed: the nose should go down about a degree and a half and come back with one small bob when the car
   stops; a standing start should lift the nose a little under a degree. If the body moves the wrong way, the signs of
   `pitchB` / `rollB` in `DriveMode.model` are the place.
2. A lane change: the body leans out of the turn (about 2 deg at full grip), the outer wheels go up into their arches.
3. At 250 km/h the body sits about 3 cm lower on its wheels than standing still.
4. Put two wheels on the shoulder: brown dust behind those wheels only, a rumble in the hands, the camera shaking a little,
   and afterwards dirt on the sills and wheels that stays. Dust should not turn grey when the car comes back onto the road.
5. A standing start on full throttle: a short puff of grey smoke at the rear wheels; a tick in the hands at each gear.
6. Full brakes from speed: the anti-lock's pulse in the hands (about twelve a second).
7. Touch the rail: one heavy knock in the hands, the body rocking toward the rail and back, orange sparks running back along
   the flank that touches (from the nose corner if the car points into the rail), and a hard buzz while it rubs along.
8. The car should feel quicker than this morning (0-100 in 3.7 s against 5.2 s) and stop shorter; a tap of an arrow should
   turn it about as much as before (3 to 5 deg).
9. If the dust or the smoke looks like squares or flickers, or lies ahead of the car, `spray_vert` (the branch for
   `sunIrr.w > 0.5`) in `Drive.swift` is the place; `renderer.dust` can be forced to 0 to switch it off. Sparks: `spark_vert`;
   `renderer.sparks.z` forced to 0 switches them off.
10. Each up-change under full throttle: the nose drops a little and comes back (a third of a degree), with a tick in the hands.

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

# SALTLINE: the car

## Live car shading (how the phone draws the car), 23 December

Where it lives: `Experiments/JSNOWCells/Sources/Drive.swift`, class `DriveRenderer` (the car's shader `car_shade`, the lamps' halos,
the shadows, `encodeCar`). The car on the phone is the level's own export: 214,000 triangles, 32 materials (`saltline.stream/car/`).
Compared: the iPhone frame of 07:26 (level 23, 2868 x 1320) against the path-traced frame of the same car (look 24, view 3).
Nothing below has been seen on a phone yet: it compiles, the formulas were run in `Experiments/SaltlineBake/phoneview/car_view.py`
(a stand-in body under the level's own sun, sky and backdrop), and every item has a switch.

| # | What the phone showed | In the cloud frame | Cause in the code | What was done | Switch (launch option) |
|---|---|---|---|---|---|
| 1 | The red bar across the tail burnt out to white-pink; amber lamps glowing yellow at noon | Dim red bars, dull amber lenses | Every lamp was drawn at nine times its own light at any hour (`emit * 9`) | In daylight a lamp is a lit lens at a set brightness on the screen (tail 0.36, headlight 0.5, signal 0.2 of full white before the tone curve); tail lamps and the bar rise to 3.4 as the brakes come on | `-no-car-lamps` |
| 2 | Red and white halos lying over the rear screen and the bumper | No halos (the lamps are lit lenses) | The halo sprites kept their dusk strength; the light bar's halo was a white one | Halos at a tenth in daylight, full only with the brakes; the bar's halo red and smaller; no headlight pool on a sunlit road | `-no-car-lamps` |
| 3 | White specks over the deck and roof | Clean dry paint | Rain beads were always on (`carWet` never set) | No beads in daylight | `-no-car-dry` |
| 4 | A smeared second car and red streaks under the car on a dry road | Nothing: dry asphalt | The wet-road picture of the car (62,000 triangles drawn again) and the lamp streaks ran at any hour | Not drawn in daylight | `-no-car-dry` |
| 5 | A soft grey patch under the car; the car seems to hover; no shadow thrown to the side | A dark, sharp shadow of the car's own shape, lying away from the sun | Only soft squares were drawn (under the body, at the tyres, one long soft square away from a low sun) | The car's own shape is laid flat on the road along the sun's rays (outer shapes only: about 85,000 triangles, trivial pixels), 70% dark in daylight, less in tree shade; the soft patches stay as the body's hiding of the sky | `-no-car-shadow` |
| 6 | Fast wheels: three fainter copies of the rims and discs (155,000 triangles more at speed) | Spokes run together into a grey disc one can half see through | Copies drawn behind in their turn | The wheel is drawn once: a share of the spokes' pixels is left out in a fine fixed pattern, what is kept is lit as a smooth disc, lettering and disc face run to even rings | `-no-wheel-smear` (brings the copies back) |
| 7 | A large pale patch on the haunch | A narrow sheen | The base coat's sun lobe at full strength under the clear coat | That lobe at 0.56 of what it was; with a cube of the surroundings the coat reads it one level down (it glittered with the leaves it mirrored) | `-no-car-coat` |
| 8 | With no cube of the surroundings (`-no-mirror-cube`, which the box needs: the cube cost about 8 ms) the flanks mirror sky down to the horizon | Dark band of verge, palms and trees between the road's grey and the sky | Only the backdrop and a flat road colour were mirrored | A dark, broken band above the horizon in what the flanks mirror, sliding as the car drives (made up, not the real trees) | `-no-car-treeline` |
| 9 | (cost) the cabin drawn behind solid dark glass | - | 19,000 triangles nobody can see from outside | Not drawn while the camera is outside | `-car-interior` |

`-no-car-fx` switches everything above off at once. The options are handed on from the test runner by one line in `Telegram.swift`.

**What it costs (estimates, not measured: no phone run was allowed).** At speed in daylight the car was 214,000 + 62,000 (road
picture) + 155,000 (wheel copies) = about 431,000 triangles a frame; now 195,000 + 85,000 (shadow shape, position-only vertices,
a constant written to alpha) = about 280,000, and the three blended wheel layers are gone. The shadow's second step is one square.
The lamps, paint and roadside band are a few more instructions in the car's own pixels.

**Not done, and why.** Reflections of the real palms and rail on the paint need the cube (8 ms this morning) or the playback view
as the mirror's source; the band of item 8 stands in. The car's shadow has a hard edge (the frame's own smoothing softens it;
a real noon shadow of a car is nearly as sharp). The shadow uses the frame's alpha as scratch: with `-msaa` leaf edges inside
the square could darken a little.

**To look at first on the phone:** (1) the shadow: one even dark shape, no double-dark patches, no dark square, nothing on the
car itself; (2) the tail lamps at rest and under braking; (3) the wheels above about 60 km/h (a fine stipple is expected, a
visible screen-door pattern is not: then `-no-wheel-smear`); (4) the flanks with `-no-mirror-cube`; (5) the log line
`CELLS DRIVE carfx Fx(...)`.

# SALTLINE playback: the cloud's path-traced views, shown on the phone

Started 23 December 2026. Why: `Docs/SALTLINE-BOX.md` (the scenery drawn as geometry read 24 ms of GPU a frame; the box is
1.67 ms). What it is: the phone draws no scenery. The cloud path-traces the view from points along the driving line, each
with the depth of every pixel; the phone sets the two views nearest its camera out in space by their depth and draws the car
live on top.

## The parts

| file | what it does |
|---|---|
| `../bake.py`, block "playback views" | with `PLAYBACK="from to step"` (metres after the section's start) renders the views in one Blender session: the game's chase camera (1.75 m over the road under the car, looking 3.2 m ahead of the car), 3840 x 1620, 112 degrees across; `PLAYBACK_TEST="s:side:up;..."` adds held-out frames from the game's camera (1434 x 660) to check against |
| `../../../.github/workflows/saltline-playback.yml` | push `../PLAYBACK` (first line `S0 S1 FROM TO STEP SPP JOBS`): up to 10 machines share the views, each packs its own (ASTC 6x6 picture, 16-bit depth for the sheet's corners), a last job writes `index.json` and publishes branch `saltline-playback-<run id>`, folder `playback/` |
| `index.py` | writes `index.json` |
| `mirror.py` | the phone's arithmetic in Python: `test` compares its picture with the held-out frames; `frame` draws one frame from the packed views |
| `../../JSNOWCells/Sources/Playback.swift` | the phone side (`-playback`), with its hooks in `App.swift` |

## The data (folder `playback/`)

- `index.json`: `size` (picture, pixels), `grid` (corners of the sheet across and down), `tanH`, `tanV` (tangent of half the
  view across and down), `block` (ASTC block), `views`: `name`, `s` (metres along the road), `pos`, `right`, `up`, `forward`
  (metres, the level's own axes: the engine multiplies by 39.37).
- `NAME.astc`: the picture as ARM's astcenc writes it (16-byte header, then blocks); the values are the finished picture's
  own (sRGB), read back unchanged.
- `NAME.d16`: `grid[0] x grid[1]` 16-bit values, top row first: 0 is the sky, else the depth along the view's axis is
  `0.5 m * 40000^((v-1)/65534)` (a part in 6000 anywhere from 0.5 m to 20 km). Where the picture breaks in depth round a
  corner the nearest depth is kept, so a thing's outline carries the thing's own depth.
- `NAME.jpg`: the picture decoded back from its ASTC blocks (for `mirror.py` and for looking at); `t*.jpg`, `t*.json`: held-out
  frames.

## How a frame is drawn (the same in `Playback.swift` and `mirror.py`)

1. View A is the last view the camera has passed, B the next; `t` is how far the camera is from A to B.
2. A's sheet is drawn whole. Where a piece of it is stretched (a screen pixel covers under 0.6 of the picture pixels it would at
   the view's own place and the depth changes by over 8% within one square of the sheet) the picture is still drawn, but the
   depth is left far and the pixel is marked (alpha 0).
3. B's sheet is drawn 0.6% nearer, without its stretched pieces, mixed over A with weight `smoothstep(0.15, 0.85, t)` times a
   fade at B's own border; on the marked pixels B is shown whole (it sees what A cannot). The pixel under it is read back from
   the tile, so this costs no blending pass.
4. The car, its shadow, tracks, birds and spray are drawn over that with the depth the sheets left.

The frame is the level's own instead when the camera is more than 3.6 m sideways or 1.3 m in height from the line, turned
more than 6.6 degrees from the view's direction (4.3 up or down), outside the stretch, or the two views are not loaded yet.

## Running it on the phone

1. The views must be on the phone, in the level's own folder: on the Mac put the branch's `playback/` files (`index.json`,
   every `.astc` and `.d16`; not the `.jpg`) into `Reports/local/saltline-small/<level>.stream/playback/`. The lane copies
   the level's folder to the phone when the level is new to the phone; for a level already there, write any other text into
   `Reports/local/saltline-phone/level-on-phone-<level>.txt` so that it is copied again.
   (Without them the app can fetch them itself: `-playback https://raw.githubusercontent.com/Thanush77/game/<commit>/playback`.)
2. `Reports/local/saltline-lane/EXTRA_ARGS`: add `-playback`. Start the drive a little before the stretch with
   `-start-m <metres from the start of the route>`.
3. For numbers: remove the lane's `FASTBUILD` file (an optimised build), start from a cool phone.
4. Read `playback` in `drive-status.json` (`Docs/SALTLINE-BOX.md`, section 6).

### The stretch of 23 December (run 51282660590)

The 21 files (31 MB) lie on the Mac in `Reports/local/saltline-playback-51282660590/playback/`. Before the lane runs a level with
sha7 `X`, copy that folder into `Reports/local/saltline-small/saltlineX.stream/` (make the folder if the level has not been
fetched yet; the lane fetches the rest into it). Views stand at 5955 to 5982 m of the world's road.

## The car in surfaces (24 December, `recar.py`, `recar.c`)

The cloud's picture of the car used to be cut into squares of 16 pixels: when the body leaned, the wing, the mirrors and the struts tore and stood double.
Now each picture is parted into whole surfaces, each complete behind the next one, with its edge in the alpha channel:

| part (drawn in this order) | moves with | what it is |
|---|---|---|
| `skin0`, `skin0w`, `skin1`, `skin1w` | body, wheels (kind + 4) | the car's left and right side (doors, windows, front wings, wheels) at half the size, from two pictures taken 30 degrees round it, brightness matched to the place. They come in when the car is seen from another side than its picture was taken from (1 to 3 degrees; `KU.b.w`), and what the picture from behind saw at a flat angle gives way to them. Without `SIDES` instead `flank`: strips from the outline straight ahead |
| `mirror0`, `mirror1` | body (kind + 8) | the mirrors with their feet, the doors' upper edge and the front wings from a picture without the wing, taken from the chase camera's full height (`Without.flanks`): in the hill's pictures the wing hides them |
| `far0`, `far1` | body | the mirrors and what is seen of the front wings, carried on a little under the cabin |
| `left`, `right` | the wheel (kind 1, 2) | tyre, hub and arms, carried on 45 pixels up behind the arch (the tread's own blocks) |
| `body` | body (kind 0) | everything else; what the wing hides is taken from pictures of the car without it (`WITHOUT`) and fitted to the place's light |
| `wing` | body | blade, flap, end plates and the two pylons |

- `index.json`: `car.mesh` = 1 says that the files below are there. The rest of `car` is unchanged (`crop` and `NAME.q` still serve the shadow, `NAME-s.astc`).
- `NAME-c.astc` (4x4, 960 x 1040): the surfaces' colours side by side, each moved as a whole and at the size of the stored view (1 to 1); colour not multiplied by alpha.
- `NAME.m`, little endian: `CUT1`; three 32-bit numbers: corners, triangle numbers, parts; per part 16 bytes (name[8], first number, how many); per corner 16
  bytes: x, y, z in tenths of a millimetre in the car's own axes (x ahead, y left, z up from the road under its middle; 16 bit signed), the kind (16 bit), the place in
  `NAME-c.astc` in 1/32 pixel (2 x 16 bit), and what to add to a pixel of the stored view to get there (2 x 16 bit signed; the shader's rolling tread needs it);
  then the triangles (16 bit). Before the cutting `calm` takes two true but troubling things out of the pictures: spots of sun on the rims' inside and the glitter of the grilles' mesh. They are drawn in the file's order with alpha blending and the depth test on (less or equal).
- In the app (`pm_*`, `drawSurfaces` in `Playback.swift`): one draw per place. Between two places each car is drawn whole into its own colour of the tile and then
  the two are mixed. `-playback-old-car`: the square pieces (needs the old `NAME.astc`).

**For another set of pictures of the car (from other sides):** `Place(base)` reads any `d*.json/.png/.z.npz` that bake.py's car block wrote; `label` names the
surfaces by where a point lies in the car's own axes; `peel` takes the front one off and gives its share of the edge pixels; `pack` builds atlas and mesh; `save` writes
them. From another side only `label` and `ORDER` (farthest first) and the order of peeling in `cut` change; the shader and the files stay the same.
A body that is one surface from there (no wing before the glass) needs only `S = {'body': (colour, alpha, smoothed(1/depth))}` and `ORDER = [('body', 0)]`.

Run: `ASTC_BIN=... WITHOUT=nw SIDES=ring python3 recar.py OUT INDEX.json FOLDER [FOLDER ...]`; `PART="0 4"` shares the places out. FOLDER: the car's pictures
(branches saltline-km-51405889627-*, then saltline-km-51484801902-*); `WITHOUT`: the car without its wing (`CAR_WITHOUT=^wing` in `car/tail.py`, branches
saltline-km-51508477864-*); `SIDES`: `d0300` and `d3300` of branch saltline-ring-51508628643-3.
Run: `ASTC_BIN=... python3 recar.py OUT INDEX.json FOLDER [FOLDER ...]`, about 4 s a place on one core with the ASTC picture; `PART="0 4"` shares the places out.

## The ring: right round the car (24 December)

The player swipes the camera round the car, all the way. What that camera sees comes from the cloud too:

- **The oval** (`bake.py ring_at`, `Playback.oval`, `ring.py oval`: the same numbers, change them together). The camera goes round the car's middle 5.98 m behind and
  before it, 3.45 m to its right (the rail is 3.8 m away there) and 4.6 m to its left; 1.9 m up behind, 1.5 to 1.7 m at the sides, looking at the car 0.75 m up; the
  frame opens from 74 to 90 degrees across at the narrow side.
- **The faces.** For a car on road metre X (its lane, every 6 m) six pictures (1 to 6) from six places on that oval look 72, 119, 166, 213, 260 and 307 degrees to the left of
  ahead, tilted 11.5 degrees down, 1434 x 1350; the kilometre's own views close the circle. 7 and 8: from the middle of either side steeply down (50 degrees), 1200 x 400, the
  road before the camera's feet; the phone knows them by their steep look. Names `rFXXXXXX`: F the face, X in centimetres. (Stage 1 had four faces, 82, 153.5, 225, 296.5, with 5 and 6 for the ground.)
- **The car** from every side: `dNNNN` (tenths of a degree), cut out, with depth, every 5 degrees, at one place in the open sun (road metre 5741). Under its pieces lies the same picture on a
  smooth skin a little deeper, so that a gap at an edge shows the car's own colour. The wheels' faces are turned about their axles in the shader.
- **Drawing** (`Playback.swift`, "Right round the car"; `ring.py ring_frame` is the same on the CPU): for every way that comes into the frame the picture behind the camera along the road and the
  one ahead, each into its own colour of the tile, as down the road; from below: the ground pictures, the
  road's own views from 7 and 3 m further back, the six ways, the view down the road from the camera's place; they melt together along their rims. The road's sheen turns with
  the direction one looks in: `rg_sheen`, fitted over all directions, brings every picture to the camera's own.
- **Making it:** `RING` (workflow `saltline-ring.yml`): a machine a line; finished pictures go to `saltline-ring-<run>-<job>` every 150 s, and when a run is cancelled too. Then `RINGPACK`
  (`saltline-ringpack.yml`): first line the pack's number, second line the run ids, then `NAME=value` (`PER` places a machine, `PB_SOFT=1`, `PB_CLUMP=8 0.25`, `PB_K=3`): only places with
  all their pictures are cut, into `saltline-ringp-<pack>-<n>`; the car's part is `saltline-ringp-<pack>-car`. A new cut needs a new number: the Mac does not fetch a number twice.
  The Mac: numbers in `Reports/local/saltline-lane/LOOK360_KM`, fetched by `fetch_playback.sh` into `STREAM/playback-ring`, copied to the phone by `run_saltline.sh`.
- **A check:** `RING_TEST` frames are the phone's own frame from the oval, held out; `ring.py test`.

## The car as one solid body (24 December, evening: `Body.swift`, `carmesh.py`)

The two sections above cut pictures into pieces or surfaces and set them out by their depth. From another height than the picture's the wing parted, and between the leaning body and the standing
wheels the sills were drawn out. Now the phone draws the cloud's own model, and only its colours come from the pictures.

- **The shape.** `carmesh_export.py` (workflow `saltline-carmesh.yml`, push `../CARMESH`) runs `parts/p40_car.py` alone in Blender and writes every triangle, the rebuilt tail of `car/tail.py` too (546,748).
  It agrees with the pictures' own depth to 0.1 mm (median). `carmesh.py` cuts the paint open at the tail's openings, leaves out what no camera round the car sees, makes each tyre one turned shape and thins the
  rest to about 65,000 triangles (95 of 100 points within 0.6 mm of the full model).
- **The colours** (`bz_look`). A point asks the pictures taken nearest to the camera's direction what they saw there: behind the car the two places' `NAME-c.astc` (part by part, `NAME.m` says where each lies), all the way
  round two of the 72 pictures, and for what those did not see two of 36 taken a metre higher (`hNNNN.astc`; workflow `saltline-carhigh.yml`, push `../CARHIGH`). Whether a picture saw the point is asked of a map of the mesh's depth from
  that picture's place, drawn once when the picture is first needed. What none saw: a colour at every corner for six directions.
- **It is rigid.** One matrix for the body with wing, glass, mirrors and lamps; one for the wheels, which turn about their axles (rims and brake discs; the calipers stand) and steer in front. A wheel that turns more than a few degrees a frame
  is shown as a disc with its picture smeared round.
- **Files** (pack `saltline-ringp-<number>-body`, joined into `playback-ring` like the ring's packs; `d*.astc` of pack 2412243 are still needed): `body.bin`, `body.json`, `h*.astc`. The formats stand at the head of `carmesh.py`.
- **A check:** `carmesh_phone.py` reads the shader out of `Body.swift`, turns it into C++ and draws the phone's frame from the phone's files.
- Flags: `-old-car-way` (as before), `-no-high`. Without `body.json` in the folder the old way draws the car. Every corner carries its normal, not used yet: for a live reflection in the paint.

## Whose picture counts, the marks and the sea (25 December)

- **A picture that could not have seen a thing has no say about it** (`sh_seen`, `sh_lay` in `Playback.swift`; `-all-say`: as before). The nearest picture looks past a pole that stands just outside its own frame; what a
  picture taken further off shows there comes over it whole. Where the nearest one does not look at all, the next nearest alone is shown (`chooseShots`; `-even-rest`: all others alike, as before).
- **Marks** (`tags.py`): `tags.bin` and `tags-1` to `tags-4` with their `.json`, each for the pictures that came later. They fit one cut: a picture that is cut anew (other neighbours helped) has other pieces and needs new marks.
  The app takes, of all marks with a picture's name, the last ones with as many marks as the picture has pieces; `playback.tagsMissing` in drive-status.json counts pictures that had none.
- **The sea** (`Sea.swift`, `wt_frag`): the clouds' shadows are laid on water there and nowhere else, a guess at what lies behind something is put a little below the sea's level, and beyond the map's edge a guess gets the far sea's
  own colour (`wt_far`). `-sea-squares`: as before. The map: `ASTC_BIN=... python3 sea.py OUT FOLDER [FOLDER ...]`; make it anew when new places come.
- **Single pictures at any place** (the ring's `VIEWS X:left/faces` with `RING_LAYOUT`): names that do not end in 00 go to the row the phone chooses from by distance alone (`ring.py join`).
- **Near by the water keeps the pictures' own colour** (`wt_own`, within some 150 m; `-sea-map-near`: the map's everywhere): the map's shallows are brighter than they look from the road, and in the slits of the grass under the rail that was a strip of
  turquoise and white specks. Boats, waves and foam as before.
- **What a wire or a pole hides** (`sh_under_f`; `-no-under`): a wire runs along the road as the camera does, so no picture ever saw the strip of a crown behind it and the sky shone through; it is guessed from nine pixels beside.
- **The mirrors** (`Real.swift`, `rz_rear`; `-mirrors-plain`): their glass shows what it shows the man at the wheel, from the panoramas of the place. The panoramas are rendered with `ALIVE=0` (no other cars, people, animals): `../PANO`.
- **What the paint mirrors** (`Real.swift`, `rz_meet`; `-env-walls`: as before, `-env-still`: no smear): `near.py ENVS.json PANORAMAS OUT/car-near.bin` finds from the panoramas alone how far off everything stands (every two metres of road, every direction). The paint asks both panoramas for the same place of the world, so trees, rail and palms run along it instead of fading from one panorama to the next, smeared by what the car drives in a frame. `car-near.bin` (4.6 MB) belongs beside `car3.bin` in `STREAM/playback-car`; after new panoramas (`envs.py`) make it anew.
- **Marks of one new pack**: `python3 tags.py pack NUMBER OUT K` makes `tags-K` from the pack's branches; the app takes K up to 4.

## The street (25 December, second half)

- **Clouds' shadows** (`cl_take`): only from 80 to 260 m from the camera on. No cloud that throws them can be seen from the road. `-road-clouds`: everywhere, as before.
- **The road's sheet** (`Road.swift`, `rd_frag`) is shown up to 50 m (26 before; `-road-sheet-near`), with the air's light fitted to 310 pictures. Beyond its edge every change of picture shows on the road as one step.
- **A place whose car stood beside its lane** is left out of the line the sheet is laid along (`road.py`: 6072). `road.py RING OUT WORK 52,53` lays single slices; `road_patch.py FOLDER PATCH` puts them into a folder that has the sheet.
- **Asphalt** (`Asphalt.swift`, `as_*`, `asphalt.py` -> `playback-car/asphalt.bin`, 5.9 MB): two maps in road metres multiplied over the finished scenery. The shutter is in the texture's own long filter: the pixel's print on the road is drawn out by the way the car goes.
  `-no-asphalt`, `-asphalt X`. Without the file the road is as before.

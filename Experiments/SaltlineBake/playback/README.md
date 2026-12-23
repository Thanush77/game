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

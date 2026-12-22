# SALTLINE opening frame: designed first, then applied to the whole kilometre

22 December 2026, from 08:34 IST. Andrew's direction: set the 1 km aside, make the opening view alone fully photoreal
(one frame, the car parked at the start), and only then carry what it needed to the rest of the road.

- The 1 km level stays on the phone untouched (stream 0122f5d, level `saltline0122f5d`).
- The opening scene is its own level: the first 400 m only (bake run 11c, AREA `5400 5800`), published as its own stream,
  so it never replaces the kilometre.
- On the phone: `-crawl 0` parks the car at the start; full screen resolution (2868 x 1320, no MetalFX).
- Target: Andrew's frame `77db66bd-image.png` (sunset over the sea on the left, palms, jungle and rock on the right,
  wet road, chevron signs, galvanised rails, glossy black car with droplets, spray, red streaks in the wet road).

## Measured against the target (region means, 0-1; drive-shot-0 of the 08:22 build)

| region | target mean / saturation | ours | gap and cause | fix |
|---|---|---|---|---|
| road | 0.26 / 0.40, warm | 0.62 / 0.25 | wet road mirrored the open sky everywhere, even where trees stand | mirror partly hidden where palms and trees stand; warm sky; lower strength |
| sea | 0.35 / 0.40 | 0.50 / 0.38 | too much sky in the water | darker body, less reflection, white water on breaking crests |
| right verge | 0.17 / 0.59 | 0.17 / 0.66 | flat lime card trees, firs on a tropical coast | AO painted into plant cards, no firs, jungle plants, rock faces, deeper green |
| car | 0.18 / 0.31 | 0.24 / 0.37 | bead highlights everywhere (starry) | beads only on upward faces, dimmer |
| sky | 0.31 / 0.52 | 0.35 / 0.71 | close | sun at 5 degrees, above the far hills |

Other gaps: grass cards on the asphalt shoulder (now kept behind the rail); stones strewn on the asphalt (removed; a few
small ones on the shoulder only); far hills flat brown (layered haze added); rails glowing white (darker zinc, thin sun line);
spray as white sheets (fine grey mist); heavy motion blur (lighter); low resolution (now full screen resolution).

## Measured cost choices (phone, 22 Dec 08:22 build, run 8 level)

| frame | fps | GPU busy | ms |
|---|---|---|---|
| MetalFX 717x330 to 1434x660, split frame | 117.9 | 79.6% | 6.75 |
| same, no split frame | 120.0 | 66.2% | 5.52 |
| direct 2294 x 1056 | 120.0 | 65.4% | 5.45 |
| direct 2868 x 1320 (full screen) | 119.0 | 74.1% | 6.23 |
| MetalFX 1720x792 to 2868x1320 | 119.0 | 95.6% | 7.97 |

Full-screen direct is the default now (graphics first); the split frame is off (it measured slower).

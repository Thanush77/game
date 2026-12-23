# SALTLINE: what makes the place alive (23 December 2026, 14:30 IST)

Andrew: "the location should feel live, not only the car". This is the engine's side of it, in
`Experiments/JSNOWCells/Sources/Alive.swift` with a few hook lines in `App.swift`, `Surface.swift` and `Telegram.swift`.
**None of it has been seen or heard on a phone.** It compiles on the Mac lane; the sound was mixed and measured offline
(`Experiments/SaltlineBake/alive/alive_mix.py`), the surf drawn offline (`surf_view.py`).

## What was there, what was missing

| | Before | Now |
|---|---|---|
| Sound of the car | Engine, tyres, wind round the car, squeal, one faint surf | Kept as it was (`DriveSound`) |
| Sound of the place | Nothing else | Breakers that swell, topple and hiss, louder near the shore and on its side; wind and palm patter with the gusts; two forest birds, a gull, insects; the rail thrown back at you, chopped by its posts; poles passing; other cars with pitch rising and falling; stones on the shoulder |
| Wind | Every leaf slid 1 cm to and fro, roots included, always the same | One wind with travelling gusts; grass and shrubs on cards bend from the root; leaves flutter and bob |
| Sea | Swells far out, no shore at all | Waves come in 13 m apart, steepen, break, run up the sand and drain; turquoise shallows |
| Sky and ground | Fixed light | Soft cloud shadows cross land, sea and car (at most half the sun) |
| Road | Clean | 54 leaves that lie, lift in gusts and swirl behind the car; thin sheets of blown sand |
| Birds | Gulls circling, crows that fly up (`DriveBirds`) | Kept |
| Other cars | Three oncoming cars (`DriveTraffic`) | Kept, now heard. **The lane's `EXTRA_ARGS` holds `-no-traffic`: take it out to see them** |

## Switches (launch arguments, no rebuild)

`-no-alive` all of it; `-no-alive-sound`, `-no-alive-wind`, `-no-alive-clouds`, `-no-alive-surf`, `-no-alive-leaves`.
The self-driving test is silent unless `-loud`, as before. With `-playback` the surf is not drawn (it is in the stored view).

## Cost (estimates, not measured)

| Part | GPU ms at 2868 x 1320 | Why |
|---|---|---|
| Wind | about 0.1 | six sines a plant corner (three before) |
| Cloud shadows | 0.05 to 0.1 | five sines a pixel of the level |
| Surf | 0.05 to 0.2 | 22,000 corners, blended over a few per cent of the screen, seven noise reads |
| Leaves and sand | under 0.05 | 60 small quads |
| Sound | 0 | processor: 24 kHz stereo, about 1% of a core optimised; more in the quick (unoptimised) build |

The shore is found with two rays a frame against the level's ground, so for the first seconds the surf fills in from near to far.

## Measured offline (sound)

40 s and more of driving: no clipped sample, no bad value; levels in `alive_mix.py`'s output. Standing by the sea the left
(sea) side is about 4 dB louder.

## Still missing

Flags and cloth stand still (they are baked with the huts). The shadows of the palms do not move with them. No people, dogs
or boats that move. The far sea in the backdrop picture does not move.

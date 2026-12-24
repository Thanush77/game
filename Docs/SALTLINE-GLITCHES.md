# SALTLINE: what is wrong in the moving picture, and what became of it

Found on 24 December 2026 in the phone's own films (run 20261224-111454: 24 s in four films, every frame, flags `-film`, `-film-at`), in its black box
(`drive-log.csv`) and in a simulation of the phone's drawing on the computer. Metres are metres along the kilometre (index.json, `s`); sides are metres from
the lane's middle. "Fixed in the code" means just that: not seen on the phone yet. "Seen" says where the proof comes from.

| # | What one sees | Where | Cause | State |
|---|---|---|---|---|
| 1 | A black corner that jumps every 3 m | anywhere, camera more than 0.5 m beside the lane's middle; films 2 and 3; up to 17.7% of the frame 3.3 m to the right (simulated) | neither of the two pictures in use saw that ground | fixed in the code: the two pictures before them fill it, the camera is held where the pictures reach (`-pb-no-fill`: as before). Simulated: 0.03 to 0.09% left at four places |
| 2 | A stop of 0.14 s at the lap line | 996.7 m, film 3, frame 467 | the shader of the dissolve was made there, the first time it was needed | fixed in the code: every shader is made while the game loads |
| 3 | Stops of 0.14 to 0.22 s in self-driven runs | black box: 4.9, 7.5, 19.3, 43.0, 48.0, 54.0 and 60.0 s | made by the test itself: at 4.9 s the film recorder's shader, at the other six (they fall on its times 4, 8, 12, 17, 23 and 29 s after each start) the self-drive's own screenshots, packed in the GPU's completion handler. A player never had these | fixed in the code |
| 3b | A stop of 0.04 s as the camera begins to turn, one of 0.08 s as it comes back | film 0, frames 22 (9 degrees round) and 345 | the first: most likely the shaders of the car's round, first needed at 8 degrees; the second: not known | shaders fixed in the code; `drive-status.json`, `hitches` now writes down every late frame and what was done before it |
| 4 | Two cars, two number plates for 0.3 s at the lap line | film 3, frames 467 to 505 | the last picture before the line lies over the first after it, and the car stands 0.27 degrees elsewhere on it | fixed in the code: car laid over car (`-no-dissolve-fit`: as before) |
| 5 | The roof smeared, the side mirrors without arms | from about 700 m, worst 960 to 996 m; film 3 | the cloud's car is level where the road climbs; ours stands on the slope (since 7e3c572), so it is seen from up to 3 degrees higher than its picture was taken | fixed in the code: there it takes the pictures of a level place that faced the same way (`-playback-hill-car`: as before). Seen on the computer with the phone's shader. What is mirrored in the paint there belongs to another stretch |
| 6 | White lines stay white inside the car's shadow | 640 m, film 2 | the sheen had pushed the paint to full white, which cannot be turned back into light | fixed in the code |
| 7 | The car stays bright under the palms | left lane, 5.75% of it is shaded; right lane 1.0% | its picture was taken in the sun | fixed in the code (shade.sls; `-playback-no-car-shade`) |
| 8 | Rear tyres over the road on the hill | from 600 m | the car was drawn level | fixed (7e3c572), on the phone since 11:22 |
| 9 | White square specks at the shore behind the left rail; brown and grey patches in the trees; thin wires in dashes (film 3, frame 640); dark slivers along poles | all along | the pictures' cut edges: a pixel is there or not | with agent cost: pack 2, soft edges |
| 10 | A blurred, made-up patch behind the left rail | film 3, frame 420 | ground no picture saw | with agent cost: pack 2; to be looked at again |
| 11 | A shrub in mid-air over the right-hand lane, its foot half a metre above the asphalt; one drives through it | 456 to 460 m, seen from about 100 m away | in the cloud's own scene: one plant of a scan of several, laid out over the road. (The scene has had a rule against it since f473fcd, but only the last 80 m were made again) | taken out of the source pictures from 354 to 456 m, with its shadow (branch saltline-km-51484730261-90, tools in `Experiments/SaltlineBake/glitch`); agent cost found the fill too wide in places, narrows it (-91) and cuts jobs 20 to 28 again: in the game with that pack. The pictures round the car (ring) may still show it: not looked at |
| 12 | From the left lane, half of the beach hut disappears at once; palm fronds at the left edge too | 750 m and, smaller, all along (simulated, 3 m to the left) | what stands past the rim of the view behind was drawn only where nothing else was, and there the far sea was | fixed in the code: nearer things past that rim go over it. Patches that jump at a change of pictures, simulated: median 2651 to 1591 of 236,610 pixels, worst 15,206 to 4493 (3 m left); 2758 to 934 and 11,613 to 4549 (1.7 m right) |
| 13 | Torn green sheets across the whole frame for a few frames | 213, 275 and 416 m, camera 0.6 to 1.8 m to the right (simulated) | branches over the road, taken from 3 m off, drawn right before the lens | fixed in the code: they end 2.8 m before it (`-pb-near-leaves`: as before) |
| 14 | A palm trunk half missing beside a pole | 636 m, 3 m to the left (simulated) | the pole hid the trunk from the picture in use; what was cut for behind the pole shows the sea there | open: belongs to the cutting of the pictures (layers.py, what lies behind); small, from the left lane only |

Branches that reach over the rail at 60, 214, 275, 367, 417, 440, 556 and 824 m hang from plants behind it and stay; see 13.

Looked for and not found: a jump in brightness of the road where the pictures change (simulated along the lane: 0.02 of 255 on average, 0.13 at most);
a jump in the mix itself (film 1).
Not looked at yet: the camera swung round the car while driving fast, the whole kilometre with pack 2.

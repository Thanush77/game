# SALTLINE bake: parts and owners

`bake.py` sets up Blender and helpers, then runs every `parts/pNN_*.py` in name order in one namespace, then renders
the chase-camera frame (and, outside hero mode, bakes the lightmap). One part = one element of the target picture.

| Part | Element (Master Visual Atlas workstreams) |
|---|---|
| p10_ground.py | terrain and ground materials (06) |
| p15_ocean.py | ocean (05) |
| p20_road.py | road, asphalt, markings, wet road and puddles, guardrails, streetlights, roadside (11-17) |
| p30_scatter.py | scanned vegetation and rocks, other trees and forests, small vegetation (08, 09) |
| p35_palms.py | palm trees (07) |
| p40_car.py | the SALTLINE GT3: body, aero, wheels, paint, glass, lights, details (18-24) |
| p50_sky.py | sky, clouds, sun (01-03) |
| p55_far.py | mountains, distant town, atmosphere (04, 10, 29) |
| p60_grade.py | colour science and post-processing (32, 33) |

A render of the 5.4-5.6 km stretch (1920x1080, chase camera) runs on GitHub Actions whenever a file named
`Experiments/SaltlineBake/TEST*` changes on the `saltline-bake` branch; it lands in
`Experiments/SaltlineBake/results/run<N>-<commit>/preview.jpg` with `bake-log-tail.txt` and `timing.json`.

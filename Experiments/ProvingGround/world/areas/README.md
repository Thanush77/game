# Bake inputs used for the surface-light tests (9 December 2026)

The bakes ran in Claude's cloud workspace (2 CPU cores, Python 3.13, mitsuba 3.9.1, drjit 1.5.0, pyoidn 2.5.1,
xatlas 0.0.11, scipy 1.18.1, numpy 2.5.3, Pillow 13). Those files are not on this Mac. Everything needed to repeat the
bakes is here.

## sponza/

The open Khronos glTF sample (github.com/KhronosGroup/glTF-Sample-Assets, Models/Sponza/glTF; CRYENGINE Limited
License, private test use). AREA folder = `Sponza.gltf` copied or linked as `area.gltf`, with `Sponza.bin`, every
texture of that folder, and `area.json` + `route.json` from here. `out-area.json` goes into the OUT folder as
`area.json` before `tiles` (16 m tiles, 8 cm texels).

```
python3 scene_bake.py import AREA OUT
cp out-area.json OUT/area.json
python3 surface_bake.py tiles OUT && python3 surface_bake.py light OUT && python3 surface_bake.py check OUT
python3 surface_bake.py stream OUT sponza-surface && python3 surface_bake.py phone-check OUT sponza-surface
```

## city/

Synthetic scale test: `python3 make_city.py AREA` writes area.gltf, area.bin, route.json and area.json
(25 cm texels, 48 m tiles), then the same commands with GAME = city-test.

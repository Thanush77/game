# Recorded-game graphics preview

**Second attempt:** the creator rejected this initial treatment as too subtle.
[The new neural appearance preview](JSNOW-NEURAL-APPEARANCE.md) includes a
visibly different GTA recording, a tiny learned spatial filter, actual CPU
measurements and a checked Core ML export. Both attempts retain the original
video as input; neither creates interactive gameplay or establishes phone
120-FPS/power/thermal performance. The first attempt below remains history.

1 December 2026. The creator requests Code Painter evaluation and a game-video
preview before attempting a live iPhone graphics upgrade. This experiment is
separate from GTA compatibility/startup; it changes no HALLOW Play path.

## Watch the result

Files are under `Reports/local/jsnow-graphics-preview-20261201/xonotic-v1/`:

- `comparison.mp4`: original and processed footage side by side, with labels.
- `enhanced.mp4`: processed footage at the original 1024×600 resolution.
- `original.mp4`: equally encoded source excerpt for comparison.
- `comparison-00120.jpg`: the middle frame of the comparison.
- `receipt.json`, `code-painter-receipt.json`, `*-probe.json`: processing,
  timing, browser feature status, output hashes and decoded frame counts.
- `colour-lut33.png`, `lut-validation.json`: baked colour table and its
  sampled approximation check.

All three videos contain **240 frames, 8 seconds at the source's 30 FPS**.
The excerpt starts at 27 seconds in the original recording. No interpolated,
repeated-to-120-FPS or generated frames are introduced. The previews are silent;
the retained source contains its original audio. These are recordings, not a
live game or an iPhone demonstration.

The change is modest: adjusted tone/colour and bounded spatial sharpening.
It does not create photorealistic materials, new lighting, hidden geometry or
detail absent from the source. It does not achieve the requested DLSS-level
realism upgrade. A visual comparison alone cannot establish better image quality.

## What actually ran

`gh repo clone JasBlack/code-painter ThirdParty/code-painter -- --depth 1`
completed at commit `a4aeead2bd5562b41ee176a0a76b1e9cf0397604` (4.48.5).
The [upstream README](https://github.com/JasBlack/code-painter/blob/main/README.md)
describes a brush-based painting studio. Its video input, stroke-search worker,
WebGL relief and signal effects are not a super-resolution/reconstruction model.
Its all-rights-reserved notice is retained; no upstream code is bundled in HALLOW.

For private evaluation, the harness reads the exact `gradeBuild`/`gradeApply`
section from the unchanged checkout into an isolated Chromium page. It processes
each decoded source frame with those actual functions. It does not claim to
benchmark the full painter. Glow, haze, brush rendering, face detection, relief,
neural generation and temporal effects are disabled. Original CPU code adds a
3×3 luma detail correction capped at four 8-bit levels per channel, reducing
sharpening of flat-area noise. This can still accentuate compression artifacts.

OpenCV OpenCL is disabled. Chromium is launched with `--disable-gpu`,
`--disable-gpu-compositing` and `--disable-webgl`. The saved browser reports
software rasterization/compositing and disabled video encode/decode acceleration.
Video encoding uses CPU `libx265`, in a sequential lane with two encoder threads.
This establishes the chosen software-processing path, **not zero measured GPU
watts, zero added CPU work, or an iPhone power result**. Normal video playback
can use the viewer's decoder and display hardware.

## Measurements and cheaper representation

On this Intel Mac, over 240 frames:

| Stage | Median | 95th percentile | Scope |
|---|---:|---:|---|
| Actual upstream grade | 24.050 ms | 39.355 ms | Grade plus forced CPU readback; decode/export excluded |
| CPU clarity | 19.318 ms | 29.466 ms | Processing only; decode/encode excluded |

These timings come from separate stages and are not end-to-end latency. The
current prototype does not meet an 8.33 ms / 120 FPS budget on this Mac.
No extrapolation to iPhone speed, usage percentage, battery or heat is valid.

The grade is also evaluated on a 33×33×33 RGB lattice and exported as a
36,468-byte PNG. CPU trilinear sampling on 12,288 source pixels across three
frames differs from the actual upstream grade by at most one 8-bit RGB level
(mean 0.1843 levels). This is a sampled check, not a whole-colour-domain proof.
The lattice uses rounded 8-bit nodes: `round(i * 255 / 32)`. The flattened PNG
layout is `x = blueIndex * 33 + redIndex`, `y = greenIndex`.

That table captures **colour grading only**, not spatial detail or relighting.
A future independent native implementation could test a CPU lookup or fuse it
into an existing final display shader. Fusing avoids an additional full-screen
pass; the lookup still costs work. Neither approach has been implemented or
measured on the phone, and neither is a DLSS substitute.

The practical next gate for this graphics lane is an original native colour
lookup evaluated against unchanged output and measured on the actual iPhone.
Only retain it if picture quality and total frame cost justify it. Reconstruction
of absent scene detail and stable 120 FPS remain separate research requirements.
For context, NVIDIA describes its [DLSS 5 model](https://research.nvidia.com/labs/adlr/DLSS5/)
as using rendered frames, motion vectors, temporal state and GPU inference;
this colour filter has none of that model's capabilities.

## Reproduce

Dependencies here are Python with NumPy/OpenCV/Pillow, the existing local FFmpeg,
system Chrome and `playwright-core`. The small Node dependency is local to the
report directory; no app dependencies were changed.

```sh
npm install --prefix Reports/local/jsnow-graphics-preview-20261201/browser --no-audit --no-fund playwright-core
python3 -B Experiments/JSNOWGraphicsPreview/make_preview.py extract \
  --input Reports/local/jsnow-graphics-preview-20261201/xonotic-source.webm \
  --output Reports/local/jsnow-graphics-preview-20261201/xonotic-NEXT \
  --start 27 --seconds 8
node Experiments/JSNOWGraphicsPreview/grade_with_code_painter.cjs \
  ThirdParty/code-painter Reports/local/jsnow-graphics-preview-20261201/xonotic-NEXT \
  Reports/local/jsnow-graphics-preview-20261201/browser/node_modules/playwright-core
python3 -B Experiments/JSNOWGraphicsPreview/make_preview.py render \
  --output Reports/local/jsnow-graphics-preview-20261201/xonotic-NEXT
python3 -B Experiments/JSNOWGraphicsPreview/make_preview.py validate-lut \
  --output Reports/local/jsnow-graphics-preview-20261201/xonotic-NEXT
```

The source is [Xonotic 0.8.2 gameplay](https://commons.wikimedia.org/wiki/File:Xonotic_0-8-2_gameplay.webm),
recorded by Drummyfish, with Xonotic developers credited. Its uploader specifies
GPL-3.0-or-later for the footage; adapted previews retain that licence and source
attribution. The original WebM and processing source are retained. No game,
Telegram account, save, signing profile or phone installation was modified.

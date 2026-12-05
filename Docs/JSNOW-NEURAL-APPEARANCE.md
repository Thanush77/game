# Neural appearance preview from recorded GTA footage

1 December 2026. The creator rejected the first preview because its colour and
sharpness changes were too subtle. This second experiment produces a visibly
different appearance with a pretrained image-to-image model, then tests two
small approximations. It is recorded-video processing, separate from GTA startup
and HALLOW gameplay. The PDF's phone quality, frame-rate and thermal targets
remain the acceptance goals; this preview does not qualify them.

## Watch and understand the result

[Three-way video](../Reports/local/jsnow-graphics-preview-20261201/gta-visible-upgrade-v2/three-way.mp4)
shows original footage, the full neural reference, and our tiny spatial student.
[Two-way video](../Reports/local/jsnow-graphics-preview-20261201/gta-visible-upgrade-v2/comparison.mp4)
shows original versus full neural output at a larger display size.

The real gameplay recording supplies every camera movement, action and scene.
The full model predicts an entire replacement RGB image from each original
frame. It changes apparent sky, colour, lighting and materials, sometimes
blurring or changing fine details. It does not construct a world from scratch,
read game assets, simulate physics or create interactive gameplay. These
predictions are not verified game truth. A visible difference alone is not
proof of improved quality.

The tiny student retains the source's fine detail and adds a learned coarse
spatial correction. It is an adaptive enhancement filter. The separate colour
lookup approximation only changes colour. Neither small version reproduces
all the full model's appearance changes.

All four exported videos have 180 decoded frames at the source's
29.97002997 FPS, lasting about 6.006 seconds. Processing resolution is 640×360;
comparison panels are scaled for viewing. There is no interpolation to 120 FPS.
The previews are silent. `gta-visible-upgrade-v2/videos.json` records encoding
commands, hashes, sizes and decoded frame counts.

## What ran

Code Painter remains unchanged at
`a4aeead2bd5562b41ee176a0a76b1e9cf0397604`. Its first evaluation is retained in
[the earlier report](JSNOW-GRAPHICS-PREVIEW.md). This second preview uses
[REGEN](https://github.com/stefanos50/REGEN), not Code Painter's brush renderer.
The reviewed generator and author-supplied GTA-to-Cityscapes weights run
locally on the Intel Mac's CPU. No remote inference or paid service is used.

REGEN is pinned at `de240056522d066235b48b541e7d49f28c80f1ed`.
Its 182,443,267-parameter generator is loaded strictly with tensor-only loading
onto CPU. Frames are converted to RGB, normalized, reflect-padded to 640×384,
inferred and cropped back to 640×360. All 180 output frames were actually
inferred. They are not borrowed from the authors' enhanced footage.

The original footage is frames 120–299 of the public
[Enhancing Photorealism Enhancement research video](https://www.youtube.com/watch?v=P1IcaBn3ej0)
by Stephan R. Richter, Hassan Abu AlHaija and Vladlen Koltun. Only its early
original-GTA segment is input. Source and attribution are retained for this local
evaluation. REGEN credits, source and licence notices remain in its checkout;
no upstream implementation is bundled into HALLOW. The full weights hash is
`46258537fb99b04c9bc891691361f38c59f3fdff79ee9f495e69402aa58c6a69`.

Our original student has 2,227 parameters: a 3×3 input convolution, four
depthwise/pointwise blocks, and a 1×1 output convolution. It predicts a bounded
160×90 RGB residual, upsampled and added to the original image. FP32 parameters
occupy 8,908 raw bytes; the saved PyTorch file is 15,970 bytes. It uses no depth,
motion vectors, recurrent history or game-state input.

Both small approximations fit 30 frames sampled every third frame from the
first 90 frames. The last 90 frames are held out. This is a chronological split
of one short clip, not independent scenes or games. The student trains for
1,200 Adam steps with a fixed seed. The colour approximation is a regularized
17³ RGB table, evaluated by original native C trilinear interpolation.

## Measured cost and limitations

Mac CPU measurements from the retained receipts:

| Path | Median | 95th percentile | Timing scope |
|---|---:|---:|---|
| Full REGEN | 5,308.723 ms | Recorded per frame | Neural inference only |
| Tiny spatial student, Python | 15.311 ms | 27.133 ms | Resize, tensor conversion, inference, residual upscale and blend |
| Native colour lookup | 5.523 ms | 6.672 ms | Lookup effect on 640×360 pixels |
| Core ML student | 5.060 ms | 6.390 ms | Model prediction only |

All exclude video decode, export and display. Core ML timing also excludes
preprocessing, residual upscale/blend and copies. These are different scopes;
the Core ML figure is not a measured complete 120-FPS effect. The Python student
exceeds the entire 8.33 ms frame budget on this Mac. These results establish no
iPhone speed, GPU/Neural Engine usage, power percentage or thermal outcome.

Mean held-out RGB absolute error relative to the neural reference, in 8-bit
levels, is 20.531 for the original, 11.031 for the spatial student and 10.442 for
the colour-only lookup. The student does not beat the simpler lookup on this
metric. Agreement with the reference is not photographic fidelity or a temporal
quality measurement. The full model can invent incorrect details; no universal
quality or temporal-stability claim is established.

The lookup has 58,956 raw float bytes (59,084-byte NumPy file). Its identity
mapping returns exact original bytes. An independent Python interpolation
reference matches the native output on the checked samples. These checks verify
the lookup implementation, not a graphics-quality benefit.

The actual trained student exports to
`coreml-student-v1/AppearanceStudent.mlpackage` as an FP16-internal ML Program
with float32 input/output, minimum iOS 17. Actual Mac CPU-only predictions on
three source frames differ from PyTorch by at most 0.002904 in normalized
residual units, below the 0.005 check tolerance. The package is not installed
in HALLOW. Core ML loading must explicitly select `.cpuAndNeuralEngine` or
`.cpuOnly` if GPU use is excluded; the default `.all` allows GPU. Exporting the
package does not persist that runtime policy. Apple documents
[prediction compute-unit selection](https://apple.github.io/coremltools/docs-guides/source/model-prediction.html).

No iPhone, live game, Telegram account, game file, save or app installation was
changed. No extra GPU work was selected for this Mac processing pipeline;
zero GPU watts and low phone heat were not measured. This is not a DLSS-equivalent
implementation. A phone prototype would first need full native effect timing,
independent footage and temporal/fidelity checks before a live rendering test.

## Evidence and reproduction

Everything below is under `Reports/local/jsnow-graphics-preview-20261201/`:

- `gta-neural-video-v1/receipt.json`: source/model hashes, per-frame inference,
  actual original and neural frame hashes.
- `spatial-student-v1/receipt.json`: split, training history, held-out errors and
  whole-effect Python timings; model and generated frames are alongside it.
- `neural-colour-lut-v1/receipt.json`: table checks, held-out errors and CPU cost.
- `coreml-student-v1/receipt.json`: actual numerical comparison and CPU prediction
  timing; the exported package is alongside it.
- `gta-visible-upgrade-v2/videos.json`: all four completed MP4 exports and checks.

The retained local Python 3.11 environment uses Torch 2.2.2, NumPy 1.26.4,
OpenCV 4.11 and coremltools 9.0. CPU threads are bounded. Use fresh outputs:

```sh
trial_root=Reports/local/jsnow-graphics-preview-20261201
"$trial_root/neural-env/bin/python" -B Experiments/JSNOWGraphicsPreview/neural_trial.py \
  --weights "$trial_root/regen-gta-cityscapes.pth" \
  --video "$trial_root/epe-research-source.mp4" --start-frame 120 --frames 180 \
  --output "$trial_root/gta-neural-video-NEXT"
"$trial_root/neural-env/bin/python" -B Experiments/JSNOWGraphicsPreview/train_spatial_student.py \
  --frames "$trial_root/gta-neural-video-NEXT" \
  --output "$trial_root/spatial-student-NEXT"
"$trial_root/neural-env/bin/python" -B Experiments/JSNOWGraphicsPreview/export_student_coreml.py \
  --student "$trial_root/spatial-student-NEXT" --frames "$trial_root/gta-neural-video-NEXT" \
  --output "$trial_root/coreml-student-NEXT"
"$trial_root/neural-env/bin/python" -B Experiments/JSNOWGraphicsPreview/encode_neural_preview.py \
  --frames "$trial_root/gta-neural-video-NEXT" --student "$trial_root/spatial-student-NEXT" \
  --output "$trial_root/gta-visible-upgrade-NEXT"
```

Model training, inference and encoding must remain sequential on this Mac.
The full neural clip is an offline reference, not a real-time phone solution.

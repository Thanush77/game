# Mac-baked DirectX shaders verified on Mac and iPhone GPUs

9 November 2026 (IST). Read all ten pages of
`Experiments/JSNOW Engine — Invention Plan.pdf` at intake, then revisited pages
3,6,9 before this checkpoint. The PDF SHA-256 remains
`0598dd66f781f1b92eedcb5be2dc94d857c2420173752d5bd69559d53658946e`.
The selected path is one-time Mac preparation, private Telegram storage, and
subsequent execution inside HALLOW on the physical iPhone. No live rendering
host or paid resource is added.

In simple terms, the Mac now translates two supported DirectX drawing recipes
into instructions the iPhone's graphics chip can use. The iPhone loaded those
prepared files and drew the expected red and green pixels. It did not perform
the DirectX-to-Metal translation itself. This verifies one preparation step;
it does not yet supply a complete game's code, physics, graphics or saves.

## Implemented path

1. The existing production upload inspection/acknowledgement code emits
   content-bound work for the original shader files. The expanded Swift probe
   exports two unchanged Wine-derived DXBC fixture shaders, alongside existing
   PNG, DDS, empty and unsupported inputs. Its Telegram transport is a local
   TDLib fixture; this milestone does not operate the real account.
2. `jsnow/Bakery/auto_baker.py --shader-tool ...` validates the existing owner,
   index, original content, task and acknowledged-part bindings, then invokes
   `shader_baker.py` for the supported DirectX container format.
3. `ShaderBake.cpp` runs on the Mac, using the pinned existing DXMT AIR
   converter and LLVM15.0.7. It emits actual iOS18/Metal3.1 libraries and
   reflection describing their entry point and constant-buffer binding.
   A separately built Mac target supports the dependency smoke check.
4. Candidate cache keys include content/recipe and compiler-binary hashes.
   Reuse validates output hashes, reflection and the actual iOS library header,
   including platform, sections and byte count. Valid reuse needs no original
   shader download. Corruption preserves the damaged cache and rebuilds from
   verified originals. Unsupported or failed conversion retains diagnostics;
   temporary raw shader snapshots are removed.
5. The isolated existing HALLOW Test lane loads the baked libraries directly.
   `ShaderPixelProof.mm` uses public Metal argument-buffer APIs to bind the
   reflected constant buffer and reads actual GPU render-target pixels.
   The app contains neither the DXBC converter nor LLVM. Normal Metal library
   loading and render-pipeline creation still happen on the device; this is
   not evidence that every driver compilation step has disappeared.

The initial supported profile is deliberately narrow: shader-model4/5 minor0
vertex and pixel shaders, MOV/RET and the implemented input/output/constant
declarations, no texture/sampler arguments, no vertex constant buffer, at most
one pixel constant buffer, and one RGBA8Unorm render target. Shader input is
bounded to4MiB and conversion to30seconds. Other opcodes, resource layouts,
stages and DXIL remain explicit recipe requirements. The qualified fixture
pair does not establish correctness for every shader in even this profile.
Every candidate still has `runtimeBindingQualified=false`,
`wholeGamePrepared=false`, and `canPlay=false`.

## Actual hardware evidence

Evidence directory: `Reports/local/jsnow-bakery-20261109/`.

| Receipt | Observed result |
|---|---|
| `automatic-upload-shader-v1/receipt.json` | 64 existing Swift upload/catalog controls under ASan; six acknowledged input work items include the two original DXBC shaders |
| `shader-worker-v2/receipt.json` | 29 actual shader-worker controls: conversion, stage/platform/hash binding, reuse, corrupt-cache recovery, owner/source/index rejection, malformed/unsupported inputs and watched intake |
| `png-regression-shader-v2/receipt.json` | 21 PNG preparation controls still pass with the shader-enabled worker |
| `dds-regression-shader-v2/receipt.json` | 105 DDS controls still pass, including existing native ASan/UBSan decoder cases and actual ASTC conversions |
| `shader-ios-v3/receipt.json` | Signed ARM64 iOS proof app built using actual automatic-baker outputs; separate installation/run evidence below |
| `shader-phone-v1/receipt.json` | Real Apple A19 Pro GPU loads both Mac-baked iOS libraries and produces the expected two render-target pixel checks |
| `shader-mac-context-v2/receipt.json` | Real Intel UHD Graphics617 produces the same expected checks using the Mac-target libraries; input, executable and report hashes retained |

The fixture renders a triangle to a64x64 RGBA8Unorm target, first red and then
green. Center readbacks are respectively `0xff0000ff` and `0xff00ff00`;
the corner remains black, `0xff000000`. Both GPUs returned those values.
These are two semantic checks, not a frame-rate benchmark or a complete frame
comparison against a Windows reference renderer.

The iPhone report binds a fresh run ID, signed build ID and the exact libraries:

| Output | Bytes | SHA-256 |
|---|---:|---|
| iOS vertex | 3044 | `933a2eed4f06e303feaf89066113275fae710f3fb7a2a9f9dbf5c5f159fa6cbb` |
| iOS pixel | 3047 | `da7aa6c2be261dac4998447c231e5e8cce7ab187fd37410b1ae9f4282813231a` |

The device operation replaced only the existing `local.HaloCubeNode` HALLOW
Test lane. The main HALLOW installation, Telegram login, game uploads and
saves were not replaced. The proof app's application bundle is about248KiB;
that is not a whole-game storage measurement. It does use the physical phone
GPU for rendering, as the selected PDF architecture specifies.

The first bare Mac command-line pixel check reported no Metal device. A normal
public AppKit/LaunchServices context made this session's Intel GPU available;
the actual pixel check then passed. The failed diagnostic remains in
`shader-smoke-v1/gpu-pixels.json`. An initial iOS proof preflight rejected a
relative artifact path; resolving it correctly fixed the builder. Neither
failure was converted into a successful-looking receipt. The first v2 signed
phone build was not installed; the final v3 uses a normal C bridging header.

`shader-bake-evidence-v1.json` binds current sources, frozen project copies,
dependency provenance, actual output hashes and final receipts. Earlier
receipts remain historical when their source hashes differ. The shader
converter itself was not run under ASan in this milestone; the stated ASan
results belong to the Swift uploader and existing DDS decoder controls.

## Dependencies and reproducibility

The pinned DXMT revision remains
`ca8a2516d819e7e1f366981825ad1f0d26f80fdd` with the existing reviewed
`ThirdParty/patches/dxmt-ios-local-d3d11.patch`. Its source/header/license
hashes and actual generated Metal-helper AIR inputs are recorded by the
build. No new game executable or protected asset was changed.

The Intel Mac lacked the corresponding host LLVM libraries. The private
installer extracts only headers,34 required static archives and retained
license/metadata from the checksum-pinned conda-forge LLVM15.0.7 package.
It does not install conda, run package scripts, or rebuild all LLVM:

- Package: `llvmdev-15.0.7-h7001e86_1.conda`.
- SHA-256: `c409a29980a89955b9b4c14c473e372f16c280bee3678e7612baed493fbfe886`.
- Primary package metadata: <https://api.anaconda.org/release/conda-forge/llvmdev/15.0.7>.
- Local provenance: `ThirdParty/downloads/jsnow-llvm15-mac/provenance.json`.
- Licenses/notices remain with sources and extracted dependencies; see
  `ThirdParty/NOTICES.md`. The Wine-derived fixture's LGPL notice is retained.

Reproduce with fresh output directories, using the sole build/device lanes:

```sh
python3 Scripts/install_jsnow_llvm15_host.py \
  --output /new/private/jsnow-llvm15-mac
python3 Scripts/build_jsnow_mac_shader_baker.py \
  --llvm /new/private/jsnow-llvm15-mac \
  --output /new/private/jsnow-mac-shader-build
python3 Scripts/test_hallow_native_upload.py --bake-proof \
  --output Reports/local/jsnow-bakery-20261109/automatic-upload-NEXT
python3 Scripts/check_jsnow_shader_baker.py \
  --upload Reports/local/jsnow-bakery-20261109/automatic-upload-NEXT \
  --compiler-build /new/private/jsnow-mac-shader-build \
  --tool ThirdParty/downloads/astcenc-5.7.1/astcenc \
  --output Reports/local/jsnow-bakery-20261109/shader-worker-NEXT
```

The automatic worker additionally accepts `--shader-tool` pointing at
`shader-bake-ios`. Its ordinary input/index/owner/cache contract remains the
same as [the automatic intake](JSNOW-AUTO-BAKER.md). The existing signed proof
can be reproduced using `build_jsnow_baked_shader_probe_ios.py --intake ...
--output ...`, followed by `run_jsnow_baked_shader_probe.py --build ...
--output ...`, with a current local provisioning profile and the authorized
phone connected. Signing the proof is not a general mechanism for delivering
arbitrary newly uploaded native game code.

## Next gate

This passes a shader-preparation dependency on both hardware targets. It does
not pass the PDF's complete original-title first-scene Mac smoke check, Phase0,
native game-code delivery, live account dispatch or prepared-game publication.
Select and audit a complete legally usable3D title; connect its real code,
shader/resource bindings, controls, audio and saves to the prepared runtime.
Unsupported shader operations must be implemented and independently checked as
that title requires them. Preserve the original game's behavior and licensing.

No GTA/Wukong frame,120FPS gameplay, maximum-settings equivalence,10% device
load, battery target or five-hour thermal qualification is produced by these
two small GPU checks. Those remain separate measured acceptance milestones.

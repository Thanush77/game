# PC DDS textures in the automatic Mac baker

9 November2026. Reread all10pages of `Experiments/JSNOW Engine — Invention Plan.pdf`
at task intake, then revisited pages1,3,9,10 at the milestone. PDF SHA256:
`0598dd66f781f1b92eedcb5be2dc94d857c2420173752d5bd69559d53658946e`.
The path remains one-time Mac preparation, private Telegram storage and
execution inside HALLOW on the iPhone. The Mac is not a live rendering host.

This extends the PDF's texture-conversion component. It does not advance a
title past missing code/shader/first-scene gates or complete a phone phase.
No prepared game was uploaded, no account was accessed and no iPhone run occurred.

## Implemented behavior

The production upload inspection already recognizes DDS. A new DDS file
therefore receives the existing checksum-bound preparation request without
new per-game user steps. The worker consumes only acknowledged input descriptors.
The new `--dds-decoder` option enables a bounded native Mac decoder, followed
by ARM's actual ASTC encoder. The watched CLI handles newly arriving DDS work.

Supported input: one2D color texture, at most4096x4096, legacy DXT1/DXT3/DXT5 or
DX10 BC1/BC2/BC3/BC7 UNORM/sRGB. Every supplied mip is retained, including1x1
tail mips and dimensions that need padded blocks. No lower mips are fabricated.
Alpha values, premultiplied/straight/custom declarations and declared color
space remain recorded. Linear and sRGB outputs are candidates; actual game
material/view binding remains unqualified. There is no row flip or implicit
unpremultiplication. BC7 reserved-mode blocks follow documented all-zero RGBA
behavior; the initial stricter rejection was corrected before this checkpoint.

Uncompressed DDS, BC4/BC5, HDR BC6, typeless resources, cube/volume textures and
arrays remain explicit recipe requirements. Malformed headers, inconsistent
sizes, missing payloads and unexpected trailing bytes reject. The input bound
remains64MiB; decoded levels are handled sequentially. DDS decode/encode work
has a120second conversion deadline and uses one ASTC encoder thread.

Cache identity includes the task/source/pipeline identity and exact ASTC encoder
and BC decoder digests. Reuse verifies every mip's dimensions, hashes and ASTC
header. It works with the original source unavailable. Damage triggers a
rebuild from the checksum-verified source and preserves the damaged directory.
Original game files and stored account/save data are not changed.

BC decoding uses unmodified bcdec0.985 under its MIT license option, pinned to
`80859ed3b7afb1c527a2a99d70c61457bea72d0c`. Header/license/provenance live in
`ThirdParty/Compat/bcdec/`; the original bounded CLI adapter is
`jsnow/Bakery/BCDecode.c`. No decoder dependency is added to the iOS app.

## Evidence

Under `Reports/local/jsnow-bakery-20261109/`:

- `automatic-upload-dds-v1/receipt.json`:64actual Swift uploader/catalog
  controls under ASan. An owned DDS passes through production inspection and
  acknowledgement into the exported work descriptors. TDLib is a local fixture.
- `dds-worker-v3/receipt.json`:105controls, including exact independent BC1/
  BC2/BC3/BC7 RGBA expectations, alpha variants, clipped block dimensions,
  all eight BC7 modes under ASan/UBSan and optimized-build consistency,
  supported/unsupported resource parsing, actual ASTC conversions, every mip,
  source-free reuse, corrupt-tail rebuild, owner/part checks and the real
  watched CLI receiving DDS work despite an unrelated rejected job.
- `png-regression-dds-v1/receipt.json`:21existing PNG, reuse, rejection and
  watcher controls pass with the extended worker.
- The decoder build in `ThirdParty/build/jsnow-bc-decoder-v2/receipt.json`
  binds the actual optimized and ASan/UBSan binaries to current source/license
  digests. A build receipt alone is not a texture or gameplay qualification.

The owned8x8 DDS has four supplied mips. Both ASTC profiles decode to the expected
colors with zero mean absolute byte error on this deliberately simple fixture.
That is not a general quality result. ASTC4x4 uses more block bytes than BC1;
the conversion provides an iPhone-supported texture representation, not a claim
that every PC texture becomes smaller. No AAA speedup is inferred.

All worker results keep `wholeGamePrepared=false` and `canPlay=false`. Native
game code, shaders, archive/material binding, signed iOS delivery, authenticated
live Mac dispatch and prepared-package publication still need implementation
and qualification. Phase0,120FPS,10%chip use and five-hour thermals remain open.

## Reproduce

Use fresh output directories and the sole build lane:

```sh
python3 Scripts/build_jsnow_bc_decoder.py --output /new/private/decoder-directory
python3 Scripts/test_hallow_native_upload.py --bake-proof --output /new/upload-proof
python3 Scripts/check_jsnow_dds_baker.py --upload /new/upload-proof \
  --tool ThirdParty/downloads/astcenc-5.7.1/astcenc \
  --decoder-build /new/private/decoder-directory --output /new/dds-proof
```

Add `--dds-decoder /new/private/decoder-directory/bcdecode` to the documented
`auto_baker.py --watch` invocation. The inbox remains a local authenticated-
producer integration boundary; these checks do not establish live Telegram dispatch.

References checked: Microsoft's [DDS header](https://learn.microsoft.com/en-us/windows/win32/direct3ddds/dds-header),
[DX10 extension](https://learn.microsoft.com/en-us/windows/win32/direct3ddds/dds-header-dxt10),
[block compression](https://learn.microsoft.com/en-us/windows/win32/direct3d10/d3d10-graphics-programming-guide-resources-block-compression),
[BC7 modes](https://learn.microsoft.com/en-us/windows/win32/direct3d11/bc7-format-mode-reference),
and [bcdec source](https://github.com/iOrange/bcdec).

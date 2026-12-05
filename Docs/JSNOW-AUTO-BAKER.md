# Automatic bake intake and the first real Mac conversion

**Archive extension, 10 November:** [Original GTA archive intake](JSNOW-RPF-BAKER.md)
fixes the upload signature and adds bounded plain-RPF7 indexing/extraction.
Supported extracted inputs automatically reach the existing ASTC/Metal recipes;
the actual encrypted GTA directory and GTA resource decoding remain open.

**Shader extension,9November:** [Actual offline DXBC-to-Metal preparation](JSNOW-SHADER-BAKER.md)
adds a bounded initial vertex/pixel profile with `--shader-tool`, verified reuse
and explicit rejection. Both real Mac and iPhone GPUs render expected fixture
pixels from baked libraries. This does not qualify a complete game or Phase0.

**DDS extension,9November:** [DDS support and current receipts](JSNOW-DDS-BAKER.md)
cover actual BC1/BC2/BC3/BC7-to-ASTC conversion with source mip preservation.
The original PNG implementation/evidence below remains historical context.

9 November 2026 (IST). The creator requested automatic baking for each new
game while its original files upload, with reusable results in Telegram or
HALLOW. The selected architecture remains one-time Mac preparation followed by
execution inside HALLOW on the iPhone. The120FPS/max-quality/10%load/five-hour
thermal targets remain acceptance requirements, not measured results.

## What now happens in the actual uploader

The checksum pass creates a versioned HallowBakeRequest for every file, with
the pipeline/target, exact original content identity, requested operation and
cache key. It is embedded in the immutable HallowGameIntegrity index that
HALLOW publishes to Telegram before sending original payload parts. This uses
the existing private account/catalog path; no bot or external service is added.

Files receive requests for code preparation, Metal shader preparation, texture
preparation, archive inspection, audio preparation or format identification.
These are work requests. They do not assert that a compiler, format adapter or
playable title implementation exists. Empty inputs use the real empty checksum.

HallowGamePreparationStore.availableBakeWork exposes each input only after all
its parts are acknowledged. Its descriptor binds owner, upload, index digest,
original file/hash, part offsets/hashes and actual message references. Thus one
file can become available while other files continue uploading. The first
published index alone does not claim its future payloads are available.

Content keys are independent of upload nonce, Telegram messages, part size and
enumeration order. They include exact paths/content plus pipeline/target/format
facts. Owner scopes remain separate. Changed source content invalidates reuse.
Old immutable indexes derive their request from validated intake metadata;
confirmed originals are neither republished nor deleted. Hashless legacy
uploads are not promoted into verified sources.

## Real Mac worker

`jsnow/Bakery/auto_baker.py` consumes acknowledged work and the exact source
index. It verifies the index/content/task bindings and owner before converting.
It is a local command-line preparation tool, not a live game host.

The first implemented conversion is **PNG to ASTC4x4**. ARM's actual astcenc5.7.1
produces linear and sRGB candidates at thorough quality. Both are retained;
choosing the correct material/color-space use still requires the title adapter.
Preparing candidate textures does not establish visual equivalence to PC max
settings. Supported DDS color textures now have a real recipe; other DDS
layouts/formats, JPEG, archives, code and audio remain explicit recipe
requirements. A narrow DXBC shader profile now has an actual optional recipe;
other shader formats/features remain pending. Registering a task name does
not implement it.

Only a bounded, checksum-verified original snapshot enters the tool. Source
components reject symlinks; the present texture limit is64MiB compressed input
and4096x4096pixels. Conversion uses one encoder thread and a120second deadline.
ASTC headers, dimensions and encoded byte counts are checked before publication.

The cache keys include the recipe and actual encoder-binary digest. Reuse
rechecks both output hashes/contracts and does not need the original again.
Corruption rebuilds from the verified source and preserves the damaged cache
for diagnosis. No game/account/save data is erased. This is Mac working storage;
automatic publication of baked artifacts to Telegram is still unimplemented.

`--watch` processes newly arriving work files without restarting the worker.
A rejected job stays explicit and does not prevent unrelated valid work.
Every returned result currently has wholeGamePrepared=false and canPlay=false.

## Qualification and actual limits

Later 10 November: the archive worker also derives supported legacy YTD textures
and automatically prepares all their BC mip levels into both ASTC profiles.
Resource identities and intact original bytes remain bound to the outputs;
unsupported siblings stay explicit. Actual NG DLC decoding is separately
qualified with explicit educational research inputs, not silently enabled in
normal upload dispatch. The current original sample contains blank placeholder
textures. See [original GTA asset decoding](JSNOW-GTA-ASSET-DECODE.md).

Evidence: `Reports/local/jsnow-bakery-20261109/`.

- `automatic-upload-v2/receipt.json`:64actual uploader/catalog fixture controls
  under Swift ASan. Requests exist before first payload acknowledgement,
  ready inputs advance file-by-file, resumption retains exact parts/keys,
  foreign owners/forged targets reject and upload cannot manufacture Play.
- That same run exports the production Swift work/index descriptors for an
  original16x16PNG, an empty input and an unsupported binary fixture. The
  Telegram transport is a local TDLib fixture, not a live account.
- `texture-worker-v3/receipt.json`:21worker controls consume those descriptors,
  perform real ASTC conversion, decode both outputs with ARM's actual decoder,
  verify reuse without originals, rebuild corrupt output, reject wrong owners,
  incomplete inputs/changed source/symlinks and handle newly arriving watcher
  work despite an unrelated rejected job.
  Boolean values cannot impersonate numeric protocol versions or file indexes.
- Each candidate ASTC file is272bytes including its16byte header, compared
  with1024raw RGBA texel bytes. This is one owned fixture's storage result,
  not an AAA bandwidth, quality, CPU/GPU or frame-rate measurement.
- `automatic-ios-v1/receipt.json`:actual unified upload/library/account sources
  type-check for ARM64 iOS with the existing18.1SDK. It is not a signed app,
  installation, phone run or complete Phase0.

No GTA/Wukong, full baker, live phone-to-Mac dispatch, prepared-output Telegram
publication, runtime-qualified package,120FPS,10%or five-hour thermal milestone
has been completed. The existing preparation readiness still cannot enable
arbitrary games. Source checksums are integrity bindings, not publisher identity;
a live Mac connector must retain existing account/sender verification.

## Reproduce

Install the encoder privately from ARM's checksum-pinned release:

```sh
python3 Scripts/install_jsnow_astc_encoder.py --output /new/private/tool/path
```

The initial Python HTTPS trust-store attempt failed. It is preserved in
ThirdParty/downloads/astcenc-5.7.1.failed-tls-v1. The corrected installer uses
macOS curl's verified HTTPS path and the pinned release SHA256; certificate
verification is never disabled. ARM's license and provenance are retained.

Run the uploader/worker proof with fresh output directories:

```sh
python3 Scripts/test_hallow_native_upload.py --bake-proof \
  --output Reports/local/jsnow-bakery-20261109/automatic-upload-NEXT
python3 Scripts/check_jsnow_auto_baker.py \
  --upload Reports/local/jsnow-bakery-20261109/automatic-upload-NEXT \
  --tool ThirdParty/downloads/astcenc-5.7.1/astcenc \
  --output Reports/local/jsnow-bakery-20261109/texture-worker-NEXT
```

A local worker watches an authenticated producer's acknowledged input directory:

```sh
python3 jsnow/Bakery/auto_baker.py --watch \
  --inbox /private/acknowledged-work --index /private/original-index.json \
  --source /private/verified-originals --cache /private/bake-cache \
  --tool ThirdParty/downloads/astcenc-5.7.1/astcenc --owner YOUR_NUMERIC_ACCOUNT_ID
```

The inbox is a local integration boundary. HALLOW currently publishes requests
and maintains available-work descriptors; no live TDLib Mac connector has been
connected by this change. Do not represent a watched local proof as automatic
remote baking already deployed to users.

## Upstream research used

The user asked to inspect GitHub and Reddit when resolving issues. Used the
GitHub connector for upstream code/docs and Reddit for leads, then checked
primary sources. No repository posts or external messages were sent.

- [ARM astc-encoder5.7.1](https://github.com/ARM-software/astc-encoder/tree/5.7.1):
  actual licensed encoder used here. Official universal release SHA256 is pinned;
  its binary, source commit and license hashes are retained locally.
- [Apple's porting sample](https://github.com/apple/game-porting-toolkit/tree/main/samples/StartingAGamePortWithMetal):
  native rendering/input/resource patterns. Its completed example is2D; it was
  not counted as the PDF's required3Dgame or copied as a GTA implementation.
- [Developer's recompilation discussion](https://www.reddit.com/r/EmulationOniOS/comments/1wzsk63/need_for_speed_most_wanted_2005_static/)
  led to [the NFSMW source](https://github.com/bep1s69/nfsmw-ios). Its title-specific
  ARM64/Metal architecture is relevant reference material. It targets an owned
  Xbox360edition, not arbitrary Windows PC binaries; reported performance is
  not a HALLOW measurement. No game data or helper-app route was adopted.

Next: authenticated live input/result dispatch, a versioned full baked-package
contract with signed runtime binding, and actual game/code/shader/archive
recipes. Keep real title qualification separate from reusable asset preparation.

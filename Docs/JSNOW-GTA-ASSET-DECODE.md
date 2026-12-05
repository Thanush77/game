# Original GTA asset decoding and preparation

10 November 2026 (IST). This follows stages 1, 4 and 5 of the invention PDF:
prepare original assets once on the Mac, retain private Telegram storage and
ultimately run native JSNOW inside HALLOW. It supplies no game scene yet.

## Original static geometry and material inputs — later 10 November

The independent bounded `rpf_drawable.py` reader now consumes the three actual
legacy YDD165 dictionaries in the verified Telegram `x64a.rpf`. It retains
original vertex/index bytes, attributes, positions, shader indices and all four
LOD identities; it does not substitute a generated scene.

| Original resource | Meshes | Original vertex layouts |
|---|---:|---|
| models/farlods.ydd | 64 | PNCT,36-byte stride |
| models/plantsmgr.ydd | 96 | PNCCT,40-byte stride |
| models/skydome.ydd | 1 | Position/two texture coordinates,28-byte stride |

Across these inputs there are22,400vertices/25,413triangles and904,052bytes
of distinct retained buffers. The skydome itself has469vertices/928triangles.
All these resource buffers are in their actual system segment; assuming vertex
data must be in the graphics segment would incorrectly reject these originals.

`original-static-meshes-v3/receipt.json` binds161meshes and45checks, including an
independent owned triangle in both system/graphics segments, exact attribute
offsets, alias/fallback cases, index bounds, bad pointers/counts/strides, NaNs,
unsupported components, skinning and versions. v1's vertex-tail control stopped
earlier at inconsistent aliases. v2 corrects that control to use consistent
aliases and verifies the intended pointer-range rejection; it changes no actual
mesh result. Spare model slots, extra model lists and distinct vertex copies
remain explicit unsupported profiles rather than invented behavior. v3 also
rejects repeated valid pointer aliases that would amplify a small file beyond
the4,096-mesh output bound; its earlier exact source snapshots remain retained.

`rpf_material.py` then reads original ShaderGroup/ShaderFX/parameter records.
`original-static-materials-v2/receipt.json` verifies all161geometry-to-material
bindings and3,470original parameters, retaining exact vector/array bits, original
hashes, texture names, null texture references and raw unknown descriptor/state
fields. Its17checks cover an independent texture/vector/array fixture, malformed
sizes/pointers/hashes, nonfinite vectors and preservation of null without a fake
default. Repeated aliases remain bounded to16,384parameters/64MiB of vector
output per group, with a valid4,096-alias control and over-limit rejection.
It does not guess parameter names, resolve all referenced textures,
interpret render-state masks or invent dynamic game values.

Both readers were independently written against sealed primary CodeWalker
layout blobs (Drawable.cs, VertexType.cs, YddFile.cs, Texture.cs). Reference code
was neither executed nor incorporated. The paths use no NG material and leave
the original archive unchanged. Proofs are private under
`Reports/local/jsnow-bakery-20261110/`; buffers have not been published/bundled.

`original-material-bindings-v2` matches the actual material shader hashes to
the original OPEN-directory names:64distant-scenery meshes use default.fxc,
96plant meshes use grass.fxc and the skydome uses sky_system.fxc. The original
grass/sky SPS records independently name those families. For the64default
materials,128VS/PS-stage plans bind128known UV-vector spans to their checked
original shader offsets and retain padding. The37per-pair runtime requirements
(34unique buffer/name fields,2,368stage/material occurrences) remain explicit:
camera/world matrices, lighting/fog/shadow state and other live values. No
unbound buffer is silently zero-filled. Null diffuse references are retained
without inventing textures/sampler states. Eight independent/altered-binding
controls qualify this partial planner. v1 omitted the name-hash helper from
its source closure; v2 adds that provenance and retains exact v1 source copies,
without changing the recorded material values or spans.

This supplies real inputs for the PDF's first-original-scene gate. Original
shader/resource binding, scene/world state and draw calls still need connection
to the prepared game runtime. No GPU draw, game frame, completed initialization,
phone gameplay,120FPS,10%power or five-hour thermal result follows.

## Latest live base archives and useful original textures

The creator connected/unlocked the iPhone. `base-archives-live-v1` installed
the signed main HALLOW build with its existing account rights, resolved all
202 existing document identities, and recovered exactly these two archives
through the real authenticated Telegram account. There were no message sends,
new login, source edits or game execution. All 71,816,704 recovered bytes were
hashed again after USB copying and after offline preparation.

| Actual archive | Bytes | SHA-256 | Entries |
|---|---:|---|---:|
| common.rpf | 27,703,808 | 211bc36d03c0039c67e63b81d523b55345678cc09d48e24f8545311b10d89453 | 1,421 |
| x64a.rpf | 44,112,896 | 1738c8481fb46c31439ca112e937953de69bbd135c1a50baea04b1d1a5f3dd31 | 658 |

Both directories are OPEN. `x64a.rpf` has 64 YTD resources: 58 dictionaries
decode under the existing BC1/2/3 reader (15 are empty), exposing 402 textures.
This includes real rope, cable, water, glass and interface imagery, beyond the
earlier tiny DLC blanks. Five dictionaries need additional pixel-format recipes;
`parachute_decals.ytd` fails strict raw-DEFLATE with “invalid distance too far
back.” That failure is retained, not repaired/ignored or assumed to prove the
entire original archive corrupt. No malformed entry is marked prepared.

`base-assets-v1` inventories both archives and all these exact per-resource
outcomes. It extracts the original rope/steel_cable/rope_n/steel_cable_n and
waterclear images into lossless DDS inputs, then bakes their 26 mip levels into
52 linear/sRGB ASTC candidates (437,696 bytes). Source blocks, resource hashes,
texture names/indexes/hashes, tool binaries and every output are bound in its
receipt. BC decoding preserves the original input interpretation; ASTC encoding
is lossy and material/color-profile/visual equivalence remains unqualified.
It is not a rendered GTA scene or a complete texture bake.
`base-original-pixel-analysis-v1.json` separately re-decodes the five original
top levels and matches their recorded RGBA hashes: each contains hundreds of
distinct colors, rather than the earlier uniform white placeholder. Its initial
temporary-file reuse was correctly rejected by the decoder's exclusive-output
rule; using separate output paths fixes that diagnostic without engine or
original-file changes.

This base-asset path uses **no external NG research material**. It consumes the
actual recovery receipt instead of inventing a new upload job/account ID or
Telegram acknowledgement. Six live-input/hash/symlink/scope controls and all
output hashes are sealed in `base-asset-binding-v1.json`. Files are private;
nothing was published to Telegram and Play remains unavailable for GTA.

`common.rpf` has 321 FXC entries and eight DDS entries, but their binary
encryption flags remain explicit requirements in this normal no-NG path.
The directory inventory alone does not translate their shader programs.
The separate explicit educational shader path now structurally identifies
144 original programs and compiles six distinct programs to actual iOS Metal
candidates, including the four default/normal draw-stage programs. The Mac driver
accepts both tested paired-stage interfaces without issuing a draw.
See [exact scope and remaining renderer work](JSNOW-GTA-FXC.md).
This does not enable NG silently in the normal upload worker.

Reproduce only into a fresh local directory:

```sh
python3 Scripts/prepare_jsnow_gta_base_assets.py \
  --intake Reports/local/jsnow-bakery-20261110/base-archives-live-v1 \
  --output Reports/local/jsnow-bakery-20261110/base-assets-NEXT \
  --tool ThirdParty/downloads/astcenc-5.7.1/astcenc \
  --decoder ThirdParty/build/jsnow-bc-decoder-v2/bcdecode
```

## Actual content now readable

The unchanged `update/x64/dlcpacks/mpchristmas3_g9ec/dlc.rpf` has SHA-256
`120bcc4132d8ce9f5236899070d501dfd7561d5a2e8bf1d1f690d0d6c1887a53`.
The NG reader recovers its nine directory entries, two original XML files and
two embedded archives, using their actual basenames and lengths:

| Original archive | Directory entries | Decoded resources |
|---|---:|---|
| entity3hsw_mods.rpf | 95 | 48 YFT and 45 YTD |
| issi8hsw_mods.rpf | 11 | 9 YFT |

The 102 resource envelopes expand to exactly 1,204,224 bytes, matching their
system/graphics page flags. Each resource is independently content-hashed.
Their retail 16-byte prefixes are opaque, not literal RSC7 headers. The reader
skips that prefix and requires an exact bounded raw-DEFLATE stream. A rebuilt
standalone RSC7 envelope is explicitly a derived artifact, not a patched original.
It does not silently return raw bytes after failed decompression.

The 45 YTD dictionaries each contain one identical **4×4 BC1 texture named
blank**. Their original BC blocks decode to uniform opaque white. The baker
produces real ASTC linear and sRGB candidates from this one deduplicated texture,
retaining all 45 original resource/name/hash bindings. This is actual GTA data,
but it is a placeholder texture, not the game's world artwork. `setup2.xml`
identifies the DLC as `EXTRACONTENT_COMPAT_PACK`; no first-scene assets are
inferred from this small compatibility pack. YFT envelopes are readable; model,
material, skeleton and collision interpretation has not been implemented here.

## Implementation and connection to the existing baker

- `jsnow/Bakery/rpf_ng.py`: bounded NG decoding, explicit caller-supplied
  research material, exact public profile/individual fingerprint validation.
- `rpf_archive.py`: optional NG directory/binary decoding and strict resource
  envelope extraction. Plain-resource YTD inputs now enter the production
  archive worker. Original input descriptors, owner checks and hashes remain.
- `rpf_texture.py`: independent bounded legacy version-13 YTD reader; 2D BC1/2/3
  with canonical legacy stride, 4–4096 dimensions divisible by four, and checked
  mip chains. It retains original blocks in a derived DDS, without inventing
  material, alpha or color-space semantics. Other versions/formats stay stops.
- `auto_baker.py`: resource-derived texture identities bind the parent archive,
  entry/path, original decoded resource, texture index/name/hash and DDS hash.
  Supported DDS inputs automatically enter the existing two-profile ASTC recipe.
  The 32-candidate invocation bound, explicit remaining work, owner separation,
  corrupted-cache retention, source mutation checks and false Play flags remain.

The actual NG experiment calls the reader with explicit research material.
The normal upload worker does **not** silently load that external material.
Its NG-directory requirement remains explicit until an appropriate production
data/provenance path exists. A separate owned YTD archive fixture qualifies the
normal dispatcher, four mip levels, both ASTC profiles, identities, cache reuse,
recovery and an unsupported Gen9 sibling. This fixture is not live Telegram
dispatch or actual GTA material binding.

## How the NG data was established

Earlier aligned file and initialized-image fingerprint scans found no referenced
expanded keys/decode tables. The initialized scan additionally identified an
AES-key fingerprint whose original file location is then rechecked read-only.
The raw inventory receipt retains a reporting-clock comparison error;
`rpf-guest-inventory-analysis-v1.json` verifies the captured native result with
the actual run clock bounds, all 141 backend records and 34 representative states.
It changes neither raw evidence nor game execution. Absence in those windows
is not a general proof that another layout/version contains no such data.

The current local educational experiment supplies an **external encrypted
format-data reference** (`CodeWalker.Core/Resources/magic.dat`, SHA-256
`dc35981f822e892ced3aa81d31e7a96927d573ee28f67417592b5afeaf330832`).
The owned executable supplies its AES key and name lookup. The decoded reference
supplies NG format material, which is not derived from the AES key alone.
All 101 expanded-key, 272 table-slot and one lookup fingerprints must match the
sealed primary reference. Some table slots intentionally share fingerprints.

Plaintext keys/tables are never downloaded, logged, saved or bundled. They exist
in process memory and the independent oracle's anonymous stdin pipe only.
The encrypted reference **was downloaded**. CodeWalker's source readme states
educational use; commercial distribution of this external data is unqualified.
Do not put it in HALLOW, publish it to Telegram or imply blanket commercial
permission. Original per-file Neodymium MIT notices accompany adapted cipher
reference expressions; the external data's provenance is a separate issue.

## Evidence and verification

Evidence root: `Reports/local/jsnow-bakery-20261110/`.

- `ng-archive-v3/receipt.json`: 323 checks against the final reader sources,
  actual original XML/archive/resource
  identities, 374 public fingerprint slots, independent NIST AES vector,
  seeded-random vector, and separate sanitized C round/name/key-selection
  comparisons at O1/O3. Original game/executable hashes remain unchanged.
  Includes original placeholder-to-ASTC output and the owned production path.
- `rpf-archive-v5/receipt.json`: 65 retained archive/upload/ASTC/Metal controls,
  including default NG rejection, checksum/account checks, original empty
  x64w archive and invalid sibling handling. No external material is installed.
- `ng-reference-v1/receipt.json`, `rpf-reference-v1/receipt.json` and
  `resource-reference-v1/receipt.json`: exact downloaded source/data hashes,
  Git blob identities and scope. No downloaded source was executed.

Fresh verification must bind the final current sources; earlier receipts retain
their own frozen hashes and are not rewritten when source changes.
`ng-final-source-binding-v1.json` verifies that the engine/reader sources still
match ng-archive-v3 and the sole subsequent test-script change corrects a NIST
section citation comment (F.1.6). No test, vector, algorithm or command changes;
the checks were not needlessly repeated. `original-asset-evidence-v2.json` binds
these receipts and the new 24-control recovery proof / unsigned unified app.

```sh
python3 Scripts/check_jsnow_rpf_ng.py \
  --originals Reports/local/jsnow-gta-intake-20261109/local-source-v1/Source \
  --format-reference Reports/local/jsnow-bakery-20261110/rpf-reference-v1 \
  --ng-reference Reports/local/jsnow-bakery-20261110/ng-reference-v1 \
  --tool ThirdParty/downloads/astcenc-5.7.1/astcenc \
  --decoder ThirdParty/build/jsnow-bc-decoder-v2/bcdecode \
  --output Reports/local/jsnow-bakery-20261110/ng-archive-NEXT
```

## Next requirements for the actual scene

1. Use verified original base/update archives and their real scene/shader/texture
   contents. The small compatibility DLC and empty x64w root cannot substitute.
   Historical phone listings show Incoming paths; CloudPlay placeholders do not
   establish their content integrity or current availability.
2. Continue the actually reached Windows initialization requirements. The current
   original entry has passed the conversion/locked-add and reached its own
   module-path request; a changing address or
   larger instruction count is not a completed initialization.
3. Bind actual models, shaders, materials, animation, collision and world state
   through the native runtime and produce the original first scene on the Mac.
   The PDF requires that smoke gate before prepared publication.
4. Finish legitimate signed iOS delivery, package verification, controls, audio
   and save/restore. Then measure original-game FPS/frame provenance, quality,
   whole-app power and five-hour thermals on the physical phone.

No original executable, asset, licence check, memory permission or stale-code
guard is patched. No complete GTA preparation, frame, gameplay, new Telegram
publication, phone deployment, 120FPS, ~10% power or five-hour heat result follows.

The bounded live intake uses HALLOW's internal development mode,
`--jsnow-gta-asset-input`. The observed manifest declares `common.rpf` as
27,703,808 bytes and `x64a.rpf` as 44,112,896 bytes (71,816,704 total).
It uses the same existing account, authenticated original messages and shared
64 MiB/file, 128 MiB/selection recovery limits; computes new whole-file hashes;
and records archive inspection separately from executable requirements.
`Scripts/recover_jsnow_gta_bake_input.py --assets` collects those exact inputs
and verifies copied bytes against the live receipt. It cannot mark Play ready.
This mode does not change normal launch/upload flow, upload new material, delete
old files or recover the entire game. The new mode has now run on the connected
phone; its actual recovery is recorded at the top of this report.
The mode passes the 24-case shared recovery fixture under Swift ASan and ARM64
compilation. `base-archive-app-v1` compiles the actual unified HALLOW app;
`base-archive-signed-v1` signs it with the preserved existing account rights and
a matching official profile. That signed build is now installed, with the
existing Telegram account preserved.

The following is the repeat-intake command; no repeat is needed for the already
verified unchanged files above:

```sh
python3 Scripts/recover_jsnow_gta_bake_input.py --assets \
  --build Reports/local/jsnow-bakery-20261110/base-archive-signed-v1 \
  --compiled-build Reports/local/jsnow-bakery-20261110/base-archive-app-v1 \
  --manifest Reports/local/jsnow-gta-intake-20261109/manifest.private.json \
  --output Reports/local/jsnow-bakery-20261110/base-archives-live-NEXT
```

Primary format references:
[RPF layout](https://github.com/dexyfex/CodeWalker/blob/master/CodeWalker.Core/GameFiles/RpfFile.cs),
[cipher rounds and per-file notice](https://github.com/dexyfex/CodeWalker/blob/master/CodeWalker.Core/GameFiles/Utils/GTACrypto.cs),
[texture structures](https://github.com/dexyfex/CodeWalker/blob/master/CodeWalker.Core/GameFiles/Resources/Texture.cs),
[resource pointer spaces](https://github.com/dexyfex/CodeWalker/blob/master/CodeWalker.Core/GameFiles/Resources/ResourceData.cs),
[Microsoft DDS block layout](https://learn.microsoft.com/en-us/windows/win32/direct3ddds/dx-graphics-dds-pguide),
[external reference source terms](https://github.com/dexyfex/CodeWalker/blob/master/Readme_Src.txt).

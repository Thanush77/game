# Original GTA archive intake in the Mac bakery

**Later 10 November checkpoint:** actual NG directories, encrypted binary files
and 102 original resource envelopes are now readable in the explicit educational
research path. Supported legacy YTD resources also enter the normal archive
worker and ASTC recipes. Read [the current original asset report](JSNOW-GTA-ASSET-DECODE.md)
for implementation, real placeholder contents, independent checks and external
format-data provenance. The plain-only report below is historical; its old
"no archive decode keys downloaded" statement describes that earlier scan.
The later path explicitly downloads an encrypted format-data reference, while
retaining no plaintext material on disk. Normal NG upload dispatch stays gated.

## Earlier plain-only implementation

10 November 2026 (IST). This work follows the invention PDF's original asset
inventory and shader/texture preparation stages. Preparation runs on the Mac;
the selected final runtime remains JSNOW inside HALLOW on the iPhone, with
private Telegram package/save storage. It does not establish a GTA scene.

## What changed

The production upload inspector checked the text `RPF7`. The actual original
archive's first four bytes are `37 46 50 52`, or `7FPR`: the little-endian integer
`0x52504637`. New uploads now request archive inspection for those actual bytes.
The old textual label no longer qualifies. Existing published indexes, account
data and game files are not rewritten. Previously published opaque work may
still need explicit verified reinspection; this does not silently migrate it.

`jsnow/Bakery/rpf_archive.py` adds an original bounded reader for plain RPF7
directory tables. It validates names, directory ranges/topology, duplicate
paths and payload extents, and reads at most 64 KiB per source call. Stored
and raw-deflate unencrypted binary entries become exact, content-hashed bake
inputs. Resource entries retain their page/offset facts but require a real
GTA resource interpreter; encrypted data is not guessed.

The normal automatic baker now dispatches acknowledged `rage-rpf7` work to
this reader. It verifies the original whole-file SHA-256 using bounded memory,
keeps the open source descriptor and rechecks its identity before publication.
Original inputs are read-only. Cache reuse checks output hashes and retains a
damaged old cache when a verified rebuild succeeds.

Supported extracted PNG/DDS/DXBC inputs automatically enter the existing ASTC
and iOS Metal recipes. Derived keys bind the original archive/task, entry/path
and payload hash. They do not fabricate Telegram messages or acknowledgements.
An invalid child is reported separately so other supported inputs can prepare.
Extraction reuse and each child candidate's reuse are reported separately.

Current bounds: original archive 8 GiB; 65,536 entries; 1 MiB name table;
32 MiB output index; 64 MiB per decoded input and 128 MiB extracted total.
At most 32 supported child candidate jobs run in one invocation; remaining
jobs stay explicit requirements. Nested archives, encrypted directories/binary
payloads, GTA resource interpretation and candidate continuation remain open.
These bounds do not claim complete coverage of the creator's game.

## Actual original inputs and connected preparation

Evidence: `Reports/local/jsnow-bakery-20261110/`.

| Evidence | Direct result |
|---|---|
| `rpf-upload-v1/receipt.json` | Production Swift uploader/preparation sources pass 67 ASan controls, including correct original signature, wrong textual label, truncated signature and existing upload/resume/account/readiness behavior. Local TDLib fixture, not a new live account operation. |
| `rpf-archive-v4/receipt.json` | 65 controls bind current archive/texture/shader sources, exercise exact extraction, rejected layouts/data, source mutation, owner/input checks, reuse/recovery and both unchanged original samples. |
| `rpf-archive-v4/connected-results.json` | An owned archive containing the existing DDS and Wine-derived DXBC fixtures automatically produces real ASTC candidates and an iOS Metal library; an invalid DDS sibling rejects. These payloads are not GTA resources. |
| `rpf-png-regression-v2/receipt.json` | Existing direct PNG-to-ASTC and watcher behavior retained with the archive-enabled dispatcher. |

The original `x64w.rpf` is 512 bytes, SHA-256
`1fcd7fc07cb10f9ddf3da0ca35b5cee10f8e1605557a5dd5e5f7cc352d347ac6`.
Its table describes one empty root directory. The reader reports zero extracted
inputs; leftover bytes outside the declared table do not become invented files.

The original `update/x64/dlcpacks/mpchristmas3_g9ec/dlc.rpf` is 120,832 bytes,
SHA-256 `120bcc4132d8ce9f5236899070d501dfd7561d5a2e8bf1d1f690d0d6c1887a53`.
It declares nine entries, a 112-byte name table and NG directory encoding.
The worker verifies its original hash and reports `rpf7-directory-ng`, with no
decoded entry list or prepared artifact. Neither original archive changes.

## Next actual resource requirement

A separate read-only inventory, `rpf-material-v1/receipt.json`, compares the
unchanged original executable with the public format reference fingerprints.
It scans complete 272/1,024/256-byte windows at eight-byte-aligned file offsets.
It locates the reference's name-hash lookup table but none of its 101 expanded
key or 272 decode-table fingerprints. Every reported match is checked again
with an independent SHA1 implementation. The original SHA-256 is unchanged.
Only offsets/fingerprints are recorded; no game key/table bytes are saved.

This is not proof that the needed material cannot exist in another executable
version, an unaligned layout or the original program's initialized guest memory.
It does not establish a working NG decoder. The next step needs the correct
original format/version binding and independently checked directory decoding;
do not substitute unrelated keys or guessed names. Do not patch licensing,
DRM/anti-cheat logic, original archives or executable byte guards.

The format was checked against the primary
[CodeWalker RPF reader](https://github.com/dexyfex/CodeWalker/blob/master/CodeWalker.Core/GameFiles/RpfFile.cs),
Git blob `bed44c61f5cc160b4f6b3802b85f180c0a1efa99`.
The read-only inventory uses the public fingerprints from
[GTAKeys.cs](https://github.com/dexyfex/CodeWalker/blob/master/CodeWalker.Core/GameFiles/Utils/GTAKeys.cs),
blob `b8f8ad8623f59680e703d452a1e5def1930fe8b4`.
Reference copies, exact hashes and the original Neodymium MIT notice remain
in `rpf-reference-v1`; a notice also accompanies the exported fingerprint data.
No archive decode keys were downloaded.

## Reproduce

Use fresh output directories and the sole build lane:

```sh
python3 Scripts/test_hallow_native_upload.py --bake-proof \
  --output Reports/local/jsnow-bakery-20261110/rpf-upload-NEXT
python3 Scripts/check_jsnow_rpf_archive.py \
  --originals Reports/local/jsnow-gta-intake-20261109/local-source-v1/Source \
  --upload-proof Reports/local/jsnow-bakery-20261110/rpf-upload-NEXT \
  --tool ThirdParty/downloads/astcenc-5.7.1/astcenc \
  --dds-decoder ThirdParty/build/jsnow-bc-decoder-v2/bcdecode \
  --shader-tool ThirdParty/build/jsnow-mac-shader-v1/shader-bake-ios \
  --output Reports/local/jsnow-bakery-20261110/rpf-archive-NEXT
```

This is a newly implemented asset-preparation dependency. No actual GTA asset
payload, game frame, complete bake, new Telegram publication or iPhone run is
claimed. Maximum-quality/120FPS/~10% power/five-hour thermal qualification
remain unchanged. No USB step is needed for this completed offline work.

# Transfer and device scope — 2026-09-27

The user now requests **offline free roam: driving and exploring**, without
missions. Requested eventual devices: iPhone 15 Pro/Pro Max, 16 Pro/Pro Max,
17 Pro/Pro Max and 18 Pro/Pro Max. The available first test target remains
the user's iPhone 17 Pro Max. None of these models has passed a physical
gameplay test. Model-specific graphics profiles remain unmeasured.

## Storage and connection observations

The last Mac capacity check found approximately 104.35 GB free. No external
physical drive was mounted. USB inventory showed the OnePlus Android;
the subsequent MTP metadata request failed. Android must be unlocked with
USB File Transfer enabled before reads can resume. No iPhone 17 Pro Max
was visible in the USB inventory/device list. No game transfer or physical
app installation has begun. The user said they can free Mac storage.

The existing archive is 127.27 GB; its potentially partial index accounts
for 127.89 GB extracted. Copying it and then extracting it locally would
need at least 255.16 GB for those two copies alone. Proposed direct
extraction keeps the archive on Android and writes one extracted Mac copy,
with an initial 160 GB free-space gate and a 20 GB operating reserve.
Those values apply to the inspected archive, not an unverified alternative.

Indexed unpacked categories:

| Category | GB, decimal |
|---|---:|
| `update/x64/dlcpacks` | 67.65 |
| Root RPF archives | 39.44 |
| `x64/audio` | 17.89 |
| Other update files | 2.51 |
| Other files | 0.41 |

These categories do **not** identify dispensable content. Skipping story
progress and removing game assets are different operations. Do not omit
whole DLC/audio groups without establishing dependencies and testing the
result. No game files have been removed or patched. Offline free roam still
requires a functioning Windows CPU/API/graphics runtime.

The user also mentioned a 57 GB unofficial internet version and asked us
to search because they did not have its link. Search found unofficial size
claims, but no complete package was downloaded or verified. Its installed
size, contents and authenticity remain unestablished.
[Rockstar's current PC requirements](https://support.rockstargames.com/articles/lMQXeP2Z1mN3g9oZiBZFR/grand-theft-auto-v-pc-system-requirements)
list 125 GB for Legacy. That does not establish the size of a specific
older/modified archive, and compressed download size is not installed size.

The [local size analysis](../Reports/gta-size-analysis.json) computes
60.24 GB (56.10 GiB) outside the existing archive's DLC directory. This is
arithmetic only: omitting that entire directory has not been validated as
a working installation. Required packs may increase that size. Windows
and download pages may also label binary GiB values as GB, so compare byte
counts before concluding that a claimed 57 GB package is substantially
different. No file exclusions have been performed.

## Streaming extractor prototype: NOT READY

`Scripts/extract_android_game.cpp` implements a host-only MTP range reader
and libarchive RAR5 extraction into a new staging directory. It uses
descriptor-relative exclusive writes, path checks, size limits, SHA-256
output records and a free-space reserve. It does not execute payloads or
write to the Android. The planned iPhone transfer is a separate stage.

**Full Android extraction is explicitly disabled in both source and the
rebuilt executable.** A conformance test found that the linked decoder
accepted stored RAR5 entries with incorrect data CRCs. Output SHA-256
records alone cannot establish agreement with the source's expected data.
Independent entry checksum validation is required before removing this
gate. The original small-entry inspector already performs its own CRC
comparison; this new streaming prototype does not yet.

The synthetic conformance runner currently fails at `bad-crc`. This is an
expected record of unfinished implementation, not a passing suite. It uses
original data and never accesses USB. The full source transfer, compressed
game entries, long transfer interruptions and resume have not been tested.
Failed extraction staging is retained; automatic resume is not implemented.

Build the host prototype using the already installed libraries:

```sh
clang++ -std=c++17 -Wall -Wextra -Werror -O2 \
  -I/usr/local/opt/libarchive/include -I/usr/local/include \
  Scripts/extract_android_game.cpp \
  -L/usr/local/opt/libarchive/lib -L/usr/local/lib \
  -Wl,-rpath,/usr/local/opt/libarchive/lib -larchive -lmtp \
  -o Reports/local/extract-android-game
python3 Scripts/test_streaming_extraction.py
```

The prototype's local fixtures use the published
[RAR5 structure](https://www.rarlab.com/technote.htm). Mature libarchive
supplies decompression; no replacement decompressor was written.

## Runtime preparation already completed

The separate `RuntimeDeviceProbe` target and the main iPhone app both
passed unsigned device builds after the probe target was added. The probe
also passed a simulator build. Its C implementation returned 42, then 43
after a rewrite, on the Intel Mac. None of these results establishes iPhone
execution permission or GTA gameplay. See [DEVICE-PROBE.md](DEVICE-PROBE.md)
and [LOCAL-GTA-RESEARCH.md](LOCAL-GTA-RESEARCH.md).

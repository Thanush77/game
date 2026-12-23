# Supplied HALO release — verified continuation, 28 October 2026

Both attachments were received and reviewed. Streaming components have been
repaired and an isolated iOS app builds. **No GTA gameplay, sustained 120-FPS
phone presentation or thermal qualification has been demonstrated.**

Start with [HANDOVER.md](HANDOVER.md) for the current entry point. The supplied
brief is preserved in [HANDOVER.original.md](HANDOVER.original.md). Its “8 of 9
delivered”, zero GPU/CPU/heat/storage, 3–4 ms and universal AAA120 claims are not
acceptance evidence. Downloads originals remain unchanged.

## Changes completed

- Python and Swift recover one missing fragment per XOR group even when parity
  arrives before data. Two missing fragments in a group are never guessed.
  Short tails, duplicates, out-of-order delivery and UInt32 rollover are covered.
- Packet/frame geometry and conflicting metadata are validated before allocation.
  Incomplete assembly is capped at eight frames, each at most 4 MiB of encoded
  data plus bounded parity and object overhead. The preserved wire format has
  **1,200-byte video and 1,204-byte parity datagrams**, before UDP/IP headers.
- Swift receives parity, uses locked input snapshots and cancels network timers
  on stop. Compressed delivery retains one newest waiting frame; reference loss
  triggers throttled keyframe requests. Decoder work is capped at two submissions
  in flight and one newest decoded surface.
- VideoToolbox requires hardware decoding and verifies the hardware property.
  Software fallback is refused. Empty readiness callbacks were removed;
  output/display callbacks drain the bounded surface slot. Annex-B conversion,
  parameter sets, keyframe recovery, timestamps and decoder reset are handled.
- The iPhone ProMotion key is corrected and the display helper is connected.
  A 120-Hz request is not counted as a game frame. HUD counters distinguish
  decoded frames, surface submissions and unmeasured game/display FPS. Input
  echo RTT uses only the client's clock; invalid cross-host uptime subtraction
  was removed. Exit/background/power/thermal stops clean up the lab session.
- Default software encoding emits real recovery keyframes; VideoToolbox encoder
  options refuse software fallback. Hardware encoder listing remains a candidate
  list, not successful runtime qualification.
- The benchmark reports observed decode rate and labels its cached synthetic
  scene. It cannot certify game execution, remote latency or phone presentation.
- Added an isolated unsigned local.HaloReleaseLab app build, iOS 17 minimum,
  SDK 18.1. A blank default host prevents accidental connection. It does not
  replace installed HALLOW or bundle PC game assets.

## Exact results

Authoritative receipt: [verification/final-v2/receipt.json](verification/final-v2/receipt.json).
Completed 2026-10-28T08:04:12.847404+00:00. Status **PASS_COMPONENTS**;
gameplayQualified=false. Recorded source hashes still matched at completion.

| Check | Actual result | Raw evidence / scope |
|---|---|---|
| Supplied baseline Python suite | 14 passed before edits | [original-tests.log](verification/original-tests.log) |
| Current Python tests | 23 passed | [python-tests.log](verification/final-v2/python-tests.log), including malformed packets and actual forced-keyframe encoding |
| Current Swift tests | 16 passed | [swift-tests.log](verification/final-v2/swift-tests.log), actual protocol/reassembly/routing/mailbox code |
| Swift/Python corpus under AddressSanitizer | 62 cases / 5,466 packets passed | [corpus-receipt.json](verification/corpus-receipt.json); compiled assembler/generator and binary/corpus hashes revalidated in final receipt |
| Actual Mac hardware H.264 decode | 12/12 synthetic frames decoded, zero errors | [decoder-results.json](verification/final-v2/decoder-results.json); hardware property verified; six surface submissions to an unattached layer |
| Actual Mac hardware HEVC decode | 12/12 synthetic frames decoded, zero errors | Same receipt; 12 surface submissions; neither test measures physical presentation |
| iOS arm64 app | Unsigned build PASS, iOS 17 / SDK 18.1 | [ios-app/receipt.json](verification/final-v2/ios-app/receipt.json), [build.log](verification/final-v2/ios-app/build.log); not installed or phone-run |
| Local loss regression | 594/600 decoded (99%), 115 fragments repaired, zero decode errors, zero blocked sends | [codec-loss.json](verification/final-v2/codec-loss.json); software 720p60, seeded 1% packet loss, cached 90-frame scene |
| Same local observed rate | 59.968 decoded frames/s | 9.889-second decode window; this is not 120-FPS gameplay |
| Same-host encode/socket/decode time | p50 12.43 ms; p95 15.02 ms; max 106.63 ms | No real network or physical input/display measurement; not motion-to-photon |

The hardware-decode fixture is 320×192, not a performance benchmark. Its
unattached display layer exercises sample submission and backpressure;
24 decoded frames do not imply 24 displayed frames. ASan corpus reuse binds the
unchanged compiled assembler/generator sources, not unrelated historical test
file hashes. Earlier app-v1 and final-v1 failed while fixing SDK/API issues;
they remain diagnostic history, not acceptance receipts.

## What remains open

The supplied custom UDP path **does not inject inputs into an actual game,
transport audio or authenticate/encrypt a session**. Subsequent loader work
replaces its generic fetcher with the repository's manifest-aware shared
preparer.73service tests pass, including12new loader controls. The actual GTA
manifest passes an offline plan; all202 exact document bindings also pass a
live read-only account metadata check. No game payload was downloaded.
Legacy source hashes anchor at first download, not independent publisher proof.
See /Users/syedkhaja/game/Reports/local/hallow-saved-restore-20261028/RESULTS.md.
Screen capture is not a game runtime; configured
capture/encode FPS does not prove the game rendered that many frames.

The existing repository's managed CloudGaming/gameStream path already has
separate authenticated session/control, H.264/Opus media and input work. Retain
that product direction rather than replacing it with this incomplete custom
transport. The new parity code is a tested component of the supplied wire
format; GameStream has a different format and cannot simply accept it.

Current owner scope requires execution exclusively on Telegram and excludes
Serverless/external HALLOW compute substitution. No available Telegram PC-game
execution environment has been identified. The Intel MacBook Air/UHD 617
and confirmed no-added-hardware/no-paid-resources constraint do not supply a
GTA120 execution host. Do not invent an endpoint, spend money, restore 49 GB
onto a nearly full Mac or repeat unchanged Telegram Serverless checks. Existing
Telegram GTA assets and iPhone access were verified on 27 October; no re-upload
is needed. USB gives device access, not a remote game processor.

When an execution host becomes available: restore through the manifest-aware
worker, verify the authorized installation/runtime, capture real GTA gameplay,
connect audio and controller injection through authenticated sessions, then
measure distinct game/encode/decode/display frames, pacing, physical
motion-to-photon and phone resource/thermal behavior. Qualification belongs
to each title/settings/host/network/device combination.

## Preserved state and reproduction

Installed HALLOW local.PCGameRuntime, its account/game/save files, Telegram
originals and the existing local.HaloPlay target were untouched. No phone
installation or operation, account access, game download, Telegram message,
deployment, payment or hardware purchase occurred during this release review.
Only one build ran at a time, at most two jobs; no background worker was left.
Dependencies are isolated in .venv; binary-wheel provenance is recorded in
[dependencies.json](verification/dependencies.json).

From this directory, in the existing /Users/syedkhaja/game repository:

    .venv/bin/python Tools/verify_release.py --output verification/recheck-UNIQUE

Choose a new output name. The script checks the build lane, runs tests, reuses
unchanged ASan evidence, builds/executes the Mac decoder, builds the unsigned
iOS lab app and runs one loss regression sequentially. It never signs/installs.
The review archive omits virtualenvs, wheels and build binaries; source-only
reproduction notes and evidence inventory are in [HANDOVER.md](HANDOVER.md).

Corrected display configuration follows Apple's [ProMotion guidance](https://developer.apple.com/documentation/quartzcore/optimizing-iphone-and-ipad-apps-to-support-promotion-displays)
and [OnPhone key](https://developer.apple.com/documentation/bundleresources/information-property-list/cadisableminimumframedurationonphone).
Hardware-only decode uses Apple's [required hardware decoder specification](https://developer.apple.com/documentation/videotoolbox/kvtvideodecoderspecification_requirehardwareacceleratedvideodecoder).
Corrected iPhone 16 Pro/Pro Max dimensions follow [Pro specifications](https://support.apple.com/en-us/121031)
and [Pro Max specifications](https://support.apple.com/en-us/121032); panel matching does not prove zero compositor cost.

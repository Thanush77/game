# HALLOW GameStream transport component

## Native output ordering (28 October 2026)

The player now uses `HallowStreamFrameOrder.swift` to identify pending decodes,
choose newer capture timestamps and reject late/replayed outputs. Decode slots
retire once; decoder failure, format replacement and Stop invalidate old output,
including a sample being prepared for enqueue. The helper keeps two pending
metadata records and one ready identity and adds no pixel readback or game data.
Metrics expose stale/replaced/invalidated output separately; enqueues still do
not measure displayed or distinct original-game frames.

18 native ASan controls include 10,000 simulated access-unit completions with
zero ordering mismatches. Final C callback/codec regressions and iOS player link
pass; complete unsigned final app evidence is under
`Reports/local/hallow-frame-order-20261028/`. See its `RESULTS.md` for exact
qualification and limits. New player changes have not run on the phone; the
earlier actual physical catalog check is a separate storage result.

## Saved Messages catalog (28 October 2026)

The shared [catalog codec and client](SAVED-CATALOG.md) now publish complete
native-v1 upload inventories and recover saved icons independently of service
availability. The original uploader commits only after final part acknowledgements;
the isolated library reads bounded metadata and clears stale account results.
Catalog recovery does not grant execution or mark a game playable. Both Python
and Swift implementations reject conflicting inventories and unknown schemas.
Evidence: `Reports/local/hallow-catalog-20261028/RESULTS.md`.

Current product requirements remain Telegram-only game execution, no added
hardware/spend, and phone media/controls only. An authorized Telegram PC executor
has not been identified; component tests and unsigned builds do not qualify
GTA120, phone10% or thermal endurance. The dated integration history below does
not supersede `Docs/HALLOW-PRODUCT-FLOW.md`.

## Native library → Play integration (27 October 2026)

The isolated `game 2/jsnow/ios` HaloPlay target now supports
`create_project.py --tdlib --gamestream`. The normal streaming route uses the
existing Telegram login, discovers service credentials through the configured
project bot's nonce-bound reply and stores them in device-only Keychain entries
scoped to Telegram owner/bot IDs. No administrator bot token goes in the app.
Linking is a foreground app action; the engineering tests send no Telegram
messages. The streaming build excludes the bundled baked street pack.

`HallowCloudAPI.swift` supplies bounded HTTPS API requests. It validates linked
HTTPS endpoints, token syntax, optional certificate fingerprint and authenticated
owner IDs. Pinned API trust also evaluates hostname/expiry with the pinned
certificate as its explicit anchor. Redirects are refused. Both the API and
GameStream HTTP transports now explicitly install the per-task delegate for
async byte requests; without it the valid pinned local server was rejected
before the custom challenge callback. These paths are tested with actual local
Foundation HTTPS requests, not just an injected request implementation.

`HallowCloudPlaySession.swift` coordinates admission, allocation, preparation,
the allocated pairing name, exact app selection, 720p120 launch, heartbeats,
first decoded-frame event and ordered Exit cleanup. No worker or incomplete
service-side upload rejects before allocation. It waits for in-flight allocation
to resolve after Exit so it can close the returned session. A failed close or
an `ending` response keeps new Play blocked until a confirmed close/retry.
This does not recover a lost allocation response after a network failure;
server watchdogs remain necessary. The server's generic configuration/readiness
is not a measured per-game performance certification.

The isolated UI supplies `HaloCloudLibrary.swift` and `HaloCloudPlayView.swift`:
library icons/Play, allocation status, automatic gamepad pairing, native video,
Apple virtual touch controls, physical gamepad input, Menu and Exit. The actual
presentation screen supplies display capabilities. Account changes clear the
library and invalidate old responses. Thermal/background/player-stop signals
close the remote session; failed remote closure offers a retry. These UI and
controller paths compile but have not run on the iPhone.

The new authenticated `GET /v1/library` returns only the device token owner's
registered manifests, supported profile names, missing-part counts, readiness
and configured-host count. It does not import an old app's local manifest or
silently forward game documents. Existing uploaded files need their metadata
and authorized service-side forwarded references registered before this library
can show/play them. Original Saved Messages and the protected HALLOW app remain
untouched. New uploads/migration are not qualified in the isolated build.

`HallowCloudUpload.swift` now supplies the foreground handoff component and
`HaloCloudLibraryModel.connectUploadedGame(manifest:)` its source hook. It reads
the existing v1 upload JSON, preserves final TDLib IDs, verifies Saved Messages
owner/documents/captions/sizes/permissions, and forwards only missing parts to
the already linked bot. It requires service acknowledgement and can resume a
partial failure; game file download/upload and original deletion are absent.
`POST /v1/games/{game}/handoff` binds one source inventory atomically, refusing
conflicting or ambiguous legacy registrations. Source fingerprints cover exact
metadata/references, not full game byte contents. Metadata limits: 1 MiB and
2,048 files/parts. No complete uploader yet calls this hook in the isolated app,
which cannot read another installed app's private manifest. Tests use fixtures;
no actual Telegram forwarding or account migration has occurred.

```sh
.venv/bin/python Scripts/test_hallow_cloud_play.py --output Reports/local/cloud-play-fresh
.venv/bin/python Scripts/build_hallow_stream_app.py --output Reports/local/stream-app-fresh
PYTHONPATH=CloudGaming/server .venv/bin/python -m unittest tests.test_service tests.test_gta_job -v
```

Current receipts: `Reports/local/hallow-120-20261027/play-v8/receipt.json`
(coordinator/account/handoff fixtures and eleven real loopback HTTPS cases) and
`app-v4/receipt.json` (unsigned complete iOS app). `service-handoff-v1/receipt.json`
and `tests.log` record 22 passing service/worker tests, including inventory
binding, ambiguous legacy reference preservation and active/preparation guards.
The actual saved GTA JSON also passes the adapter read-only (199 files/202
parts); no document bytes or Telegram connection are used for that check.
Local HTTPS validates correct/wrong pins, hostname mismatch, untrusted/no-pin,
redirects, size limits, HTTP401, cancellation, and the GameStream HTTP pin path.
Mutual client-certificate TLS and live Sunshine/game interoperability still
need real-host qualification. No installed app, live account/service/game or
120-FPS/thermal result is implied by these checks.

The owner reconfirmed no added hardware or paid resources. No compatible game
host is available; these components do not establish an off-device AAA120 run.

The unsigned build includes existing Swift 5 diagnostics in legacy media/WebKit
code and iOS SDK delegate-completion isolation warnings. They do not prevent
the current build; Swift 6 migration is unqualified. No phone deployment or
release/App Store approval is part of this result.

## 120-FPS native receiver (27 October 2026)

Latest direction prioritizes 120-FPS AAA gameplay and low phone heat and
delegates architecture. The selected product path is Telegram storage plus
HALLOW-managed game hosts, with native media/control on the iPhone. No paid
resource is authorized and no game-capable host is currently allocated.

`HallowGameStreamControl.launch` now defaults to 120 FPS, with explicit
30/60/90/120 modes; launch and resume preserve the requested mode. These are
configuration requests, not measured frame throughput or host capability proof.

`HallowGameStreamSession.c` joins the pinned Moonlight core to the bounded H264
framer and Opus decoder. It carries launch input keys into transport setup,
requests network encryption, restricts formats to SDR H264/stereo audio and
serializes process-wide connection ownership. Start/Stop/Destroy run on one
non-callback lifecycle lane. Call Stop after failed Start; create a fresh
session object for each attempt. Interrupt may be requested from another thread.
The video callback must consume/copy compressed bytes synchronously; refusing
a frame requests an IDR and suppresses following dependent frames until recovery.
Input API sends complete standard-gamepad states; callers send a neutral state
on release. Stop/Destroy cannot be called synchronously from a callback.

`HallowGameStreamPlayer.swift` is an iOS 17+ reusable receiver/surface, linked
with the core through `HallowGameStreamBridge.h`. It requires and checks hardware
VideoToolbox decoding, uses IOSurface-backed NV12/system video presentation,
keeps at most two decode submissions in flight and one newest decoded surface,
and bounds scheduled audio. It does no game simulation, asset caching, software
pixel rendering or pixel readback. Decoded frames are display submissions, not
proof of photons or distinct game frames. H264 compressed bytes and small audio
buffers are copied; this is not a literal zero-copy/zero-CPU claim.

Create one player per allocated session. Call start on the main thread with the
actual presentation screen and authenticated `HallowGameStreamLaunch`; call
controller with touch/controller state and stop on Exit. The SwiftUI surface
also stops its player on teardown/replacement. App Info.plist must contain
`CADisableMinimumFrameDurationOnPhone = YES` for requests above 60 FPS (the
isolated HaloPlay plist already does). The player rejects a screen below the
requested maximum refresh, Low Power Mode or serious/critical thermal state;
backgrounding, serious/critical heat or entering Low Power Mode stops the stream.
No silent FPS fallback is reported as 120-FPS success. This policy does not
guarantee sustained refresh or safe five-hour thermal behavior.

Metrics expose cumulative whole-app CPU time normalized by elapsed seconds and
active logical cores sampled at start. The window ends at Stop. GPU utilization,
actual displayed FPS, game performance, surface temperature and battery savings
are **not** measured by this component. The earlier 10% and 100x RTX ambitions
remain unqualified.

```sh
python3 Scripts/test_hallow_stream_session.py --output Reports/local/stream-session-fresh
python3 Scripts/test_hallow_gamestream_control.py --output Reports/local/stream-control-fresh
```

The first command reuses/hash-checks the previously qualified local dependencies
under Reports/local/hallow-worker-20261024; build those with the earlier scripts
if absent. It tests callback/input/backpressure/Opus/failure contracts with
sanitizers, exercises two real-core loopback RTSP-503 failures and links the full
player for iOS arm64. The second tests PIN pairing and 120-FPS launch/resume with
an explicit in-process protocol fixture and links for both Apple targets. No
script installs an app, signs in, downloads games or runs a live stream/game.

The isolated library Play/allocation/coordinator now instantiates the receiver
and connects touch/controller state; see the newer integration above. It still
needs a real authenticated host and physical qualification.
The new receiver has not run on the iPhone. Live Sunshine interoperability,
interruptions/late callbacks, actual presentation pacing, latency, AAA title
compatibility and sustained energy/thermal behavior remain unqualified. Neither
the installed HALLOW identity nor the existing login/library path was changed.

Apple sources: [ProMotion display requests](https://developer.apple.com/documentation/quartzcore/optimizing-iphone-and-ipad-apps-to-support-promotion-displays),
[hardware decoder status](https://developer.apple.com/documentation/videotoolbox/kvtdecompressionpropertykey_usinghardwareacceleratedvideodecoder).
Host display modes must also be qualified; see [Sunshine configuration](https://docs.lizardbyte.dev/projects/sunshine/latest/md_docs_2configuration.html).

## Earlier transport work

The server advertises `sunshine-gamestream`; the installed Arena thin client
uses a different experimental TLS protocol. This component builds the actual
Moonlight transport core as a static library, with its required exact ENet and
nanors revisions. It does not turn Telegram storage into an execution service.

## Reproduce

Use macOS/Xcode, Python 3.9+, CMake and OpenSSL. Keep the build lane exclusive
and read `Docs/AGENT-COORDINATION.md` first. The script records the lane, enforces
two build jobs, refuses modified/wrong upstream revisions, hashes source inputs
before/after, and writes artifact receipts. Choose fresh output folders.

```sh
git clone --recurse-submodules https://github.com/moonlight-stream/moonlight-common-c.git ThirdParty/downloads/moonlight-common-c-421bd74
git -C ThirdParty/downloads/moonlight-common-c-421bd74 checkout 421bd74e0184a5cfd760efbf84433134c6f6e00b
git -C ThirdParty/downloads/moonlight-common-c-421bd74 submodule update --init --recursive
python3 Scripts/build_hallow_gamestream.py --platform macos --output Reports/local/gamestream-macos-v1
python3 Scripts/build_hallow_gamestream.py --platform ios --openssl-root ThirdParty/build/openssl-ios-install --output Reports/local/gamestream-ios-v1
```

CMake can be on PATH or at `.venv/bin/cmake`. The macOS build resolves
`pkg-config --libs libcrypto`. The iOS build requires an existing iOS arm64
OpenSSL installation, records its actual headers/libraries, and uses SDK
`iphoneos` with deployment target 17.0. This script does not build OpenSSL or
claim a clean-clone build of that pre-existing dependency.

Both targets link `transport_probe.c` against the core, bundled ENet and crypto,
so unresolved dependencies in the connection path cannot hide inside an unused
archive. The macOS executable actually attempts two connections to a loopback
fixture, receives RTSP 503, checks the failure stage/error, and cleans up before
retrying. This verifies a negative connection path, not a successful stream.
The iOS executable is linked and its Mach-O target inspected; it is not installed
or run on the phone. No server, game, credentials or funds are needed.

## Bounded H264 adapter

`HallowH264Adapter.c` consumes actual Moonlight `DECODE_UNIT`/`LENTRY` layouts
from the pinned header. Its synchronous converter copies a bounded fragmented
Annex B frame into caller-owned scratch and emits length-prefixed H264 for
VideoToolbox. It retains validated framing for SPS/PPS, requires an IDR after
initialization/failure and commits parameter updates only on a successful
frame. VideoToolbox still validates H264 payload syntax. Only SDR H264 is
qualified by this component; it rejects HDR and unsupported NAL types.

Input/output are bounded to 2 MiB and chains to 8,192 fragments. Cycles, length
mismatches, overlapping buffers and insufficient output capacity fail with an
empty result and `DR_NEED_IDR`. One owner serializes calls. Output parameter
pointers borrow adapter state until its next conversion/reset; callers must
copy or consume them within that lifetime. The converter performs no disk,
network, allocation, decoding or game rendering.

```sh
python3 Scripts/test_hallow_gamestream_media.py \
  --worker Reports/local/hallow-mission-20261023/arena-video-host-v6 \
  --worker-receipt Reports/hallow-mission-20261023/video-host-v6-build.json \
  --output Reports/local/gamestream-media-fresh
```

This opt-in control builds C tests with address/undefined-behavior sanitizers,
links an iOS arm64 C probe and builds a Swift VideoToolbox probe on Mac. It
verifies the worker binary's receipt, generates real hardware-encoded original
Arena frames, fragments their Annex B representation, compares converted bytes
exactly with the encoder's AVCC/SPS/PPS and requires hardware decoding of every
frame. It records frozen source/worker/artifact hashes. Fixture fragmentation
uses real encoded frames but is constructed locally; it is not a successful
Sunshine connection, iPhone media run, GTA test or throughput/latency benchmark.

## Remaining integration (historical list; receiver component added above)

- Authenticated session allocation and trusted Sunshine pairing/server identity.
- Server-info/app-list/launch/resume HTTP requests and session input keys.
- Connect the bounded H264 adapter to real transport callbacks and the phone's
  hardware decoder/presentation, including format changes and backpressure.
- Opus decode/playback, controls, connection interruption and lifecycle handling.
- Actual compatible game-worker allocation, Telegram gateway linking, full GTA
  integrity/preparation, genuine gameplay and the five-hour physical test.

Do not enable GTA Play based on library compilation or the rejection fixture.
The installed original-game client and user account/game/save data are untouched.

## Upstream notices

Moonlight-common-c includes GPL version 3 in `LICENSE.txt`; ENet and nanors carry
their own MIT notices. Preserve these exact upstream license files and required
source/attribution when distributing a linked product. OpenSSL is a separate
dependency whose notices must also be included. These builds are local research
artifacts and do not establish release, license or App Store approval.

Sources: [Moonlight core](https://github.com/moonlight-stream/moonlight-common-c),
[Moonlight iOS](https://github.com/moonlight-stream/moonlight-ios).

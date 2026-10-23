# HALLOW GameStream transport component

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

## Remaining integration

- Authenticated session allocation and trusted Sunshine pairing/server identity.
- Server-info/app-list/launch/resume HTTP requests and session input keys.
- Bounded H264 decode-unit conversion, hardware-only VideoToolbox decode and
  presentation; format changes, keyframe recovery and backpressure.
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

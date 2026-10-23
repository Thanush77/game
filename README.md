# HALLOW

HALLOW's consumer target is **open → connect Telegram once → upload → Play**.
The iPhone displays streamed video/audio and sends controls. Game simulation,
CPU translation and GPU rendering run on actual remote workers. Telegram is
the intended store for game, engine and save packages; storage alone does not
provide execution. No commercial game data is distributed by this repository.

The current milestone adds an original deterministic Arena, verified resumable
packages, live TDLib storage validation, recoverable compute workers, a real
Mac Metal/hardware-H264 producer and an iPhone TLS/hardware-decoding client.
The native Arena is a physical-device diagnostic control. Telegram-associated
Cocoon has been source-audited; its public inference API does not establish a
game-worker service. **GTA V gameplay and Telegram-hosted game computation
are unqualified.** Start with [current status](CURRENT_STATUS.md),
[test results](TEST_RESULTS.md), [architecture](ARCHITECTURE.md),
[verdict](FINAL_VERDICT.md) and [next actions](NEXT_ACTION.md).

The [worker preparation service](CloudGaming/server/README.md) now has 40 passing
tests for cache integrity, ZIP staging, save recovery and session handling. An
actual local control prepares/repairs the earlier Telegram-restored engine and
runs its hardware encoder. Live worker Telegram access, a compatible GTA stream
client and a qualified GPU host are still required; no remote GPU is available.

The older native Windows runtime, importer, PE mapper and Wine/jsnow/Metal
experiments remain for compatibility research and evidence. The instructions
below include historical workflows, not a promise of the final consumer flow.

Open **`PCGameRuntime.xcodeproj`** in Xcode and select the `PCGameRuntime`
scheme. Use an installed iOS Simulator first. The current code targets
iOS 17 or later and was built using the existing Xcode 16.1 / iOS 18.1 SDK.
The shared core also builds as a Swift package on macOS.

```sh
swift test --jobs 2
Scripts/setup_host_engine.sh       # pinned Unicorn in .venv; no global install
.venv/bin/python Scripts/run_x64_conformance.py
```

`Scripts/validate.sh` reproduces host tests, native graphics checks and
unsigned simulator/device builds. Build logs stay under `Reports/local`.
It never signs, installs or launches on a physical phone. A build for
`iphoneos` is only a cross-compilation check.

`Scripts/run_simulator.sh SIMULATOR_UDID` installs the built app into the
explicitly named simulator. List available IDs with
`xcrun simctl list devices available`. The first boot can be slow on this
8 GB Intel Mac. No XcodeGen, CocoaPods or paid services are needed.

## Import

Choose IMPORT GTA V and select the installation's root folder in Files.
The root must contain a supported GTA executable and the expected basic
archive/directory markers. Copy mode streams files into one local
container, excludes game storage from backups, and commits only after
validation. Cancellation/error removes the in-progress staging directory.
Source game files are left intact. The first version supports one
installation and refuses to overwrite an existing container.

Folder reference mode is available in Settings before importing. It
avoids a copy, but the selected folder must remain accessible. A folder
under On My iPhone is already local; a reference to external storage does
not copy its files onto the phone. Folder bookmarks remain private to the
app. Large files require enough local storage. A provider-managed folder
should be fully downloaded and stable before import.

The new acceptance workloads are original synthetic fixtures. Existing user
game, save and Telegram account data are preserved. Importing or inspecting
an executable never establishes that the game can run.

## Read the engineering evidence

- [Runtime alternatives and physical FEX execution after debugger detach](Docs/RUNTIME-ALTERNATIVES.md)
- [Non-JIT interpreter investigation and original console fixture](Docs/INTERPRETER-INVESTIGATION.md)
- [Physical iPhone native Metal report](Reports/iphone-native-metal.json)

- [Fresh simulator launch, tests and exact GTA loader failure](Docs/RUNTIME-AUDIT.md)
- [FEX iOS ARM64 libraries, compatibility repairs and strict link check](Docs/FEX-IOS-BUILD.md)
- [Wine ARM64EC loader repair, tests and isolated component build](Docs/WINE-ARM64EC-BUILD.md)
- [Updated Windows-on-iPhone research, build audit and device test method](Docs/LOCAL-GTA-RESEARCH.md)
- [Separate iPhone execution probe and its limits](Docs/DEVICE-PROBE.md)
- [Compiled iPhone debugger-prepared execution and rewrite: actual 42 then 43](Docs/DEBUGGER-JIT-PROBE.md)
- [Physical FEX x86-64 translation: arithmetic returned 42 and 43](Reports/probe-iphone-fex.json)
- [Offline free-roam scope, transfer preparation and integrity blocker](Docs/TRANSFER-AND-DEVICE-TARGETS.md)
- [Inspection of the downloaded GTA V Lite ZIP and included save](Docs/GTA-LITE-INSPECTION.md)
- [Status and remaining blockers](Docs/STATUS.md)
- [Development environment](Docs/ENVIRONMENT.md)
- [Architecture and source-backed candidate review](Docs/ARCHITECTURE.md)
- [Execution ladder and reproducible checks](Docs/TEST-LADDER.md)
- [Third-party dependency ledger](ThirdParty/DEPENDENCIES.md)
- [Host x86-64 execution result](Reports/x64-conformance.json)

The work is not ready for App Store submission or game compatibility
claims. No distribution license has been selected for this application;
third-party licenses remain attached to their dependencies. Physical
iPhone testing begins only after the user explicitly confirms the USB
connection and the intended target.

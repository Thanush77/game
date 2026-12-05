# iOS implementation and reproduction

The existing HALLOW app identity, keychain group and application container are
retained. No uninstall/reset or account/game/save migration was attempted.
`PCGameRuntimeApp.swift` adds two developer-only entry flags; normal launch
still presents the existing library.

| Flag | Behavior |
|---|---|
| `--halo-phase3-local-validation` | Known guest in bundled interpreter,16s scripted acceptance run |
| `--halo-phase3-telegram-validation` | Restore same original guest through existing TDLib session, then16s run |
| `--hallow-arena-stream-validation --halo-phase3-stream --halo-baseline-input` |40s scripted stream, ordinary30Hz packets, pixel witness enabled |
| `--hallow-arena-stream-validation --halo-phase3-stream` | Same trace with input coalescing |
| `--hallow-arena-stream --halo-phase3-stream` | Manual controls, coalescing and witness, bounded40s research session |

The local view provides touch movement, Pause/Resume and Exit. Its report uses
standard JSON-compatible numeric types and validates the complete object before
serialization. It records computation cadence, per-frame time, whole-process
CPU time, footprint and end thermal state. It does not measure GPU percentage,
physical screen FPS or battery energy. The first writer crashed on a boxed
optional numeric value; the guard identified `guestFrameMaxMs`, which is now
bound to a concrete Double. Only the subsequent valid report is acceptance proof.

Prepare the existing generated project without changing identity/signing:

```sh
python3 Phase3/Scripts/prepare_ios.py --build-id 20261024180101
xcodebuild -project PCGameRuntime-jsnow.xcodeproj -scheme PCGameRuntime -configuration Release -sdk iphoneos -destination generic/platform=iOS -derivedDataPath Reports/local/jsnow-20261021/hallow-native-build-v1/derived -jobs 2 COMPILER_INDEX_STORE_ENABLE=NO CODE_SIGNING_ALLOWED=YES DEBUG_INFORMATION_FORMAT=dwarf -allowProvisioningUpdates build
```

A private pre-change project backup is retained. The patch adds original Swift
sources and a privacy manifest, and stages a versioned Info.plist. The normal
project generator also includes these files. Preparation reuses existing file
references, so rerunning does not duplicate build entries. An existing valid
private Telegram application configuration and reviewed TDLib archive are
prerequisites; never commit them or export the phone's authorized session.

Install over the existing bundle with devicectl, never uninstall. Launch with
the intended developer flag. Copy only generated `Documents/HallowLab` receipts
from the application container. Assert the build/session matches before using
results. Restore normal library entry after tests. USB and Developer Mode here
are development facilities, not customer setup requirements.

Streaming still uses required hardware VideoToolbox decode, bounded buffers,
certificate-pinned TLS and actual audio playback. Phase3 reads only64 luma
samples per diagnostic frame. These validation costs are off in normal mode.
A clean modern-SDK distribution target and full content/service integration
remain separate release work. The research client has bounded sessions and
has not qualified five-hour customer play.

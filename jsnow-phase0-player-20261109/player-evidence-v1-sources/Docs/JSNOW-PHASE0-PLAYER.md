# Native HALLOW player for the prepared 3D title

9 November 2026 (IST). The complete LibreQuake preparation now has an original
iPhone player: Metal display, touch/controller input, buffered game audio,
pause/resume, local save/load, Exit to a library screen and bounded telemetry.
The actual iOS player compiles and links. **It has not been installed or run on
the iPhone:** official provisioning returned `No Accounts`, and the existing
HALLOW Test profile expired on 9 November at 06:25:06 UTC (11:55:06 IST).
The creator has been asked to sign in to the existing Xcode account.

This builds on [the offline native game preparation](JSNOW-PHASE0-NATIVE-GAME.md).
Read all ten invention PDF pages at intake. Its SHA-256 is unchanged:
`0598dd66f781f1b92eedcb5be2dc94d857c2420173752d5bd69559d53658946e`.
The direction remains Mac preparation once, Telegram storage, and subsequent
physical iPhone execution inside HALLOW. No live Mac/cloud game host is added.

## Implementation

| File | Actual work |
|---|---|
| `jsnow/Phase0/NativePlayer.swift` | Reusable native UIKit player: content verification, CAMetalDisplayLink scheduling, gamepad/touch controls, audio, saves, lifecycle and telemetry. |
| `NativePlayerApp.swift` | Entry point for the existing isolated `local.HaloCubeNode` HALLOW Test identity. Main HALLOW and its TDLib/account data are untouched. |
| `Display.metal` | RGB565 game-frame display on the GPU. Compiled offline to separate iOS/Mac Metal libraries; no runtime Metal source conversion. |
| `AudioRing.c` | Bounded stereo single-producer/single-consumer audio ring. The real-time callback uses no heap allocation, file I/O or mutex. Overflow/underflow are counted. |
| `PlayerBridge.h`, `PlayerBridge.c` | Read actual native-game counters, original audio timing, process CPU time and memory footprint; hash real source framebuffers. |
| `DisplayCheck.mm` | Mac preparation check using the physical GPU and a complete actual game capture. It is not shipped in the iOS player. |

The game's original CPU software rasterizer remains the 320×200 baseline.
The Metal display pass preserves its output; this is not a new GPU game renderer
or maximum-settings result. All 22,216 gameplay statements remain in the
previously prepared native code, with original program identity checks. Existing
TitleHost and native engine sources/archives were not changed or rebuilt.

Controls are left drag to move, right drag to look, FIRE/JUMP, and native
extended gamepad support. Pause and app backgrounding stop gameplay/audio;
backgrounding requests a local game save. Exit requests a save and shows the
library overlay. A later manual launch uses an existing local save when present.
These are implemented behaviors awaiting actual phone interaction checks.
Telegram save synchronization and reinstall/cross-phone restoration remain open.

## Improvements added beyond the PDF starter

- **Preserve timing explicitly.** Simulation uses the engine's actual 120-step
  setting, while presentation uses real drawable timestamps. They are logged
  separately. Delayed callbacks have a bounded catch-up loop; excessive debt
  and GPU backpressure remain visible instead of becoming a claimed frame rate.
- **Keep logging off the frame thread.** Append only new telemetry batches on a
  separate serial writer. Do not repeatedly serialize the growing whole-session
  history every second. Frame/GPU logs have a 14,400-row cap and expose truncation.
- **Count actual presentations.** Zero-time/skipped drawable callbacks are
  recorded but excluded from the live presentation counter and offline FPS.
  Source pixel hashes distinguish changed game output from repeated buffers.
- **Bound audio latency and memory.** A fixed 8,192-frame stereo ring joins
  native game audio to AVAudioSourceNode. The original engine supplies its actual
  sample rate. Pause releases the audio session to other apps. Initial silence,
  underruns and dropped samples are measurable, not hidden by a success label.
- **Verify real GPU output.** A complete source-game RGB565 frame is checked
  against the new display shader's actual GPU readback. The phone player contains
  an equivalent first-connected-level check, but it has not executed there.
- **Resume only signing after login.** The complete compiled bundle can be
  signed without rerunning the source engine, gameplay bake or UI compilation.
  An expired development profile is never presented as an installable result.

The runtime uses no frame generation in this phase. Game state, rendering,
display, audio and network work still require physical device resources. The
PDF's 10% chip-power and long-session targets remain acceptance goals.

## Verified evidence

Evidence root: `Reports/local/jsnow-phase0-player-20261109/`.

| Evidence | Result |
|---|---|
| `audio-checks-v1/receipt.json` | Actual ring under ASan/UBSan: full/overflow, silence/underflow, pause/resume, repeated wrap and a real producer/consumer thread sequence of 254,000 frames. This is not whole-app or TSan qualification. |
| `mac-display-v1/receipt.json` and `gpu.json` | Intel UHD 617 executes the same display shader on the original native game's `turned.rgb565`. All 64,000 pixels match the RGB565-to-BGRA reference, maximum channel difference **zero**. This is actual Mac GPU output, not iPhone output or FPS. |
| `ios-player-v4/receipt.json` | Final iOS 18.0 ARM64 player, bridges, offline Metal library and prepared native game archive compile/link. No compiler diagnostics. Status `UNSIGNED_NATIVE_3D_TITLE_PLAYER_BUILT_SIGNING_REQUIRED`. |
| `ios-player-v2/profile.stdout` | Actual official Xcode provisioning attempt: `No Accounts` and expired `local.HaloCubeNode` profile. No phone installation occurred. |

The actual input game-frame SHA-256 for the GPU check is
`58bb4cdfcb74739588ccea72752968b192fc7dab5c4ba34947d8aa98dfed3dc8`;
GPU BGRA output SHA-256 is
`31db88a6ccb7269e46efd0abd4061e90e2e00fca2f994f79e9a6dbc442b208a5`.
The source comes from the previously verified real LibreQuake native scenario,
not a generated visual fixture.

Draft v1 exposed a Swift type-checker limit in a distance expression; that was
replaced by an explicit three-component calculation. Draft v2 compiled, then
reached the real account/signing boundary; a linker SDK-context warning was
resolved by selecting the iPhone SDK explicitly at xcrun invocation. Final v4
also excludes skipped callbacks from the HUD's presentation count. These draft
diagnostics remain retained. They are not successful device runs.

## Storage and qualification boundary

For this first native-player qualification, the complete unchanged free title
is bundled in the isolated test app. The unsigned bundle is 202,322,981 bytes
(about 193 MiB). Local APFS clones avoid duplicating the original PAK blocks
on this Mac. This is **not** the intended live Telegram intake and does not
qualify app-size-only iPhone storage. The main HALLOW build is not replaced.
Original game files, source/license notices and account/save data are preserved.

The product flow remains connect Telegram once → upload/preparation → Play.
Native signed title code must be linked into a legitimate iOS build; these
tests do not establish general execution of arbitrary downloaded ARM64 code.
The free title and runtime are not yet integrated into the production app's
authenticated Telegram package/readiness/save path.

## Resume the existing work

After signing in under **Xcode → Settings → Accounts**, keep the paired iPhone
unlocked and connected. Resume only the prepared signing stage, into a fresh
directory:

```sh
python3 Scripts/sign_jsnow_phase0_player.py \
  --build Reports/local/jsnow-phase0-player-20261109/ios-player-v4 \
  --output Reports/local/jsnow-phase0-player-20261109/player-signed-NEXT

python3 Scripts/run_jsnow_phase0_player_device.py \
  --build Reports/local/jsnow-phase0-player-20261109/player-signed-NEXT \
  --output Reports/local/jsnow-phase0-player-20261109/phone-NEXT
```

The observer checks the existing test identity, fresh build/run IDs and unlocked
device, installs that test app and collects a 35-second automatic input exercise.
It captures real native-game state, an actual GPU game image, drawable/GPU
timestamps, process CPU time, battery level, categorical thermal state and audio
counters. Save/restore must match the observed player state. A subsequent human
touch/controller/Pause/Exit check is still required. Keep automatic controls
distinct from manual confirmation; neither is prerecorded gameplay.

Report measured presentation rate and interval percentiles, not the requested
refresh setting. CPU percentages are **of one CPU core**, not whole-chip power.
GPU display timings do not include the CPU software renderer's work. No public
API temperature-in-degrees, complete GPU utilization or energy figure is invented.

Apple references, also checked against the actual installed iPhoneOS18.1 SDK:
[CAMetalDisplayLink](https://developer.apple.com/documentation/quartzcore/cametaldisplaylink),
[drawable presented callbacks](https://developer.apple.com/documentation/metal/mtldrawable/addpresentedhandler(_:)),
and [AVAudioSourceNode](https://developer.apple.com/documentation/avfaudio/avaudiosourcenode).

## Remaining gates

- [x] Implement and compile the native game player and lifecycle/input/audio paths.
- [x] Verify actual full-game-frame display conversion on the physical Mac GPU.
- [x] Check bounded audio behavior and cross-thread sample sequence.
- [x] Prepare official signing-only resume and fresh device observation tooling.
- [ ] Renew the existing development profile after Xcode account sign-in.
- [ ] Install/run this title on the actual iPhone; inspect runtime, pixels, saves
  and measured presentation pacing; resolve actual device findings.
- [ ] Verify human controls, pause/resume and Exit on the phone.
- [ ] Connect authenticated Telegram title delivery, production HALLOW library
  readiness and durable cloud saves; qualify the full Phase 0 flow.
- [ ] Profile/optimize the actual title and qualify the PDF's later phases.

No iPhone gameplay/FPS or long-session heat result is reported by this milestone.
Aggregate source/artifact bindings are in `player-evidence-v1.json` in the
evidence root. The signing/account condition is the immediate installation
blocker; other complete-product requirements remain explicitly open.

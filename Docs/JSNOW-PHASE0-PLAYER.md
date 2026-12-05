# Native HALLOW player for the prepared 3D title

**Unified Telegram result,9November:** the existing main HALLOW app now uploads
the actual prepared free title to private Saved Messages, verifies downloaded
PAKs, plays the native game and acknowledges its original Exit save. A fresh
home restored the exact cloud save and the same position/map/health. Integrated
corrected-build short runs average119.886and119.920presentations/s. See the
[Telegram report and raw evidence](JSNOW-PREPARED-TELEGRAM.md).
This uses the iPhone CPU for game logic/software rendering and Metal for display;
it does not demonstrate Telegram computation,AAA/max-quality,10%power,locked120
or five-hour cooling. Human controls in the unified build remain unconfirmed.

The isolated player/signing details below are historical checkpoints. They are
not the build identity or performance results of the later unified app.

**Current phone result, 9 November:** LibreQuake now executes through the
offline-baked native gameplay program on the physical iPhone 17 Pro Max inside
HALLOW Test. The 35-second automatic run verifies original game pixels, real
input-driven world changes, audio production and an actual save/load. In the
29-second measurement window, 3,478 positive presentations yield **119.920 FPS**;
p99 interval is **8.33417 ms**. Thermal state is nominal throughout this short
run. This is the small-title runtime/display milestone; full Telegram Phase 0,
AAA/max-settings, 10% chip power and five-hour thermal qualification remain open.
Manual touch/audio/Pause/Exit confirmation has been requested separately.

The latest installed build is `ios-player-v5`, and its direct device evidence
is `phone-v2`, under the evidence root below. Prior compile/signing checkpoints
and the first failed save experiment are retained as history.

**Signing update, 9 November:** the creator signed into the existing Personal
Team. Official Xcode provisioning succeeded and the prepared player is now
signed, with profile expiry 16 November 2026 at 08:05:05 UTC (13:35:05 IST).
Signing reused the compiled game: all 30 native Mach-O sections match the
unsigned build. The signed app is in `player-signed-v1/NativePlayer.app`, with
`signing-audit.json` alongside it. At that signing checkpoint the iPhone was
unavailable to CoreDevice; the later reconnection/run is recorded above. No
installation or phone gameplay occurred during signing. Earlier account-failure evidence
below remains historical.

9 November 2026 (IST). The complete LibreQuake preparation now has an original
iPhone player: Metal display, touch/controller input, buffered game audio,
pause/resume, local save/load, Exit to a library screen and bounded telemetry.
The initial iOS player compiled before the account/profile was restored. That
historical account boundary is now passed: official signing, installation and
the bounded native phone run have succeeded.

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

Controls are left drag to move, right drag to look, FIRE/JUMP, Restart, and native
extended gamepad support. Pause and app backgrounding stop gameplay/audio;
backgrounding requests a local game save. Exit requests a save and shows the
library overlay. A later manual launch uses an existing local save when present.
Automatic controls and a native save/load have run on the phone. Human input,
sound heard by the user, Pause/Resume and Exit are awaiting separate confirmation.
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
  an equivalent first-connected-level check, now passed on the Apple A19 Pro GPU
  with a maximum channel difference of zero across the actual game image.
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
| `ios-player-v2/profile.stdout` | Earlier official Xcode provisioning attempt: `No Accounts` and expired `local.HaloCubeNode` profile; retained as history. |
| `player-signed-v1/receipt.json`, `signing-audit.json` | Existing team/profile renewed through official Xcode; actual signed app verified. All 30 native sections match the compiled player. No phone installation. |
| `ios-player-v5/receipt.json` | Current compiled, signed player. Early live-state save and verified load, explicit dead-player save rejection, Restart and genuine Exit/save reporting. Existing engine/gameplay archive is reused without changes. |
| `phone-v1/receipt.json` | First actual phone run: game/pixels/audio/presentation work, but automatic player was defeated before its late scheduled save. Game correctly refuses a dead-player save; observer rejects missing save/reloaded-program evidence. This is retained as an incomplete save experiment. |
| `phone-v2/receipt.json`, `metrics.json`, `device-data/` | Updated actual phone run completes: original bytes verified, real A19 Pro GPU pixels, native instructions, actual controls/audio and native save/restore. Raw state and presentation/GPU/sample logs retained. Full Phase 0 remains false. |

### What was measured on the phone

Measurement window: actual positive drawable presentation timestamps at active
game seconds 5 through 34, excluding startup. This is a single short connected
device run, not a stress/thermal or universal title qualification.

| Quantity | Observed value |
|---|---:|
| Positive presentations / measured time | 3,478 / 28.994328 s |
| Presented FPS | 119.920005 |
| Frame interval p50 / p95 / p99 | 8.334083 / 8.334167 / 8.334167 ms |
| Intervals longer than 12.5 ms | 1: 25.002208 ms at the actual native save reload near second 9 |
| Display callback CPU time p50 / p95 / p99 | 1.294833 / 2.139000 / 2.384750 ms |
| Display GPU time p50 | 0.501750 ms; includes only the display pass, not CPU game rendering |
| Actual game frame identifiers in window | 3,478 distinct IDs |
| Changed successive source pixel buffers in window | 1,431; includes static views, so do not call all 3,478 presentations different images |
| Changed images during look, seconds 6–8 and 14–16 | 119.988985 changes/s in each observed two-second window |
| Whole-process CPU time | Median 24.969% of one CPU core, not whole-chip power |
| Process memory footprint, final one-second sample | 144,623,480 bytes |
| Categorical thermal states | Only 0, nominal; not a Celsius temperature or five-hour result |
| Audio, final one-second sample | 1,634,800 frames written, zero overflow drops, 1,713 cumulative underrun frames; audible quality awaits human confirmation |
| Native gameplay statements, final snapshot | 1,050,087 |
| Verified original program loads, final snapshot | 3 |

There is one 25 ms reload interval; this is not a locked, zero-drop 120 FPS
result. Source-frame hashes show a static view in seconds 26–33 before the final
reload, so aggregate presentation rate must not be described as unique dynamic
world images throughout. Controls demonstrably change buffers at approximately
120/s in the stated look windows. No generated/interpolated video is used.
The iPhone is connected over USB and its battery reading stays at 80%; no battery
drain rate or energy saving is inferred from that charging/short-session reading.

### Actual phone save evidence

The first automatic scenario scheduled its save at second 20. Enemies had
already defeated the unattended character (health -9); the original game's save
command correctly refused to create a file. Position equality alone would have
mistakenly resembled restoration; the host observer's native-program-load and
file checks rejected the run. No original rules, enemy behavior, permissions or
game assets were modified to make this scenario pass.

The updated scenario saves at second 1.5 while health is 100, then applies real
movement/look controls and reloads at second 9. It requires the actual save bytes,
their hash, increased verified original-program loads, live player health and
rewound game time. The UI now avoids claiming a new save when the player is dead
and provides Restart/Load. Automatic mode reloads once more near its end so the
user can start a manual session with a live character.

| State | Native game observation |
|---|---|
| Saved | Health 100, game time 2.800000 s, original program loads 1 |
| Before load | Health 80, moved player at a different position, game time 10.300000 s, loads 1 |
| Restored | Health 100, game time 2.975000 s, loads 2, position within 1.555 units after subsequent physics ticks |
| Final | Health 100, original program loads 3 |

Original save file: 94,277 bytes, SHA-256
`e749b38281b22528329ab0d4eac8c2c6ff6a8ed1cf4fc94283bee1a6c66fe535`.
This is the game's actual save, kept in the isolated run directory, not a
constructed replacement. It has not been synchronized through Telegram.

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
is bundled in the isolated test app. The earlier unsigned v4 bundle is
202,322,981 bytes (about 193 MiB); the installed signed v5 receipt records its
current bundle size. Local APFS clones avoid duplicating the original PAK blocks
on this Mac. This is **not** the intended live Telegram intake and does not
qualify app-size-only iPhone storage. The main HALLOW build is not replaced.
Original game files, source/license notices and account/save data are preserved.

The product flow remains connect Telegram once → upload/preparation → Play.
Native signed title code must be linked into a legitimate iOS build; these
tests do not establish general execution of arbitrary downloaded ARM64 code.
The free title and runtime are not yet integrated into the production app's
authenticated Telegram package/readiness/save path.

## Resume the existing work

The updated signed player is installed and the automatic run has completed.
Replay only if needed, retaining fresh output and the paired unlocked iPhone:

```sh
python3 Scripts/run_jsnow_phase0_player_device.py \
  --build Reports/local/jsnow-phase0-player-20261109/ios-player-v5 \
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
- [x] Renew the existing development profile after Xcode account sign-in and
  sign the same compiled player, preserving native sections and game assets.
- [x] Install/run this title on the actual iPhone; inspect runtime, pixels,
  actual save restoration and measured presentation pacing. The observed reload
  hitch and limited duration remain outside a locked/long-session qualification.
- [ ] Verify human controls, pause/resume and Exit on the phone.
- [ ] Connect authenticated Telegram title delivery, production HALLOW library
  readiness and durable cloud saves; qualify the full Phase 0 flow.
- [ ] Profile/optimize the actual title and qualify the PDF's later phases.

The native small-title iPhone run and its measured presentation rate are now
directly observed. Five-hour heat, 10% power and AAA/max-settings remain open.
Earlier `player-evidence-v1.json` records the historical pre-signing state;
`phone-evidence-v1.json` binds the latest phone/build/raw logs/current sources.

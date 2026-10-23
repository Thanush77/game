# HALLOW — complete continuation prompt and engineering handoff

Prepared 2026-10-24, Asia/Kolkata. This document is a prompt the user may give
Claude Code. Read the whole document before changing the project. It describes
observed results, incomplete work and existing authorization. It does not ask
any assistant to ignore its policies or to bypass provider/platform controls.

## Your assignment and authorization

Continue Project HALLOW as the principal implementation engineer. Design,
implement, build, test, debug and integrate the actual application. Work through
feasible tasks independently; do not stop at a plan or repeatedly ask permission
for ordinary reversible coding, local tests or already authorized device work.
Use DESIGN → BUILD → TEST → ANALYZE → IMPROVE → RETEST → INTEGRATE → VERIFY.

The user owns this development workspace, has authorized testing the existing
HALLOW app on the connected iPhone, and has provided access to their existing
Telegram game library and Mac GTA copy for investigation/testing. Preserve all
user game, save and account data. Keep commercial game content and credentials
out of commits, uploads and public issues. If an individual action actually
requires missing credentials, human interaction or paid resources, identify
that precise prerequisite and continue independent implementation work.

The user wants a full handoff to Claude when switching assistants. Codex is
still working after the user's latest instruction to continue. Before Claude
starts a build or operates the phone, claim the lanes in
`Docs/AGENT-COORDINATION.md` and ensure Codex is idle. The earlier Codex-only
ownership is a concurrency rule, not a reason to refuse the user-directed
handoff. Never run both assistants against the phone or build lane at once.

## Product goal — preserve this direction

HALLOW should provide: install/open → connect Telegram once → upload/select
supported game → Play. Customers must not need a personal gaming PC, Mac,
USB cable, helper app, manual JIT setup or manually managed game server.
Windows/Wine/other runtime details remain internal.

The iPhone handles UI, touch/controller input, networking, hardware video
decode, display and audio. Game execution, simulation, physics, asset loading
and scene rendering belong on identified remote CPU/GPU hardware. Games,
engine packages and saves should live authoritatively in Telegram, with working
installations/caches on the remote worker, not downloaded onto the iPhone.

The user specifically targets GTA V and other AAA games, powerful off-phone
CPU/GPU execution, responsive play and comfortable sessions up to five hours.
Treat low heat/energy as measured targets. Screen, radio and decoding still use
energy; never promise literally zero load, zero heat or zero network latency.

The user specifically answered that **only Telegram is available; no remote
Windows/Linux GPU machine exists**. This is the main external prerequisite.
Do not silently substitute a rented cloud service or describe this Mac as
Telegram infrastructure. The original mission explicitly says that storage
location does not establish execution location.

## Workspace and checkpoints

Actual project root: `/Users/syedkhaja/game`.

The IDE's `game 2` folder is only a handoff/bookmark folder:
`/Users/syedkhaja/game/Reports/local/webkit-memory-20261014/game 2`.
It is not a second source checkout. Run project commands from the actual root.

Branch: `codex/hallow-mission-20261023`. Functional checkpoints:

| Commit | Completed work |
|---|---|
| `e41d426` | Original preserved workspace baseline |
| `2dc2a99` | Native diagnostic Arena, verified packages/experiments, live Telegram storage checks, physical remote Arena and remote-first app |
| `db6cfa6` | Worker integrity/cache/ZIP/save recovery, 40 service tests, actual local restored-engine repair/execution |
| `21a71fa` | Pinned Moonlight transport core Mac/iOS build/link, negative connection tests, Cocoon proposal |

Documentation after those commits may be newer. Run `git status` and `git log`
before editing. At handoff inspection there were **1,846 pre-existing untracked
files**, including important native runtime inputs. Do not `git clean`, reset,
mass-add or assume untracked means disposable. Keep private material in ignored
`Reports/local`, `.venv`, `ThirdParty/downloads`, `ThirdParty/build`, etc.
The older native application has not been qualified as a clean-clone build.

Original complete user mission:
`/Users/syedkhaja/.codex/attachments/258b72a1-7f94-41da-afb5-ff6c639d42c9/Pasted text.txt`.
A copy is saved next to this handoff in `game 2`.

Read next: `Docs/AGENT-COORDINATION.md`, `Docs/HALLOW-PRODUCT-FLOW.md`,
`CURRENT_STATUS.md`, `NEXT_ACTION.md`, `TEST_RESULTS.md`, `FINAL_VERDICT.md`,
`Docs/AAA-THIN-CLIENT-ACCEPTANCE.md`, `CloudGaming/server/README.md`,
`CloudGaming/gameStream/README.md` and `CloudGaming/nativeArena/README.md`.
Old dated handoffs are historical; this continuation supersedes their state.

## Hardware and the exclusive lanes

MacBookAir8,1: dual-core Intel CPU, 8 GB RAM, Intel UHD 617, macOS 14.8.5.
Xcode 16.1, Swift 6.0.2, iOS 18.1 SDK. Physical phone: iPhone 17 Pro Max,
iPhone18,2, arm64e, iOS 27.0.1 build 24A446. These are recorded observations,
not a claim that SDK 18.1 exposes newer OS APIs.

Recorded paired device identifier: `BAF81B3E-0311-477E-A0E2-057C31D013BA`.
Developer Mode/DDI were available. Recheck connection when needed; trust/unlock
can require the user. Bundle: `local.PCGameRuntime`; signing team `5D24ZUVL72`.
Preserve the existing Telegram Keychain access group and app container.
Recorded provisioning expiry: 2026-10-30 17:20:32 UTC; inspect before reuse.

Only one multi-core build at a time, jobs/threads **2**. First read
`Reports/local/wine-pipeline.log` and inspect live compiler processes. Only one
agent installs, launches, debugs or otherwise drives the iPhone. Do not start
another full LLVM/Wine build for routine streaming work.

Free disk was approximately **877 MiB** at handoff inspection. Do not extract
49 GB of GTA here. Retire only clearly disposable generated intermediates when
needed, preserving active build inputs, signed rollback, source/evidence,
Telegram sessions/manifests, games and saves. No such cleanup was performed
during this handoff.

No compiler or game producer was running at the inspection. One idle private
LAN Arena TLS service remained: PID 19382, port 54042, host 192.168.1.11,
producer `Reports/local/hallow-mission-20261023/arena-video-host-v6`, directory
`Reports/local/hallow-mission-20261023/stream-service-v5`. Recheck PID/process
identity before reuse/stop. Identity is short-lived; never disable TLS checks
to reuse an expired certificate. The producer starts per session and stops
on Exit. This service is not a remote GPU provider.

## What actually works on the physical iPhone

Installed app: **appv15**, build **20261023182432**. Signed app on Mac:
`Reports/local/jsnow-20261021/hallow-native-build-v1/derived/Build/Products/Release-iphoneos/PCGameRuntime.app`.

Handoff inspection rehashed all **365** app source inputs: zero changed/missing.
The app signature still verifies. Executable SHA-256:
`07f8a705d346fe2fbe96b50dc443ebea6ff6f6981d8f6536252db4471b207e5b`.
Raw install/launch/build/source receipts are in
`Reports/local/hallow-mission-20261023/appv15/`. The build result's
`installed:false` means that the build script itself never installs; separate
`install.json`, launch and physical test receipts establish the installation.

Default consumer entry is `HallowRemoteLibraryView` in
`PCGameRuntime/App/HallowArenaRemoteLibrary.swift`. It displays the existing
GTA V Telegram library. GTA Play remains unavailable until an actual compatible
worker exists. Telegram account management uses
`TelegramDownloadsView(allowsFileDownloads: false)` in this flow. The older
local runtime is available only through explicit diagnostic entry arguments.

Original native Arena was a diagnostic control: user confirmed graphics,
sound, swipe/touch movement, Pause, Resume and Exit. Recorded 273 touch events,
216 movement steps and a changed player position. An initial answer claiming
movement was corrected by the user to sound-only; later touch repair genuinely
passed. Preserve that chronology. Native simulation does not satisfy the final
thin-client requirement.

Original **remote Arena** genuinely runs simulation/Metal rendering/hardware
H264 encoding on this Intel Mac. iPhone performs pinned TLS, bounded buffering,
required hardware H264 decode, display, streamed sound and touch controls.
The user confirmed video/audio, touch-following movement, Pause/Resume and,
after the v15 navigation repair, Exit back to the GTA library.

Selected physical results:

| Run | Recorded observations |
|---|---|
| v12 real touch | 2,322 decoded/enqueued frames, 221 touch events, acknowledged input 1,195, zero decode errors; echo median 37.55 ms, p95 56.74 ms |
| v15 repaired Exit | 964 decoded/enqueued frames, 234 touch events, acknowledged input 497, 481 echo samples; median 37.840 ms, p95 55.329 ms; 11 audio callbacks; zero decode failures; clean user-exit |
| v15 host | 216 input movement steps, pause 1/resume 1, 61 paused frames, zero failures |

Echo timing ends at decoder callback, **not screen photons**. Display enqueuing
does not prove physical presentation of every frame. Nominal thermal samples
are not surface temperature, battery drain or five-hour qualification. Host
`durationSeconds:60` is the configured cap, not actual early-exit duration.

Phone stream source: `PCGameRuntime/App/HallowArenaStream.swift`. Shared bounded
protocol: `PCGameRuntime/Core/Streaming/HallowStreamProtocol.swift`.
Mac producer/service: `CloudGaming/nativeArena/ArenaVideoHost.swift` and
`tls_server.py`. Current research uses TCP/base64 JSON and PCM; it is not
Sunshine/GameStream. Client tests are bounded to 40 seconds with a 45-second
connection/session deadline. Three-frame decode backpressure and thermal
protection exist. Do not relabel this as a five-hour test.

640×360/30 and 1280×720/60 have run on real hardware. 320×180 hardware encoding
failed and remains unqualified. No AAA, 1080p60, physical controller, Internet
loss/jitter, battery/10%-processing or five-hour success is established.

## Telegram and the GTA copy

The existing HALLOW TDLib account remains authenticated; preserve its database,
Keychain group and user content. Do not copy its credentials into a worker.

An original 219-byte Arena level passed cold Telegram restore with actual local
document cache absent, exact bytes and SHA-256. The original remote Mac engine
also passed a real cold Telegram transfer: 297,088 bytes, SHA-256
`37516e3b1600c675b79b2e9df68b73655e6f22932bcfc3ecd2e162c1237b7c04`.
That restored binary actually rendered/encoded 85 frames on Mac in a 3-second
control. It was never executed on iPhone. Storage is established, Telegram GPU
execution is not.

GTA Telegram manifest: **199 files, 202 parts, 48,861,697,255 declared bytes**.
All part references resolved through live TDLib metadata lookups. Bounded 4 KiB
headers of GTA5.exe and PlayGTAV.exe are x86-64 PE and match the Mac ZIP samples.
Every manifest path/size matches the archive's exact game root. This is not
full-file hashing, complete archive CRC verification or GTA gameplay.

Mac archive:
`/Users/syedkhaja/Downloads/GTA V LITE V13.2 OptiJuegos.zip`.
Size 47,154,931,278 bytes, 921 ZIP entries. Exact matching prefix:
`GTA V LITE V13.2 OptiJuegos/gta_data/`.
Use that prefix; naive suffix matching earlier produced false ambiguities.
Do not extract the full game onto the almost-full Mac. Use the user's
authorized installation/account without distributing commercial files.

Raw account-specific IDs/manifests/configurations stay under ignored
`Reports/local`. Sanitized evidence is in
`Reports/hallow-mission-20261023/`; its index has 23 checked receipt hashes,
all matching at handoff inspection.

## Worker preparation software — built, tested, not deployed

`CloudGaming/server/hallow_cloud/` implements manifest validation, storage
gateway, verified preparation/cache, ZIP extraction receipts, save checkpoints,
host/session management and authenticated HTTP API. Run using root `.venv`;
global Python lacks some dependencies.

**40 service tests pass**. Telegram and Sunshine are explicit doubles. Actual
local file/socket operations test independent bounded download/disk hashing,
same-size cache corruption, size/hash lies, archive path/type/case/conflicts,
CRC and expanded-space checks, extracted-file repair, failed save restore and
replacement rollback, retained recovery data, session/no-host behavior and
real macOS Apple certificate/hostname policy validation.

ZIP extraction is staged and CRC-checked before replacement. Non-ZIP archives
are refused until qualified. Save failures preserve live/recovery data; abrupt
power loss and whole-transaction atomicity are not fully qualified. Legacy
manifests without hashes anchor content on the first successful transfer;
integrity receipts are not publisher authentication.

Actual local integration prepared the earlier Telegram-restored engine in five
parts, fetched zero parts on intact reuse, repaired one corrupt 64 KiB part,
matched the full engine hash, and ran **90 hardware-encoded frames with zero
host failures**. This continuation's gateway read local files; it did not
perform another live Telegram transfer. Evidence:
`Reports/hallow-worker-20261024/engine-integration.json` and `engine-host.json`.
All six indexed evidence hashes and all 28 worker source hashes matched at
handoff inspection.

Important unfinished deployment boundaries:

- No bot token/operator setup/live gateway exists for this service. Intended
  server-side Telegram forwarding and save return are not connected to the
  installed app. Do not pipe the full game through the phone.
- `GET /v1/capabilities` declares **sunshine-gamestream**, which the installed
  Arena TLS client cannot consume. No-host start returns `503/no_hosts`.
- Worker cache/player paths are opened in the service's filesystem. A remote
  Sunshine URL does not mount a remote Windows SSD. Deploy on the worker or
  implement a properly authenticated worker agent/storage integration.
- Multi-user isolation, actual GPU allocation, release auth, production costs
  and real save/worker integration remain open. The example configuration uses
  documentation addresses/empty credentials and is not a functioning host.

## GameStream work — exact current implementation point

Actual upstream Moonlight core is cloned under
`ThirdParty/downloads/moonlight-common-c-421bd74`.
Locked core: `421bd74e0184a5cfd760efbf84433134c6f6e00b`.
Required ENet: `aca87840b57f045a1f7f9299e4b1b9b8e2a5e2f1`.
nanors: `b1e3c22ca0cdc0bb83e3cd6ed1a2fc77869ed99a`.
Do not replace this ENet with the system version; upstream documents ABI changes.

`Scripts/build_hallow_gamestream.py` verifies pinned clean sources, seals 117
upstream files plus HALLOW inputs, builds at jobs2, links the complete
connection path and writes receipts. It successfully built/linked macOS and
iOS arm64 targets. The iOS executable is IOS17.0/SDK18.1, statically links
OpenSSL/ENet/core and only depends dynamically on libSystem; not installed/run.
Mac OpenSSL was 3.6.0; pre-existing iOS arm64 OpenSSL 3.5.9 was used from
`ThirdParty/build/openssl-ios-install`. Its fresh clean-clone build is unqualified.

The real Mac connection code twice received a deliberate loopback RTSP503,
reported the expected stage/error, cleaned up and allowed retry. This is a
negative-path test, **not a successful stream**. Wrong revision/untracked-source
negative controls reject; upstream sources were restored unchanged.
Public receipt: `Reports/gamestream-core-20261024.json`.
Raw complete receipts: `Reports/local/hallow-worker-20261024/gamestream-repro-{mac,ios}-v1/`.

**Latest continuation:** bounded H264 conversion is now implemented in
`CloudGaming/gameStream/HallowH264Adapter.{h,c}`, with C sanitizer controls and
`h264_decode_probe.swift`. It accepts actual Moonlight structure layouts,
handles fragmented Annex B/start codes, emits AVCC, caches SPS/PPS and requires
IDR recovery after failure. It bounds frame/output size to 2 MiB and fragment
count to 8,192, rejects cyclic/inconsistent/overlapping inputs and commits
parameter changes only on success. Payload syntax remains VideoToolbox's job.

`Scripts/test_hallow_gamestream_media.py` passed on frozen inputs in
`Reports/local/hallow-worker-20261024/h264-adapter-v3/`: sanitizer controls
including all19two-fragment boundaries; iOS arm64 C executable link; actual Mac
worker generated53hardware H264 frames,2keyframes; every converted AVCC/SPS/PPS
matched exactly and all53frames hardware-decoded with0errors. Raw fixture
fragmentation is constructed locally from real video; it is not a live
GameStream session or phone media test. Public receipt:
`Reports/gamestream-media-20261024.json`.

Earlier v1 link timed out at60seconds; not qualified. v2 caught a Swift importer
failure for an arithmetic C macro. A flat numeric constant repairs the bridge;
fresh v3 passes. No installed app/runtime source changed. Next integrate the
adapter into actual transport callbacks/phone hardware presentation, test format
changes/backpressure and implement Opus audio, authenticated pairing/server
identity, HTTP server-info/app-list/launch/resume, session keys and input/
lifecycle/teardown. Do not mistake a component replay for a complete client.

Official source references for integration:
`https://github.com/moonlight-stream/moonlight-common-c` and
`https://github.com/moonlight-stream/moonlight-ios/blob/master/Limelight/Stream/VideoDecoderRenderer.m`.
Preserve upstream license notices and assess distribution requirements before
shipping; local component builds are not license/App Store clearance.

## Telegram-associated compute / Cocoon — exact external blocker

Official candidate: `https://cocoon.org/developers`,
`https://cocoon.org/architecture`, `https://github.com/TelegramMessenger/cocoon`.
Latest live HEAD check matched the audited revision
`9060ce5b4b9892b4e2ec419c9e952ca06015f774`.
The inspected `runners/helpers/ValidateRequest.cpp` supports chat completions,
completions and audio transcription. Standard images run inference engines;
no supported persistent game-session endpoint was found. Approved image/model
measurements/routing and an operator allocation would be required for an
extension. No live Cocoon execution, funded wallet or paid resource was used.

NVIDIA's checked support matrix lists zero NVENC for H100 SXM/PCIe/NVL. This
does not mean every GPU cannot play games; it means a proposed provider must
qualify actual graphics/driver and off-phone encoding support rather than
assuming that AI compute capability proves game-streaming suitability.
Sources and exact audit hashes: `Reports/cocoon-access-20261024.json`,
`Reports/cocoon-capability-20261023.json`, `Docs/TELEGRAM-COMPUTE-PLAN.md`.

Prepared request: `Docs/COCOON-GAME-WORKER-PROPOSAL.md`. The user **explicitly
approved posting this exact request** to the official Cocoon GitHub repository.
Do not ask for that approval again. Approval does not authorize spending or
unrelated messages.

GitHub account is **andrewroshan42-hash**:
`https://github.com/andrewroshan42-hash`.
The user explicitly chose to keep using this account; do not create another.
Authenticated connector read/profile access works. Its installation covers
that user's repositories. Posting the approved issue to TelegramMessenger/cocoon
actually returned **403 Resource not accessible by integration**. **No issue
was created and no operator was contacted.** Do not blindly repeat the write
without changed access. Local `gh` and the Git credential helper had no usable
GitHub authentication. No passwords/tokens were printed or saved in this report.

`game 2/COCOON-REQUEST.html` contains a prefilled GitHub issue link with the
approved body. It still needs a real submission through a permitted connection
or the user's authenticated browser. Do not claim that saving/opening the page
publishes an issue. Existing unrelated user repositories were read only; no
HALLOW repository was created or source pushed. GitHub access does not allocate
GPU hardware. Handle unavailable connector features honestly and continue
independent client work rather than repeatedly stopping at the same limitation.

## Other implemented work and test baselines

113 Swift core tests, 26 HaloMesh tests, five storage-worker tests, 40 cloud
service tests and six TLS/real hardware-video tests passed at their recorded
checkpoints. They have not all been rerun merely for this documentation handoff.

Original deterministic integer Arena, collision/replay/state hashes, bounded
clock catch-up, verified 64 KiB content-addressed packages/resume/activation/
rollback, exact hash-bound state deltas and leased worker result validation
are implemented. Read `INVENTION_LOG.md`, `PERFORMANCE_REPORT.md`,
`STORAGE_REPORT.md`, `COMPUTE_REPORT.md`, `PROBLEM_SOLVING_REPORT.md`.

Three measured original research components: neighborhood index (five paired
samples, 21.75× median vs brute force with identical answers); exact binary
state deltas (~3.4× fewer bytes in tested states); immutable chunks (4 MiB
reconstruction, 1 MiB missing fetch, 64 KiB one-chunk update). A local process
worker experiment ran 13 benchmarks at 1/2/4 workers with fault/retry/result
checks; two workers were best on this dual-core Mac. These are experiments,
not a novelty/patent claim, Telegram throughput claim or multi-machine GPU test.

The historical Windows validation lab/source is not present/reproduced. Its
reported 273 records versus 272 category total remains unresolved. Older
Wine/FEX/DXMT/jsnow local runtime files and reports are retained; historical
loader faults or compositor output are not GTA gameplay. Do not resume heavy
local-on-iPhone GTA work as the consumer architecture without a user change
of direction.

## Commands — use only when the work calls for them

All commands below start in `/Users/syedkhaja/game`. Keep independent tests
separate from multi-core builds, check the lanes and use fresh output names.

```sh
git status --short
git log -4 --oneline
tail -20 Reports/local/wine-pipeline.log
df -h .
```

```sh
# Swift tests, if changes require them. One build lane; jobs2.
swift test --jobs 2

# Existing Python environments; no global installs needed.
PYTHONPATH=HaloMesh .venv/bin/python -m unittest discover -s HaloMesh/tests -v
.venv/bin/python -m unittest discover -s Experiments/HallowCompute -v
PYTHONPATH=CloudGaming/server .venv/bin/python -m unittest discover -s CloudGaming/server/tests -t CloudGaming/server -v
```

```sh
# Original worker control, fresh output, only if needed.
python3 Scripts/build_hallow_video_host.py --output Reports/local/arena-worker-fresh
HALLOW_VIDEO_HOST="$PWD/Reports/local/arena-worker-fresh" .venv/bin/python -m unittest discover -s CloudGaming/nativeArena -p 'test_*.py' -v

# Preparation control uses local files, not new live Telegram access.
PYTHONPATH=CloudGaming/server .venv/bin/python CloudGaming/server/lab/prepare_worker_fixture.py --engine Reports/local/hallow-mission-20261023/engine-restored-v13.bin --receipt Reports/hallow-mission-20261023/engine-telegram-transfer-v13.json --output Reports/local/worker-fixture-fresh
```

```sh
# Pinned source already exists; do not clone over it.
python3 Scripts/build_hallow_gamestream.py --platform macos --output Reports/local/gamestream-macos-fresh
python3 Scripts/build_hallow_gamestream.py --platform ios --openssl-root ThirdParty/build/openssl-ios-install --output Reports/local/gamestream-ios-fresh

# Exact source-sealed converter/sanitizer/Mac hardware decode control.
python3 Scripts/test_hallow_gamestream_media.py --worker Reports/local/hallow-mission-20261023/arena-video-host-v6 --worker-receipt Reports/hallow-mission-20261023/video-host-v6-build.json --output Reports/local/gamestream-media-fresh
```

```sh
# Current app build path is the generated jsnow project, not the older README's
# general simulator instructions. This script builds/signs; never installs.
python3 Scripts/build_hallow_mission.py --revision appv16 --previous Reports/local/hallow-mission-20261023/appv15
```

The app builder permits a narrow set of changed inputs and auto-adds
`HallowArena*.swift`. New C/static libraries or other file paths require a
deliberate, audited project/builder integration and fresh source seal; do not
disable checks to force a build. Never edit frozen inputs while it is building.
appv10 was rejected for that issue; the frozen rebuild replaced it.

After a successful verified build and when holding the phone lane:

```sh
xcrun devicectl device install app --device BAF81B3E-0311-477E-A0E2-057C31D013BA 'Reports/local/jsnow-20261021/hallow-native-build-v1/derived/Build/Products/Release-iphoneos/PCGameRuntime.app'
xcrun devicectl device process launch --device BAF81B3E-0311-477E-A0E2-057C31D013BA --terminate-existing local.PCGameRuntime
```

Explicit diagnostics: `--hallow-arena-stream` real touches;
`--hallow-arena-stream-validation` automatic controls;
`--hallow-gta-library-audit` bounded content audit;
`--hallow-remote-engine-storage-validation` original engine storage test.
The stream needs private `client-config.json` provisioned into
`Documents/HallowLab/stream-config.json`; see nativeArena README. Do not launch
storage validation expecting GTA gameplay. Older local labs are explicit
`--hallow-local-runtime-lab` / `--jsnow-native-autoplay`; not the default flow.

## Prioritized continuation and actual completion criteria

1. Inspect current status, latest code after this snapshot and lane ownership.
   Preserve the installed working app/account; avoid redundant full rebuilds.
2. Finish the real GameStream media/client integration described above. Prove
   actual byte conversion/hardware decode, then a successful original-game
   session with inputs/audio/clean exit. Keep negative tests labeled negative.
3. Resolve supported provider access in parallel: approved Cocoon request,
   actual game-worker extension/allocation, or an explicit user-approved change
   of resource plan. Do not use inference endpoint tricks or bypass image
   approvals. A missing provider is a specific dependency, not a coding fix.
4. On an authorized suitable worker, integrate live worker-side Telegram
   retrieval, full GTA integrity and preparation, runtime/dependencies, graphics
   and encoder. Implement authenticated app/gateway linking and save recovery.
5. Test genuine GTA gameplay with visible state responding to live controls,
   sound, Pause/Resume/Exit, load/save/reconnect and named execution hardware.
   Capture evidence. Do not present Arena, executable headers, a recording or
   a fake success indicator as GTA.
6. Measure sustained 720p/1080p profiles, latency/loss/recovery, server resource
   use, battery/thermal/memory and the actual five-hour phone test. Cost/capacity
   require measured provider data. Keep safety/thermal handling effective.
7. Complete consumer UX, production trust/auth, release privacy/licensing and
   current App Store review (including downloadable-code/streaming rules).
   Development signing does not establish App Store readiness.

Current verdict: CONDITIONAL GO for original thin-client and tested components;
GTA gameplay, Telegram-associated game CPU/GPU execution, five-hour comfort,
production service and App Store release are **not qualified**. Continue
practical independent work while recording exact external prerequisites.

Report concrete changes, tests, evidence and remaining dependencies. Do not
claim an unimplemented design solved a problem. Do not make repeated blanket
permission requests. Ask only for the missing action that actually blocks the
next dependent step; preserve work so either assistant can resume reliably.

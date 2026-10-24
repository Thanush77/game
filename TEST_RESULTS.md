# Executed validation — updated 2026-10-24

2026-10-24 worker continuation: **40 service tests pass** (replacing the earlier
21-test service baseline). Actual local integration also passes: five engine
parts prepared, zero fetched on intact cache reuse, one 64 KiB part repaired,
exact restored engine hash and 90 actual hardware frames with zero failures.
Telegram/Sunshine in service tests are doubles. The integration gateway reads
local files and does not claim live Telegram GPU/game execution.
Evidence: `Reports/hallow-worker-20261024/`.

| Test | Classification | Evidence / limits |
|---|---|---|
| Swift core suite | PASS | 113 tests, 0 failures; `swift-tests-v3.log` |
| HaloMesh suite | PASS | 26 tests; actual TCP/local processes, lease/result repair included |
| Content-addressed storage workers | PASS | 5 tests and 13 benchmark runs; 1/2/4 local processes; crash, timeout, wrong result, duplicate recovery |
| Cloud service suite | PASS | 40 tests including integrity, ZIP staging and save rollback; Telegram/GPU host doubles, not live remote gameplay |
| GameStream core build/link | PASS for component | Pinned Moonlight/ENet/nanors; actual macOS and iOS arm64 link, 117 upstream source hashes each; no phone run |
| GameStream connection failure/retry | PASS for negative path | Two loopback RTSP503 attempts, expected stage/error, cleanup/retry, zero connection-start callbacks; no successful stream |
| GameStream source pin controls | PASS | Wrong revision and untracked source rejected; original source restored/unchanged |
| Bounded H264 adapter sanitizer/iOS link | PASS for component | All19two-fragment boundaries, byte fragments, malformed lengths/cycles/capacity/overlap, IDR recovery; ASan/UBSan; arm64 iOS C link, no phone run |
| Adapter → Mac hardware decode | PASS for real media control | 53 actual hardware-encoded frames,2keyframes, exact AVCC/SPS/PPS conversion and53hardware decodes,0errors; constructed fragments, no GameStream session/GTA |
| TLS/framing/hardware-video tests | PASS | 6 tests; real TLS, Apple certificate policy and wrong-host/untrusted/token rejection; real hardware worker immediate input, pause/resume and EOF teardown receipt; `tls-video-tests-v6.log` |
| HALLOW Release signing/install | PASS | Physical iPhone; source seals and signature verified; account group retained |
| Native original Arena input/display/audio | PASS | User confirms colored graphics, sound and touch movement; 273 touch events, 216 movement steps |
| Native Pause/Resume/Exit | PASS | User confirmation plus pause 1/resume 1/clean `player-exit` report |
| Telegram original-level storage | PASS | 219 bytes, cold local cache, exact/SHA-256 verification; no simulation in storage-only test |
| Mac hardware video producer | PASS | Real Intel Metal and hardware H264, 285 frames/5 s, zero failures; shared-host timing is not qualification |
| Thin-client physical stream | PASS for short original-game control | User confirms video/audio/touch movement; 2,322 decoded/enqueued frames, 221 touch events; Mac worker, not Telegram compute |
| Remote Pause/Resume/Exit | PASS after repair | User confirms Pause/Resume and v15 Exit return to GTA library; host pause1/resume1/61 paused frames, phone clean user-exit |
| GTA V Telegram library and Mac copy | PASS for metadata/samples | 199 files/202 TDLib part lookups/48.86 GB; all ZIP paths/sizes and both executable 4 KiB samples match; no full integrity/gameplay claim |
| Telegram engine cold restore → Mac execution | PASS for research artifact | 297,088 bytes, absent local TDLib path, sealed hash matches, actual 85-frame hardware rendering/encoding run |
| Physical controller | NOT TESTED | Software input support exists; no connected-controller evidence |
| Cocoon game-worker request publication | VERIFIED | Public issue79 under andrewroshan42-hash; exact approved body SHA matches authenticated read. Zero comments at verification; no operator approval/allocation. |
| Cocoon compute-first source recheck | VERIFIED for inspected interface | Official HEAD9060ce5b, exact validator hash matches; three inference request paths and SGLang worker init. No qualified game-session API. See compute-priority report. |
| Live Cocoon | NOT TESTED | Published operator request and pinned source audit; no allocated game worker or remote game execution |
| Compute raster correctness | PASS on Intel Mac GPU and CPU control | Six cases each,13,824GPU pixel/depth comparisons and13,824ASan/UBSan CPU comparisons; opposite draw orders, texture/depth/offset controls and corruption rejection |
| Compute graphics → hardware video | PASS for local original geometry | Final30second640x360 run:900GPU-compute/HW-encoded frames and900subsequent HW decodes; service p95=10.62ms,2budget overruns/maxinterval141ms; synthetic input, no live stream/AAA claim |
| Portable CUDA worker probe | PREPARED; GPU NOT RUN | Source bundle extraction/hashes/corruption controls pass; actual extracted no-CUDA preflight exits2 without CPU fallback. No CUDA compilation, NVIDIA CC or provider qualification |
| GTA V gameplay | NOT TESTED this session | Historical native loading/fault reports remain unresolved; no GTA gameplay success |
| Current physical GTA Telegram check | PASS for storage metadata/samples | Existing appv15 on connected iPhone:199files/202parts resolved, two4KiBPE samples match ZIP. Ordinary library restored; no full game download/execution or app update |
| Exact GTA worker target | PREPARED | Legacy1.0.2845;199non-bonus paths/sizes match ZIP; twofullEXECRC/SHA checks match. No whole-game integrity or launch claim |
| GTA-first launch path and FPS controls | PASS for7local tests; game NOT RUN | Fresh bundle extraction/tests pass; same-sizeEXE corruption/escape/duplicate/short or60FPS/foreignprocess/swapchain/invalid metrics controls. Actual --run preflight stops without worker runtime/prepared game |
| Interactive compute over TLS | PASS for local diagnostic |55frames captured and subsequentlyHWdecoded,0errors; realinput changesGPU pixels,Pause freezes,Resume/Exit/EOF/reconnect work; auth/concurrency/stale/length reject. Mac originalgeometry, noGTA/provider |
| Battery, 10% CPU, Internet latency, production capacity | NOT TESTED | No extrapolation from desktop or callback timing |
| App Store distribution | NOT TESTED | Development signing only |

Raw files are under `Reports/local/hallow-mission-20261023/`. Source snapshots and raw receipts distinguish Mac, iPhone, local processes, simulated dependencies and unexecuted deployment prerequisites. The historical Windows validation laboratory is not reproduced.

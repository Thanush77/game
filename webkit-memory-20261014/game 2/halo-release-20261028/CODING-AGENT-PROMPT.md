> **Historical supplied document — correction, 28 October 2026:** Read [HANDOVER.md](HANDOVER.md) and [RESULTS.md](RESULTS.md) first. Estimates, local/synthetic measurements and proposed commands below do not establish live GTA120, zero phone load/heat or Telegram execution. Do not run account/host tools blindly.

# Halo Stream — build and device-test brief

You are picking up a working remote-rendering engine. The Python host, the wire
protocol, and the iOS client source are already written and the host side is
measured. Your job is to build the iOS app, get it on a device, and run the
test plan at the end of this document.

---

## 1. What this system is — and what it is not

**Is:** a low-latency game-streaming engine. One machine with a real GPU runs the
game and encodes frames; the iPhone decodes and displays them and sends input
back. The phone does display and control only — no game logic, no rendering.

**Is not:** a GPU running on Telegram, and not 100× an RTX 5090. Do not attempt
either; they are not deferred features, they are closed questions. The measured
reason, from this project's own benchmarks:

| | FP32 throughput | source |
|---|---|---|
| SwiftShader (Google's production software GPU) | 1.556 GFLOPS | measured, Intel i5-8210Y, median of 4 runs |
| iPhone 16 Pro GPU (A18 Pro) | ~2,289 GFLOPS | 768 FP32 ALUs × 2 × 1.49 GHz |
| RTX 5090 | 104,883 GFLOPS | 21,760 lanes × 2 × 2.41 GHz |

A software GPU is **~1,470× slower than the iPhone's own GPU**, so offloading the
phone's graphics to one makes it slower, not faster. 100× a 5090 is 10.49 PFLOPS
— about 157 H100s at ~110 kW. Telegram also has no compute substrate to run any
of it on: Telegram Serverless reports `serverlessEnabled: false, waitlisted:
true` for this account, and it runs bot logic, not shaders.

Telegram **does** have a verified role here: 4.36 MB/s measured = 34.9 Mbit/s,
which is enough for a 1080p60 stream (needs 15–25 Mbit/s). Use it for game and
asset distribution, save state, and patches — not for rendering.

---

## 2. Repository layout

```
halo_stream/            Python render host (reference implementation)
  protocol.py           wire format: fragmentation, reassembly, input, control
  codec.py              low-latency H.264/HEVC encode + decode
  transport.py          datagram endpoints (connected UDP; socketpair for tests)
  server.py             frame source -> encode -> fragment -> send; input intake
  client.py             reference client, mirrors the iOS one
  capture.py            frame sources: real screen capture, or synthetic scene
  scene.py              deterministic high-entropy test scene
host_run.py             run the host against a real game or the test scene
bench.py                end-to-end latency/throughput harness
test_halo.py            correctness tests (10, all passing)
protocol_vectors.json   golden wire-format vectors for cross-language checks
ios/
  HaloProtocol.swift        wire format (must stay identical to protocol.py)
  HaloReassembler.swift     fragment reassembly, late-frame abandonment
  HaloVideoDecoder.swift    Annex-B -> AVCC, VideoToolbox, display layer
  HaloConnection.swift      UDP via Network.framework, 250 Hz input
  HaloViewController.swift  full-screen player + touch controls
  HaloProtocolTests.swift   XCTest proving Swift == Python byte-for-byte
```

---

## 3. Measured results you must not regress

Host-side, 600 frames per case, software x264 on a 2-core Intel i5-8210Y, over
connected datagram sockets. "Engine latency" is capture → encode → fragment →
socket → reassemble → decode → displayable. **Network RTT is not included** — it
is a property of where the host sits and is measured separately with `ping`.

| resolution | bitrate | engine p50 | p95 | p99 | encode p50 | decode p50 | delivery |
|---|---|---|---|---|---|---|---|
| 960×540   | 8.05 Mbit/s  | 8.39 ms  | 9.55 ms  | 11.41 ms | 6.53 ms  | 1.61 ms | 100% |
| 1280×720  | 12.04 Mbit/s | 11.28 ms | 15.26 ms | 18.66 ms | 9.06 ms  | 1.95 ms | 100% |
| 1920×1080 | 20.13 Mbit/s | 21.36 ms | 25.03 ms | 63.61 ms | 17.19 ms | 3.60 ms | 100% |
| 1280×720, 2% reordering | 12.04 Mbit/s | 12.83 ms | 20.76 ms | 41.9 ms | 10.20 ms | 2.36 ms | 100%, 0 frames lost |

Two things to read off this:

1. **Transport and reassembly cost under 0.6 ms.** Subtract encode and decode
   from the total and almost nothing is left. The engine is not the bottleneck.
2. **Encode dominates, and that is a hardware problem, not a code problem.**
   libx264 on two old cores takes 9 ms at 720p. On the real host use
   `hevc_videotoolbox` (Mac) or `h264_nvenc` (NVIDIA), where encode is ~1–3 ms.
   That is what moves 1080p inside the 16.7 ms budget.

`h264_videotoolbox` and `hevc_videotoolbox` could not be benchmarked in the
sandbox — `avcodec_open2` is refused there because media services are
unavailable. They should open normally on a real Mac. Test D2 covers this.

---

## 4. Running the host

```bash
# synthetic scene, no game needed — use this first to prove the link works
python host_run.py --source scene --res 1280x720 --fps 60 --codec libx264

# a real game: capture the display the game is running on
python host_run.py --source screen --res 1280x720 --fps 60 --codec hevc_videotoolbox
```

It prints the LAN IP and waits for the phone's HELLO on UDP 9001, then streams.

---

## 5. Building the iOS client

Create an iOS app target named `HaloClient` (iOS 16+; iOS 17+ takes the
`sampleBufferRenderer` path). Add the five `ios/*.swift` sources, and add
`HaloProtocolTests.swift` plus `protocol_vectors.json` to the test target's
*Copy Bundle Resources*. Entry point:

```swift
window.rootViewController = HaloViewController(host: "<host LAN IP>",
                                               port: 9001,
                                               codec: .hevc)   // .h264 for libx264
```

`Info.plist` needs `NSLocalNetworkUsageDescription`. Signing: Xcode → Settings →
Accounts, add the Apple ID, then target → Signing & Capabilities → *Automatically
manage signing* → select the team. This is the blocker that stopped the previous
session — the unsigned Release build already succeeded, only signing failed with
*"No Accounts" / "No profiles for local.HaloPlay"*. App Store **submission**
additionally needs Xcode 26 / iOS 26 SDK; building to your own device does not.

### The three things that break a VideoToolbox client

These are already handled in `HaloVideoDecoder.swift` — do not "simplify" them:

1. **Annex-B → AVCC.** x264/ffmpeg emit start-code-separated NALs; VideoToolbox
   needs 4-byte big-endian length prefixes. Feeding Annex-B directly fails with
   `kVTVideoDecoderMalfunctionErr (-12911)`.
2. **Parameter sets are not pictures.** SPS/PPS (H.264) or VPS/SPS/PPS (HEVC)
   must build the `CMVideoFormatDescription`, never be enqueued as frames.
3. **`kCMSampleAttachmentKey_DisplayImmediately`.** Without it
   `AVSampleBufferDisplayLayer` queues against a timebase and adds latency that
   does not show up in a profiler.

---

## 6. Test plan — every test states its own pass condition

### Host tests (run these first; no device needed)

| id | command | pass condition |
|---|---|---|
| **H1** | `python test_halo.py` | 10/10 OK. Byte-exact reassembly, out-of-order reassembly, MTU ≤ 1200 B, input packet exactly 28 B, encoder emits exactly 1 packet per frame, decoded PSNR > 25 dB |
| **H2** | `python bench.py --frames 600 --case 1` | 720p: delivery 100%, engine p50 ≤ 14 ms, p95 ≤ 20 ms, 0 decode errors |
| **H3** | `python bench.py --frames 600 --case 4` | 2% reordering: delivery 100%, 0 frames lost, 0 decode errors |
| **H4** | `python bench.py --frames 600 --case 3` | 1% loss with FEC: delivery ≥ 95% (measured 99.33%), `fragments_repaired` > 0 (measured 103), decode errors = 0 |

**Measurement validity rule.** Check `link.send_blocked` in every result before
you believe any latency number. It counts datagrams the kernel refused because
the send buffer was full, which only happens when the host cannot keep up with
its own frame pacing. A run on a loaded machine showed `send_blocked: 19402` at
1080p and delivery collapsing to 14% — that measures the laptop, not the engine.
**Any run with `send_blocked > 0` is void; re-run it on an idle machine.** On
this hardware encode times move by up to 3× with load. What is load-independent,
and what you should hold to, are the delivery, loss, repair and decode-error
counts.

### Device tests

| id | what to do | pass condition |
|---|---|---|
| **D1** | `xcodebuild test` on the HaloClient test target | all `HaloProtocolTests` pass — this proves Swift and Python agree on the wire format. If these fail, nothing downstream is meaningful |
| **D2** | Host with `--codec hevc_videotoolbox` | encoder opens; host log shows encode p50 ≤ 4 ms at 720p |
| **D3** | Phone and host on the same Wi-Fi, run host with `--source scene`, launch app | video appears within 2 s; on-screen HUD shows e2e under 60 ms and `lost 0` after 30 s |
| **D4** | `ping <host IP>` from another device on the same Wi-Fi | record RTT. Motion-to-photon ≈ engine latency + RTT + display. Report the sum; target < 60 ms, which is where streaming stops feeling remote |
| **D5** | Drag on screen for 30 s | host log `input pkts` climbs at ~250/s; no input is sent before the first frame arrives |
| **D6** | Host with `--source screen` while a real game runs | game is visible and controllable on the phone; sustained 60 fps delivery for 5 minutes with 0 decode errors |
| **D7** | Walk to the edge of Wi-Fi range during D6 | picture degrades and recovers; it must never freeze permanently or show persistent corruption. Any permanent freeze is a fail — report it rather than working around it |

Report every measured number, and report failures as failures. A test that was
not run is "not run", never "passed".

---

## 7. Packet loss — solved on the host, still open on the phone

Packet loss was the engine's real weak point, and the fix is measured.

**The problem.** A 24 kB frame at 720p spans ~21 datagrams, so an independent 1%
*packet* loss gives 0.99²¹ = 0.81 — about 19% *frame* loss. Every lost frame then
breaks the decoder's reference chain until the next refresh sweep finishes.
Measured at 1% loss before any fix: **53.8% of frames displayed** (323 of 600),
103 frames lost, 110 decode errors.

**The fix.** XOR forward error correction — `protocol.fec_packets` and
`Reassembler._repair`. One parity packet per 7 fragments recovers any single loss
in that group, taking per-group survival from 0.99⁷ = 0.932 to 0.997. Two losses
in one group remain unrecoverable; that is the trade XOR makes against
Reed–Solomon, which costs far more CPU. A short refresh wave
(`gop_seconds = 0.5`, was 2.0) bounds recovery time when XOR cannot repair,
because with intra-refresh the GOP length *is* the recovery time.

**Measured at 1% loss after the fix, 600 frames, 720p:**

| | before | after |
|---|---|---|
| frames displayed | 53.8% | **99.33%** |
| frames lost | 103 | **4** |
| decode errors | 110 | **0** |
| fragments repaired by parity | — | **103** |
| measured bitrate | 12.0 Mbit/s | 12.0 Mbit/s |

Cost of carrying parity: **+16% packets** (17,793 vs 15,316 for 600 frames) and
no measurable latency — in a single back-to-back run the clean link and the
1%-loss link both returned 35.0 ms p50, which is also the clearest evidence that
repair happens inside the frame deadline rather than by delaying playout.

On a clean link every parity packet is unused by definition; the reassembler
reports those as `parity_unused`, not as late fragments.

### Outstanding: the iOS client has no FEC path

`HaloConnection.swift` has the same defect the Python client had — `handle(_:)`
matches `case Halo.tVideo` and lets `T_FEC` (type 3) fall through to
`default: break`, so parity would be silently discarded on the phone. **This is
your first task.** Add `T_FEC` to the video branch and port
`Reassembler._add_parity` / `_repair` from `protocol.py` into
`HaloReassembler.swift`. The FEC header is `!BBBBIHHQI` = 24 bytes: magic, type,
flags, rsv, frameID(4), groupIdx(2), groupSize(2), captureNs(8), frameLen(4),
followed by 1180 parity bytes. XOR is over each fragment zero-padded to 1180
bytes; the repaired fragment is truncated using `frag_len(frameLen, idx, count)`.
Then regenerate `protocol_vectors.json` to cover FEC packets and extend D1 to
check the parity round-trip. Until this lands, the phone will behave like the
53.8% row above on any lossy Wi-Fi.

If 1% loss is still not enough headroom in the field, the next step is
Reed–Solomon (recovers multiple losses per group) — but measure first.

### Already fixed and verified

`force_keyframe()` set `frame.pict_type = "I"`, but PyAV 18 requires the
`PictureType.I` enum, so every call raised `TypeError: an integer is required`
and killed the host process. Fixed and verified: with intra-refresh off a forced
IDR is produced (`is_key=[True]`); with it on the request is counted only, since
x264 emits no IDRs in that mode.

---

## 8. Scope discipline

Do not add features. Do not change the wire format without regenerating
`protocol_vectors.json` and re-running D1. If something cannot be made to work,
say so with the error output rather than substituting a mock, and never report a
test as passing unless you ran it and saw it pass.

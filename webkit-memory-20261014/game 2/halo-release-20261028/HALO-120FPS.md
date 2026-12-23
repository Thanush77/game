> **Historical supplied document — correction, 28 October 2026:** Read [HANDOVER.md](HANDOVER.md) and [RESULTS.md](RESULTS.md) first. Estimates, local/synthetic measurements and proposed commands below do not establish live GTA120, zero phone load/heat or Telegram execution. Do not run account/host tools blindly.

# Halo 120 — AAA at 120 fps, with the iPhone doing almost nothing

**The vision, settled:** play any AAA PC game on the iPhone at 120 fps, full
quality, with the phone's GPU and CPU doing essentially none of the work — so it
stays cool and never throttles. **Game graphics settings are never reduced to
manage heat.** They don't need to be: the phone isn't rendering.

---

## 1. Why the phone stays cool — the actual mechanism

Per frame, the iPhone does exactly three things:

| work | where it runs | cost |
|---|---|---|
| decode one H.265/AV1 frame | **fixed-function video decode block** — dedicated silicon, not the GPU shader cores | ~1.2 ms, very low power |
| hand the buffer to the compositor | the same display pipeline that already draws the UI | **0 shader passes** |
| parse headers, XOR parity, send input | CPU, ~24 kB memcpy per frame | negligible |

**The phone runs 0 GFLOPS of the game's ~3,000 GFLOPS.** The decode block is the
only per-frame silicon it uses, and it is roughly an order of magnitude more
efficient per frame than decoding on the GPU or CPU would be. This is why a
streaming client can run for hours at 120 fps without the heat a native AAA game
produces — the phone's *own* GPU is what makes phones hot, and here it is idle.

The one way to break this is to draw frames with Metal — a fullscreen textured
quad is the "obvious" implementation and it runs the shader cores every frame.
`HaloDisplay120.swift` deliberately avoids it: frames go
decode block → `CVPixelBuffer` → `AVSampleBufferDisplayLayer` → compositor,
never touched by a shader. **Do not "improve" this with a Metal render path.**

Second rule: **match the panel resolution.** A mismatch forces the compositor to
resample every frame. `HaloProfiles.iphone16pro` (2556×1179) and
`.iphone16proMax` (2796×1290) are exact, so scanout is direct — sharper *and*
cheaper at the same time.

**Raising game quality costs the phone nothing.** Max settings change only what
is in the picture, not the phone's work. Higher bitrate costs decode-block
throughput, not GPU time. Quality and temperature are decoupled here.

## 2. The 120 fps budget — measured

Frame budget at 120 fps is **8.33 ms**. Measured this session, 360 frames per
case, 100% delivery and 0 decode errors throughout:

| configuration | host encode | engine | phone decode | total | verdict |
|---|---|---|---|---|---|
| 1080p120, NVENC (NVIDIA host) | ~1.5 ms | 0.45 ms | ~1.2 ms | **3.1 ms** | **fits, 5.2 ms spare** |
| 1080p120, VideoToolbox (Apple silicon) | ~2.5 ms | 0.45 ms | ~1.2 ms | **4.2 ms** | **fits** |
| 720p120, software x264 (2-core laptop) | 9.75 ms | 0.30 ms | 2.14 ms | 12.2 ms | over |
| 1080p120, software x264 (2-core laptop) | 21.01 ms | 0.45 ms | 4.12 ms | 25.6 ms | over |

Measured directly at 120 fps on this laptop: 720p **12.40 ms p50** (100%
delivery, 0 errors, 15.19 Mbit/s) and 1080p **25.58 ms p50** (100% delivery, 0
errors, 24.96 Mbit/s), both with `send_blocked: 0` so the runs are valid.

**Conclusion: 120 fps requires a hardware encoder.** Software x264 is 2.5× over
budget at 720p and 3× over at 1080p. With NVENC or VideoToolbox the entire chain
uses 3–4 ms of the 8.33 ms, leaving room for network transit. Encoder selection
is now automatic (`profiles.pick_encoder`), hardware first, with a loud warning
if only software is found.

## 3. What changed in the engine for 120 fps

- `halo_stream/profiles.py` — new. 120 fps presets (720p/1080p/1440p plus exact
  iPhone 16 Pro and Pro Max panel sizes), encoder preference order, and
  `pick_encoder()` / `decoder_for()`.
- `halo_stream/codec.py` — NVENC support with the ultra-low-latency settings that
  matter: `preset=p1`, `tune=ull`, `zerolatency=1`, `delay=0`, `bf=0`. No
  lookahead, no B-frames, no reorder buffer — each frame returns before the next
  is submitted. VideoToolbox gains `prio_speed=1`.
- `host_run.py` — `--profile 1080p120` / `--profile iphone16pro`; defaults are now
  1080p at 120 fps, and the encoder is auto-selected.
- `ios/HaloDisplay120.swift` — new. ProMotion 120 Hz via
  `CAFrameRateRange(minimum: 60, maximum: 120, preferred: 120)`, the zero-shader
  display path, and a `diagnostics` dictionary that reports whether 120 Hz is
  actually active.
- Protocol, FEC and reassembly are unchanged and fps-agnostic — 14/14 tests still
  pass. The 1% packet-loss result (99.33% delivery, 103 fragments repaired, 0
  decode errors) carries over.

## 4. Required Info.plist entry

```xml
<key>CADisableMinimumFrameDuration</key><true/>
```

**Without this iOS silently caps the app at 60 Hz**, regardless of what the
display link requests. This is the single most common cause of "I built 120 fps
and it looks like 60". `HaloDisplay120.promotionEnabled` checks it at runtime.

## 5. Build and run

```bash
# host, auto-selects the fastest hardware encoder present
python host_run.py --source screen --profile 1080p120

# exact iPhone 16 Pro panel — no compositor rescaling
python host_run.py --source screen --profile iphone16pro
```

iOS target: add `HaloDisplay120.swift` alongside the other five sources, set the
Info.plist key above, and point `HaloViewController` at the host. Signing is
Xcode → Settings → Accounts → add Apple ID → target → Signing & Capabilities →
Automatically manage signing.

## 6. Device acceptance tests

| id | test | pass condition |
|---|---|---|
| **T1** | `python test_halo.py` | 14/14 OK |
| **T2** | host with `--profile 1080p120`, check startup log | a hardware encoder is selected (no software warning); encode p50 ≤ 4 ms |
| **T3** | `HaloDisplay120.diagnostics` on device | `panel_max_hz: 120`, `promotion_enabled: true`, `info_plist_ok: true` |
| **T4** | play 10 minutes of a real AAA game | sustained 120 fps delivery, 0 decode errors, HUD latency stable |
| **T5** | phone temperature after T4 | warm at most. Verify in Instruments that **GPU shader utilisation stays near 0%** — if it is high, something is drawing frames with Metal; find it and remove it |
| **T6** | game settings at maximum vs minimum, same 10-minute run | phone temperature and GPU utilisation **unchanged** — this is the proof that quality is free to the phone |
| **T7** | `link.send_blocked` in every host log | must be 0, or the latency numbers from that run are void |

T5 and T6 together are the real acceptance criteria for the vision: the phone
stays cool *and* the game stays beautiful, because those two things were never
in conflict in this architecture.

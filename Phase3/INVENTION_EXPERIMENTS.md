# Implemented experiments and outcomes

## Experiment1: control lease and transition coalescing

Hypothesis: keep changed controls and release while avoiding identical30Hz
messages. Implementation: `InputPacer.swift`; a monotonic0.5s heartbeat plus an
optional0.8s host lease. Same30Hz poll remains; fewer timer wakes is not claimed.

Synthetic60s trace:1800→120 packets; all changes retained; maximum heartbeat
gap0.5s. Real Mac loopback:1311→85 packets. Physical iPhone:1196→80 packets,
93.31% reduction; all4241 frame/input stamps matched
across paired streams. Both host runs recorded806 movement steps. Manual
coalesced mode recorded268 actual touch events and238 movement steps.

Black-box stale input test: keep the pipe open and send one held input, with
no refresh. Ordinary mode produced118 movement steps over2s; the leased mode
produced46 and stopped movement. Hardware encoding remained active and no
worker failure occurred. The safety test exercises the real compiled worker.

Outcome: VERIFIED packet savings and bounded stale-hold behavior for this
workload; EXPERIMENTAL total performance. The720p adaptive run had worse video
cadence/latency and higher worker encoder time. Do not enable by default or
claim power savings. Test controlled repeats and a lower worker profile;
consider binary media framing separately from packet pacing.

## Experiment2: decoded-pixel lineage witness

Hypothesis: an in-band stamp can expose frame/input metadata that no longer
matches the actual compressed video. Implementation: `PixelWitness.swift`,
worker64-cell overlay, Mac probe and iPhone luma sampling. Frame/input IDs are
16-bit modulo counters plus CRC16 and magic. This is a diagnostic integrity
check, not adversarial attestation or a game-input/physical-display proof.

Mac positive:4955 frames matched through actual Metal/H264/TLS/HWdecode.
Phone positive:4241 matched in paired720p runs; manual test2257 more matched.
Mac negative control: change exactly one frame header without changing the
H264 pixels; exactly one mismatch detected among598 decoded frames in the first
control. The revised probe's controlled-error exit repeats that detection among
594 frames without an unhandled exception. A single-bit synthetic sweep also
rejects all64 flipped positions, and modulo rollover is checked.

Outcome: VERIFIED at these resolutions/routes. No observed mismatches in
positive runs. It does not establish screen photons, arbitrary game's use of
input, or novelty over existing watermark/checksum methods. Keep validation
sampling and overlay off in the normal app. Test crop/scale/bitrate extremes
and larger IDs before a production diagnostic design.

These are functioning executable experiments with both positive and negative
controls. They do not create hardware resources from storage or establish AAA
compatibility. See INDEPENDENT_IDEAS for the other ranked hypotheses.

## Smaller development profile

A subsequent640×360 coalesced stream on the physical iPhone delivered
2371 decoded/stamp-verified frames, 59.721Hz sample
cadence and 49.515ms input-to-decode p95. The host recorded
zero busy-frame skips and hardware encoding; the phone used hardware decode.
All stamps matched. This is a separate quality profile, not a like-for-like
causal coalescing comparison or satisfaction of720p60. It is a practical
development fallback while the720p worker bottleneck remains unresolved.

# Performance report — measured scopes

| Test | Result | What it means |
|---|---:|---|
| Mac original software guest,3000 frames |0.0736ms mean/frame| CPU interpreter plus160×90 software canvas; unpaced, not displayFPS |
| iPhone original guest,16s |59.936Hz computation cadence|959 timer-driven frames; no photon/scanout measurement |
| iPhone guest median /p95 /max |0.0644 /0.1046 /0.2570ms| Guest step only, excludes CGImage/UI presentation |
| iPhone whole-process CPU |7.821% of one core| getrusage(user+system)/wall; not GPU or whole-chip utilization |
| Mac loopback baseline/adaptive decode cadence |58.77/60.13Hz| Actual HW decode callbacks, not physical FPS |
| iPhone720p baseline/adaptive sample decode cadence |57.74/50.57Hz| Derived from first/last periodic sample deltas |
| iPhone720p baseline/adaptive input→decode median |47.39/61.52ms| Client timestamp echoed after server input sampling; excludes photons |
| iPhone720p baseline/adaptive input→decode p95 |84.88/170.75ms| Different sample populations; no causal speedup claim |

The720p phone comparison used the same original Arena, host binary, TLS path,
40s scripted trace and diagnostic overlay. Control packets fell1196→80 while
all4241 pixel stamps matched. The adaptive run's host encoder median rose
22.60→31.96ms, p95 rose46.95→83.28ms and skipped busy frames rose45→144.
This demonstrates deterioration in the worker pipeline during that run;
background/thermal/order effects were not controlled, and cause is not proven.
The optimization is not enabled by default. Packet reduction alone is not a
latency or energy improvement. Actual simulation movement steps were806 in
both runs, supporting held-control delivery at this test's coarse level.

Hardware H264 was required and queried at each end. Wi-Fi/LAN and loopback are
separate classes. 720p60 on iPhone and1080p60 remain unqualified; neither is
established by a60Hz timer target or a short local decode cadence above60.
The low-resolution fallback, if present in Evidence, is a separate quality
profile and cannot satisfy a720p criterion.

Final positions of the959-frame phone guest match an independent integer
position recurrence. Exact register/memory/pixel cases and fault rollback
are checked in the7-test suite. No game-GPU percentage or Windows/GTA FPS was
measured. Results are from short development runs, not five-hour stability.
Raw original values are preserved in Evidence; BENCHMARKS.csv labels each scope.

## Smaller development profile

A subsequent640×360 coalesced stream on the physical iPhone delivered
2371 decoded/stamp-verified frames, 59.721Hz sample
cadence and 49.515ms input-to-decode p95. The host recorded
zero busy-frame skips and hardware encoding; the phone used hardware decode.
All stamps matched. This is a separate quality profile, not a like-for-like
causal coalescing comparison or satisfaction of720p60. It is a practical
development fallback while the720p worker bottleneck remains unresolved.

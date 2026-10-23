# Measured performance — 2026-10-23

Physical native Arena control: 176.386 active seconds, frame interval median 16.668 ms and p95 16.743 ms. Sampled physical footprint 60,671,792–62,113,584 bytes; every sample nominal thermal. User-driven movement and clean exit are recorded. This local-rendering workload does not measure the target thin-client architecture, battery consumption, CPU/GPU utilization or GTA performance.

Mac release simulation, 120 measured ticks after warmup:

| Bodies | Median update ms | p95 update ms |
|---:|---:|---:|
| 180 | 0.0029 | 0.0029 |
| 1,000 | 0.0144 | 0.0150 |
| 10,000 | 0.1154 | 0.2086 |
| 50,000 | 0.5978 | 0.7997 |
| 100,000 | 1.1217 | 1.4398 |

Each final state equals its replay. These simple integer-body updates are not a model of AAA game physics. The Mac is a 2-core Intel MacBook Air with 8 GB RAM and UHD Graphics 617.

The neighborhood prototype matches brute force for all test queries and achieves 21.75× median speed ratio over five paired samples, including index construction. State deltas use 3,944 versus 13,530 bytes at 180 objects, and 210,164 versus 746,689 bytes at 10,000 objects, with exact reconstructed state digests. They remain prototypes for appropriate multi-query/state-transfer workloads.

The initial real 1280×720/60 Metal/H264 producer test encoded 285 frames in 5 s, hardware encoder confirmed, zero failures, four busy-frame skips. Encode completion median 22.55 ms and p95 25.08 ms. A simultaneous Xcode build makes this a shared-host control; repeat with the build lane idle before using timing as a baseline.

Physical thin-client touch run on satisfied Wi-Fi: 2,322 decoded and enqueued
1280×720 frames in a 40 s bounded client session; zero decode failures,
certificate pin/hardware decoder confirmed, 221 real touch events and
acknowledged input 1,195. User confirms video, sound and touch-driven movement.
Input-send-to-decode median 37.546 ms, reported p95 56.736 ms. This callback
metric excludes physical presentation; it is not input-to-photon latency.
The earlier batched-input run's two-sample percentile calculation was flawed;
the new tested summary uses a conventional median and nearest-rank p95.

The earlier 30 s authored stream encoded/decoded/enqueued 1,750 frames with
zero host failures, first decode 0.442 s after TLS readiness. Phone samples
23,693,104–34,146,120 bytes, all nominal. The Mac reported fair thermal state.
These short, simple original-game runs do not qualify AAA performance, five-hour
thermals, battery consumption or 10% CPU/GPU work. The 320×180 hardware encoder
profile failed a real test and remains unqualified; 640×360/30 input/pause/resume
and 1280×720/60 streaming have executed successfully.

Final v15 user session: 964 decoded/enqueued frames, 481 echo samples,
median 37.840 ms and p95 55.329 ms, 11 audio playback callbacks and zero decode
failures. Host confirms actual input movement and pause/resume. `durationSeconds`
in host receipts is the configured session cap; user exit can end earlier.

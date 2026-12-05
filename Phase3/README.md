# HALLOW Phase3 — measured software engine and streaming experiments

The original software guest now runs on the physical iPhone after an actual
Telegram upload/cache-eviction/download/hash-verification cycle. The native
interpreter is bundled; Telegram stores the guest. Its processor is identified
explicitly. This is an original small ISA/2D workload, not Windows or GTA.

- iPhone: 959 computed frames / 16.000s;
  guest frame p95 0.105ms; whole-process CPU
  7.82% of one core; end thermal nominal.
- Live Telegram: 420 bytes, exact SHA256 match, disposable TDLib copy
  absent before download, 0.366s download. Existing account preserved.
- Physical iPhone streams: 1196 → 80 input
  packets (93.31% fewer), 4241
  decoded frame stamps verified, zero mismatches. Both required hardware decode.
- The second720p run had worse encode/delivery latency; coalescing remains
  experimental and disabled by default. No phone-energy benefit is established.
- Mac loopback: 4955
  valid stamped frames; an injected wrong header was detected exactly once.
- Seven Swift core checks,55 local storage/service checks,3 TLS security checks,
  3 real hardware-host regressions and a black-box stale-input lease control pass.

User confirms movement, sound, Pause/Resume and Exit on the updated stream.
Fresh manual telemetry independently records268 touch events and238 movement
steps; its bounded session ended by deadline and records zero pause/resume
messages, so the user's full control report is distinct from those counters.
No automated finger gestures were injected.

## Reproduce

From the repository root, check `Reports/local/wine-pipeline.log` and running
build processes first; use one build lane and2 threads/jobs only.

```sh
swift test --package-path Phase3 -c release -j 2 --disable-index-store
swift run --package-path Phase3 -c release -j 2 halo-bench
python3 Scripts/build_hallow_video_host.py --output /tmp/halo-worker-new
python3 Phase3/Scripts/build_probe.py --output /tmp/halo-probe-new
.venv/bin/python Phase3/Scripts/benchmark_stream.py --producer /tmp/halo-worker-new --probe /tmp/halo-probe-new --directory /tmp/halo-stream-new
.venv/bin/python Phase3/Scripts/benchmark_stream.py --producer /tmp/halo-worker-new --probe /tmp/halo-probe-new --directory /tmp/halo-fault-new --duration 10 --negative-control
.venv/bin/python Phase3/Scripts/test_input_lease.py --producer /tmp/halo-worker-new --report /tmp/halo-lease-new.json
PYTHONPATH=CloudGaming/server .venv/bin/python -m unittest discover -s CloudGaming/server/tests -t CloudGaming/server -v
```

`Package.swift` is independent of the historical Windows laboratory and third
party game runtimes. The worker needs real macOS Metal/VideoToolbox hardware;
TLS harness uses existing Python cryptography. No unavailable external GPU is
silently substituted. Choose fresh output paths and preserve previous evidence.
The iOS integration reuses the configured HALLOW development project, signing
and TDLib build; see [IOS_IMPLEMENTATION](IOS_IMPLEMENTATION.md). Do not ship
that research bundle as the completed App Store product.

## Read the results

[Final answers](FINAL_VERDICT.md) · [Performance](PERFORMANCE_REPORT.md) ·
[Experiments](INVENTION_EXPERIMENTS.md) · [Architecture decision](ARCHITECTURE_DECISION.md) ·
[Next work](NEXT_ENGINEERING_STEPS.md) · [Test matrix](TEST_MATRIX.md).

All required mission reports live here. `MISSION.md` preserves the supplied
brief. `HALO_CAPSULE_IMPORT.md` explains historical lab reuse. Evidence contains
sanitized JSON, source/binary hashes and separated hardware/test classes.
Account identifiers, session keys, TLS keys/tokens, TDLib paths and device
serials stay in private ignored storage. No paid resources were provisioned.

The additional640×360 fallback passes media/stamp correctness at about59.72Hz
decode sample cadence; the720p60 acceptance remains open. See Evidence/low-profile-summary.json.

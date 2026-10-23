# Implemented research experiments — 2026-10-23

These are HALLOW engineering experiments, not claims of patent novelty.
Each has an executable implementation, a correctness control and measured limits.

| Experiment | Implemented hypothesis and control | Observed result | Decision |
|---|---|---|---|
| Stable neighborhood index | Group bodies in a deterministic grid; compare every query with brute force, including index-build cost | 10,000 bodies, 512 queries, five paired samples: 21.75× median time ratio, identical answers | Retain for repeated spatial queries; not yet integrated into the current simple game update |
| Hash-bound state delta | Encode only changed fixed-width fields against a named baseline; reconstruct and compare exact target digest | 180 bodies: 3,944 vs 13,530 JSON bytes; 10,000: 210,164 vs 746,689; wrong baselines and malformed packets rejected | Retain for checkpoints/task state; it does not replace video on the thin-client phone |
| Verified immutable chunks | Fetch missing SHA-256 chunks, validate whole resources and atomically activate a version; compare with full fetch | 4 MiB resource: resumed fetch 1 MiB; one-chunk update 64 KiB, exact reconstruction and rollback | Retain package core; results use in-memory transport plus local disk, not a measured Telegram speedup |
| Storage-centered leased workers | Content-addressed tasks and authenticated bounded worker messages; compare 1/2/4 processes and verify exact answers independently | 13 runs; crash/stall requeue and wrong/duplicate rejection pass; two processes outperform four on the dual-core Mac | Retain experimental scheduler; physical distributed/TLS transport remains unqualified |

Evidence: `Reports/local/hallow-mission-20261023/mac-benchmarks.json`,
`worker-benchmarks.json` and corresponding tests. Implementations are in
`PCGameRuntime/Core/Arena`, `Core/Packages` and `Experiments/HallowCompute`.
The simple simulation timings do not reproduce the historical Windows engine.

The central Telegram invention remains an integration objective: verified
engine/game packages plus provider-approved persistent CPU/GPU game workers,
with a video/input session to HALLOW. Cocoon is a real candidate to investigate,
but audited AI inference support is not evidence of game execution support.

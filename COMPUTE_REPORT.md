# Actual execution hardware

2026-10-24 continuation confirms no remote GPU machine is available. Worker-side
preparation/recovery passes 40 service tests with explicit Telegram/Sunshine
doubles. A local-file fixture gateway prepares the earlier Telegram-restored
engine, reuses its cache, repairs one corrupted64KiBpart, then actually runs the
exact binary on this Mac:90hardware frames,0host failures. No iPhone, live
Telegram session or provider resource was used in this additional run.

| Workload | Actual execution location | Result |
|---|---|---|
| Native Arena control | iPhone A19 Pro CPU/Metal GPU | Physical input/display/audio/lifecycle pass; diagnostic only |
| Swift simulation/codec/CAS benchmarks | This Intel Mac CPU and local disk | Correctness and measurements recorded |
| 1/2/4-worker experiment | Separate processes on this one Mac CPU | 13 runs verified; not multiple physical machines |
| Metal/H264 producer | Intel Mac CPU, UHD Graphics 617, confirmed hardware encoder | Physical phone receives video/audio and controls the remote player |
| Telegram level test | Telegram supplies stored data; iPhone does networking/hash verification | Storage pass; no game computation claimed |
| Restored engine artifact | Retrieved from Telegram, run on Intel Mac CPU/Metal/H264 | Exact sealed binary hash, real 85-frame execution; not Telegram CPU/GPU |
| Cocoon | External confidential-compute GPU workers described by official source | Source audit only; no HALLOW execution tested |

Worker medians over three 5,000,000-integer runs: 1 worker 0.86574 s, 2 workers 0.66412 s, 4 workers 0.77294 s. Two workers are strongest on this limited Mac; oversubscribing four workers is slower than two. Measurements include process startup, coordination and verification. Crash and timeout tests each requeue once; wrong and duplicate results are rejected without changing the exact aggregate.

Each stored task is bounded, content-addressed and HMAC authenticated to explicitly launched local workers. The worker executes a real loop; the coordinator independently verifies the closed-form answer. Process pipes are not a qualified encrypted network. HaloMesh's TCP results now require the current random lease, actual connection and exact expected answer; its transport still needs TLS/worker authentication for external deployment.

Cocoon is the concrete Telegram-associated compute candidate. Its audited public request validator exposes inference, and standard workers start vLLM/SGLang. Existing interfaces do not establish persistent game sessions, arbitrary CPU executables, graphics/encoding support or HALLOW worker approval. [Pinned audit](Reports/cocoon-capability-20261023.json), [compute plan](Docs/TELEGRAM-COMPUTE-PLAN.md).

The Mac's original-game stream is a real thin-client control. It is not an AAA
GPU worker. The GTA ZIP is present locally, but no suitable remote GTA worker
is configured and the Mac has approximately 1.9 GB free. Strengthening software
does not allocate additional physical CPU/GPU capacity. Qualify actual game
hardware, supported runtime, storage, network and encoder before enabling GTA.

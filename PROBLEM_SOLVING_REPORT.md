# Repairs and evidence — 2026-10-23

2026-10-24 worker continuation adds 40 passing service tests. Reproduced
same-size extracted-asset corruption as a failing negative control, then repaired
it with verified extraction receipts. Other repairs independently bound/hash
download writes, recheck actual disk ranges, reject bad archive paths/CRC and
expanded-space overflow, preserve saves across download/validation/commit
failures and retain recovery data after failed rollback. No-worker requests
return503immediately. Corrected the separate service certificate generator's
server-auth usage/private-key creation, validated against real Apple SSL policy.

Actual local engine preparation/cache/one-part repair/execution passes with
90hardware frames and0failures. Gateway is a local file fixture; no live
Telegram worker/GTA deployment is implied. Full evidence and limitations are
in `Reports/hallow-worker-20261024` and `CloudGaming/server/README.md`.

| Observed failure | Concrete repair | Verification / remaining limit |
|---|---|---|
| Adding a second CLI file conflicted with `@main` in `main.swift` | Rename entry file to `RuntimeTool.swift` | Swift suite and release CLI benchmark build pass |
| Native Arena drew correctly but received zero touches | Place an explicit SwiftUI gesture surface over the renderer | Physical 273 touch events, 216 movement steps; user confirms movement and controls |
| Session could re-enter a launch task after SwiftUI condition changes | Guard one-time automated startup and rebind renderer state explicitly | Later builds compile; these were hardening changes, not established causes of the original touch failure |
| Telegram validation could start before Saved Messages UI lookup completed | Resolve account/private chat directly after authentication; add safe stage/error receipts | Storage-only fresh level download passes; earlier generic error alone does not prove causality |
| Uploaded engine retained an external local upload source and stale TDLib completed metadata | Retire only generated export after remote completion; inspect actual TDLib path absence; clear stale latest receipts and identify attempts | Cold 297,088-byte restore passes; sealed restored engine renders/encodes on Mac |
| HaloMesh accepted results without proving the current assignment and exact answer | Bind leases to actual connection, random session/token and deadline; independently verify bounded sum | 26 tests pass, including wrong, duplicate and stale results |
| Mac producer failed Swift type checking on complex expressions | Use typed audio buffers and explicit Data copies | Real Metal rendering/hardware H264 output generated |
| Phone waited without a useful transport error | Record safe TLS/POSIX code and actual network path | Physical report establishes satisfied Wi-Fi and TLS -9808 |
| Test TLS certificate passed Python but failed Apple SSL policy | Add server-authentication EKU and explicit leaf usage constraints | Apple trust policy accepts corrected certificate, rejects wrong host; physical TLS pin/hardware decoding confirmed |
| Bursts of compressed frames overflowed the decoder allowance | Pause TCP receive at bounded hardware decode capacity; retain compressed reference order; bootstrap one display frame | Physical video/audio/touch streaming passes with zero decode failures |
| Worker buffered input until a large pipe read filled | Use immediate POSIX pipe reads | Real hardware regression with open input pipe passes; physical echo median ~38–43 ms rather than delayed bursts |
| Two-sample timing p95 could be lower than reported median | Central tested summary with arithmetic median and nearest-rank p95 | Small-sample and 100-sample boundary tests pass |
| Root-opened stream Exit stopped media but did not return to a library | Explicit root exit callback plus sheet dismissal for library-opened sessions | User confirms return to HALLOW GTA library on appv15 |
| Build source changed while compilation was active | Source seal rejected appv10; discard without installing and rebuild frozen appv11 | appv11 source hashes/signature pass; appv12 uses a fresh freeze |

User observations are preserved chronologically. The first “movement and sound”
answer was corrected to sound-only, then later touch movement was confirmed
after the gesture repair. No earlier answer is used to claim a passing test.

Account/session data, games and saves were preserved. Only explicitly named
synthetic document caches and generated test exports are eligible for eviction.
No genuine errors were hidden or reclassified as successful game execution.

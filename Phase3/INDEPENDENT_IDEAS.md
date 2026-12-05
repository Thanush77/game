# Additional engineering ideas and ranking

These are HALLOW integration hypotheses built from established techniques.
No novelty/patent/world-first conclusion is made. Scores are engineering
judgment: feasibility, impact, differentiation, cost and effort (5 is best).
The eight proposed ideas in MISSION.md remain separate prior inputs.

| Rank | Additional idea | F/I/D/C/E | Why this order |
|---|---|---|---|
| 1 | Control lease and transition coalescing | 5/4/2/5/5 | Measurable now; unchanged controls need few packets |
| 2 | Pixel/input lineage witness | 5/4/3/5/4 | Detects misleading successful metadata paths |
| 3 | Decoder-first worker admission | 4/4/3/4/3 | Avoids expensive allocation for unusable client paths |
| 4 | Save publication escrow | 3/5/3/4/2 | Protects progress across crashes and competing sessions |
| 5 | Reproducible compatibility failure capsules | 4/3/3/5/3 | Makes unexplained launch failures reproducible |

## 1. Control lease and transition coalescing — IMPLEMENTED

Principle: send changed axes immediately on the next input poll, otherwise send
a 0.5s heartbeat; expire held movement after a 0.8s host lease. Hardware: phone
or Mac client and ordinary worker. Public networking APIs; no extra permission.
Benefit: less packet/JSON work. Risks: jitter can expire a valid hold; the timer
still wakes at30Hz. Falsify with press/hold/release, clock errors and stalled
links: any lost transition, stale hold, or no packet reduction fails. Low
complexity. Works around streamed unmodified games; no game source needed.
This is more specific than selecting a compute router or changing graphics.

## 2. Pixel/input lineage witness — IMPLEMENTED

Principle: render frame ID and sampled-input ID plus CRC/magic into an 8×8
binary patch, read the luma plane after actual H264 decode, and compare metadata.
Hardware: worker renderer/encoder and client decoder. Public pixel-buffer APIs;
keep this validation-only to avoid permanent display/CPU cost. Benefit:
distinguish an actual moving media pipeline from a successful packet counter.
Risks: compression/scale/crop can destroy bits; stamp is a diagnostic, not a
cryptographic remote-attestation system or photon measurement. Falsify with
real lossy video and a one-header corruption. Medium complexity. Works in an
authorized overlay around unmodified games; does not prove the game consumed
input. It is not the proposed StateCast scene reconstruction.

## 3. Decoder-first worker admission — HYPOTHETICAL

Principle: validate required hardware decode, codec profile, display readiness
and a short authenticated probe before reserving expensive per-title GPU time.
Hardware: lightweight admission service, phone and pool of actual workers.
Store/privacy handling follows the normal stream path. Benefits: fewer failed
billed sessions. Risk: probe passes but real resolution/codec fails. Test:100
valid and intentionally incompatible clients, measure allocation-seconds saved
and false acceptance. Medium complexity. Works with unmodified streamed games.
Unlike general routing, this changes when scarce resources are reserved.

## 4. Save publication escrow — HYPOTHETICAL

Principle: session lease plus a two-phase versioned save publication; retain
last known good and pending bytes until durable Telegram acknowledgment.
Hardware: service disk/DB and authorized storage. User data stays scoped and
consented. Benefit: fewer lost/conflicting saves. Risk: stale leases or a bad
restore may overwrite progress. Test: inject crashes at every publication step
and two concurrent restores; require exact latest acknowledged version and
recoverable pending bytes. High complexity. Applicable to permitted save files
of unmodified games, with per-title profiles. Existing pending-save code is a
foundation, not evidence that the escrow protocol is complete.

## 5. Reproducible compatibility failure capsules — HYPOTHETICAL

Principle: record runtime hashes, OS/graphics/codec capabilities and a reduced
legal API/instruction reproducer at the first failure. Do not include the
user's commercial assets or credentials. Hardware: real target and CI host.
Export only an explicit redacted diagnostic with consent. Benefit: distinguish
CPU semantics, missing Win32 API, shader and loader failures quickly. Risk:
reduction fails or captures private material. Test: seed five independent
failures and reproduce each on a second clean host from the capsule alone.
Medium complexity. Diagnoses unmodified games but does not add compatibility
by itself. This is an executable failure-reduction tool, beyond a title list.

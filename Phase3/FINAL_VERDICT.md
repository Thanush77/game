# Final verdict for this engineering phase — 2026-10-24

The original bounded software engine, actual Telegram-backed guest loading,
physical iPhone execution and two measured streaming experiments now work.
The full AAA/App Store product is unfinished. This is an engineering milestone,
not a Windows/GTA compatibility or zero-energy demonstration.

| # | Question | Classification and answer | Evidence |
|---|---|---|---|
|1|Does HALLOW launch on a physical iPhone?|VERIFIED: existing identity, updated development build20261024180101|build.json; device guest and stream receipts|
|2|Real interactive graphics?|VERIFIED: actual worker Metal/H264 video, hardware phone decode and268 manual touch events; original software guest also runs|iphone-stream-manual.json; user-observations.json|
|3|External permitted content?|VERIFIED: original420-byte guest retrieved from Telegram after disposable cache absence|iphone-telegram.json|
|4|Functional Telegram integration?|VERIFIED for this actual TDLib account/transfer; large-title throughput unqualified|iphone-telegram.json|
|5|Engine package/configuration workflow?|VERIFIED bounded original guest loading into bundled runtime; EXPERIMENTAL policy classification; no downloaded replacement native engine or Store approval|HALO_CAPSULE_SPEC; APPLE_POLICY_RESEARCH|
|6|A real game workload?|VERIFIED original Arena gameplay/controls on development worker and phone; not a commercial Windows game|manual/host receipts and user observations|
|7|JIT requirement?|VERIFIED Phase3 guest needs no JIT, debugger or executable guest memory; general Windows compatibility is not established|source/build/device receipts|
|8|Normal App Store distribution?|EXPERIMENTAL architecture; BLOCKED release candidate: supported SDK/tooling, clean target, policy/content/privacy/licensing and service qualification remain|APPLE_POLICY_RESEARCH; IOS_IMPLEMENTATION|
|9|Actual phone CPU/GPU usage?|VERIFIED small guest whole-process CPU7.821% of one core; GPU utilization and streaming CPU percentage NOT MEASURED|iphone-local.json|
|10|Battery and heat?|VERIFIED nominal OS thermal samples during short phone runs; battery energy, temperatures and5h behavior NOT MEASURED|THERMAL_AND_POWER_REPORT|
|11|Additional compute for demanding AAA?|HYPOTHETICAL performance qualification; selected thin-client design explicitly requires actual off-phone game CPU/GPU hardware|ARCHITECTURE_DECISION|
|12|Who supplies/pays?|BLOCKED for service deployment: HALLOW operator must provide capacity; no allocation, subsidy or paid spend exists|COST_REPORT|
|13|Most plausible GTA path?|EXPERIMENTAL: licensed installation on qualified operator Windows/Linux-Wine GPU worker with hardware encoder; current Mac is an original-game control|COMPATIBILITY_REPORT|
|14|Incorrect initial assumptions?|VERIFIED: storage identity is not execution; timer targets are not displayFPS; packet savings are not energy savings; development signing is not distribution approval|actual test boundaries and policy research|
|15|Additional ideas?|HYPOTHETICAL ranking of5 HALLOW integration ideas; novelty not established|INDEPENDENT_IDEAS|
|16|Which were implemented?|VERIFIED control coalescing/lease and decoded-pixel lineage, real positive/negative controls|INVENTION_EXPERIMENTS|
|17|Strongest measured improvement?|VERIFIED93.31% fewer phone input packets; no causal latency or power improvement claimed|iphone-stream-comparison.json|
|18|What cannot be validated here yet?|BLOCKED full-title AAA/runtime support, production WAN/fleet economics, current-SDK distribution, instrumented energy/GPU and5h reliability|TEST_MATRIX|
|19|Biggest product blocker?|BLOCKED: no qualified supported-title execution path that delivers the intended AAA experience under the one-app customer flow; modern release tooling is an independent hard gate|COMPATIBILITY_REPORT; APPLE_POLICY_RESEARCH|
|20|What next?|EXPERIMENTAL plan: clean supported-SDK release target, actual legal3D/Windows compatibility ladder and authorized qualified worker, then exact licensed GTA; controlled energy/latency tests|NEXT_ENGINEERING_STEPS|

Evidence file references above are under `Evidence/` unless they name a report.

The720p phone baseline/adaptive comparison delivered about57.74/50.57Hz decoded
sample cadence. The latter had slower host encoding and more busy skips. A
separate640×360 fallback delivered59.72Hz with zero busy skips and49.51ms
input-to-decode p95. This is a usable development profile, not720p acceptance,
physical screen60FPS proof or evidence for GTA performance.

The user's current full-control confirmation is preserved separately. Fresh
manual telemetry verifies touch/movement, but its bounded window ended by
deadline with0 pause/resume messages. Do not invent corresponding counters;
prior physical observations and fresh real-worker regressions are distinct.

Software now implements a small virtual CPU/memory/2D renderer, and its guest
can reside in Telegram. The physical executor remains explicitly identified.
For AAA with minimal phone game work, the worker path keeps game simulation and
rendering off the phone. No unexplained Telegram processing hardware is claimed.

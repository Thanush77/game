# Architecture decision

Decision: keep one HALLOW app with explicit per-title supported execution
profiles. Use service-operated streaming as the leading AAA/low-phone-work
route; use the bounded local interpreter as a small original-workload research
path. Telegram remains authorized storage in both cases. No paid host is
allocated and no Serverless/Cocoon approval is a dependency of this phase.

| Route | Actual processor | Main benefit | Major unresolved gap | Decision |
|---|---|---|---|---|
| Local interpreter | iPhone CPU plus system compositor | Simple install; no per-session GPU rental | Windows/API/graphics compatibility and energy at scale | Implement original guest; measure |
| Service compute | Operator CPU/GPU and encoder; phone decoder | Removes game simulation/rendering from phone | Qualified affordable hardware, WAN and licensing | Main AAA path; real Mac control exists |
| Hybrid game partition | Phone plus operator host | Possible latency/cost improvement | Requires explicit state interface and correctness proof | Research only |
| File stored in Telegram | No executor implied | Persistence and transfer | Still needs an executing host | Storage layer, not execution mode |

The choice follows measured behavior, not a world-first assertion. Local guest
frame time cannot be extrapolated to GTA. A 60-Hz loopback decoder is not a
60-FPS internet game service. Publisher/source cooperation could make native
ports more efficient than general emulation; no such access is assumed.

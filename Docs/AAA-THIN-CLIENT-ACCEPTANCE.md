# AAA thin-client acceptance contract

The user explicitly requires powerful remote CPU/GPU execution and low phone
power/heat during sessions lasting up to five hours. The existing GTA V Telegram
library is the first AAA compatibility candidate. Arena is a transport control.

The iPhone performs UI/input, encrypted networking, hardware video decoding,
video presentation and audio playback. All game simulation, physics, CPU
translation, asset processing and scene rendering belong to an identified
remote worker. The screen, radio, decoder and battery still consume energy;
zero device workload or guaranteed zero heating is not a physically valid
acceptance claim. More remote compute does not eliminate those costs.

## Worker qualification

- Obtain authorized, persistent game-worker execution with a named operator,
  actual CPU/GPU allocation, supported graphics driver/runtime and hardware
  video encoder. Package storage or AI inference access alone does not qualify.
- Resolve verified Telegram game/engine/save versions into a worker-side cache.
  The existing GTA manifest declares 48,861,697,255 bytes; provision sufficient
  working space, runtime storage and headroom. Do not download this to the
  development Mac's approximately 1.9 GB of free space.
- Exercise the actual game build with normal supported authentication and its
  graphics/runtime dependencies. Test interactive gameplay, loading, saves,
  interruptions and recovery; executable headers do not prove compatibility.
- First qualify 1080p60 before raising resolution/frame rate. Report simulation,
  rendering, encoder queue, frame-time p50/p95/p99, drops and sustained capacity.
  A 60 FPS frame interval is 16.667 ms; powerful marketing labels do not prove
  that the game meets its frame budget.
- Keep capacity/admission limits per worker. Qualify each concurrency level and
  reserve a persistent session; an arithmetic task scheduler is not evidence
  that splitting a game's frame across machines will reduce latency.

## Physical five-hour test

Record the exact iPhone, iOS/app/game/runtime versions, remote hardware and
stream settings. Record ambient conditions, brightness, charging state,
network path and interruptions. Use periodic frame/decode/drop/queue and
thermal samples plus battery/energy measurements. Device thermal state is
coarse; surface temperature needs an appropriate external measurement.

Measure input-to-photon separately from input-send-to-decoder callback timing.
Qualify sustained responsiveness under actual network loss/jitter, background
transitions and server recovery. Retain thermal protection and stop on unsafe
conditions; a stopped session fails the sustained-play requirement.

The five-hour test, AAA worker qualification, live Telegram-associated game
execution and power/temperature guarantees remain unproven. Current short Arena
streaming shows real video/input separation, not an extrapolated five-hour result.

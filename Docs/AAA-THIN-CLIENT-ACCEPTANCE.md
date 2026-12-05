# AAA thin-client acceptance contract

**Historical remote-execution contract, superseded for the current native path.**
The subsequently supplied Invention Plan and creator's one-time Mac-baking
approval select private Telegram storage and native JSNOW execution inside
HALLOW on the iPhone. All native JSNOW work counts toward phone CPU/GPU/power.
Read [current GTA preparation](JSNOW-GTA-PREPARATION.md) and
[verified startup progress](JSNOW-OWNED-STARTUP.md) for the active work and
unfinished acceptance gates. The old28October contract below is retained as
history; it must not be presented as today's execution architecture or proof.

Latest owner direction (28 October 2026) requires **all game execution and
storage exclusively on Telegram**, **120 FPS**, maximum recorded game settings
and low phone heat, with at most10% phone media/control hardware use. External
HALLOW-host substitution, Serverless, added hardware and paid resources remain
excluded. No available Telegram PC-game executor has been identified. Earlier
60-FPS controls are transport evidence only, not current product acceptance.

The28October research proposal for automatic dependency-checked rendering reuse
is an unimplemented hypothesis with close prior art. It does not allocate
execution or supersede these requirements. See game2/HALLOW-RESEARCH-20261028.md.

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
  working space, runtime storage and headroom. Check current free space; do not
  restore the complete game to a development machine without adequate capacity.
- Exercise the actual game build with normal supported authentication and its
  graphics/runtime dependencies. Test interactive gameplay, loading, saves,
  interruptions and recovery; executable headers do not prove compatibility.
- Qualify 120 distinct live gameplay frames/s at explicitly recorded resolution,
  game settings and image quality, through host rendering, encoding, network,
  decoding and actual display. 120 FPS has an 8.333 ms frame interval. Report
  per-stage frame times, p50/p95/p99 pacing, drops, queue age and sustained
  capacity; generated/repeated frames and submitted display buffers alone do
  not establish 120 game frames shown. A 60-Hz screen cannot qualify this target.
- Measure phone CPU and GPU load separately with explicit denominator and
  sampling windows; previous 10% allowance is an unmeasured optimization goal.
  Prefer verified hardware decoding and system video surfaces; bound queues,
  avoid pixel readbacks/CPU color conversion and halt on critical thermal state.
  Any lower-quality/resolution/FPS fallback must be reported as degraded,
  never silently called a successful 120-FPS qualification.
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

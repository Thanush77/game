# Thermal and power report

The local guest used 1.251411 process CPU seconds during
16.000397 wall seconds: 7.821% of one core.
100% on this scale is one fully occupied core. The phone has6 logical CPUs,
which are heterogeneous; this is not a claim about total chip power or GPU load.
The small workload happened to fit below10% on this CPU scale. It says nothing
about unmodified Windows/AAA execution.

Local footprint at end was 22.60MiB. End thermal
state was nominal. Both720p stream runs sampled nominal thermal state on the
phone; the Mac worker ended fair. Public OS thermal state is not a temperature
measurement. No external thermometer or wattmeter was used.
[OS thermal state](https://developer.apple.com/documentation/foundation/processinfo/thermalstate-swift.property).

Not measured: streaming client CPU percentage, GPU utilization, joules,
battery drain, skin temperature, charging effects or five-hour throttling.
Hardware video decoding still consumes energy. No zero-heat or zero-total-load
claim follows from remote game rendering or fewer control packets.

Next controlled test: compare equal-quality sessions with fixed brightness,
network, audio, charge state and initial thermal conditions. Capture approved
Instruments energy/CPU/GPU counters on a supported toolchain, physical energy
where available, temperature and actual display cadence. Run repeated paired
30min sessions before a5h soak. Include baseline video playback, idle app,
local guest and remote game conditions; retain failures and throttle intervals.
Use graceful quality/bitrate reductions when measured thermal pressure rises,
then verify controls and saves survive. Do not upload raw private profiling
or account data to reports.

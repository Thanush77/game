# Game and execution compatibility

| Workload | Mode tested in this milestone | Evidence-based verdict |
|---|---|---|
| Original HALLOW Arena | Native iPhone CPU/Metal/audio | GO for diagnostic workload: visible game, touch movement, pause/resume/exit and audio confirmed |
| Original HALLOW Arena | Mac CPU/Metal/hardware-H264 → physical iPhone thin client | CONDITIONAL GO for bounded test: user confirms video/audio/touch/Pause/Resume and repaired Exit |
| Original HALLOW Arena | Telegram storage | GO for cold exact original-level and remote-engine restore; restored engine actually executes on Mac |
| Bounded arithmetic tasks | Mac local worker processes / HaloMesh TCP | GO for controlled experiments with independently checked answers; not a game engine |
| GTA V | Existing Wine/FEX/DXMT/jsnow research | NO-GO for claiming playable gameplay; preserved loader/compositor/fault evidence does not demonstrate an interactive game session |
| GTA V | Existing HALLOW Telegram library and Mac ZIP | GO for 199 path/size matches and 202 TDLib part lookups; x86-64 PE header samples match; no full integrity/gameplay claim |
| Other PC titles / Android games | Consumer remote-worker flow | INSUFFICIENT EVIDENCE; no compatibility claims |
| Any game on Cocoon | Telegram-associated compute | INSUFFICIENT EVIDENCE; public API source audit only |

The original Arena uses bounded integer physics and original colored graphics
and synthesized audio. It is a legal integration workload, not an AAA benchmark
or evidence that a Windows executable, DRM, launcher or anti-cheat works.

Advanced compatibility requires a real authorized worker with the supported
runtime, owned game content, normal game authentication, correct graphics/audio,
controller mapping, stable saves and independently measured interactive sessions.
Only after that should a title be advertised as supported. Keep compatibility
results tied to exact game/runtime/driver versions and actual hardware.

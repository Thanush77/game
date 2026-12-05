# Compatibility ladder

| Level | Current evidence | Classification |
|---|---|---|
| Original tiny ISA guest | Known register/memory/pixel trace, fuel and malformed-input tests on Mac; iPhone result in Evidence when observed | VERIFIED local core; device receipt separate |
| Original Arena game | Prior physical iPhone native/streaming proof and user-confirmed touch/audio/Pause/Resume/Exit; fresh Metal/H264 loopback | VERIFIED for that original workload |
| Open-source3D game | No new legally distributable3D game executed in Phase3 | BLOCKED by integration/qualification work, not inherently impossible |
| Distributable Windows executable | Historical Wine/jsnow/PE research retained; not requalified as Phase3 App Store runtime | EXPERIMENTAL historical evidence only |
| Licensed lightweight commercial title | No new qualified installation/runtime/session | BLOCKED |
| Exact GTA V edition | Existing files/target descriptors retained; no gameplay observed | BLOCKED |
| Demanding newer AAA | No qualified hardware/runtime/session | BLOCKED |

The original guest implements ten opcodes and software rectangles, not Win32,
x86-64 instruction coverage, D3D11/12, shader translation, launcher services,
DRM/anti-cheat, game audio APIs or storage behavior of GTA. Raising the bytecode
fuel or naming the package an engine cannot bridge those missing semantics.

GTA's earlier JIT-assisted iPhone claim has no reproducible method/benchmark in
this phase. It must not become evidence for a JIT-free App Store path. Preserve
existing development-assisted controls, but keep them out of customer setup.

Most plausible GTA experiment: authorized service-operated Windows or qualified
Linux/Wine hardware with an encoder, actual owned installation and a working
launcher/license flow. Capture real gameplay, input/audio, per-frame durations,
720p60 percentiles, startup/storage and energy. The current Intel Mac has an
original-game development role, little free disk and no qualified GTA runtime.
No commercial assets were uploaded/extracted or protections bypassed.

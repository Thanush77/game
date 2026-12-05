# Local execution architecture

Implemented: `Sources/HaloExperiments/TinyMachine.swift`, `Capsule.swift` and
`../PCGameRuntime/App/HaloPhase3View.swift`. The Swift interpreter is bundled
and compiled ahead of time. It requests no executable guest pages, JIT,
debugger, additional entitlement or private API.

A hashed JSON capsule names the exact original runtime. The guest has eight
Int32 registers, persistent bounded memory, a small fixed-width instruction
set and a BGRA software canvas. Each frame receives clamped controls, executes
with instruction and pixel-work fuel, and publishes only on HALT. Bounds,
invalid opcode, bad branch, or exhausted fuel roll back all guest state.
The reference guest moves an 8×8 player on a 160×90 canvas.

Limits: 64–320 pixels wide, 36–180 high, 1–65,536 memory bytes, 16,384 code bytes,
4,096 maximum instructions per frame and twice the canvas pixel count in
raster work. These are work limits, not a hard real-time scheduler guarantee.
No file, network, native-call or allocation instructions are exposed to guests.
Only the known original capsule is currently offered in the app test.

The iPhone test creates CGImages from software pixels and uses normal system
presentation. UI/compositing and touch handling still use actual phone hardware.
Compute cadence measures timer-driven guest work, not physical screen FPS.

This ISA is not x86, ARM, Windows or Direct3D. Native/retro ports and a genuine
Windows compatibility layer require separate conformance and licensing work.
An interpreter can improve packaging/accessibility; it does not manufacture
AAA compute capacity. This prototype must not replace the existing Wine/jsnow
research or be advertised as GTA support.

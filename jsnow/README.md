# jsnow

**8 November 2026 numerical experiment:** the creator supplied a new software
runtime/CPU-renderer brief. Native Swift numerical state, original interactive
scene, exact shading reuse and Mac/iOS compilation evidence are documented in
[JSNOW-NUMERICAL](../Docs/JSNOW-NUMERICAL.md). This experiment uses physical CPU
hardware, with Telegram optional storage/transport. It is not AAA compatibility,
120FPS,10% phone-load or sustained thermal qualification. Older paths below are
preserved; the default HALLOW title/Play behavior is unchanged.

Experimental native iOS Windows-game runtime for HALLOW. The engine name is
**jsnow**, in lowercase. HALLOW remains the user-facing app.

The first implementation is a native Apple host for the pinned MIT-licensed
Box64 interpreter, commit `ae3412c1bf9179b341996e18b656f11fd145f01e`. It interprets
x86-64 instructions as data without booting Android or generating native guest
code. `CPU/ApplePrototypeHost.c` supplies real Apple allocation, synchronization,
clock and randomness services. Unprovided OS operations report explicit errors.
That Box64 host is an isolated prototype, and is not used for uploaded games.
HALLOW's separately configured native candidate uses the faster existing
checked Blink CPU with the native Windows/Wine/DXMT providers instead.
The downloaded source stays unchanged. A generated `Run` copy now polls the host
deadline every4096 outer instructions; a compile-time helper rename avoids an
ABI collision with Blink. Long REP/helper operations are not preempted by that poll.

CPU checks cover Windows x64 argument passing, integer flags/loops, SSE, AVX,
exact x87 arithmetic, locked XADD and error handling, plus two original Wine
CPU-only exports. They do not establish complete instruction correctness,
Windows process startup, graphics, GTA gameplay, first-frame time or FPS.

Current limits: trusted fixtures only, direct host addresses, serial context,
unprovided CPUID/Windows/Linux services and no complete guest memory fencing.
Do not feed uploaded executables to this prototype. The core's guest execution
permissions are metadata; guest bytes use normal readable/writable allocations.

Build and verify on the Mac:

```sh
python3 Scripts/build_jsnow_cpu.py --platform macos --output <fresh-core>
python3 Scripts/verify_jsnow_cpu.py --core <fresh-core> --output <fresh-check>
python3 Scripts/build_jsnow_cpu.py --platform ios --output <fresh-ios-core>
```

`Scripts/build_jsnow_cpu_probe_ios.py` packages a normally signed isolated
diagnostic after the host check passes. It does not install automatically.
Source seals, exact original Wine input hashes and test scope are in each
result. Initial evidence lives in `Reports/local/jsnow-20261021/`.

First physical qualification: build `20261021053656` passes all 15 CPU groups
on the iPhone with debugger state zero before/after and nominal temperature.
See `device-verification-v2/qualification.json`. The measured 5.805 ms covers
the C verification suite only; it excludes app launch and does not measure GTA.

Next integration gates: establish correct guest memory/addressing and CPU
context contracts, compare against HALLOW's existing CPU backend, connect the
Windows services and native Metal bridge, then qualify actual startup and
sustained gameplay. Native ARM64EC Wine modules also need normal signed iOS
packaging and ABI integration; changing CPU interpreters alone does not supply
that. No performance percentage or 60 FPS guarantee is established.

The next physical integration build (`20261021061336`) passes18 authored PE
checks: the existing strict PE reader feeds jsnow, DIR64 relocations target an
owned image, imported clock calls cross the real native provider ABI, and
GS/TEB/static TLS attach/entry/detach complete. Deadline, invalid import, invalid
relocation, pointer permissions and return-stack failures are checked. Host
wrappers pass ASan/UBSan; the upstream CPU archive is not instrumented. Physical
debugger state is0/0 and temperature0/0. The20ms suite includes an intentional
loop timeout and does not measure Windows/GTA startup.

The same phone build compares identical authored x64 workloads, alternating
order and excluding the first warmup trial. Medians in milliseconds:

| Workload | Box64 direct pointers | Existing Blink checked MMU |
| --- | ---: | ---: |
| Register xorshift | 22.184 | 14.6515 |
| Integer memory | 23.6815 | 19.4165 |
| Packed SSE float | 11.6045 | 6.8195 |

All30 outputs match independent native references. These memory contracts are
different: this is a candidate ceiling check, not equivalent backend or GTA
performance. Even without the missing software-MMU work, this Box64 candidate
is slower on these workloads. Do not replace the checked engine on the promise
of a speedup. Evidence: `windows-device-v2/qualification.json` and `comparison.json`.

Native Windows/Metal reuse is now being checked with the faster existing CPU.
The first presentation replay exposed a native provider lifetime defect:
borrowed device-name/CString objects could die when its autorelease pool ended.
The provider now transfers their lease as required by the checked bridge.
`Scripts/test_native_metal_provider_lifetime.py` reproduces2 pre-fix failures
and passes10 checks after the fix with real Foundation deallocation. Physical
presentation subsequently passed120 real presentations, exact authored pixels
and cleanup (`native-present-device-v2`). Native HALLOW integration now also
displays actual GTA intro pixels from the Telegram-backed game. Its observed
first compositor callbacks were86.8s and73.3s across two configurations/runs;
the first captured frame is black. This does not establish gameplay,60FPS,
an under60-second loading screen or a disconnected cold launch. The game exits
before gameplay. Current v4 addresses a missing original cryptbase.dll/random
service and expands bounded allocation metadata while retaining byte budgets.
See the actual per-build evidence in `hallow-native-device-v*`.

The intended flow remains install/open HALLOW → connect Telegram once → upload
→ Play. Telegram stores originals and HALLOW manages its working cache. No
helper app or manual JIT preparation is part of that product target.

The native CPU fast-path omission is corrected in HALLOW build20261021081039.
It restores the retained signed registry and chunked checked-memory dispatch,
with runtime profiling and per-drawable logging disabled. Actual first
compositor time was47.689s (prior instrumented build85.842s); verified intro
pixels are in `hallow-native-device-v6/frame-900.png`. Intro callback median
was26.06FPS and all reported thermal states were nominal. This is a combined
single-run comparison, not an isolated performance attribution. GTA still
exits before gameplay on an invalid CLFLUSH memory access;60FPS gameplay is
not established. Guest CPU execution remains serialized, with native GPU work
submitted separately. Source provenance: `CPU/Precompiled/README.md`.

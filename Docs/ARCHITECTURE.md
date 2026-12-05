# Local Windows game runtime: initial architecture decision

**Update 2026-09-27:** the [Madeira evaluation](LOCAL-GTA-RESEARCH.md)
supersedes this initial review's assumption that no concrete iOS Wine/FEX
port had been identified. Madeira is now the first integration candidate,
with measured source-completeness blockers and untested physical-device
requirements. It has not been integrated. The remaining sections preserve
the initial implementation decisions and candidate comparisons.

Research date: 2026-09-26. Exact upstream revisions observed during this
review are in [research-revisions.json](research-revisions.json). These are
research snapshots, not a claim that those projects have been integrated.

## Decision and limits

Build a native SwiftUI shell and reusable Swift infrastructure first:
transactional import, isolated container layout, a bounded PE inspector,
preferred-base guest image loading, explicit launch gates, input state,
diagnostics, and native Metal conformance. Those are real components.

Use **Unicorn 2.1.4 only for the initial Mac execution harness**. Its compact
embedding API allows the original x86-64 fixture to exercise the same PE
mapper as the application without implementing an instruction decoder.
It is a QEMU-derived JIT CPU engine under GPLv2, not a Windows compatibility
layer. The Intel Mac result does not test its ARM64 backend or iOS. The
three console API bindings exist only to validate the Windows x64 call
boundary; do not expand them into an ad hoc Windows implementation.
[Unicorn upstream](https://github.com/unicorn-engine/unicorn/tree/2.1.4).

The defensible **production research direction** is Wine for Windows APIs,
an independently validated ARM64 CPU backend, and an independently
validated Direct3D-to-Metal path. **A shipping engine is not selected**:
device JIT behavior, Wine's iOS process model, the user's GTA edition, and
graphics feature support are still unresolved. Selecting Box64, FEX or a
full guest OS now would imply a major unvalidated port. No performance
winner can be asserted without comparable ARM64 measurements.

The app therefore always rejects PLAY with structured backend-unavailable
errors. An imported installation cannot become READY just because its
files parse. There is no networking path for remote execution.

## Windows compatibility

[Wine](https://github.com/wine-mirror/wine) supplies PE/DLL loading, registry,
Win32/Win64 services and platform drivers; its main license is
[LGPL-2.1-or-later](https://github.com/wine-mirror/wine/blob/master/LICENSE).
Current upstream has ARM64/ARM64EC work; support for ARM64 does not itself
execute x86-64 instructions. The macOS driver and build are not an iOS
backend. [Wine's supported platforms and build prerequisites](https://github.com/wine-mirror/wine/blob/master/README.md)
include macOS; no ready iOS embedding target was established in this review.

Porting work that remains, inferred from its existing architecture:

- Replace the desktop Cocoa window/event path with a UIKit/Metal surface.
- Audit wineserver, child-process startup, signal/exception handling,
  thread state and shared-memory synchronization against iOS's app model.
- Map Windows virtual memory and guest page protections without assuming
  host 4 KiB pages; measure actual device page size and allocation limits.
- Bridge native and emulated ABI boundaries, TLS, SEH/unwinding, timers,
  system DLLs and legitimate launchers before loading a game.
- Use container-confined filesystem and registry paths. The current
  registry directory is metadata, not a functioning registry backend.
- Port audio, input and socket services using supported Apple facilities.

No Wine sources have been patched or shipped here. A future patch series
must record exact commits, source changes, build instructions and notices.

The checked-in [SDK dependency probe](../Reports/wine-driver-sdk-probe.json)
confirms one concrete porting obstacle: the AppKit import used by Wine's
`cocoa_app.h` compiles with the macOS SDK and is unavailable in iPhoneOS.
`Scripts/check_wine_driver_port.py` reproduces that narrow result; it is
not a full Wine cross-build.

## CPU candidates

| Candidate | License / upstream | Relevant capability | Current obstacle and decision |
|---|---|---|---|
| Box64 | [MIT](https://github.com/ptitSeb/box64/blob/main/LICENSE) | x86-64 interpreter and ARM64 dynarec; Wine on Linux | Native library wrapping and Linux assumptions need a Darwin/iOS port. Its [Wine guide](https://github.com/ptitSeb/box64/blob/main/docs/WINE.md) distinguishes x86-64 Wine from ARM64EC support. Not a drop-in iOS library. Keep as a candidate. |
| FEX | [MIT, plus component licenses](https://github.com/FEX-Emu/FEX/blob/main/LICENSE) | x86/x86-64 translation on ARM64, native thunks, Wine integration | [Upstream usage](https://github.com/FEX-Emu/FEX) targets ARM64 Linux and commonly a guest root filesystem. Recent Darwin work must be evaluated at its actual revision; it does not establish an iOS backend. Cannot benchmark ARM64 translation on this Intel Mac. |
| QEMU TCG / TCI | [GPLv2 and component licenses](https://www.qemu.org/docs/master/about/license.html) | Mature x86 translation, system emulation and a slower interpreter option | A full local VM brings a guest OS, storage, licensing and GPU-passthrough/translation problems. TCI is a valid non-JIT research baseline, not evidence that GTA performance is viable. A full VM is a materially different architecture. |
| Unicorn 2.1.4 | [GPLv2](https://github.com/unicorn-engine/unicorn/tree/2.1.4) | Embeddable instrumented CPU engine | Selected only for host fixture execution. No Windows OS, Wine, Direct3D or iOS integration. Does not choose the final application's license. |

[QEMU documents its interpreter's performance limitations](https://www.qemu.org/docs/master/about/build-platforms.html).
[UTM SE](https://github.com/utmapp/UTM) demonstrates a legitimate interpreter
approach on iOS; that is useful feasibility evidence, not a GTA benchmark.
Ahead-of-time guest translation still needs Windows semantics, indirect
code discovery and a legitimate handling of dynamically generated or
authenticated code. It cannot be treated as a signing/DRM workaround.

Benchmark protocol for the next device phase: execute identical arithmetic,
branch, SSE, memory-ordering and API-boundary fixtures; record exact engine
commit, host architecture, compiler flags, mode, output checks, warm/cold
latency, guest throughput, code-cache bytes and physical footprint. Then
run 10-minute sustained workloads and record thermal state. Do not compare
the current Intel conformance latency to published ARM64 game FPS.

## Executable memory and signing

Apple documents sandboxing and executable-memory restrictions for iOS in
[runtime process security](https://support.apple.com/guide/security/sec15bfe098e/web).
The macOS hardened-runtime `allow-jit` entitlement must not be assumed to
grant the same capability to an ordinary iOS app. The current app requests
no custom JIT/private entitlements.

`Scripts/probe_execmem.c` runs a separate Mac process, allocates RW pages
with `mmap`, writes a tiny native function, changes protection to RX with
`mprotect`, flushes the instruction cache and calls it. Results distinguish
permission checks from actual execution. This does not test MAP_JIT, iOS
signing or an ARM64 translator. No writable/executable mapping or security
bypass is used. The observed Mac executable is unsigned and not hardened.

On the explicitly connected iPhone, make a separate development-signed
probe target so a denied instruction fetch cannot kill the library app.
Record OS/build, page size, signed entitlements, debugger state, each API
result and errno, and output/crash logs. Compare ordinary launch with a
normal Xcode debugger launch; do not alter code-signing state or use a JIT
enabler. [UTM's development notes](https://github.com/utmapp/UTM/blob/main/Documentation/iOSDevelopment.md)
provide evidence that debugger state matters, not a guarantee for this
device. A successful `mprotect` alone is not an execution PASS.

## Graphics candidates

| Path | Evidence and licensing | Decision |
|---|---|---|
| D3D11 → DXMT → Metal | [DXMT](https://github.com/3Shain/dxmt) implements D3D10/11 for macOS/Wine. Current source is [LGPL-2.1-or-later](https://github.com/3Shain/dxmt/blob/main/LICENSE); older tags must be evaluated under their own license. [Build requirements](https://github.com/3Shain/dxmt/blob/main/docs/DEVELOPMENT.md) include LLVM 15, Meson, Xcode and Wine tooling for cross builds. | First direct-path candidate **if the supplied build uses D3D11**. Requires iOS surface, ABI and GPU feature validation. Not integrated or benchmarked. |
| D3D11 → DXVK → Vulkan → MoltenVK → Metal | [DXVK](https://github.com/doitsujin/dxvk), zlib license; [MoltenVK](https://github.com/KhronosGroup/MoltenVK), Apache-2.0. MoltenVK supports Apple platforms including iOS but implements a Vulkan portability subset. | Comparison candidate. Audit DXVK's [exact driver requirements](https://github.com/doitsujin/dxvk/wiki/Driver-support) against queried MoltenVK capabilities; a Vulkan version number alone is insufficient. No assumption this chain works unchanged. |
| D3D12 | DXMT/DXVK's D3D11 coverage does not provide D3D12. | Requires a separate candidate/feature evaluation if imports or dynamic traces show D3D12. Do not silently downgrade or relabel the supplied game edition. |
| Apple's game-porting evaluation stack | Not an established freely redistributable iOS runtime dependency. | Not integrated; no commercial purchase or proprietary runtime redistribution assumed. |

The initial native Metal test renders a red triangle to a 64×64 private
texture, blits once to a readback buffer and checks foreground/background
pixels. Native pipeline archives are persisted with a versioned key; an
archive hit is reported only when `failOnBinaryArchiveMiss` succeeds.
Shader compilation time, pipeline time and GPU timestamps are measured.
This validates native Metal only. It is not Test D, E or F and produces no
GTA FPS claims. The validation readback is intentional and is not a proposed
per-frame game-rendering design.

Production comparisons must use the same Windows D3D11 workload on both
paths, confirm actual rendered pixels, and measure CPU encode time, GPU
time, pipeline compilation, memory, synchronization and sustained thermals.
No graphics path is promoted until it passes on the physical iPhone.

## GTA V installation and authentication

No complete legitimate game folder was supplied to this workspace. A later
read-only Android inspection recovered one executable for static analysis;
see [the report](ANDROID-GTA-INSPECTION.md). Runtime execution validation
still uses only original fixtures. The UI accepts a
folder through Files; local copy is the default, with an explicit external
reference option to avoid an unnecessary duplicate. References require
storage to remain connected. Originals are never patched. The code checks
the PE architecture and minimal structural markers, not complete content
integrity. The synthetic import test deliberately contains no game assets.

The inspector recognizes likely executable names, lists normal and delayed
imports, and reports graphics DLL evidence. Static PE imports cannot prove
the complete runtime or launcher dependency set. Dynamic LoadLibrary calls
need later execution tracing. [Rockstar's requirements](https://support.rockstargames.com/articles/lMQXeP2Z1mN3g9oZiBZFR/grand-theft-auto-v-pc-system-requirements)
describe separate editions and entitlement/authentication dependencies.
We have not identified the user's edition or observed an authentication
failure; any specific DRM/anti-cheat incompatibility would be speculative.
No authentication, ownership or security checks are bypassed.

## Runtime boundaries and remaining work

The launch sequence is validation → container mount → Windows services →
CPU engine → graphics translation → Metal → audio/input → legitimate
launcher → executable. Current implementation intentionally stops at the
preflight gate because those backend services are absent.

`Core/WindowsCompatibility` owns PE inspection/mapping; `Core/Filesystem`
owns safe path resolution and descriptor-relative source opening;
`Core/Containers` and `Core/Importer` own storage transactions;
`Core/Input` owns normalized XInput state; `Core/Graphics` owns native
conformance; `Core/Diagnostics` exports an allowlisted snapshot. Logs never
export the bookmark, file paths, game assets or arbitrary OS messages.

A real runtime adapter must fail on unsupported APIs, report its own
capabilities and validate all launch stages. There are currently no fake
Wine DLLs, successful placeholder graphics calls, artificial shader
progress counters, prerecorded game frames or streaming components.

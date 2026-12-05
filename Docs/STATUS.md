# Engineering status — 2026-09-29

**The app builds, but it is not ready to execute real Windows PC games.**
**Newest physical results (evening):** the original D3D11 fixtures passed on
the iPhone through Wine + FEX + DXMT. The off-screen render was pixel-verified,
and an **on-screen window swap chain presented 300 frames** with zero failures,
at about 65 FPS vsync-limited. A 512 MiB executable pool and the increased-memory
entitlement (6.1 GB available, previously 3.35 GB) both work with the free
Personal Team. The main app's PLAY now launches the imported executable
through the same runtime; the Mac debugger still prepares the pool.
[Details](WINE-IOS-BRIDGE.md#on-screen-direct3d-11-presentation--pass).

**Earlier physical result (20:04 IST): a Windows program ran through Wine on
the iPhone.** The full native Wine + DXMT runtime now links with zero
unresolved imports. RuntimeDeviceProbe's `--wine-probe` build ran the
original x86-64 console fixture through Wine, FEX and the ARM64EC Windows
modules on the iPhone 17 Pro Max (iOS 27.0). It printed exactly
`PCGameRuntime x64 guest: 42` and exited with 0. Only the executable pool was
debugger-prepared, and the debugger had detached before Wine started.
[Details](WINE-IOS-BRIDGE.md#first-windows-program-through-wine-on-the-iphone--pass),
[report](../Reports/probe-iphone-wine-console.json). GTA-specific requirements
(pool size, executable window, DLL closure) are in
[GTA-IPHONE-READINESS.md](GTA-IPHONE-READINESS.md). Codex and Claude
coordinate through [AGENT-COORDINATION.md](AGENT-COORDINATION.md).
**New physical result:** FEX translated and executed two original x86-64
arithmetic blocks on the iPhone **after the debugger detached**, returning
RAX 42 and 43. This used a public debugger-prepared 32 MiB RX pool and an
app-side RW alias; the app released both mappings after execution.
It is CPU execution evidence, not Windows API, graphics or GTA validation.
[Report](../Reports/probe-iphone-fex-detached.json).
The [alternative-runtime review](RUNTIME-ALTERNATIVES.md) identifies StikDebug
as a candidate for phone-side startup preparation; that integration is untested.
The preceding [compiled debugger-prepared memory test](DEBUGGER-JIT-PROBE.md)
passed on the physical phone: the app wrote/executed 42, then rewrote/executed
43 through a public RW alias of a debugger-allocated and initially written
RX page. This supersedes the earlier statement that every tested JIT path
failed. Initial debugger preparation is still required; the later FEX test
passed without continuous attachment. Phone-only startup and game execution
are unverified.
GTA V has not booted, reached its menu or produced gameplay. A separate
execution success is a tiny original Windows console fixture on the Intel
Mac and now on the physical iPhone through an isolated Unicorn TCI/console
ABI adapter. Two fresh corrected iPhone runs passed without a debugger. No iPhone gameplay claim is made. The subsequent
[interpreter investigation](INTERPRETER-INVESTIGATION.md) tests a CPU path
that avoids host executable-memory allocation; it does not implement Wine.

**Physical-device preflight:** the intended iPhone 17 Pro Max was identified
and paired over USB, confirming iOS 27.0, build 24A437. The subsequent check
confirmed Developer Mode enabled and a wired, connected tunnel. Creating an
Apple Development certificate through Xcode resolved signing. An unmodified
Apple iOS developer image from a signature-verified support package resolved
the missing-hardware-variant error; Apple's updater accepted it with version
checks enabled. The device-specific build then registered the phone, produced
a matching profile and passed strict signature verification. The execution
probe was successfully installed over USB. Installation alone does not establish
generated-code execution or Windows compatibility.
The app-trust obstacle was subsequently resolved. The actual ordinary run was
killed at the generated-code call with `CODESIGNING: Invalid Page`. A separate
normal LLDB-attached run stopped at the same call with `EXC_BAD_ACCESS`, with
the report confirming the debugger was attached. Neither returned 42 or 43.
This specific allocation method failed in both modes. The distinct debugger
allocation/alias method above subsequently passed. Both baseline modes were repeated in fresh processes, with
distinct run IDs and the same failures; neither returned generated values.
[Redacted preflight record](../Reports/iphone17-preflight.json).

A separate public `MAP_JIT` allocation check was then compiled, signed,
installed and run without a debugger. The phone reported hardware protection
support but denied allocation with `EPERM` (Operation not permitted). Actual
entitlements still contain no JIT authorization. This check did not write or
execute generated instructions. [Allocation result](../Reports/probe-iphone-map-jit-assessment.json).
Those JIT paths remain blocked. The subsequent non-JIT interpreter experiment
passed the original console fixture twice on the phone. It is isolated in
Runtime Probe; no Wine/graphics bridge or game execution is established.

**Fresh audit:** all 22 core tests and the host conformance/build checks
passed again. The app was opened in the iOS 18.1 simulator and produced a
successful native Metal pixel-readback report. The actual Lite executable
failed the shared loader with `LOAD_UNSUPPORTED` because TLS is unsupported.
See [the runtime audit](RUNTIME-AUDIT.md) for evidence and the missing stack.

**Research update:** Madeira's FEX/Wine/DXMT iOS port is the first candidate
for integration. The [source/input audit](../Reports/madeira-preflight.json)
verified the three published dependency commits but found a required Wine
source file missing. A subsequent [FEX build investigation](FEX-IOS-BUILD.md)
compiled seven native CPU libraries and passed a strict iOS ARM64 link
check after recorded compatibility repairs. The later
[Wine investigation](WINE-ARM64EC-BUILD.md) supplied and tested an original
replacement for the missing loader helper, fixed a dependency-generation
error, and built ARM64EC NTDLL, KernelBase and Kernel32. Native Wine core/server archives now build, but their final link remains
blocked; DXMT remains unbuilt. FEX is now linked into RuntimeDeviceProbe for the
bounded arithmetic test; the main PCGameRuntime backend remains unavailable.
The [native Wine bridge work](WINE-IOS-BRIDGE.md) now compiles all 22 NTDLL
core files and all 46 wineserver source files. Their combined relocatable
link passes after namespace repairs; strict final linking exposes 30 missing
imports. The original public-VM adapters passed 52 host sanitizer checks.
No complete native Wine link or execution exists.
The [research and testing decision](LOCAL-GTA-RESEARCH.md)
covers the reported iOS 27 / 212 GB device, storage plan, tooling constraints
and physical acceptance gates. A full candidate build was not attempted.

The user subsequently narrowed gameplay to offline free roam and requested
eventual Pro/Pro Max coverage for generations 15–18. A streaming extraction
prototype was written, but its integrity tests found an unchecked CRC case;
full Android transfer is disabled pending a fix. No smaller game build's
playability is verified. [Transfer scope and current blockers](TRANSFER-AND-DEVICE-TARGETS.md).

The separate `RuntimeDeviceProbe` now builds for iPhone and Simulator. Its
actual Mac native execution/rewrite test returned 42 then 43. The main
iPhone app was rebuilt successfully after the target was added. Those earlier
builds were unsigned; the later probe build is development-signed and installed
on the physical iPhone. The main `PC Games` app also passed device-specific
signing and strict signature verification and was installed through `devicectl`.
Its physical launch and native Metal triangle readback now pass on the
Apple A19 Pro GPU. The Windows backend remains unavailable and PLAY remains
disabled. [Physical native graphics report](../Reports/iphone-native-metal.json).

**New local package:** the user downloaded GTA V Lite V13.2. Its ZIP declares
48.99 GB extracted and includes a save plus duplicate backup. Selected
entry CRCs and the x64 executable (embedded version 1.0.2845.0) were inspected.
Full integrity, authenticity, save compatibility and gameplay remain
unverified. Package scripts/crack tools were not run or integrated.
See [the exact package report](GTA-LITE-INSPECTION.md).

## Implemented and verified

| Subsystem | Result | Evidence / scope |
|---|---|---|
| Repository and native app | PASS — build | Shared Swift package and SwiftUI Xcode project; simulator and unsigned ARM64 iOS builds |
| Library UI | PASS — simulator launch | iPhone 16 Pro Max simulator, iOS 18.1; visible GTA V card, import/settings/diagnostics, disabled PLAY |
| Game import/container | PASS — Mac synthetic test | Streamed copy, persisted manifest, original source preserved, staging rollback, cancellation during transfer, duplicate-container rejection |
| Filesystem isolation | PASS — Mac unit tests | Case-insensitive lookup; traversal, device names, other drives and symlink escapes rejected; descriptor-relative source opening |
| PE inspection (A) | PASS — Mac | PE32/PE32+, architecture, sections, normal/delayed/ordinal imports; 2,560 truncated prefixes and hostile header mutations tested |
| Guest image mapping (B) | PASS — Mac | Preferred base, section contents, zero-fill and allocation limits; unsupported TLS/non-executable entry rejected |
| Console execution (C) | PASS — **minimal ABI, Mac and physical iPhone** | Unicorn TCI interpreted the original fixture on iPhone without debugger; exact result 42, output 28 bytes, three API calls, exit 0; two fresh corrected runs; no Wine |
| Windows graphics fixture builds | PASS — **Mac cross-compilation only** | Original GDI and D3D11 programs compiled with LLVM-MinGW/Clang 22.1.4; PE32+, x86-64 and expected imports verified; neither executed |
| Candidate FEX native libraries | PASS — **physical x86-64 arithmetic execution** | Pinned FEX in RuntimeDeviceProbe translated two original blocks and returned 42 and 43; debugger-prepared memory required; no Windows/game integration |
| Candidate Wine core DLLs | PASS — **ARM64EC PE compilation only** | NTDLL, KernelBase and Kernel32 built; exports and mixed-ISA metadata inspected; no native iOS Wine bridge or guest execution |
| Replacement Wine loader helper | PASS — **host tests/static DLL checks** | 4,120 sanitizer assertions; 4,096 byte mutations; 1,780 upstream IAT slots and 930 freshly rebuilt Kernel32 slots checked; ARM64EC cross-compilation passed |
| Native Metal | PASS — Mac and physical iPhone | Real triangle rendered on Intel UHD Graphics 617; foreground/background readback verified; cold archive miss and subsequent verified hit on Mac; physical A19 Pro triangle pixels passed, cold archive created |
| Executable-memory probe | PASS — **Mac baseline; physical iPhone debugger-prepared alias** | Compiled iPhone app actually returned 42 then 43 using public LLDB RX allocation/initial zero write and public app-side RW alias; baseline iPhone mmap/mprotect still failed |
| Diagnostics | Implemented | Allowlisted JSON + text, structured errors, OSLog events; bookmark/path redaction unit tested |
| Core tests | PASS — Mac | **22 tests, 0 failures**; full log in `Reports/local/swift-tests.log` |
| Device build/signing | PASS — signed build and probe installation | arm64 probe signed for the intended phone; strict signature verification and USB installation passed; first launch denied by iOS |

The byte count and result in the console test come from actual guest
execution. Its 37 instruction-hook callbacks include imported-call trap
entries; that is not a game benchmark or an ARM64 throughput measurement.
See [the machine-readable execution result](../Reports/x64-conformance.json).

The importer tests use the original fixture renamed inside a synthetic
folder plus text marker files. They verify the import mechanism, **not a
genuine GTA V installation's completeness or playability**. External Files
providers, removable storage, large-game transfer and bookmark renewal
still require device testing. A killed process can leave a `.import-*`
staging directory; automatic crash-recovery/resume is not implemented.

## Not ready or not tested

| Subsystem | Status | Concrete missing requirement |
|---|---|---|
| Windows API / Wine in iOS | NOT READY | Three ARM64EC DLLs and 72 native core/server/support objects built; final native link has 15 unresolved imports, app linkage/execution remain missing |
| x86-64 → ARM64 runtime in app | NOT READY | No CPU engine is linked into the app; host harness is Intel-only |
| iOS generated-code probe | FAILED — this allocation method | Ordinary launch: CODESIGNING Invalid Page; LLDB-attached run: EXC_BAD_ACCESS at the generated code call; neither returned a value |
| Windows GUI (D) / GDI workload (E) | NOT READY | Original fixture compiled and PE-inspected; Windows backend not integrated, no execution |
| Direct3D test (F) | NOT READY | Original pixel-verification fixture compiled and PE-inspected; translator not integrated, no execution |
| Windows shader translation | NOT READY | Native Metal cache test does not translate Windows shaders |
| Windows audio / registry / sockets | NOT READY | Mature compatibility backend integration required |
| Physical controller → game | NOT TESTED | Native GameController polling and XInput state conversion exist; no guest DLL bridge or physical controller validation |
| Touch overlay | DEFERRED | Follows a working physical-controller-to-game path |
| GTA V inspection | PARTIAL — static only | Android RAR executable 1.0.3751.0 and local Lite ZIP executable 1.0.2845.0 inspected; both x86-64 PE32+; no complete install or authenticity validation |
| GTA V boot/menu/gameplay (G) | NOT READY | Execution, graphics, audio and legitimate launcher/authentication paths incomplete |
| Physical iPhone | NATIVE METAL, SMALL INTERPRETER FIXTURE AND DEBUGGER ALIAS PASS; GTA NOT READY | Main app launches; native A19 Pro triangle readback passes; original x64 console fixture runs without debugger; separate compiled native alias test passes with debugger preparation |

The later request to finish the app without game files does not make the
backend obstacles disappear. Other Windows PC games also need compatible
CPU instructions, APIs, graphics features and launchers. A `.exe` extension
or “PC version” is not a compatibility guarantee. GTA V remains the initial
major profile; the generic PE infrastructure can serve future profiles.

## Isolated blockers and next work

1. **Existing Wine desktop code cannot be reused unchanged on iOS.** The
   dependency probe for its `cocoa_app.h` succeeds against the macOS SDK
   and fails against iPhoneOS with `'AppKit/AppKit.h' file not found`.
   [Probe output](../Reports/wine-driver-sdk-probe.json). This is a measured
   framework incompatibility, not a full Wine build or proof that an iOS
   port is impossible. The later Madeira research identifies existing
   UIKit/process-model work; evaluate that port before implementing another.
2. **The CPU architecture decision needs physical-device evidence.** The
   Intel host cannot establish ARM64 translation throughput, iPhone memory
   limits or executable-memory policy. The selected phone has now rejected the tested mmap/mprotect execution
   method in both ordinary and debugger-attached launches, including fresh
   repeats. A distinct public debugger allocation/alias method subsequently
   passed compiled native execution and rewrite. FEX arithmetic also passed
   with a 32 MiB pool after debugger detach. Larger workloads and phone-only
   startup still require evidence. An interpreter is a legitimate alternative
   but has not been benchmarked for this workload. A full local Windows VM
   is a materially different design with guest OS and graphics costs.
3. **No Windows graphics path is integrated.** DXMT and DXVK/MoltenVK are
   researched candidates with different porting/feature requirements;
   neither is assumed to work. Native Metal success cannot clear this gate.
4. **Game execution remains unvalidated.** At the user's request, the
   Android Downloads folder was inspected over USB MTP. A 127.27 GB RAR5
   archive contains Windows GTA V files; one executable was extracted for
   static analysis, passed its archive CRC, and parsed successfully with
   the project's PE inspector. Its 447 imports, TLS and Windows subsystem
   requirements exceed the current conformance harness. No game code was
   executed, phone files modified, complete installation imported, or
   authenticity verified. See [the inspection report](ANDROID-GTA-INSPECTION.md).
   Original fixtures remain the execution-validation path.

No ordinary Apple device restrictions, ownership checks or DRM were
disabled to make a test pass. No paid action was taken. The project stops
short of claiming a production architecture or game readiness because
those technical and physical-device gates remain unresolved.

## Bugs found and fixed during validation

- A command-line Metal test initially found no default device. Linking
  Core Graphics, as required by [Apple's documentation](https://developer.apple.com/documentation/metal/mtlcreatesystemdefaultdevice()),
  fixed enumeration. Triangle readback and cache-hit tests then passed.
- Foundation canonicalized `/var` and `/private/var` differently while
  scanning temporary folders. Relative path construction now uses path
  components, and descriptor-relative reads reject substituted symlinks.
  Copy/persistence and cancellation tests pass after the fix.
- An initial manifest build was interrupted by a manifest edit. The final
  manifest was rebuilt and tests rerun successfully; the interrupted run
  is not counted as validation.
- The simulator's Metal binary archive serialization aborted inside
  Apple's MTLLoader. The code now skips pipeline archives on the simulator;
  the simulator build passed after this change. A fresh simulator run on
  September 27 also verified native triangle readback and exported
  `Reports/simulator-runtime-audit.json`; simulator archive caching was
  disabled. Mac GPU/cache results above remain separate evidence.

Reproduction commands and criteria are in [TEST-LADDER.md](TEST-LADDER.md).
The final [architecture review](ARCHITECTURE.md), [environment report](ENVIRONMENT.md)
and [dependency ledger](../ThirdParty/DEPENDENCIES.md) distinguish research,
implemented code and measured results.

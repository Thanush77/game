# Interpreter investigation — September 28, 2026

The current app does not run GTA V. The measured mmap/mprotect execution
failure and MAP_JIT denial motivated testing a CPU interpreter that treats
guest instructions and intermediate bytecode as ordinary data.

## Source review

- [Madeira](https://github.com/willfaust/Madeira/tree/735e323364597a0ff46679d1bb3730c73fff2527)
  remains the closest researched Windows/Wine/Metal integration. The developer
  reports some playable games and requires StikDebug. Comparing this latest
  revision to our pinned checkout shows no JITAllocator.c changes. Its private
  memory-accounting calls and debugger memory preparation were not adopted.
  No reviewed result establishes GTA V on this phone.
- The [winlator-ios README](https://github.com/phakoda/winlator-ios/blob/main/README.md)
  still describes Android/APK installation. The repository name is not evidence
  of a usable iPhone runtime.
- [Unicorn TCI](https://github.com/1rhino2/unicorn-tci/tree/e3f075a62742913bb734a55a474aec65c9e5745e)
  restores the QEMU tiny code interpreter to Unicorn 2.1.4 and allocates the
  bytecode buffer RW, without MAP_JIT or host executable permission. Its author
  cautions that this backend is less exercised. We selected it only for the
  bounded console experiment. [QEMU also cautions about TCI performance](https://www.qemu.org/docs/master/about/build-platforms.html).

## Actual build and Mac execution

The fork compiled for Intel macOS and ARM64 iPhoneOS using the existing Xcode
16.1 toolchain. QEMU initially assumed the Intel build machine was its target,
producing a misleading TLS failure. The recorded CMake patch supplies the real
cross-compilation CPU and fails configuration when QEMU fails, instead of
continuing with incomplete generated headers. No execution-permission check
is removed. Both builds explicitly enable CONFIG_TCG_INTERPRETER.

The original Windows console fixture passed on the Mac through the actual TCI
library: result 42, exact 28-byte output, three console calls, exit 0. A C adapter
for the phone passed the same checks on the Mac, including an invalid-bounds
rejection. [Engine result](../Reports/x64-tci-conformance-mac.json),
[iOS library build](../Reports/unicorn-tci-ios-build.json).

## Physical probe and limits

The optional interpreter configuration adds only the reviewed original fixture
to Runtime Probe. SHA-256 and PE imports are checked before execution. The
adapter supports GetStdHandle, WriteFile and ExitProcess, limits instructions,
time, image size and output, and rejects unexpected calls. It does not grant
guest filesystem/network access. Guest executable-page flags are interpreter
metadata, not host executable-memory requests. Reports record a distinct run
ID, debugger state, device/OS, actual output and errors before/after execution.

This does not provide Wine, TLS, exception/thread compatibility, Direct3D,
audio, authentication or GTA performance. The main PC Games app's PLAY gate
remains closed. Only a physical PASS report can establish this tiny fixture's
iPhone execution; a library build alone cannot.

The first physical interpreter run returned the correct value and exact fixture
output without a debugger, but its in-app checker incorrectly compared the
newline against a literal backslash-n. That report is retained as FAILED.
The expected-text bug was corrected for a fresh signed build; no historical
report was changed to PASS.
[Initial independent assessment](../Reports/probe-iphone-tci-initial-assessment.json).

## Physical result

The corrected signed build passed twice in fresh processes on iPhone18,2,
iOS 27.0 (24A437), without a debugger. Both reports contain actual result 42,
exact 28-byte fixture output, three console calls and exit 0. No custom JIT
entitlement was added. This establishes local x86-64 interpretation for this
fixture under normal development signing, not a game-capable Windows runtime.
The approximately 1.5 ms fixture duration is not a throughput/FPS benchmark.

[First corrected run](../Reports/probe-iphone-tci.json),
[fresh-process repeat](../Reports/probe-iphone-tci-repeat.json),
[actual signing keys](../Reports/probe-tci-signing.json).

Remaining engineering gate: the adapter implements only three console APIs.
GTA's TLS, DLL/runtime, thread/exception and Windows graphics requirements need
an independently integrated compatibility layer. FEX's ARM64EC Wine bridge
cannot simply be plugged into this three-call interpreter adapter. This is
an architectural integration task, not a game-file tuning or transfer fix.
No performance commitment or production CPU architecture is made from this test.

## Reproduce

The source checkout must match the pinned commit in the dependency ledger.
Its GPL and component notices remain in the checkout; this is a personal
research build, not a redistributed runtime package.

```sh
python3 Scripts/build_tci_probe.py
python3 Scripts/generate_project.py --interpreter-probe
```

Build the RuntimeDeviceProbe scheme for the explicitly intended iPhone using
normal development signing, install, and launch with
`--run-x64-interpreter-probe`. Retrieve `Documents/last-interpreter-probe.json`
and require a new run ID plus the expected output. Default project generation
without the option omits the interpreter dependency; this optional archive is
ARM64 iPhoneOS only and is not a Simulator library.

## Exact GTA follow-up

The supplied GTA5.exe was rechecked with the actual shared loader and still
returns LOAD_UNSUPPORTED because TLS is not implemented. No game files were
modified or transferred. Madeira's ARCHITECTURE_ANALYSIS.md puts GTA V 20–40 FPS
under **Game Tier Predictions**; this is not measured compatibility evidence.
Its native Wine bridge references FEX code arenas and ARM64EC dispatch hooks,
so the working three-call Unicorn TCI adapter cannot simply replace that engine.
[Recorded integration gaps](../Reports/gta-runtime-gap.json).

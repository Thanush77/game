# Wine ARM64EC component investigation — September 27, 2026

September 29 follow-up: [native iOS bridge compilation](WINE-IOS-BRIDGE.md)
now has explicit results. An original public-memory-read adapter makes the
thread and process translation units compile for iPhone ARM64 without
suppressing compiler errors. Loader, virtual-memory, signal and server
units still fail; there is no complete native Wine link or execution.

**NTDLL, KernelBase and Kernel32 now compile as ARM64EC PE DLLs.** Their
required exports and both ARM64EC/x64 code ranges were inspected. They have
not been executed or linked into the app.

This work builds isolated Windows runtime components. It does not run
Windows code, provide the native iOS Wine bridge or establish GTA V compatibility.
The current build outcome is recorded in
[`wine-arm64ec-build.json`](../Reports/wine-arm64ec-build.json).

## Missing loader source

The pinned Wine commit `723d1bf5132768276cea9bc35ab59c83557bb5fb`
includes `arm64ec_x64_export_iat.c` from its loader but omits the file.
The [upstream issue](https://github.com/willfaust/Madeira/issues/20)
was still open during this investigation.

The original replacement in
[`ThirdParty/Compat/arm64ec_x64_export_iat.c`](../ThirdParty/Compat/arm64ec_x64_export_iat.c)
recognizes direct exported x64 `FF 25 disp32` jumps through the import
address table. Wine must retain an x64-facing destination for those slots;
redirecting them to ARM instructions would cause a translated x64 caller
to enter the wrong instruction set. Ordinary ARM64EC imports retain the
existing native-redirection path.

The helper checks image/table bounds, count overflow, code-map ordering
and non-overlap, and six-byte instruction coverage. It skips empty exports,
string forwarders and ARM code ranges. It handles signed RIP-relative
displacements and ordinal-only exports. It reads little-endian bytes without
assuming metadata alignment; the checked DLLs actually use unaligned maps.

The CHPE range encoding is documented in
[LLVM's COFF definitions](https://github.com/llvm/llvm-project/blob/main/llvm/include/llvm/Object/COFF.h).
The instruction format and the intended call-site behavior are also present
in the pinned Wine `signal_arm64ec.c` and `loader.c`. The replacement is
original code licensed LGPL-2.1-or-later to match Wine; it is not recovered
upstream source. It requires a readable, PE-mapped image already validated
by the caller. It is not a general loader, malware scanner or recognizer of
every possible forwarding sequence.

## Tests

`python3 Scripts/test_wine_export_iat.py` passed:

- 4,120 assertions under AddressSanitizer and UndefinedBehaviorSanitizer,
  including every truncated prefix using a correspondingly short allocation.
- 4,096 deterministic single-byte mutations as a memory-safety smoke test.
- Independent Python classification of 1,780 actual IAT slots in the pinned
  candidate's `kernel32.dll`, `advapi32.dll` and `user32.dll`. The C helper
  selected 1,197 x64 export slots and left 583 other slots unselected.
- ARM64EC compilation of the same helper through the existing LLVM-MinGW
  compiler, with warnings treated as errors.
- A further 930 slots in Kernel32 rebuilt locally from the pinned source:
  791 selected and 139 left unselected. This checks the current compiler's
  emitted thunks as well as the upstream binaries.

Evidence, DLL hashes and source hashes:
[`wine-export-iat.json`](../Reports/wine-export-iat.json).
These DLLs were read as data. No Windows DLL or guest instruction executed.
An exported jump through an advapi32 private data pointer was also found;
it is outside the import table and is not counted as an IAT slot.

## Reproduce the component build

```sh
git -C ThirdParty/downloads/madeira submodule update --init --depth 1 wine
python3 Scripts/setup_wine_build_tools.py
python3 Scripts/test_wine_export_iat.py
python3 Scripts/build_wine_arm64ec.py
# Once the DLLs exist, also inspect the locally rebuilt Kernel32:
python3 Scripts/test_wine_export_iat.py
```

The existing verified LLVM-MinGW 20260421 toolchain is reused. The setup
script downloads GNU Bison 3.8.2 from GNU, checks its pinned archive SHA-256,
and builds it under `ThirdParty/build/bison`. The checksum agrees with
[Homebrew's formula](https://formulae.brew.sh/formula/bison). The Mac's Bison
2.3 failed Wine's configuration check; the project-local replacement does
not modify the system installation. Tool evidence is in
[`wine-build-tools.json`](../Reports/wine-build-tools.json).

The Wine script verifies the source commit and exact tested helper hash,
applies only the recorded
[`wine-arm64ec-build-fixes.patch`](../ThirdParty/patches/wine-arm64ec-build-fixes.patch),
rejects other tracked changes, and supplies the helper at the missing
include path. The patch puts `config.h` first in `unix/sync.c`, satisfying
Wine's dependency generator while retaining `madeira_cfg.h` before Wine's
API headers. The original order stopped Makefile generation. It limits
compilation to two jobs and targets the ARM64EC PE DLLs `ntdll.dll`,
`kernelbase.dll` and `kernel32.dll`. The script checks key exports and
hybrid code-map metadata after compilation. Logs and binaries stay in
ignored build directories. It does
not overwrite the candidate's shipped DLL, pad it for a particular runtime
mapping strategy, sign an app, install to a phone or modify game files.

The DLLs retain development debug information (approximately 4.2, 6.0 and
2.2 MB respectively). Artifact hashes identify each observed build; this
does not claim byte-for-byte deterministic outputs across build times or
hosts. Upstream diagnostic warnings remain. No compiler error was suppressed
to make these three components link.

## Remaining execution work

Even a successful PE build must still be connected to native Wine process,
thread, synchronization, filesystem and exception handling; the FEX guest
bridge; and the iOS application. Direct3D translation and working Windows
audio remain separate components. Small execution/graphics workloads must
pass before attempting GTA V.

The initial physical executable-memory tests failed. The later
[device preflight](../Reports/iphone17-preflight.json) identified the intended
iPhone 17 Pro Max. Signing and USB installation subsequently succeeded after
certificate creation and an official Apple developer-image update. The separate
[device probe](DEVICE-PROBE.md) subsequently ran: its mmap/mprotect generated-code
call failed in both ordinary and normal LLDB-attached launch modes. Neither
returned a value. A distinct public debugger allocation/RW-alias method
subsequently passed, and FEX translated two original arithmetic blocks on
the phone September 29. [FEX result](../Reports/probe-iphone-fex.json).
This does not supply the native Windows runtime or execute these PE DLLs.

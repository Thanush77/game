# Dependency ledger

September 29 native bridge addition: the original LGPL-2.1-or-later
`Compat/WineIOSMemoryRead.h` maps own-process diagnostic reads to the public
Darwin `vm_read_overwrite` API, with address/count/task checks. It passed
host sanitizer tests and iOS compilation, and allows the candidate's thread
and process units to compile. It is not linked into either installed app.
See [the bridge investigation](../Docs/WINE-IOS-BRIDGE.md).

Recorded before integration, 2026-09-26. The iOS application currently links
only Apple frameworks and this repository's Swift package. No third-party
execution engine or game assets are embedded in the iOS app.
This describes the main PCGameRuntime app. RuntimeDeviceProbe has optional
Unicorn TCI and native FEX research configurations; their bounded fixtures
and build provenance are documented separately below.

| Project | Pin | Source | License | Purpose | Modifications | Build / install |
|---|---|---|---|---|---|---|
| Unicorn Engine | 2.1.4 | https://github.com/unicorn-engine/unicorn/tree/2.1.4 | GPL-2.0; component notices also apply | Mac-only x86-64 execution conformance harness | None | Project-local Python venv; pinned wheel from PyPI, `Scripts/setup_host_engine.sh` |
| Unicorn TCI research fork | 53471ef9cf480fab094bf13db3e5d2f9e2c30dc5 | https://github.com/Naville/unicorn/tree/53471ef9cf480fab094bf13db3e5d2f9e2c30dc5 | GPL-2.0 and component licenses | Evaluate a non-JIT CPU backend for in-app conformance | Upstream fork restores QEMU TCI and RW-only code buffers; local changes must be logged separately | CMake, x86 guest only, `UNICORN_INTERPRETER=ON`; investigation in progress |
| CMake | 3.31.6 | https://gitlab.kitware.com/cmake/cmake/-/tree/v3.31.6 | BSD-3-Clause and component notices | Local build tool only | None | Python wheel in project `.venv`; not bundled in the app |
| LLVM-MinGW | 20260421 UCRT macOS universal; archive SHA-256 bd85a3975723815cef28dbbd2ca2cb0c926f6b348a12a0453f39f7af273cb3f7 | https://github.com/mstorsjo/llvm-mingw/releases/tag/20260421 | LLVM Apache-2.0 with LLVM exception; mingw-w64/toolchain component notices retained in downloaded distribution | Host-only compiler for original Windows GUI/D3D fixtures; not a Windows runtime | None | Pinned official archive in ignored ThirdParty/downloads; `Scripts/build_windows_fixtures.py` |
| pkgconf | 2.5.1 | https://github.com/pkgconf/pkgconf | ISC and component notices | Host build prerequisite for interpreter investigation | None | Homebrew Intel bottle; not bundled in the app |
| libmtp | 1.1.22 | https://github.com/libmtp/libmtp/tree/libmtp-1-1-22 | LGPL-2.1-or-later | Mac-only, read-only inspection of GTA files in Android Downloads | None | Homebrew Intel bottle installed 2026-09-27; `Scripts/inspect_android_mtp.c` uses its public API |
| libusb | 1.0.29 | https://github.com/libusb/libusb/tree/v1.0.29 | LGPL-2.1-or-later | USB transport dependency of the host MTP tool | None | Homebrew dependency; not bundled in the app |
| libarchive | 3.8.1 | https://github.com/libarchive/libarchive/tree/v3.8.1 | BSD-2-Clause and component notices | Host-only RAR5 inspection and streaming extraction | None | Existing Homebrew installation; the host streaming helper links its library; no code linked into the iOS app |

Unicorn is a test dependency, not the selected shipping engine. It executes
guest instructions and does not provide a Windows OS or Wine. The test
harness implements only the three console calls needed by our original
fixture and rejects every other import. Its dependency and notices are
kept separate from the iOS application. Do not embed or redistribute the
engine in an application without handling its GPL source and licensing
requirements and choosing an appropriate project distribution license.

The exact installed artifact hash, host architecture and package version
are recorded by setup under `Reports/local/host-engine-install.json`.
Source builds are documented upstream in `docs/COMPILE.md`; they require
CMake and a C compiler. We use the official Python wheel for this host
experiment instead of installing system build tools.

## FEX iOS build investigation — September 27

The Madeira FEX submodule at
`0f8edf8f6383ae8085e0ffac511c789cdae97514` is now checked out at
`ThirdParty/downloads/madeira/FEX` for an isolated CPU-library build.
Source: https://github.com/willfaust/FEX/tree/0f8edf8f6383ae8085e0ffac511c789cdae97514.
Its `LICENSE`, `LICENSE-MADEIRA.md` and `COPYING.GPL-3.0` are retained:
upstream MIT, Madeira modifications GPL-3.0-or-later with the recorded
Apple-library exception. The isolated build has the explicitly recorded
atomic compatibility patch below. The September 28 `--fex-probe` configuration
now links these verified archives into RuntimeDeviceProbe only, using the
original GPL-3.0-or-later `RuntimeDeviceProbe/FEXProbe.cpp` host. It accepts
only a debugger-prepared 32 MiB pool and its own arithmetic instructions.
This is not a general Windows or game backend; no FEX library is linked
into the main PCGameRuntime app.

The four source dependencies used for this build retain their own notices:

| Dependency | Pinned commit | Source | License |
|---|---|---|---|
| fmt | `407c905e45ad75fc29bf0f9bb7c5c2fd3475976f` | https://github.com/fmtlib/fmt | MIT |
| xxHash | `e626a72bc2321cd320e953a0ccf1584cad60f363` | https://github.com/Cyan4973/xxHash | BSD-2-Clause library; repository component notices retained |
| range-v3 | `ca1388fb9da8e69314dda222dc7b139ca84e092f` | https://github.com/ericniebler/range-v3 | Boost Software License 1.0 and included component notices |
| unordered_dense | `3234af2c03549bc85656bfd3a86993bf1cd8aef1` | https://github.com/martinus/unordered_dense | MIT |

`Scripts/build_fex_ios.py` verifies these pins and builds with the existing
CMake and Xcode toolchains. It sets the iOS target/ARM64 processor
explicitly, avoids host CPU tuning, disables LTO/ccache/offline telemetry,
uses vendored dependency sources and limits compilation to two jobs.
The script records success or failure in `Reports/fex-ios-build.json`.
It does not install an application, execute guest code or establish JIT
permissions. Native Wine and graphics libraries remain separate work.

The first compilation failed because Xcode 16.1's libc++ does not expose
`std::atomic_ref`. `patches/fex-ios-build-fixes.patch` changes five
FEXCore files to use the original `Compat/FEXAtomicRef.h` adapter. This
adapter provides only the integral load/store/CAS/add/sub operations used
by the native FEXCore, through Clang atomics, without adding declarations
to `std` or casting storage to `std::atomic`. It aliases the standard type
when available. Its supported widths must be lock-free on the target and
retain natural-alignment, lifetime and atomic-access requirements.

The same patch wraps two ARM64EC-only diagnostic readers in `Core.cpp`
with `FEX_IOS_HOST`, matching the existing declarations and definitions of
their capture buffers. The native Apple library does not provide those
buffers; the original unguarded readers failed compilation. This preserves
the reporters in the ARM64EC build rather than inventing empty buffers.
It also guards a Windows-only region query, removes an rpmalloc-only guard
from the system-allocator branch and scopes rpmalloc snapshot diagnostics
to the ARM64EC build. The complete changes and observed failures are in
[the FEX build report](../Docs/FEX-IOS-BUILD.md).

`python3 Scripts/test_fex_atomic_ref.py` executes the original tests on the
Mac and cross-compiles the same source for iOS ARM64. Tests cover 8–128-bit
values, failed CAS updating the expected value, successful CAS, concurrent
increments and release/acquire publication. The iOS object is inspected
for unresolved atomic-library calls; it has not run on a physical phone.
See `Reports/fex-atomic-adapter.json`. This does not validate all FEX
synchronization, instruction execution or hardware behavior.

Semantic references used for the original adapter:
[compiler atomic builtins](https://gcc.gnu.org/onlinedocs/gcc/_005f_005fatomic-Builtins.html)
and [C++ atomic reference requirements](https://eel.is/c++draft/atomics.ref.generic).
The recorded patch is applied only to the pinned checkout, and the build
script rejects any other tracked changes. Source and adapter hashes are
included in the build record.

All seven selected native archives now compile as ARM64. The strict link
check (`Scripts/check_fex_ios_link.py`) adds the original
`Compat/FEXAppleCache.cpp` implementation of the compiler cache-invalidation
ABI, using public `sys_icache_invalidate`. It follows the installed SDK's
contract and the Darwin path in
[LLVM compiler-rt](https://github.com/llvm/llvm-project/blob/main/compiler-rt/lib/builtins/clear_cache.c).
No upstream cache implementation or private JIT allocator was copied into
our app. The link check passed without calling its entry point.

Wine, Box64, FEX, QEMU, DXMT, DXVK and MoltenVK are candidates, not linked
app dependencies. Their evaluated revisions and licenses are in
`Docs/ARCHITECTURE.md`. The isolated FEX build has the recorded patch above;
the Wine addition is recorded below.

## Wine ARM64EC build investigation — September 27

The pinned Wine submodule `723d1bf5132768276cea9bc35ab59c83557bb5fb`
is checked out under `ThirdParty/downloads/madeira/wine`. Source:
https://github.com/willfaust/wine/tree/723d1bf5132768276cea9bc35ab59c83557bb5fb.
Its `LICENSE`, `COPYING.LIB` and authorship notices are retained
(LGPL-2.1-or-later). The recorded `patches/wine-arm64ec-build-fixes.patch`
corrects an include-order error rejected by Wine's dependency generator.
The original
LGPL-2.1-or-later `Compat/arm64ec_x64_export_iat.c` supplies a missing file;
the build script verifies the helper's tested hash and preserves any
differing existing file. No Wine code is linked into PCGameRuntime.

The helper recognizes public x64 import-forwarding stubs using PE exports
and the CHPE code map. Its algorithm, limits, sanitizer tests and static
DLL checks are described in [the component report](../Docs/WINE-ARM64EC-BUILD.md).
No prebuilt Wine DLL was executed. The existing LLVM-MinGW compiler above
is reused for the isolated ARM64EC build.

GNU Bison 3.8.2 is a host-only build prerequisite: source
https://ftp.gnu.org/gnu/bison/bison-3.8.2.tar.xz, archive SHA-256
`9bba0214ccf7f1079c5d59210045227bcf619519840ebfa80cd3849cff5a5bf2`.
It retains GPL-3.0-or-later and generated-parser exception notices in the
source distribution. `Scripts/setup_wine_build_tools.py` builds the source
without modifications and installs only under `ThirdParty/build/bison`.
Neither Bison nor its executable is included in the app. The checksum was
checked against Homebrew's published formula. Its exact local executable
hash is in `Reports/wine-build-tools.json`.

## September 27 source-only additions

Madeira is the first integration candidate after the broader iOS search.
Repository: https://github.com/willfaust/Madeira, commit
`8c050d03f4d89096e1e2e2c8bb44479fffd86619`. Exact Wine/FEX/DXMT gitlinks are
in [the source lock](../Docs/madeira-source-lock.json). Its top-level tree
is cloned under ignored `ThirdParty/downloads/madeira`. At the initial
source-only audit no components had been built. The later isolated FEX
build and exact source changes are recorded above; no candidate code is
linked into the iOS application.

Purpose: evaluate existing iOS Windows execution and Direct3D-to-Metal work.
License record: pinned `docs/LICENSING.md` describes app GPL-3.0-or-later
with an additional permission; Wine LGPL-2.1-or-later; FEX/DXMT upstream
MIT plus GPL fork modifications and additional permission. It also records
LLVM, crypto-library and proprietary converter terms. The older README's
Wine table conflicts with this newer branch record. Verify exact notices
and source/relink requirements before integrating or redistributing.
Build recipes are in upstream `docs/BUILDING.md`; the project's
[candidate audit](../Docs/LOCAL-GTA-RESEARCH.md) records missing source and
inputs. No third-party scripts, game code or downloaded runtime binaries
were executed as part of this source review.

The newer Unicorn TCI research checkout is
https://github.com/1rhino2/unicorn-tci at
`e3f075a62742913bb734a55a474aec65c9e5745e`, based on Unicorn 2.1.4 with
interpreter patches (GPL-2.0 and component notices). It is stored under
ignored `ThirdParty/downloads/unicorn-tci-current`. On September 28 its Mac
and iOS ARM64 libraries compiled, and the original console fixture passed
with the Mac interpreter. `patches/unicorn-tci-ios-configure.patch` adds an
explicit QEMU host-CPU option and propagates QEMU configuration failures;
this fixes Intel-to-iPhone cross-configuration. No other fork changes are made.
`Scripts/build_tci_probe.py` records the pin, patch and archive hashes.
`Scripts/generate_project.py --interpreter-probe` optionally links the engine
only into RuntimeDeviceProbe. Default builds and PCGameRuntime do not link it.
The original adapter and Swift test driver are GPL-2.0-or-later. Upstream
COPYING, COPYING.LGPL2, COPYING_GLIB and file-specific notices remain in the
source checkout. The older fork's initial build did not produce a working
engine. Neither fork is a GTA performance result.
See [the interpreter investigation](../Docs/INTERPRETER-INVESTIGATION.md).


## Native Wine source build — September 29

The existing pinned Madeira/Wine inputs now build 22 native NTDLL core objects
and 46 wineserver objects. No additional dependency version was selected.
`Scripts/prepare_wine_ios_native_bridge.py` applies/verifies only
`patches/wine-ios-native-bridge.patch` and
`patches/wineserver-ios-source-build.patch` against the pinned candidate,
plus `patches/wine-ios-system-platform.patch` against its pinned Wine submodule.
These patches modify the existing fork under its recorded license terms.
The original `Compat/WineIOSVirtualMemory.h`, its test and
`Compat/WineIOSAudioNTDeclarations.h` use LGPL-2.1-or-later.

`Scripts/build_wineserver_ios.py` replaces the missing-base-archive dependency
with compilation of the entire server manifest, preserving the candidate's
source replacements and symbol isolation. It also isolates three additional
client/server globals discovered by actual linking. Compile errors remain
errors. Compiler input config is still generated for Darwin, not fully validated
for iOS. Native archives are research outputs, not bundled in the app.

See [native build/adapter tests and remaining link requirements](../Docs/WINE-IOS-BRIDGE.md).
The support builder adds four pinned synchronization/network/audio objects;
all 72 objects combine. Desktop IOKit branches are excluded on iOS, using
Wine's existing virtual firmware and unsupported-battery-query behavior.
Audio source includes RemoteIO output and silent fallback, neither tested here.
The strict final link has 15 unresolved imports. No new source version,
prebuilt crypto library or game execution is introduced by this step.

## Native Wine additions — September 29, afternoon

These inputs were added after the "15 unresolved imports" point above. None is
linked into PCGameRuntime or RuntimeDeviceProbe, and none has been executed.

| Project | Pin | Source | License | Purpose | Modifications | Build / install |
|---|---|---|---|---|---|---|
| GnuTLS, Nettle/Hogweed, GMP (iOS archives) | Blobs at Madeira `8c050d03`; hashes in `Reports/wine-crypto-dependencies.json` | `app/Madeira/lib{gnutls,nettle,hogweed,gmp}.a` in the pinned Madeira tree | GnuTLS LGPL-2.1-or-later; Nettle/GMP LGPL-3.0-or-later or GPL-2.0-or-later | Wine `bcrypt`/`secur32`/`crypt32` crypto backends | None | **Prebuilt, vendored by Madeira, not built here.** `Scripts/prepare_wine_crypto_headers.py` byte-matches each to its Git blob and checks every member is iOS ARM64 |
| GnuTLS public headers | 3.8.9 source archive SHA-256 `69e113d8…` (inside Madeira) | `build/gnutls-ios/src/gnutls-3.8.9.tar.xz` | LGPL-2.1-or-later | Compile Wine's GnuTLS backends | Documented `@VERSION@`/iovec substitutions only | Extracted to ignored `ThirdParty/build/wine-crypto-headers` |
| FreeType | 2.13.3, `42608f77f20749dd6ddc9e0536788eaad70ea4b5` | https://github.com/freetype/freetype | FTL or GPL-2.0-or-later (dual) | Wine `dwrite` and Win32u font rendering | None; zlib/bzip2/PNG/HarfBuzz/Brotli disabled | Static iOS library built from source by `Scripts/build_wine_ios_crypto_fonts.py` |
| LLVM | 15.0.7; `llvm-15.0.7.src.tar.xz` SHA-256 `4ad8b2cc8003c86d0078d15d987d84e3a739f24aae9033865c027abae93ee7a4`, `cmake-15.0.7.src.tar.xz` `8986f29b634fdaa9862eedda78513969fe9788301c9f2d938f4c10a3e7a3e7ea` | https://github.com/llvm/llvm-project/releases/tag/llvmorg-15.0.7 | Apache-2.0 with LLVM exception | 34 static libraries required by DXMT's `airconv` shader converter | None | Host `llvm-tblgen` plus iOS ARM64 static libraries, `Scripts/build_llvm15_ios.py`; no tools built for iOS |
| mingw-directx-headers | `9df86f2341616ef1888ae59919feaa6d4fad693d` | https://github.com/misyltoad/mingw-directx-headers (DXMT's pinned submodule) | MinGW-w64 (`COPYING.MinGW-w64.txt`) | Direct3D declarations for DXMT's DXBCParser | None | Submodule initialized in the ignored DXMT checkout |

`ThirdParty/Compat/WineIOSLifecycle.c/.h` is original LGPL-2.1-or-later code
providing Wine's in-process exit and lifecycle storage. DXMT (pinned commit
`ca8a2516`, upstream MIT with GPL fork modifications as recorded above) is
compiled with the local `patches/dxmt-ios-local-d3d11.patch`. The patch
restricts it to public iOS APIs, D3D11 only and local rendering. It leaves out
Madeira's D3D12 path, which depends on Apple's separately licensed Metal Shader
Converter. The UIKit driver uses `patches/wine-ios-uikit.patch` to remove a
private code-signing query.

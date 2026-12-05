# Native Wine bridge investigation

Current state, October 1: the native runtime links with no unresolved
symbols and the signed main app is installed. **GTA V gameplay is not
verified.** The game installation and supplied completed save remain on
the phone. Original Windows console and Direct3D rendering fixtures have
passed; those tests do not establish GTA compatibility.

The latest normal run, `3051B919-6C25-4150-BC2B-7F493882029B`, starts Wine’s
services, PlayGTAV and GTA5, then reaches Direct3D setup. It faults on execute
at `0x13b095945`, relative to GTA’s loaded base `0x138000000`: RVA
`0x3095945`, in the on-disk non-executable `.tls` section. The same relative
target failed in the earlier normal launch. Why the game supplied that
address remains unproven, including any protection-check explanation. The
optional null-write experiment was disabled, suppression count 0. See the
[latest launch assessment](../Reports/local/gta-launch-20261001T095933Z/assessment.json).

Two runtime corrections have physical evidence. The iOS wineserver now
notifies its host pthread correctly; OpenSCManager, running RpcSs and COM
export checks pass with fast synchronization enabled. Wine also retires
executable-copy translations when their backing image is unmapped. Previously
it mistook a reused DLL address for its old image when both had the same
size, routing combase’s entry into uxtheme’s old bytes. The corrected launcher
gets past that failure. See the
[image lifecycle validation](../Reports/local/image-retirement/validation.json).

Pinned wbemprox and its dynamic ATL registrar are bundled. The independent
WMI diagnostic still blocks inside LoadLibrary before registration; WMI is
not validated. Its later LLDB snapshot was taken after the bounded diagnostic
child ended and cannot establish the blocked stack. A compositor timer that
still sampled every thread in quiet mode now respects that setting; the
updated signed main app is installed.

The original executable-memory fixture passed RW/RX rewrites on heap and
image data in an earlier run. It now additionally checks atomic rewrites of
instruction bytes while memory stays RWX, including actual changed bytes
and execution by two threads. The first expanded run passed heap RW/RX,
then failed on the RWX VirtualQuery protection check, before full RWX
execution verification. Its evidence is preserved in
[the first RWX report](../Reports/local/rwx-atomic-first/probe-iphone-wine-exec-memory.json).
The fixture now records the actual permissions and continues checking bytes
and execution while retaining a failed protection verdict; its retest is pending.
Unchanged bytes in a log are insufficient to prove that a store was dropped
without comparing them to the expected write value. Startup still requires
Mac debugger preparation of the executable pool.

Codex is the sole phone/build owner after the user’s handoff. Current evidence
and handoff notes are in [agent coordination](AGENT-COORDINATION.md). Entries
below describe earlier investigations and are not completion claims.

## September 29 build investigation

All six selected bridge files and all **22 native NTDLL core files** now
compile for iPhone ARM64. A new source-only builder also compiles **46
wineserver files**, producing its library without a prebuilt base archive.
Later the same day, real crypto, FreeType font, Win32u/GDI, lifecycle and
UIKit display/controller objects were added. All **127 native objects**
combine into one relocatable object. The strict dynamic-library link is now
blocked by **2 imports, down from 30**; both belong to the DXMT Direct3D-to-Metal
layer (see [DXMT and LLVM 15](#dxmt-and-llvm-15)). No Windows runtime was
installed or executed. These counts measure unresolved dependencies, not
progress toward game compatibility or performance.
The separate [physical FEX arithmetic pass](../Reports/probe-iphone-fex.json)
does not establish Windows API support.

`Scripts/check_wine_ios_bridge.py` compiles the pinned Madeira sources with
the existing Wine-generated Darwin configuration. This reuses a configuration
input for diagnosis; it is **not** proof of a validated iOS configuration.
The script keeps compiler/API errors enabled, uses at most two jobs and
records each source hash, result and private log. It does not run the
upstream scripts that patch a prebuilt wineserver archive or copy output
libraries into the candidate app.

## Earlier baseline (before the September 29 source fixes)

| Source | Baseline | With public memory-read adapter |
|---|---|---|
| thread_ios.c | Failed: undeclared memory-read call | ARM64 object compiled |
| process_ios.c | Failed: undeclared memory-read call | ARM64 object compiled |
| loader_ios.c | Failed | Still failed: misplaced startup declaration and macOS-only APIs |
| virtual_ios.c | Failed | Still failed: memory API declarations absent from the iOS SDK |
| signal_arm64_ios.c | Failed | Still failed: missing declarations and unsupported memory API references |
| server_ios.c | Failed | Still failed: newer resource-usage field and desktop bootstrap API |

[Baseline evidence](../Reports/wine-ios-bridge-check.json),
[adapter build evidence](../Reports/wine-ios-bridge-check-public-memory.json).
An emitted object does not prove that its other imports resolve or that its
behavior is correct on a physical phone.

## Public memory read

The original LGPL-2.1-or-later adapter
`ThirdParty/Compat/WineIOSMemoryRead.h` uses SDK-declared `vm_read_overwrite`
for the candidate's own-process diagnostic reads. Compile-time checks require
64-bit addresses/sizes. It checks address-range overflow and rejects another
task or a null output-count pointer. Failures propagate as failures with
zero bytes read. It does not invent inaccessible memory contents or manually
declare an unsupported system function.

The test reads and compares a complete allocated page, verifies the returned
byte count, rejects both source/destination overflow, invalid task and null
output pointer, and verifies failure for a protected unreadable page.
It passed on the Intel Mac under AddressSanitizer and UndefinedBehaviorSanitizer
and compiled against the iPhoneOS SDK with warnings treated as errors.
This adapter test has not run on the phone. The two compiled Wine objects
reference public `vm_read_overwrite` and no `mach_vm_read_overwrite` symbol.

```sh
clang -Wall -Wextra -Werror -fsanitize=address,undefined \
  Scripts/test_wine_ios_memory_read.c -o Reports/local/wine-memory-read-test
Reports/local/wine-memory-read-test
# The two baseline compile modes require pristine candidate bridge sources.
# Use the current patched workflow below for this checkout.
```

## Current source-build workflow

```sh
python3 Scripts/prepare_wine_ios_native_bridge.py
python3 Scripts/test_wine_ios_virtual_memory.py
python3 Scripts/check_wine_ios_bridge.py --public-vm --full-core
python3 Scripts/build_wineserver_ios.py
python3 Scripts/build_wine_ios_support.py
python3 Scripts/prepare_wine_crypto_headers.py
python3 Scripts/build_wine_ios_crypto_fonts.py   # also builds FreeType
python3 Scripts/build_win32u_ios.py
python3 Scripts/build_wine_ios_lifecycle.py
python3 Scripts/build_wine_ios_uikit.py
python3 Scripts/build_llvm15_ios.py              # hours on the 2-core Mac
python3 Scripts/build_dxmt_ios.py
python3 Scripts/link_wine_ios_runtime.py
```

The link command exits nonzero and records `LINK_BLOCKED` while any import is unresolved.
It does not ignore undefined symbols or add placeholder implementations.
[Six-file check](../Reports/wine-ios-bridge-check-public-vm.json),
[22-file core build](../Reports/wine-ios-bridge-check-public-vm-full-core.json),
[46-file server build](../Reports/wineserver-ios-build.json),
[four-file support build](../Reports/wine-ios-support-build.json),
[actual combined-link result](../Reports/wine-ios-native-link.json).

The recorded fixes move a startup declaration outside an x86-only branch,
exclude unused macOS startup/bootstrap functions whose callers were already
excluded on iOS, use SDK declarations for clock/cache operations, and remove
a local variable's collision with Apple's `host_page_size` function.
An unavailable SDK telemetry field is labelled unavailable rather than filled
with an invented value. Internal helper declarations now match their definitions.

`WineIOSVirtualMemory.h` supplies original own-task adapters for allocation,
mapping/remapping, protection, region queries, writes and purgeable state,
using public SDK `vm_*` declarations. Pointer outputs use local SDK types;
errors propagate. Null pointers, overflowing ranges, other-task requests and
global purge requests are rejected. There is no added executable-memory
permission. The [adapter test](../Reports/wine-ios-virtual-memory-test.json)
passed **52 host checks under ASan and UBSan** and compiled for iPhone ARM64
with warnings treated as errors. These adapter tests have not run on the phone.

The wineserver builder enumerates every source from the pinned Wine manifest
and applies the candidate's recorded iOS replacements. It corrects private
header lookup and Darwin/Wine macro include ordering. It renames client/server
collisions across every server object, including `native_machine`,
`supported_machines_count` and `server_start_time`; those variables are distinct
in desktop Wine's separate processes. All input/output hashes are recorded.
No prebuilt base archive, app installation or fake API success is introduced
by these build scripts. Existing upstream runtime behavior is not thereby validated.

## Synchronization, networking, audio and platform guards

`Scripts/build_wine_ios_support.py` compiles the pinned `madsync.c`,
`nsi_unixlib_ios.c`, Winsock `unixlib.c`, and `audio_null_ios.c`. Compiler errors
remain enabled. The linker verifies their source, object and non-system header
hashes before combining them with the core/server objects. Actual linking
resolved all five synchronization imports, the NSI and Winsock tables, and
the audio table without adding placeholder implementations.

Despite its filename, this version of the upstream audio source includes a
RemoteIO output path, with a silent fallback if audio initialization fails.
Neither audio path has been tested here. Two missing NTDLL declarations are
supplied by `WineIOSAudioNTDeclarations.h`; compilation against the pinned
Wine headers with warnings treated as errors verifies their types. The strict
link uses the iPhone SDK's AudioToolbox framework. NSI remains the candidate's
limited TCP-table implementation, not a complete network-information backend.

`wine-ios-system-platform.patch` excludes the desktop IOKit headers and
hardware/power paths when `WINE_IOS` is defined. The iPhone build uses Wine's
existing generic virtual firmware tables and returns `STATUS_NOT_IMPLEMENTED`
for the unsupported battery-state query. It does not report physical iPhone
firmware or battery measurements. All 22 core sources were rebuilt; their
system object has no IOKit or `mach_vm_*` imports. This resolves seven desktop
imports without supplying fake IOKit functions or linking host Mac libraries.
The reused Darwin configuration still needs a wider iOS feature audit.

At that point, 15 imports remained: lifecycle/reporting (7), crypto (3),
fonts (1) and graphics (4). Integrating each group exposed a few further
dependencies, and all were then resolved as described below.

## Crypto and fonts

`Scripts/prepare_wine_crypto_headers.py` extracts GnuTLS 3.8.9 public headers
from the source archive pinned inside Madeira (SHA-256 `69e113d8…`) and audits
the four **prebuilt** iOS archives Madeira commits (`libgnutls.a`, `libnettle.a`,
`libhogweed.a`, `libgmp.a`). Each must byte-match the pinned Git blob, and every
member must be an iOS ARM64 Mach-O object. These archives were not built here;
they are vendored binaries with their own license and relink obligations
([audit](../Reports/wine-crypto-dependencies.json)).

`Scripts/build_wine_ios_crypto_fonts.py` builds FreeType 2.13.3 (`VER-2-13-3`,
commit `42608f77`) from source as a static iOS library with its optional
compression/PNG/HarfBuzz dependencies disabled. It then compiles Wine's real
`bcrypt` and `secur32` GnuTLS backends, Madeira's `crypt32` Unix library, its
FreeType-backed `dwrite` bridge and its static GnuTLS symbol table. Before
compiling, it confirms every GnuTLS function Wine loads is present in that
table and exported by the archive (69 required, 106 exported). Missing
Wine public headers are generated with the pinned WIDL tool, not copied from an SDK
([build record](../Reports/wine-ios-crypto-fonts-build.json)).
None of these paths has been executed.

## Win32u / GDI

`Scripts/build_win32u_ios.py` compiles all **46** Win32u and DIB-driver sources
(41 in `win32u/` plus 5 in `dibdrv/`, excluding `main.c`), using Madeira's
recorded iOS replacements for seven of them (class, winstation, sysparams,
defwnd, driver, message, freetype). It links against the FreeType build above.
Object names are prefixed so `dibdrv/bitblt.c` and `dibdrv/dc.c` cannot
overwrite their `win32u/` namesakes; this was re-checked during the link
([build record](../Reports/win32u-ios-build.json)).

## Lifecycle host

`ThirdParty/Compat/WineIOSLifecycle.c` (original, LGPL-2.1-or-later) supplies
the in-process contract Madeira's `wine_ios_exit.h` shim expects: four
thread-local exit variables, `fatal_error`, `g_wineserver_should_stop`,
`wine_build`, and `pc_wine_invoke`. That function runs a Wine entry point and
catches the shim's `longjmp` exit, rather than letting Wine terminate the app.
It rejects nested invocation and does not catch crashes or signals. The host
test ran eight threads under ASan and UBSan: 80 trapped exits, 80 normal
returns, nested-call rejection and fatal-error propagation all passed
([record](../Reports/wine-ios-lifecycle-build.json)). The iOS object is compiled
with `PCG_WINE_UIKIT_PHASE_LOGGER` so it does not also define `winios_phase`,
which the UIKit driver owns.

## UIKit display and controller driver

`Scripts/build_wine_ios_uikit.py` compiles Madeira's `Winios.m` (window,
cursor, touch/keyboard and compositor bridge), `WiniosGamepad.c` and
`IOSDisplayShim.m` for iPhone. `wine-ios-uikit.patch` removes their private
`csops` code-signing query, and the build fails if that import reappears
([record](../Reports/wine-ios-uikit-build.json)).

These objects had compiled but were not yet part of the link, which left 13
`winios_*` driver imports unresolved even though `Winios.o` defines them.
Adding them only to the final link would not work. `Winios.m` calls
`winios_drv_post_key`, `winios_drv_post_mouse`, `winios_dump_window_tree` and
`ios_dump_all_thread_stacks`. Wine compiles those functions with hidden
visibility, and symbol inspection showed the relocatable step turns them into
local symbols that later-linked objects cannot reach. The link script therefore
feeds the UIKit objects into the relocatable step itself. It also links CoreText (which resolved
`kCTFontCollectionRemoveDuplicatesOption`), CoreGraphics, ImageIO, QuartzCore,
Metal, UIKit and GameController. With that change the strict link went from 16
missing imports to **2**, both defined by DXMT:

| Remaining import | Referenced by | Defined in |
|---|---|---|
| `dxmt_winemetal_unix_call_funcs` | `NtQueryVirtualMemory` (unix-call table lookup) | DXMT `winemetal_unix.c` |
| `madeira_wmt_released_class` | `ios_mach_exception_thread` (fault diagnostics; weak import) | DXMT `winemetal_unix.c` |

## DXMT and LLVM 15

DXMT's Metal side calls the `SM50*` functions of `airconv`, DXMT's
DXBC-to-Metal shader converter. `airconv` is C++ built on LLVM 15 and runs
LLVM's full optimization pipeline (`PassBuilder`), so it needs 34 LLVM static
libraries, not a small subset. Madeira builds them in two stages: a host
`llvm-tblgen`, then iOS libraries generated with it.

`Scripts/build_llvm15_ios.py` reproduces that recipe from the official
LLVM 15.0.7 source archives, verifying their SHA-256 hashes
(`llvm-15.0.7.src.tar.xz` `4ad8b2cc…`, `cmake-15.0.7.src.tar.xz` `8986f29b…`). It builds no
tools, utilities or code-generation targets for iOS. Madeira's recipe also edits
`AddLLVM.cmake` to use `-dead_strip`, but that only affects linked executables
and dylibs. Because this build produces static archives only, the edit is not
applied and the LLVM source stays unmodified.

`Scripts/build_dxmt_ios.py` compiles the same object list as Madeira's
`build/dxmt-ios/build.sh`: the Metal side (`winemetal_unix.c`, `cache.c`),
15 `airconv` sources and three DXBCParser sources. It verifies the pinned DXMT
commit (`ca8a2516`) and the recorded `dxmt-ios-local-d3d11.patch`, and it
compiles with that patch's switches:

- `PCG_IOS_SHADER_TARGET` emits `air64-apple-ios18.0` modules with an iOS
  metallib header. The header values match a library produced by Apple's own
  Metal toolchain ([reference](../Reports/dxmt-ios-platform-reference.json)).
- `PCG_PUBLIC_IOS_API_ONLY` removes private Metal Mach-port texture/event
  sharing and `bootstrap_register2`. Those calls now return
  `STATUS_NOT_IMPLEMENTED`. The build fails if the private import or selectors
  reappear in an object.
- `PCG_D3D11_ONLY` leaves out Madeira's D3D12 converter, which depends on
  Apple's separately licensed Metal Shader Converter.
- `PCG_LOCAL_RENDERING_ONLY` disables the remote-Metal client.

The three bundled shader helpers (`air_msad`, `air_samplepos`,
`air_tessellation`) are compiled with the installed Metal toolchain for
iOS 18.0 and embedded as C arrays. Whether LLVM 15's bitcode reader accepts
this toolchain's AIR output is a runtime question and has not been tested.

DXBCParser includes DirectX headers from DXMT's pinned
`include/native/directx` submodule (`misyltoad/mingw-directx-headers`, commit
`9df86f23`, MinGW-w64 license), which was initialized for this build.

**Deployment target.** Compiled for iOS 17.0, the DXMT Metal side makes one
unguarded iOS 18 API call (`MTLCopyAllDevices`), and the shader libraries it
generates declare iOS 18.0. The combined Wine/DXMT runtime link check therefore
targets **iOS 18.0**, matching Madeira's tested configuration. Every
iPhone 15 Pro or later can run iOS 18, and the test phone runs iOS 27. The main
app still targets iOS 17 and does not link this runtime.

The DXMT objects also reference hidden Wine symbols (diagnostic counters and
`ios_xp_set_role`), so they join the relocatable step as well. The LLVM
archives, `libc++` and SQLite (DXMT's shader cache) are added only to the final
dylib link.

## First Windows program through Wine on the iPhone — PASS

With DXMT built, the strict link has **zero** unresolved imports. The
`--wine-probe` configuration of RuntimeDeviceProbe (`Scripts/generate_project.py
--wine-probe`) links the whole native runtime statically and bundles the
audited Madeira ARM64EC Windows modules, NLS tables and prefix template
([bundle audit](../Reports/wine-probe-bundle.json)).
`Scripts/run_wine_probe_device.py` installs it, launches it and waits until
the app has shaped its address space. It then has public LLDB allocate and zero a 128 MiB
RX pool, detach, and collect the app's report.

`RuntimeDeviceProbe/WineProbe.m` (original, with review fixes from Codex):

- reserves `[0x140000000, +128 MiB)` and the run above it at image load, then fills
  low holes so the debugger's first-fit pool lands above FEX's `0x119000000`
  floor. The earlier FEX test's pool had landed at `0x115400000`;
- creates the RW alias, publishes `WINE_IOS_JIT_RX/RW/SIZE`, seeds the prefix,
  links the Windows modules into `system32`, and starts wineserver as a thread
  over an injected socketpair;
- runs `__wine_main` under `pc_wine_invoke`, capturing guest stdout and Wine's stderr
  separately.

**First physical run** (`0A721802`) got as far as executing the fixture's x86-64 code
through FEX. The fixture computed 42 and reached its `WriteFile` call, then
died with `STATUS_ILLEGAL_INSTRUCTION` at a 64-byte-aligned PC in the JIT
pool. Root cause, found independently by Codex and Claude: the reused Darwin
`config.h` lacks `HAVE___CLEAR_CACHE`, so `NtFlushInstructionCache` was a
silent no-op on ARM64, and FEX executed stale instructions. The iOS SDK
exports no `__clear_cache`. `ThirdParty/Compat/WineIOSConfig.h` (force-included
after `config.h`) routes the flush to the public `sys_icache_invalidate`.

**Second physical run** (`F4E02A18-0FF3-4108-BB20-AA5BCF2DC7AB`, iPhone18,2,
iOS 27.0) **passed**. The original console fixture printed exactly
`PCGameRuntime x64 guest: 42`, exited with 0, and wineserver stopped cleanly. The
debugger had detached before Wine started
([report](../Reports/probe-iphone-wine-console.json)). The app had 3353 MiB of
available memory at launch. This proves Wine + FEX console execution on
this device with Mac-side debugger preparation only; it does not prove
graphics, phone-only startup or GTA V.

## Direct3D 11 through DXMT on the iPhone — PASS

Run `B914738E-79BC-4327-A211-6B067421A142` used the same build with
`--fixture d3d11`. The original off-screen triangle fixture created a hardware
D3D11 device, compiled its shaders through Wine's `d3dcompiler_47`, drew, copied
to a staging texture and verified a red centre and black corner. It printed
`{"workload":"d3d11-triangle","featureLevel":45056,"pixelsVerified":true}` and
exited with 0. The trace shows `winemetal.dll`, `DXGI.DLL` and `d3d11.dll` (DXMT)
loading. The verdict is parsed strictly: exact workload, feature level
0xb000, and a JSON boolean.

## Larger pool and memory limit — measured

`WineProbe.m` now accepts `--wine-pool-mib=256|512` and exports
`pc_wine_probe_requested_pool_bytes`. Codex's `lldb_allocation_probe.py`
refuses a mismatched size and checks the whole range before zeroing it with
one reusable 1 MiB buffer. `RuntimeDeviceProbe/WineProbe.entitlements`
requests `com.apple.developer.kernel.increased-memory-limit`. The free
Personal Team provisioned it, and the signed app carries it.

Run `E2031711-99EF-41B8-B45D-56D2570F22B0` repeated the D3D11 fixture with a
**512 MiB** pool at RX `0x1489f8000`, above the floor and outside the window.
It **passed**. Available memory at launch rose from **3353 MiB to 6121 MiB**
with the entitlement. Wine now reports 6144 MB of physical memory to Windows
programs (`ml992`). Codex's static GTA estimate (125–155 MiB of images) fits
inside 512 MiB with room left for FEX code buffers. That is an estimate,
not a measured GTA load.

## On-screen Direct3D 11 presentation — PASS

`PCGameRuntime/Fixtures/d3d11-present.cpp` (original) creates a Win32 window
and a flip-model D3D11 swap chain (1280×720, feature level 11_0). It presents
300 frames with vsync while pumping messages, and verifies the last back
buffer (red centre, blue corner) before presenting it. Stage markers go to
stderr. With `--wine-fixture=present`, the probe first puts a window-level
`CAMetalLayer` on screen and registers it through DXMT's display shim
(`madeira_display_set_layer`). The layer is created before placement,
because Metal's own allocations otherwise took the freed pool range (the
debugger's pool then fell below FEX's floor, which the LLDB range check
caught).

The first on-screen attempts crashed at the first `PeekMessage`/
`DispatchMessage`, which jumped to a stack address. Cause: the pinned
`virtual_ios.c` leaves win32u's Unix side dormant (stub call table) unless
`MADEIRA_WIN32U=1` is set, as Madeira's own launcher always does. With it set, run
`0DE4D2F4-CAB3-4106-BCEB-CB4377B24102` **passed** on the iPhone 17 Pro Max
with a 512 MiB pool. Output:
`{"workload":"d3d11-present","featureLevel":45056,"frames":300,"presentFailures":0,"pixelsVerified":true,"averageFrameMs":15.424,...}`,
exit 0. That's 300 presents with no failure, about 65 FPS (vsync-limited), and
pixels verified ([report](../Reports/probe-iphone-wine-present.json)). The
user watched the phone and confirmed seeing the red triangle on the blue
background.

## Main app: PLAY through Wine

`Scripts/generate_project.py --wine-runtime` links the same host into the main
PCGameRuntime app: `WineProbe.m` (game mode), the Windows modules, NLS,
prefix, the runtime link inputs and the memory entitlement. It always
reserves address space at launch (`PC_WINE_HOST_ALWAYS`) with a 512 MiB pool.
PLAY maps the imported installation folder as drive `D:`, puts up the display
layer, prepares placement and waits. Then
`python3 Scripts/prepare_wine_pool.py` on the Mac attaches, prepares the pool
and detaches, and the app starts the imported executable through Wine with no
timeout. Phone-only startup (StikDebug) is not integrated yet.

Windows console execution and the original D3D11 render/presentation workloads
passed on the physical phone, as recorded above. GTA initialization and
gameplay remain unverified.

## Lite archive transfer and main-app checks

The selected `gta_data/` ZIP tree expands to 48,944,475,157 bytes in 838 files.
`Scripts/transfer_game_usb.py` sends it over USB using bounded Mac staging,
CRC checks and a resumable checkpoint. It writes a SHA-256 manifest last.
The app verifies every received file and references Documents/Incoming/GTA5
in place, avoiding a second expanded game copy. The folder is visible in Files.

Developer launch arguments: `--usb-transfer-session` keeps the app awake and
writes its storage preflight; `--import-usb-game` verifies/imports a completed
transfer; `--play-imported-game` starts the imported executable. PLAY still
requires `Scripts/prepare_wine_pool.py` on the Mac.

The game-mode report used to box a NULL expected-output string, which could
throw before Wine started. It now records JSON null for game expectations.
Worker startup failures are surfaced, and referenced-folder access is
released on exit. The tested display-before-placement order is retained.
The first transfer attempt stopped at storage preflight; no game data was
copied. Raw free space and reclaimable download capacity disagreed, so the
preflight now uses Apple's public important-usage capacity measurement.

September 30 transfer update: after the user freed storage, the app measured
80.6 GB important-usage capacity and 68.4 GB raw free space. The bounded USB
transfer is in progress; see `Reports/local/usb-game-transfer.log` and its
checkpoint directory. `Scripts/run_imported_game_device.py` automates the
post-transfer hash verification/import, pool preparation and capture of a real
game launch. It explicitly records gameplay as unverified until separately
observed. A secondary Codex reviewer checked the first-launch call path and
found an already-imported retry argument issue, fixed in source and handled
by the runner. No game run has occurred at this update.

September 30 completion: all 838 game files (48,944,475,157 bytes) and their
manifest reached the iPhone. Initial integrity verification cancelled before
import. A 256 MiB host regression reproduced whole-file buffer retention in
the synchronous FileHandle hashing loop. Per-chunk autorelease pools fix the
retention; all 27 core tests pass. The app now records byte progress, sampled
footprint and cancellation reason. An unattended build/install/verification
retry is active; consult `Reports/local/usb-unattended-status.json`. File
transfer completion does not yet establish integrity verification or gameplay.

First real launch (A77E9A4B): all transferred hashes verified and container
imported; sampled verification peak34.4 MB after the streaming fix. Wine
mapped GTA5.exe, initialized dependencies and started PlayGTAV.exe as a child.
The initial process then exited, and the host stopped wineserver too early.
This is a host session-lifetime bug, not a demonstrated complete game exit.
The game-mode host now retains Wine after the initial process returns and
records that return separately. It makes no child/gameplay success inference
from a live server. Fixture shutdown is unchanged. A signed rebuild and
physical launch retry run locally without chat polling; status remains in
Reports/local/usb-unattended-status.json. Main game entry/rendering, controls
and audio still require observation.

September 30 second launch (0EFD1E79): retaining the Wine session allowed
PlayGTAV.exe to launch a second GTA5.exe instance. The iOS app then terminated
before any game frame was verified. The last RUNNING JSON is stale after that
termination. A bounded attached-debugger diagnostic is being prepared to
capture a native exit or fault; it does not count as standalone gameplay.

The user-provided archive includes SGTA50015 and its identical backup under
extra/Partidas guardas y Completas/Partida Completa. Its UTF-16 label says
100.0% complete. Both were installed in the package's documented V13 save
location beneath the Wine user's AppData/Roaming directory, derived from the
actual phone user.reg. Both files were pulled back and SHA-256 verified.
See Reports/local/gta-completed-save/report.json. The save has not yet been
loaded by GTA, and free roam remains unverified.

September30 native failure investigation: launcher-first run DCA6B954 also
terminated at the first16MiB FEX call/return-stack decommit. A public devicectl
console monitor captured signal6 (abort). The memory census used vec[1024]
for a16MiB allocation starting4KiB into a16KiB host page; Darwin mincore rounds
the range to1025pages. The page-span helper now checks rounding/overflow and
the census supplies1025bytes with an exact-capacity guard. Host AddressSanitizer
reproduced the old buffer overflow and passes the fixed boundary cases
(Reports/local/page-range-regression.json). The native core rebuilt; strict
link/app rebuild and physical GTA regression are next. This is a confirmed
source bug, with its role in the phone termination still being tested.

## October 1 physical continuation

The updated DXMT geometry-input handling passed the original Windows
geometry fixture on the iPhone as run
`506F922E-2C95-45DF-BCEB-31EA998E3C51`. It created a D3D11 device at feature
level 11_0 and verified rendered pixels; the guest exited with 0. See
[geometry report](../Reports/probe-iphone-wine-geometry.json).

The rebuilt main app then ran the existing verified installation through
`PlayGTAV.exe`, run `AFE73FB4-B850-4863-B424-EE9B89920FCE`, with the optional
null-write experiment disabled (suppression count 0). GTA reached D3D11
initialization without the previous geometry assertion. The app still
terminated with exit code 76 before any gameplay was verified.

The terminal guest exception is an execute access violation at
`0x143105945`. Relative to the actual loaded GTA image at `0x140070000`, this
is RVA `0x3095945`, inside the non-executable `.tls` section. FEX's three
registered GTA executable intervals exclude that address. This identifies
the failed target but does not establish why GTA supplied it, a permission
tracking defect, or a protection-check cause. A separate host fault later
loops at `0x71fb3a13e8` and ends the app. Full evidence is in
[launch assessment](../Reports/local/gta-launch-20261001T080952Z/assessment.json).

An original Windows executable-memory fixture now tests code written to
heap memory and initially non-executable PE image data. It checks 64 RW/RX
rewrites per region, instruction-cache flush, reported permissions and actual
results on two threads. Physical run `EC393D89-013F-465C-A8A7-28FA4C0E7FF6`
passed with exit 0 and all values/permissions verified after debugger detach.
See [earlier executable-memory report](../Reports/local/image-retirement/prior-exec-memory.json).
The fixture does not exercise in-place RWX self-modifying-code faults. These
results establish working RW/RX transitions for this workload; the game’s
failed target and gameplay remain unresolved.

The independent services diagnostic reproduced RPC error 1726 with fast
synchronization enabled: the svcctl pipe exists and accepts binds, but reply
reads have incorrect byte counts. A supported `inproc-sync = 0` comparison
made OpenSCManager succeed and RpcSs reach running state. WMI registration
still timed out. The comparison used a separate configuration directory and
left normal configuration untouched. See
[synchronization comparison](../Reports/local/services-sync-comparison/experiment.json).

The iOS server notification path now resolves the recorded host Mach thread
to its pthread and calls public `pthread_kill`, without requiring the absent
separate-process task port. It checks the host PID and preserves existing
process-memory behavior. Real cross-thread delivery and error checks passed
ASan/UBSan host tests; server build, strict link and signed app installation
passed. Physical run `386F9692-0A38-4129-999B-5EC13BEEC2CA` then passed
SCM/RpcSs/COM with fast synchronization enabled; WMI module loading remains
blocked before registration.

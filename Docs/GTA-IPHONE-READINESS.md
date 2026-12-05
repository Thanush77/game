# GTA V iPhone runtime requirements

September 30, 2026. The combined Wine/FEX support and DXMT native runtime
links, and the signed main app is installed. GTA launch attempts reached its
launcher and child-process initialization; **no GTA frame or gameplay has
been verified.** All 838 selected game files and the supplied completed save
are on the phone and hash-verified. This
document identifies specific requirements from the actual local executable;
it does not infer playability from compilation, archive size or phone model.

Machine-readable results: [gta-iphone-readiness.json](../Reports/gta-iphone-readiness.json).
Codex owns the current main-app transfer/device test after Claude's handoff;
current messages and ownership are in
[AGENT-COORDINATION.md](AGENT-COORDINATION.md).

The first full Wine console run reached the original fixture's `WriteFile`
call on the physical phone, then failed with `0xc000001d` and no stdout
([run evidence](../Reports/local/wine-first-console-failure/probe-iphone-wine-console.json)). Its log and the
compiled native object confirm that `NtFlushInstructionCache` was returning
success without flushing: the reused Intel Darwin configuration had disabled
`HAVE___CLEAR_CACHE`. FEX uses that API to publish generated ARM64 code.
The configuration fix subsequently passed the physical console run
`F4E02A18` (exact stdout and exit 0). The off-screen D3D11 run `E2031711`
verified pixels with a 512 MiB pool, and on-screen run `0DE4D2F4` presented
300 frames with zero presentation failures and verified pixels. Reports:
`Reports/probe-iphone-wine-{console,d3d11,present}.json`. These original
workloads do not establish GTA gameplay or its frame rate.

## Verified executable facts

Nine previously extracted executable/graphics/media files were checked against
the ZIP directory CRCs. Their hashes and all 140 vendored runtime-module hashes
match the static-analysis record. No second game extraction was needed. The
full archive was not CRC-verified and authenticity was not established.

| GTA5.exe property | Measured value |
|---|---|
| SHA-256 | `e5db0e8a1f8f6d743c09fcf95973197b9b49645dfd95b4ed15d8c7a7ba9de3f7` |
| CPU / executable format | x86-64 / PE32+ |
| File size | 46,263,280 bytes |
| Preferred image base | `0x140000000` |
| Loaded image size | 63,526,912 bytes; 60.584 MiB |
| Image rounded to iPhone 16 KiB pages | 63,537,152 bytes |
| Executable section virtual bytes | 38,797,824 |
| Ordinary imports | 445 symbols from 33 DLLs |
| Delay imports in this executable | None |
| Relocations | Present; 183,566 DIR64 entries; `RELOCS_STRIPPED` clear |
| TLS | Present, 2,194-byte template; callback list empty |

The empty TLS callback list does not remove the requirement for Windows
thread-local storage. Dynamic DLL loading also remains possible despite an
empty delay-import directory. LLVM's PE header inspection independently
agrees with the key image and relocation fields.

## Concrete memory requirements

The pinned Wine allocator copies an entire PE image into its executable pool,
then reserves x18 trampolines and sometimes an additional alignment page.
Counting only `.text` underestimates this runtime's requirements.

| Static analysis case | Inspected modules | 16 KiB-rounded image total |
|---|---:|---:|
| GTA ordinary import closure, plus NTDLL and FEX module | 58 | 125.4375 MiB |
| Including selected graphics modules and delayed imports | 79 | 154.828125 MiB |
| Launcher ordinary import closure, plus NTDLL and FEX module | 6 | 10.421875 MiB |

These are sums of mapped image sizes under the analysis's selected DLL
resolution, not measured resident memory or a claim that every optional
module loads together. The analysis prefers the vendored Wine module where
the game package supplies the same filename. Actual DLL overrides can change
both behavior and memory usage.

The incomplete ordinary closure left **2.5625 MiB** in the original 128 MiB
probe pool before FEX translated code, trampolines, uninspected imports or
dynamic loading. That pool is not an established GTA budget.

The validated 128/256/512 MiB setting is now shared by the app and debugger.
512 MiB passed both D3D11 workloads. The increased-memory entitlement raised
reported available memory at launch to about 6,121 MiB (5.98 GiB). GTA's actual working
set and pool consumption remain unmeasured; static image totals exclude
translated code and other runtime allocations.

The debugger helper now implements the size contract, range checks and
reusable zero buffer. It accepts the current 128 MiB host without a new size
symbol; 256/512 MiB require the app to export an exact matching request.
Its 23 host contract/fault-injection checks passed, including short writes
and rollback failure ([test record](../Reports/local/lldb-pool-contract-test.json)).
The app/runner setting and physical 512 MiB tests are now complete.

## Executable-window conflict

The upstream window at `0x140000000` is released only for a matching mapping
of at least 64 MiB. **This GTA image is smaller than that threshold.** Keeping
the reservation can obstruct its preferred address just as it obstructed the
small console fixture. Increasing the window size alone does not fix that.

The probe now releases its temporary image reservation after pool placement
and before entering Wine. A later game host should retain that behavior, or
use an exact target-image handoff with bounds checks. Relocations being
present does not prove this modified executable tolerates every relocation.

## DLL and graphics coverage

All 33 directly imported DLL filenames exist in either the runtime bundle or
the game ZIP. That establishes file presence only. The inspected ordinary
closure found no missing named/ordinal exports, but remains incomplete:
the packaged `bink2w64.dll` imports `asiloader.dll` and `launc.dll`, which were
inventoried without extraction or execution. No changes to those files or
their behavior were made.

The optional/delayed closure also reaches absent `advpack.dll`, `cabinet.dll`,
`cryptsp.dll`, `evr.dll`, `gdiplus.dll`, `glu32.dll`, `mlang.dll`, `mss64.dll`
and `shdocvw.dll`. Their absence is a potential path-specific failure, not
proof that all are required at startup. Use the actual loader trace to decide
which implementation is needed; never substitute dummy-success DLLs.

The source-built native DXMT path targets iOS Metal and D3D11. The original
D3D11 fixture creates a hardware device, compiles shaders, draws, copies to
a staging texture and checks red centre/black corner pixels. Passing that
test established one real off-screen render, followed by the 300-frame
window presentation pass. GTA's shader/resource usage, audio and controller
behavior still require separate execution evidence.

## Acceptance sequence

1. A fresh physical Wine console report must show exact expected stdout,
   completed invocation and exit code zero, after debugger detachment.
2. The physical D3D11 fixture must verify its actual pixel readback and exit
   zero. Associate the report with the current launch, not a saved prior run.
3. Run the game with module-load and pool diagnostics. Capture its actual
   first frame and address the earliest reproducible runtime failure.
4. Exercise free roam with live controls, presentation and audio. Measure
   frame times and memory/thermal pressure over a sustained session.
5. Integrate the verified host into the main app's import-and-launch flow,
   including repeated launch and truthful reporting of debugger setup.

The main app now integrates Wine/FEX/DXMT via `generate_project.py
--wine-runtime`. PLAY waits for `Scripts/prepare_wine_pool.py` on the Mac;
phone-only executable-pool preparation remains unimplemented. No game launch
or smooth-play guarantee is recorded by this assessment.

## Transfer without a second full Mac copy

The selected ZIP's `gta_data/` contains 838 files totaling 48,944,475,157 bytes.
Its largest file is 2,994,292,736 bytes. `Scripts/transfer_game_usb.py` overlaps extraction and copying with
at most two 512 MiB batches or larger individual files, checks ZIP CRCs,
records SHA-256 hashes, and merges batches over USB into
`Documents/Incoming/GTA5`. A checkpoint permits resuming; only a completed
transfer gets a valid manifest. No archive program is run on the Mac.

The main app writes fresh free-storage measurements to
`Documents/transfer-status.json`. Launch with `--usb-transfer-session`
before starting the transfer. After transfer, launch with
`--usb-transfer-session --import-usb-game` to hash-check every received file
and run the normal GTA structure/PE importer in reference mode. This keeps
one expanded game copy on the phone, visible under Files → PC Games → Incoming.
`--play-imported-game` additionally starts the Wine launch test after import.
The transfer itself, integrity verification, successful process start, and
playable graphics/input are separate results.

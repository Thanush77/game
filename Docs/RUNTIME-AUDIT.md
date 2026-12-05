# Runtime audit — September 27, 2026

**The application does not yet contain the execution stack needed to run
the supplied GTA V executable.** This audit includes a fresh simulator
launch and actual tests; no game launch or physical-iPhone result is inferred.

September 28 follow-up: the development-signed execution probe was installed
on the physical iPhone after certificate and Apple developer-image setup. Its
initial app-trust obstacle was resolved. Actual generated-code execution then
failed in ordinary and normal LLDB-attached modes for the tested mmap/mprotect
method; neither run returned a value.
The table below preserves the September 27 audit; see the
[current device record](DEVICE-PROBE.md) for subsequent results.

## Checks completed

| Check | Actual result | Limit |
|---|---|---|
| Core test suite | 22 tests, zero failures on Intel Mac | Includes synthetic import/persistence/cancellation, path isolation, PE parsing/mapping, diagnostics and controller state conversion; not full game compatibility |
| Original Windows console fixture | Executed with Unicorn on the Mac; exact output, result 42 and exit 0 | Three minimal ABI calls; no Wine or ARM64 translation |
| Native Metal on Mac | Verified triangle pixels; cold cache then warm hit | No Direct3D translation |
| App build | Simulator and unsigned ARM64 iPhone builds succeeded | No device signing or installation |
| Simulator app launch | Opened on iPhone 16 Pro Max simulator, iOS 18.1 | Intel-hosted simulator, not an iPhone 17 Pro Max |
| Native Metal inside simulator app | Verified red center and black corner pixels; fresh diagnostic report exported | Pipeline archive deliberately disabled for the previously observed simulator serializer crash |
| Original Windows GDI / D3D11 workloads | Compiled and PE-inspected | No Windows graphics backend available to execute them |
| Supplied GTA V Lite executable | Shared PE image loader returned `LOAD_UNSUPPORTED`, exit 1 | Rejected before any guest code execution |
| Physical iPhone 17 Pro Max | Not detected by Xcode during this audit | JIT, signing, game execution, performance and thermal behavior untested |

Evidence: [simulator screenshot](../Reports/simulator-audit.png),
[fresh app diagnostics](../Reports/simulator-runtime-audit.json),
[exact game loader failure](../Reports/gta-lite-loader-test.json),
[console result](../Reports/x64-conformance.json),
[graphics fixture build](../Reports/windows-fixture-build.json).
Build and unit-test logs remain under `Reports/local`.
The simulator was shut down after capturing its results to free Mac memory
for candidate compilation; its data was not erased.

## Exact game failure

The tested file has SHA-256
`e5db0e8a1f8f6d743c09fcf95973197b9b49645dfd95b4ed15d8c7a7ba9de3f7`,
matching the executable previously read and CRC-checked from the user's ZIP.
It is x86-64 PE32+, with a nonzero entry point in an executable `.text`
section, and a TLS directory. The current loader rejects any TLS directory.
Its error is:

```text
[PE] LOAD_UNSUPPORTED at load: Loader requires an x86-64 PE32+ entry point and no TLS callbacks.
```

The implementation checks for the TLS directory's presence; the diagnostic
does not establish that actual callbacks were enumerated. Removing this
guard would silently omit Windows TLS setup and would not produce a correct
game loader. The intended mature Windows runtime must supply that behavior.

## What is missing from the app

| Required capability | Current implementation |
|---|---|
| ZIP download → game folder | Folder import exists; ZIP extraction must currently happen in Files before selecting `gta_data` |
| Full Windows PE/DLL loader | Bounded conformance mapper only; TLS, relocations and DLL resolution not implemented |
| Windows API/process environment | No Wine backend linked; directories and registry metadata are not Windows registry semantics |
| x86-64 → ARM64 execution | FEX native libraries now compile/link for iOS ARM64 in isolation; no CPU engine linked into the app or executed on a phone |
| Direct3D → iPhone GPU | No translator linked; a native Metal triangle cannot run the game's Windows shaders |
| Windows audio | No integrated backend |
| Controller → guest XInput | Native polling/state conversion exists; guest DLL bridge and physical validation are missing |
| Touch controls | Deferred until guest input works |
| Launcher/authentication | Unvalidated; package crack tools have not been executed or integrated |
| Completed-save loading | Save found in ZIP; active game profile and save compatibility not established |
| Graphics/performance tuning | Planning targets only; no real GTA frame times, FPS, memory budget or thermal results |

`RuntimeCoordinator.launch` currently always throws `BACKEND_UNAVAILABLE`.
`AppModel.canPlay` remains false because runtime blockers are present. The
simulator screenshot confirms the disabled PLAY button. Enabling that button
would not provide execution.

## Candidate build work

Madeira's published Wine loader includes the missing
`arm64ec_x64_export_iat.c`. The call site uses its helper to distinguish
public x64 export thunks from native ARM64EC targets while binding imports.
A blank replacement or deleting the include could corrupt cross-architecture
calls. The [upstream issue](https://github.com/willfaust/Madeira/issues/20)
remained open when rechecked. A later original replacement now passes
sanitizer tests and independent static checks against 1,780 IAT slots in
three candidate Wine DLLs. The isolated ARM64EC component build is recorded
in [the Wine investigation](WINE-ARM64EC-BUILD.md): NTDLL, KernelBase and
Kernel32 now compile. The freshly built Kernel32 also passed 930 static
slot classifications. No guest execution is inferred from those tests.

An independent FEX CPU-library build is now reproducible with
`python3 Scripts/build_fex_ios.py` after retrieving the pinned sources in
the dependency ledger. Its [result record](../Reports/fex-ios-build.json)
records seven compiled ARM64 archives. A strict context API link check
also passed after the [recorded compatibility repairs](FEX-IOS-BUILD.md).
These results remain separate from app linkage and execution tests. Native
Wine/graphics libraries, a supported executable-memory implementation,
integration and physical testing are still required.

The candidate's [documented runtime](https://github.com/willfaust/Madeira)
requires debugger-assisted JIT. Standalone launch of this game on the user's
reported iOS 27 device has not been established. No game-file adjustment
can substitute for this physical execution-permission test.

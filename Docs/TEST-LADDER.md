# Execution ladder and acceptance criteria

Every result must name its environment: MAC TEST, SIMULATOR TEST or
PHYSICAL IPHONE TEST. The current Intel host cannot validate ARM64
translation. The native Metal test is separate from Windows graphics.

The [2026-09-27 candidate review](LOCAL-GTA-RESEARCH.md#test-method-and-stopping-conditions)
adds concrete Madeira build, iOS 27 permission, local-GPU and sustained GTA
acceptance gates. Run `python3 Scripts/check_madeira_candidate.py --verify-upstream`
for the read-only prerequisite audit (currently exits 2: blocked). A source
audit does not replace any execution stage below.

| Step | Reusable artifact | Required evidence |
|---|---|---|
| A: PE parsing | `PEInspector`; `hello-x64.exe` | Correct machine, PE format, sections, entry point, imports, ordinal/delayed imports; hostile/truncated input tests |
| B: guest loading | `PEImageLoader` | Correct image base, section contents, zero fill, executable entry; no unsupported TLS; explicit memory budget |
| C: console execution | `run_x64_conformance.py`; `hello-x64.exe` | Real instruction execution, loop result 42 in guest memory, exact WriteFile output, exit code 0; bounded run |
| D: Windows window | `window-gdi.c` | Compile original source, real Win32 window creation, event handling and an observed frame; backend must be real |
| E: Windows graphics workload | `window-gdi.c` | 120 GDI paints, visible moving square, completion log and timing; no fake graphics API success |
| F: Direct3D | `d3d11-triangle.cpp` | Real D3D11 device/shader/draw/copy/map calls; red center and black corner pixels; GPU/translation backend identified |
| G: GTA initialization | User-supplied legitimate installation | All preceding applicable gates passed; launcher/authentication working; genuine executable output; target physical iPhone logs |

Steps D–F now have **compiled and PE-inspected x86-64 fixtures**, built on
the Intel Mac with LLVM-MinGW 20260421 / Clang 22.1.4. Both compiled with
warnings treated as errors; the shared PE inspector checked architecture,
format and required graphics imports. **Neither has executed; D–F have
not passed.** See [the build record](../Reports/windows-fixture-build.json).

Reproduce compilation with the pinned official archive under
`ThirdParty/downloads`, as recorded in the dependency ledger:

```sh
python3 Scripts/build_windows_fixtures.py
```

This build command completed successfully. The resulting binaries are in
`Reports/local/windows-fixtures`. A working Windows graphics backend is
still required to exercise them. There is no fake graphical window or D3D
implementation in the console harness. Genuine game data is not required
for A–F.

The console host harness currently accepts only the repository fixture,
not arbitrary user executables. It intentionally has no host filesystem,
network or process APIs. Unicorn provides instructions; the three ABI
bindings test the loader/call boundary. It is not an integrated Wine stack.

## Reproduce the implemented checks

```sh
python3 Scripts/make_fixture.py
swift test --jobs 2
Scripts/setup_host_engine.sh
.venv/bin/python Scripts/run_x64_conformance.py
.build/debug/runtime-tool inspect PCGameRuntime/Fixtures/hello-x64.exe
.build/debug/runtime-tool metal-test Reports/local/metal-cache
.build/debug/runtime-tool metal-test Reports/local/metal-cache
clang -Wall -Wextra -Werror Scripts/probe_execmem.c -o Reports/local/probe-execmem
Reports/local/probe-execmem
```

Native Metal tests compile a shader even on a pipeline-archive hit; shader
compilation and pipeline lookup are measured separately. Their timings are
single conformance samples, not a performance benchmark for GTA V.

## Physical-device phase

Wait for the user's explicit USB-connected instruction. Then identify the
chosen iPhone by the user-confirmed device identifier, check its actual OS,
and use Xcode's normal development signing and debugger. A separate
executable-memory probe is required with crash-safe evidence collection.
No device install, signing-identity discovery or account authorization was
performed in the initial phase. No private entitlements or signing bypass
may be introduced to make a test pass.

The separate `RuntimeDeviceProbe` scheme now implements the small native
execution/rewrite test with persisted stage reports. Its
[build and comparison instructions](DEVICE-PROBE.md) distinguish Mac
implementation checks, unsigned compilation and physical measurements.

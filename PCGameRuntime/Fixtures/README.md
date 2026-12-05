`hello-x64.exe` is generated entirely from the original instructions in
`Scripts/make_fixture.py`. It is not a game asset. No Windows SDK, Microsoft
DLL, copyrighted game code or downloaded executable is included.

The console entry point computes 6 × 7 in a real x86-64 loop, stores the
result, calls GetStdHandle and WriteFile, and calls ExitProcess with a
nonzero code if the result is incorrect. The host harness verifies the
stored result, emitted bytes, bytes-written output and exit code.

The fixture requires only those three KERNEL32 functions. This intentionally
narrow ABI is a conformance test, not a replacement for Wine or a claim of
general Windows application support. The same Swift PE inspector and guest
image mapper used by the application prepare its image.

Rebuild with `python3 Scripts/make_fixture.py`.

`window-gdi.c` and `d3d11-triangle.cpp` are original graphics workloads.
The former creates a Win32 window and paints a moving square with GDI;
the latter draws through D3D11 and checks readback pixels. Both were
cross-compiled into x86-64 PE32+ executables with the pinned LLVM-MinGW
toolchain and inspected with the shared PE parser. Neither graphics
executable has been run through a Windows backend or on an iPhone.

Rebuild with `python3 Scripts/build_windows_fixtures.py` after placing
the official archive specified in `ThirdParty/DEPENDENCIES.md` under
`ThirdParty/downloads`. The script verifies its SHA-256 before use.
Generated binaries stay in ignored `Reports/local/windows-fixtures`;
source/binary hashes, imports and compiler details are recorded in
`Reports/windows-fixture-build.json`.

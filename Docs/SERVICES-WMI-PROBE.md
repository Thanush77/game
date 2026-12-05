# Service and WMI validation

`PCGameRuntime/Fixtures/services-wmi.cpp` is an original Windows x64 diagnostic.
It does not load GTA, modify executable code, or suppress game checks. Build:

```sh
python3 Scripts/build_services_wmi_fixture.py
```

The result is `Reports/local/windows-fixtures/services-wmi.exe`. The build
report records the source, binary and pinned compiler hashes and PE imports.
It has compiled with warnings treated as errors. The earlier physical test
failed: SCM connection returned RPC error 1726 and WMI stopped at an
unimplemented `ole32.CoRegisterInitializeSpy` call. Service-manager readiness
alone is not a passing SCM/RpcSs/WMI test. Codex owns device deployment/testing.

Run it as a child of the existing ARM64 Wine desktop session, using the same
prefix and environment as GTA. Capture stdout and its actual exit status.
The default mode observes SCM/RpcSs without starting or reconfiguring them:

```bat
C:\pcg\services-wmi.exe
C:\pcg\services-wmi.exe --wmi-only
C:\pcg\services-wmi.exe --start-rpcss
C:\pcg\services-wmi.exe --register-wmi --start-rpcss
```

The last form explicitly asks the existing SCM to start RpcSs and waits up
to 30 seconds while its status is START_PENDING. It does not create SCM or
change service configuration. `--wmi-only` skips the service tests so a
blocked SCM connection cannot prevent an independent WMI result.
`--register-wmi` calls the real Wine DLL's `DllRegisterServer` before checking
COM activation and records its HRESULT. No hardware values are fabricated.

`Scripts/build_wine_wmi.py` builds `wbemprox.dll` from the pinned Wine source
and checks its hybrid metadata, exports and direct imports. The app bundles
the DLL and an original ARM64 `runtime-bootstrap.exe`. The ARM64 explorer
starts this bootstrap, which starts `services.exe` and waits at most 60 seconds
for `__wine_SvcctlStarted` or early process exit. Normal game mode starts the
game after this readiness event. `--services-only` runs the independent x64
diagnostic instead. Its failure remains a runtime failure even if GTA launches.

Use `Scripts/run_imported_game_device.py --existing-container --services-only
--observe-seconds 200` to test this path without starting GTA. The app writes
atomic snapshots `Documents/wine-probe/runtime-bootstrap.jsonl` and
`services-wmi.jsonl` every 15 seconds. The runner requires both an actual
zero diagnostic exit and a full services/WMI PASS record. App liveness does
not count as a passing test.

Each stage flushes a JSON line before potentially blocking. The probe tests:

- `GetTickCount64` advances across a real sleep.
- A finite `MsgWaitForMultipleObjectsEx` with no requested messages times out.
- The `svcctl` pipe and `OpenSCManager` connection, with actual error codes.
- RpcSs service status, plus StartService's result when requested.
- Both COM export paths for `CoRegisterInitializeSpy` resolve; the real
  implementation rejects a NULL spy with `E_INVALIDARG` without side effects.
- WbemLocator COM registration, activation and `ROOT\CIMV2` connection.
- Nonempty results for processor name, total physical memory and video
  controller caption, preserving returned values and HRESULTs.

Exit 0 requires all checks selected by the mode to pass. Exit 1 means a
completed failure. A 90-second watchdog terminates **this diagnostic's own
process** with exit 124; no game process is targeted. A WMI-only PASS says
nothing about SCM or RpcSs. A probe PASS does not establish GTA playability.

## Source findings for the runtime owner

The ARM64 bundle contains `services.exe`, `rpcss.exe`, `wineboot.exe` and
their principal RPC/COM modules. Both bundled architectures lack
`wbemprox.dll`. All its direct DLL dependencies listed in
`wine/dlls/wbemprox/Makefile.in` are present in the ARM64EC bundle; ARM64
additionally lacks `winspool.drv`. A built DLL still needs its own PE import
closure inspected before deployment.

The pinned `wbemprox/wbemlocator.c` implements local `ConnectServer` by
creating an in-process `IWbemServices` object. Do not assume it requires a
separate Windows WMI service or that fixing SCM alone supplies WMI. Its
CLSID registration must resolve to a real DLL of the appropriate guest
architecture. `wbemprox.idl` supplies registration resources and the spec
exports `DllRegisterServer`; use the normal registration path and verify
activation instead of fabricating successful COM responses.

For service startup, `wine/programs/wineboot/wineboot.c:start_services_process`
starts `services.exe` and waits for `SVCCTL_STARTED_EVENT` or process exit.
Use equivalent readiness/error handling rather than a fixed sleep.
`rpcss.exe` calls `StartServiceCtrlDispatcherW`, so launch it through SCM.
The candidate's `ContentView.swift:prepareSteamLaunch` also documents the
working SCM-before-application sequence and its process-lifetime caveat.

The reported one-minute GTA crash does not yet identify which prerequisite
failed. These tests separate missing SCM, missing RpcSs, COM registration,
DLL activation and individual WMI query failures.

October 1 runs default to quiet mode, disabling intrusive thread samplers.
The services-only path enables RPC/service/COM/module tracing automatically.
Use `--pool-mib 256` only for services diagnostics; GTA retains its 512 MiB
pool. `--startup-diagnostics` explicitly restores intrusive sampling when
needed for a separate experiment.

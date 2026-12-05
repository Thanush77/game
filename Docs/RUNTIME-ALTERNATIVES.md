# Runtime alternatives — September 29, 2026

The useful route is to reuse Madeira's Wine/FEX/DXMT port and investigate
StikDebug for startup preparation on the phone. No reviewed alternative
establishes GTA V gameplay on this iPhone. The source audit is recorded in
[the comparison report](../Reports/runtime-alternatives-sep29.json).

| Candidate | What it supplies | Decision from inspected evidence |
|---|---|---|
| [StikDebug / StikJIT](https://github.com/StikDebug/StikJIT/blob/32287268fa5824f9edce4cb359f5833ce0cf7b00/INTEGRATION.md) | On-device debugger preparation of executable regions, followed by detach | Promising startup helper; needs initial pairing, loopback VPN and matching app protocol. Not installed or tested end to end here. |
| [Madeira](https://github.com/willfaust/Madeira) | Existing FEX, Wine ARM64EC and DXMT iOS port | Retain as runtime source. Current upstream still expects a base wineserver archive. [PR 14](https://github.com/willfaust/Madeira/pull/14) supplies a bootstrap/full build workflow, but remains unmerged and unvalidated on this Intel Mac. |
| [WiniOS](https://github.com/yanyantukebo1224/WiniOS/blob/7be78cf3b6ad9fefbe5a98bb037785236e7dd36c/.github/workflows/build.yml) | Madeira-derived app and build automation | Its workflow ignores component failures and combines host LLVM libraries with an iOS archive. Successful Actions runs alone do not establish a valid runtime. No release or latest-run artifact was returned by the API. |
| [Juice](https://github.com/ExoCore-Kernel/Juice) | Another Wine/FEX port, with author-recorded smaller-app/game tests | Its documented jailbreak/TrollStore/private-entitlement target does not fit this device's development workflow. |

The Stik universal protocol allocates or receives RX memory, initializes
pages through the debugging connection, and detaches after preparation.
The app provides writable aliases. Source inspection found debugger memory
writes for this step; the project's compiled test uses public LLDB APIs.
No Stik framework or helper code has been embedded in the application.

## Physical result: execution after detach

The new test passed on the connected iPhone 17 Pro Max, iOS 27.0:

1. The Mac debugger allocated and initially wrote a 32 MiB RX arena.
2. The debugger detached before the app began the FEX test.
3. The app confirmed no attached debugger, created its public RW alias,
   initialized FEX and translated two original x86-64 `mov/add/hlt` blocks.
4. Both blocks executed locally and returned actual RAX values 42 and 43.
   The app checked debugger absence immediately before each execution.
5. FEX was destroyed, and the app successfully released both memory mappings.

[Actual device report](../Reports/probe-iphone-fex-detached.json),
[assessment](../Reports/probe-iphone-fex-detached-assessment.json),
[build hashes](../Reports/fex-detached-probe-build.json).
Run ID: `23BF61EE-56CE-4F00-B00B-72F290E83C5E`.

This establishes that continuous debugger attachment is unnecessary for
this bounded FEX workload. It does **not** establish phone-only startup:
the Mac still performed preparation. StikDebug integration, a cold launch,
reboot, larger memory demand and sustained execution remain untested.
Windows API integration and Windows graphics execution remain separate gates.

## Reproduce the detached test

Build the optional FEX probe as described in [FEX-IOS-BUILD.md](FEX-IOS-BUILD.md).
Launch RuntimeDeviceProbe with `--run-fex-detached-probe`, attach LLDB and
wait until the process is actually stopped. Call
`lldb_allocation_probe.prepare_compiled` with
`prime=True, pool_bytes=32*1024*1024`. Then use `process detach`.
The app waits for both prepared memory and debugger absence before execution.
Do not deallocate the handed-over arena from LLDB; this mode owns and releases
it in the app. Retrieve `Documents/last-fex-detached-probe.json` and require
a fresh run ID, debugger false, actual 42/43 and successful RX/alias cleanup.

The attached mode (`--run-fex-probe`) still requires debugger attachment and
retains debugger ownership of its arena. The main app remains unchanged.

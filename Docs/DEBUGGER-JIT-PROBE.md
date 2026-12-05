# Debugger-prepared native execution — September 28, 2026

The compiled Runtime Probe **returned 42 then 43 on the physical iPhone 17
Pro Max**, using executable memory allocated and initially written by Apple's
LLDB debugger. This is a native permission/coherence test, not GTA or FEX
execution. [Actual report](../Reports/probe-iphone-debugger-alias.json),
[preparation](../Reports/probe-iphone-debugger-alias-preparation.json),
[assessment](../Reports/probe-iphone-debugger-alias-assessment.json).

The baseline mmap/mprotect execution tests and ordinary MAP_JIT allocation
check still failed. Their results do not cover this different method.

## Tested sequence

1. Launch our development-signed app with `--run-debugger-alias-probe`.
   It waits asynchronously with its UI running; no test runs on ordinary launch.
2. Attach LLDB and wait for the process to actually stop. The asynchronous
   `device process attach` command may return before attachment is complete.
3. Use public `SBProcess.AllocateMemory` for one 16 KiB RX page, and public
   `SBProcess.WriteMemory` to initially fill the page with zeroes.
4. Set the probe's explicit address/ready globals and resume normally.
5. Compiled app code uses public SDK `vm_remap` to create a shared alias,
   then `vm_protect` to make that alias RW. It writes original ARM64 code,
   invalidates instruction caches, checks alias coherence and calls RX.
6. The app records actual return 42, rewrites the function, records actual
   return 43, releases its RW alias and saves PASS.
7. Stop after the saved result, release RX with LLDB `DeallocateMemory`,
   then terminate the probe. The observed release returned success.

The app has no custom JIT entitlement. No signing flags, kernel state or
private memory-accounting APIs were changed. LLDB's public API is documented
in [SBProcess](https://lldb.llvm.org/python_api/lldb.SBProcess.html).

## Reproduction helper

After attaching to the correct probe and confirming `process status` is
stopped, import `Scripts/lldb_allocation_probe.py` in LLDB's Python console.
Call `prepare_compiled(lldb.debugger, PRIVATE_REPORT_PATH, prime=True)` and
retain its returned RX address. Continue, retrieve the app's
`Documents/last-debugger-alias-probe.json`, and verify the fresh run ID and
both `aliasCodeReturned` events before releasing RX.

The helper refuses a running process or missing probe control symbols.
Preparation is explicitly recorded as PREPARED_NOT_EXECUTED, never PASS.

## Limits and failed control

An earlier expression-based check also passed on a page initially written
with LLDB. A fresh allocation without an initial debugger write failed
during expression evaluation with SIGKILL. Its precise cause/instruction
was not established; do not infer that allocation alone is sufficient or
that initial writing alone explains every failure.

The one-page result does not establish detached execution, restart
persistence, Windows APIs, graphics translation, game performance or GTA
compatibility. A separate September 29 test subsequently passed FEX CPU
translation of two original arithmetic blocks using a 32 MiB prepared pool.
See [its independent report](../Reports/probe-iphone-fex.json).

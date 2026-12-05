# The original GTA package-identity request

8 November 2026. After resolving LCMapStringEx, the original prepared startup
asks for GetCurrentPackageId at 0x141816db0. That trace requests its address;
it does not establish arguments to the function body.

The [Windows contract](https://learn.microsoft.com/en-us/windows/win32/api/appmodel/nf-appmodel-getcurrentpackageid)
defines a package-ID query whose status is returned directly. An unpackaged
process has no package identity and returns APPMODEL_ERROR_NO_PACKAGE (15700).
That is an error result, not successful package creation or a LastError code.

The runtime now lets its trusted owner explicitly declare an unpackaged virtual
Windows process before any guest API call. Default identity stays unknown.
The iOS bundle, Mac identity, remote filenames and a guessed missing manifest
are not used as the guest's identity. This first implementation supports only
a readable/writable zero-length size argument and NULL output buffer. It leaves
the input and LastError unchanged. Nonzero output modes, unknown identity and
inaccessible pointers remain explicit stops; no packaged-process data is invented.
This is a bounded compatibility policy, not a general Windows packaging model
or a claim about invalid-argument precedence on every Windows version.

`Reports/local/jsnow-m6-20261108/package-sdk-v1/receipt.json` records 24 real SDK
imported/resolved cases per O1/O3 under ASan/UBSan/Werror. It checks declared
versus unknown identity, immutable configuration after the first API, unchanged
buffers, full pointer widths, unaligned valid size arguments, page boundaries,
permissions and explicit rejection of unqualified output modes. The existing
109 mapping cases, 49 stops and six stack checks still match. Prior 64 exports
stay unchanged; the new service is ordinal 65/RVA 0x1400. ARM64 iOS compilation
succeeds; this archive is not an installed GTA app or phone-performance result.

The developer replay creates a classic guest executable process, without an
MSIX/AppX installation. Its harness now explicitly declares that environment
before guest execution. This changes no original game byte or licence/security
state. The completed `gta-package-startup-v1/receipt.json` now resolves this
lookup to 0x76001400 and reaches the actual imported
InitializeCriticalSectionAndSpinCount call at 0x141809ff1. The package body was
not called. The original entry, 18-billion instruction ceiling, 1,500-second
process deadline, 1,485-second internal wall bound, 100,000-instruction followup
and code/memory guards remain unchanged. The creator will reconnect later.

That replay records 14,500,575,617 native-budget units, zero interpreted units
and 63 API attempts. Only 62 attempts appear in the observer trace: the final
unsupported lock import was rejected before observer invocation. The trace
capacity was not exhausted; do not call the trace complete. Both full earlier
checkpoints and all pre-final recorded snapshots match. The 748.664792084-second
cost is not an FPS result. All frozen sources matched at completion; later
lock work is recorded separately and is not attributed to this source hash.

`package-transition-v1.json` checks the first 61 API records, captured clock/
cookie arithmetic, 23 guarded original instructions after the lookup, final
registers/defined flags and both captured return addresses. Five controlled
flags/pointer/stack/target/count corruptions are rejected by
`package-transition-negative-v1/receipt.json`. The reached arguments are lock
address 0x142f76610 and spin count 4,000; the surrounding loop has 36 table
entries. The old run did not capture the table flag or lock object's initial
contents. It proves reaching the first call, not initializing all 36 locks or
Windows equivalence. See [the lock work](JSNOW-CRITICAL-SPIN.md).

Complete initialization, graphics, interactive GTA, 120 FPS/max-settings,
10% CPU/GPU and five-hour thermal qualification remain open.

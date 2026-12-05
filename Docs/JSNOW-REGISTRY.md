# GTA registry dependency — 24 November

The previous stop was an unprepared original constructor. Its exact saved
bytes and first callee prefixes are now checked against Intel; the new original
observation passes them and stops at `0x14184cbfe`, calling `RegOpenKeyExW`.
The gain is twenty native-budget units and one attempted API dispatch, with no
new handled API. This is startup progress, not gameplay.

Evidence is under `Reports/local/jsnow-gta-intake-20261109/`:

- `gta-observed-initializer-startup-v1`: completed original entry, unchanged
  limits; 14,504,398,624 native-budget units, 33,425 dispatches, no interpreted
  instructions. Native observation took 706.758552 seconds.
- `observed-initializer-transition-v1.json`: all 33,421 prior API records and
  37 common observations compared; 34 identical snapshots, four exact own-run
  QPC output words explain the remaining three snapshots. No whole-Windows
  equivalence is inferred.
- `observed-initializer-registry-boundary-v1.json`: binds the import, actual
  arguments, terminated UTF-16 key, stack output pointer and paired reads.

## Actual request

`HKLM\SOFTWARE\Classes\CLSID\{A6519E67-7632-4375-AFDF-CAA889744403}\ServerBinary`,
options zero, `KEY_READ` (`0x20019`), `PHKEY=0x7000feb0`, initially zero.
The backend sees the pushed return address `0x14184cc04`; argument five is at
RSP+40. RSP+32 would read the wrong home-space slot.

The matching [developer integration documentation](https://github.com/VRocker/LogiLed2Corsair)
supports the inference that this is Logitech lighting SDK discovery. It is not
evidence that a particular SDK is installed in JSNOW. No vendor DLL, key or
license information is fabricated.

## Small implementation

`PreparedRegistry.inc` provides an explicit immutable, process-owned virtual
registry. It never reads host system configuration. Configuration is sealed
before launch; bounds, permissions, case-insensitive ASCII names, opaque typed
handles and stale/foreign handle rejection are explicit. Unimplemented Unicode
names, registry views, links, notification and mutation modes remain stops.

The Win32 bridge admits only static `RegOpenKeyExW` and typed `RegCloseKey`
imports after owner installation. It checks guest UTF-16 input, argument five,
output bounds/permissions and input/output overlap before mutation. Successful
opens return real handles in the snapshot; missing keys return error 2 and a
zero output. Errors are returned as LSTATUS without overwriting LastError.
The snapshot core has bounded W-value query support, but no Query import is
admitted by this bridge. No dynamic advapi32 image/exports are implemented.

Contracts were checked against Microsoft's [RegOpenKeyExW](https://learn.microsoft.com/en-us/windows/win32/api/winreg/nf-winreg-regopenkeyexw),
[registry rights](https://learn.microsoft.com/en-us/windows/win32/sysinfo/registry-key-security-and-access-rights)
and the independently published [Wine registry tests](https://github.com/wine-mirror/wine/blob/master/dlls/advapi32/tests/registry.c).
The review corrected the draft's failed-open output handling before core
qualification; lower-DWORD predefined-root recognition is also modeled.

## Checks and original continuation

`registry-snapshot-checked-v1` passes 394 assertions at each O1/O3 with
ASan/UBSan, plus ARM64 compilation. `registry-win32-checked-v2` uses a
source-built Windows SDK executable through the actual prepared core and
Win32 ABI: two SDK cases, six direct cases, twelve rejection cases and six
ownership cases at each O1/O3; ARM64 objects compile. The first harness attempt
placed direct-call scratch space above the stack top; its failure is preserved.
Moving fixture scratch space into its actual mapped stack corrected the test.

The root Win32 source lacked earlier frozen semaphore, clock and growing-lock
registry changes. `registry-runtime-v2` applies only the new registry edits to
the exact previous runtime and reverses byte-exactly to it. The first merge
attempt rejected a changed destructor context; that incomplete directory is
preserved and unused. `registry-win32-current-runtime-v1` repeats the bridge
checks against this actual runtime variant, including ARM64 compilation.

`gta-registry-open-startup-v1` is the fresh original-entry run using that variant
and an explicit empty immutable virtual registry. All prepared instruction
objects are reused unchanged; only the backend and its declaration change.
Existing byte guards, permissions, explicit failures and execution bounds remain.
The completed result is 14,504,410,181 native-budget units / 33,449 dispatches /
33,446 handled records: +11,557 units, +24 dispatches and 25 newly handled
records. Both actual opens return error 2 for the missing key. The independent
`registry-progress-audit-v1.json` checks the two registry records and 23 known
API records; eight corrupted controls are rejected. The actual trace does not
capture the output writes or inline key contents at those calls. The next stop
is `CODE_CHANGED` at `0x140a61df8`; see [the stack handoff investigation](JSNOW-STACK-HANDOFF.md).
No original executable, game asset or protection path is patched. No phone is
needed until a legitimate playable package exists.

The remaining delivery gates include actual original initialization, file
provider/graphics binding, first GTA scene, Telegram publication, signed HALLOW
delivery and measured phone performance/thermals. This component does not mark
any of those gates complete.

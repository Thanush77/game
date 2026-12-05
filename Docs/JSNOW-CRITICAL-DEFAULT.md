# Original GTA: reached default-mode critical-section initialization

11 November 2026. Rechecked the selected Invention Plan pages 6/9 and the GTA
pipeline. This continues the first-original-Mac-scene prerequisite. Original
game bytes, memory permissions, stale-code checks and execution limits remain.

In simple terms, GTA has reached a real Windows request to create a lock that
protects shared data. JSNOW knows the same API in one mode, but rejected the
mode this particular original function requested. The next change adds that
mode to the existing explicit modern profile and verifies an actual lock
object and lifecycle, rather than just returning “success.”

## What the original runs establish

Evidence is in `Reports/local/jsnow-gta-intake-20261109/`.

| Receipt | Actual original-entry Mac result | Boundary |
|---|---|---|
| gta-constructor-dependencies-startup-v1/receipt.json | 14,501,974,166 native-budget units; 286 dispatches; 283 handled records | CONTROL at 0x141804ff2 → 0x14194dfc0 |
| gta-constructor-batch-startup-v1/receipt.json | 636.937113 seconds; +454 units / +28 calls; 14,501,974,620 units; 314 dispatches; 311 handled records | CODE_CHANGED at 0x1418a0070, an explicit missing-live-code placeholder |
| gta-constructor-lock-helper-startup-v1/receipt.json | 643.225292 seconds; +8 units / +1 dispatch; 14,501,974,628 units; 315 dispatches; 312 trace records, 311 handled | UNSUPPORTED at 0x1418169e8 → 0x760011f0 |

Dispatches and trace records are different counts. The last record is an
**unhandled** call, not a successful service. It is resolved from actual
GetProcAddress call 38 as `InitializeCriticalSectionEx`:

- object: `0x142f8bc60`;
- spin count: `0xfa0` (4,000);
- flags: `0`;
- original caller: tail jump at `0x1418169e8`;
- object before and after rejection: the same 40 zero bytes;
- RAX before and after rejection: `0x760011f0`;
- LastError before and after: zero.

All 311 earlier records compare, including each run's actual pointer encoding.
The added helper uses checked live bytes, not the original encrypted-file
placeholder. No stale-code check is removed. The previous batch's three saved
return addresses and saved table cursor independently support entry 7 instead
of the earlier entry 1. That is consistent with six further initializer
returns; each individual return is not separately traced by a Windows oracle.
See `constructor-return-chain-investigation-v2.json` and its five rejected
stack corruptions. Its v1 CALL-encoding diagnostic mistake is preserved.

## Smallest understood runtime improvement

[Microsoft's API contract](https://learn.microsoft.com/en-us/windows/win32/api/synchapi/nf-synchapi-initializecriticalsectionex)
permits flags zero and the no-debug-info option. It also specifies zero
effective spin for a single processor. JSNOW's existing implementation admits
only the no-debug flag; its owner-selected modern/single-vCPU profile already
has actual lock records, recursion, ownership and deletion.

The isolated candidate admits flags zero **only when that existing modern
profile is explicitly configured**. It uses the profile's lazy/no-debug
representation. Current
[Wine initialization code](https://github.com/wine-mirror/wine/blob/master/dlls/ntdll/sync.c)
is a reference for that modern representation, not an independent Windows
execution oracle. No Wine code is copied. Default-profile behavior and other
flags remain rejected. Debug allocation/forced-debug modes and cross-thread
contention remain outside this subset.

The candidate changes one predicate in a private source copy under
`critical-default-qualified-v2/sources/jsnow/Windows/PreparedWin32.c`.
The active `jsnow/Windows/PreparedWin32.c` remains unchanged so that all earlier
sealed source comparisons remain reproducible. The replay records both the
original dependency hashes and the actual compiled candidate source hashes.
This is an isolated runtime experiment, not an app/runtime release.

## Qualification and remaining gate

`critical-default-qualified-v2/receipt.json` records actual source-built Windows
SDK fixtures through both imported and GetProcAddress-resolved API paths.
O1 and O3 ASan/UBSan runs each pass 20 cases: normal and extreme spin inputs,
the existing no-debug option, default-profile rejection, unknown flags, invalid
addresses, read-only memory and a protected page crossing. Additional actual
lock-state checks cover 64 records, failure of record 65, preserved failed
initialization, recursion, deletion while owned and proper release/delete.
The candidate also compiles for ARM64 iOS; no signing, installation or phone
execution occurs. The v1 fixture-link failure and sources remain preserved;
v2 supplies the normal single-file preparation fallback.

`critical-default-comparison-qualified-v2/receipt.json` rejects ten corrupted
source/outcome cases, including success without actual object state. Its
positive API-outcome fixture is explicitly synthetic over the saved prior
result; it is not a new GTA execution. v1's inconsistent synthetic final
counter remains preserved; v2 fixes that fixture, not the checker or runtime.

`gta-critical-default-startup-v2` completes in **618.745069 seconds** with
**14,501,975,002 native-budget units / 339 dispatches / 336 trace records,
all 336 handled**. It adds 374 units and 24 dispatches relative to the prior
unhandled call. All 311 prior records compare; actual calls 312–315 return one
and initialize four objects at `0x142f8bc60`, `0x142f8bc88`, `0x142f8bcb0` and
`0x142f8bcd8`. Their captured 40-byte states have the expected debug marker,
lock count −1, zero recursion/owner/semaphore and zero effective spin. Three
further original callbacks register through real API sequences.
`critical-default-progress-investigation-v1.json` independently checks those
objects and every actual compiled runtime source. Exactly one C file differs
by the qualified predicate change; the active runtime stays unchanged.

The new CONTROL is **0x14000130c → 0x1412df684**. The actual live vtable
slot `0x141b4ba30` contains that target, whose captured original bytes start
`4963c1488b4cc108488b0148ff6040`. Its code is already in the existing windows,
but its entry is not yet admitted. This function indexes the incoming owner,
loads a secondary object/vtable, then forwards through offset 64. Current
owner+8 and secondary-slot values are not separately sampled; an original-image
candidate slot is not proof of a current live call. Next bind those facts and
qualify entry admission without fabricating target behavior.

All translated objects, original entry, observer and native bounds are
retained. The first runner attempt failed its legacy source-snapshot preflight
before any build/game execution: an isolated candidate intentionally differs
from the original dependency. The exact source/failure is preserved in
`critical-default-driver-before-v2`; v2 checks root dependencies, candidate
artifacts and actual compiled runtime hashes separately. All three original
runs have finished and the sole lane is released.

Ranked next work:

1. Admit the newly captured virtual-function entry with exact live-slot/code
   provenance; investigate its actual owner-selected secondary target.
2. Investigate its next actual instruction/API/module requirement, preserving
   failure reporting and prior evidence; do not add speculative API stubs.
3. Complete original initialization and capture live graphics bindings for
   the first original Mac scene.
4. Qualify the private prepared GTA package and Telegram/HALLOW delivery.
5. Demonstrate original interactive GTA and saves on the physical iPhone.
6. Measure quality, real/synthetic/presented rates, all phone work/power,
   battery and five-to-six-hour heat against the creator's targets.

Startup execution is partial. Complete initialization, graphics initialization,
actual gameplay, stable extended gameplay, iPhone deployment, 120 FPS, ≤10%
phone work/power and long-session thermal qualification remain separate,
unfinished milestones. No iPhone connection is required for this investigation.

# GTA startup: calling-thread error restoration

9 November 2026. This is original GTA startup compatibility work on the Mac.
It is not a GTA frame, completed bake, phone build or performance result.
Evidence is under `Reports/local/jsnow-gta-intake-20261109/`.

## Reached requirement

`gta-thread-thunk-startup-v1/receipt.json` completes739.962seconds,
14,500,577,254native-budget units/106API dispatches. The reached32-byte stub
at0x141816998executes its checked original bytes and dispatches the actual
FlsGetValue binding recorded by GetProcAddress lookup36. FlsGetValue(1)returns
0x72001000, the pointer originally allocated and stored in FLS slot1by the
original HeapAlloc/FlsSetValue calls. This is runtime thread data, not a game
world, save or completed initialization.

The caller had saved GetLastError()=0 before the lookup. It now asks
SetLastError(0)at0x14180883a to restore that saved value. That purpose is inferred
from the original save/lookup/restore code and observed arguments; original
debug symbols were not recovered. The old backend does not accept SetLastError,
so routing stops before invoking the observer. There is no backend call record
for this failed dispatch. The guarded FF15 instruction, IAT metadata and actual
stop target identify the missing import. Trace truncation is false.

`thread-thunk-transition-v1.json` verifies101earlier backend records and34prior
representative states with checked clock/cookie/QPC conditioning. It rejects
five modified skip/guard/result/limit/delta controls. The change from the prior
boundary is eight completed native-budget units and two dispatch attempts;
one is the handled FLS lookup and one is the unaccepted setter. Neither the
counter change nor the recorded addresses alone establish Windows equivalence.

## Contract and implementation

SetLastError accepts one32-bit DWORD and sets the calling thread's error value;
it has no return value. GetLastError retrieves that same per-thread value.
These contracts come from Microsoft's
[SetLastError](https://learn.microsoft.com/en-us/windows/win32/api/errhandlingapi/nf-errhandlingapi-setlasterror)
and [GetLastError](https://learn.microsoft.com/en-us/windows/win32/api/errhandlingapi/nf-errhandlingapi-getlasterror)
documentation, not from a guessed successful response.

The new PreparedWin32 implementation appends export71without renumbering the
existing exports. It checks GS+0x68 arithmetic and writable access to all four
guest bytes before copying the low DWORD. No host error state is used. The
existing GetLastError reads this same checked guest TEB cell. Restricted internal
worker services also admit the setter, using each worker's distinct guest TEB.

The service preserves the entire CPU, including RAX and flags. Its C return1
means that the backend handled the request; it is not a guest BOOL result for
this VOID Windows API. Overflow, inaccessible or read-only error memory stays
an explicit rejection before any write. Actual guest permissions and code-byte
guards remain in force. No original GTA byte or asset is changed.

## Qualification

`last-error-before-v1/manifest.json` seals the old PreparedWin32.c and actual
startup/analysis receipts before the implementation change. `last-error-v1/`
contains the frozen sources, exact patch, commands, outputs and artifact hashes.

At each sanitized O1and O3mode:

- Seven source-built Windows PE cases exercise both imported and GetProcAddress-
  resolved setters, then retrieve and check real error bytes. Inputs include
  zero, small/nonzero values, the high bit and0xffffffff.
- Nine direct cases check DWORD truncation, unchanged CPU and neighboring bytes,
  and independent values on a parent and an actual restricted JSNOW worker.
  This does not claim arbitrary Windows CreateThread compatibility.
- Five rejection cases check zero/inaccessible GS, overflow, the unmapped stack
  boundary and read-only TEB memory. CPU and original error bytes remain intact.

The prior14PE/seven configuration/31direct wide-conversion cases still match.
Five unchanged core permission/stale-code/session guards pass. A partial ARM64
archive compiles; it is not a signed HALLOW app or an iPhone execution result.

This setter does not repair the separate legacy core-result error channel used
by some core IO failures. It implements the observed thread-error contract
through the same TEB source already used by Win32 GetLastError. Broader error
coherence remains separate work when its exact behavior is established.

## Original-game replay

`gta-last-error-startup-v1` completes753.397seconds,14,500,577,351native-budget
units/111API dispatches, with no interpretation. The two original SetLastError(0)
calls at0x14180883a are handled and preserve their saved pointer in RAX. The
thread-data lookup repeats successfully, followed by matched critical-section
enter/leave at0x142f76778. Next is CODE_CHANGED0x1417fa93c, called from
0x14180ff3f; no startup completion, GetACP call or graphics is demonstrated.

`last-error-transition-v1.json` verifies102prior records/34prior states,
allocation/store/lookup/getter identity and the actual error restoration, with
five changed-evidence rejections. There are97more completed native-budget
units/five dispatches and six new backend records, because the old rejected
setter attempt had been counted without reaching a backend. This is not a
controlled speed comparison or complete final Windows-state equivalence.

This is the fresh original-entry replay with only the
qualified Win32 source change. Original assets, generated objects, harness,
owner command line/environment/ACP, guards and18b/1485s/1500s bounds remain.
The unchanged sealed native-function proof is reused, not rebuilt or represented
as a new game result. The lane is released and USB is not needed yet.

The observed restoration value is zero; that call alone cannot prove nonzero
writes. The separate nonzero fixture cases provide that evidence. No complete
initialization, graphics, GTA gameplay, private baked-package publication,
iPhone120FPS/max-quality/10%or five-hour thermal milestone is claimed here.

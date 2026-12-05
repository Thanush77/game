# Original GTA owner-buffer reset continuation

19 November 2026. This is a dependency of the PDF pages 6/9 one-time original
first-scene bake. It has produced no GTA frame or phone gameplay. The original
game executable, assets and user data are unchanged.

## Actual reached state

The completed `gta-pointer-array-reset-startup-v1` returns through the original
caller and stops at `0x140777bd4`. It adds 26 native-budget units, with no new
API calls; all 32,919 earlier handled API records compare under their retained
contracts. The actual return token is `0x14073b252`. This is a new loading-code
boundary, not completed initialization or proof of Windows-equivalent execution.

The captured 176-byte / 38-instruction routine clears fields in the current
owner object, calls the original fill routine for 16,000 static bytes, invokes
a small field helper, and requests a 256,000-byte fill through owner + `0xb8`.
It then calls the previously qualified list reset and a small eight-record helper.
Its exact game subsystem remains unidentified.

Two complete helper candidates were captured: 34 bytes / five instructions and
36 bytes / eleven instructions. One copies a four-byte literal into an object
field and resets neighboring fields. The other clears selected fields in eight
32-byte records. These are bounded local behaviors, not a replacement game world.

In simple terms, GTA is clearing and setting up its own boxes of data before it
can open the game. JSNOW must perform those original steps correctly.

## Evidence and limits

`owner-buffers-reset-investigation-v2.json` binds the paired code, current object,
registers, stack/callers, original function metadata, existing emitters and ten
malformed-evidence rejection controls. The four-byte MOVSS literal is uncaptured;
only 3,456 bytes of the static 16,000-byte buffer are paired, and the 256,000-byte
heap payload was not acquired. No original-file value replaces those unknowns.
The translated MOVSS reads current guest memory dynamically.

The initial forensic v1 incorrectly required every old fill operation to be
supported. That attempt remains failed, with its exact producer retained.
The corrected v2 records 59 supported, freshly matching fill operations and one
matching but still unsupported MOVNTI at `0x1417fa4a0`. Reaching that instruction
must stop explicitly. Its upcoming execution path has not been established.

## Completion checklist

- [x] Inspect the reached current bytes, caller, object and bounded memory state.
- [x] Preserve unknown literal/buffer data and the old unsupported fill instruction.
- [x] Prepare the caller and two captured helpers with existing emitters:
  `gta-owner-buffers-reset-code-v1` has 125,072 operations, 463 windows and
  1,513,886 captured bytes. Only old group 42 changes; 53 new operations occupy
  group 292. Original roots, prior supported bodies and runtime remain unchanged.
- [x] Independently compare both exact helpers with Intel and reject bad
  code/permissions/memory/stack/budget cases. Check the caller's own instructions
  and call routing under an explicit owned callee contract; that experiment
  must not claim actual fill or other game-callee behavior.
- [x] Complete a fresh original-entry replay, compare all earlier records and
  inspect the next actual requirement without raising execution limits.

## Independent checks and current run

`owner-buffers-reset-qualified-v2` passes at sanitized O1/O3. Each build compares
8,192 raw MOVSS-helper cases, 2,048 raw eight-record/F3C3 helper cases, 4,097
caller cases under an explicit owned callee contract, and 65,536 isolated word
stores against Intel. All 261 scaffold rejection controls pass. Routing covers
125,087 cases / 293 groups; changed groups compile for ARM64.

The caller experiment uses owned callee capture/resume gates; it does not qualify
real fill or other game-callee behavior. The helpers' raw Intel checks are a
separate phase. Memory/stack/guard hooks are test scaffolding, not a new full-core
or iPhone qualification. The actual literal value remains unknown, with owned
bit patterns and MXCSR controls varied independently.

The initial qualification v1 is retained as INCOMPLETE. Its test dispatcher
missed same-group direct CALL entries, so caller mode executed a helper instead
of its declared owned contract. The fresh v2 adds the same test-only contract
gate at both helper labels before their unchanged instruction bodies. No runtime,
emitter, original caller byte, assertion or budget changed. The stopped LLDB
attempt supplied no CPU-state evidence; the predicted failing state is not an
observed result.

`gta-owner-buffers-reset-startup-v1` remains INCOMPLETE after a wall-limit stop
at 7,313,153,024 units / 25 API calls, before the earlier completed anchor or the
new routines. The power log records lid-close and maintenance sleep. This is an
interrupted host observation, not evidence about the new caller/helper behavior.
The failed result and binary/source artifacts remain preserved.

`gta-owner-buffers-reset-startup-retry-v1` is a fresh original-entry run using the
exact existing binary and verified compiled-source/input hashes. The binary is reused; guest memory starts
from original entry with no restored checkpoint. All 32,919 earlier API records compare. The retry completes with
14,504,291,442 native-budget units, 33,106 dispatches and 33,103 handled API
records, at CODE_CHANGED `0x1407d5080`. It adds 9,953 units and 184 dispatches.
There is no interpreter, truncated trace or wall-limit stop; native observation
takes 677.789482 seconds. Original limits remain unchanged. The post-stop reader
closes without modifying CPU result/snapshot or resuming execution.

`owner-buffers-api-tail-qualified-v1.json` audits all 184 new records under the
retained contracts: 32 lock entries, 32 lock leaves, 48 pointer encodes, 48 pointer
decodes and 24 heap-size queries. Twenty-four altered controls are rejected.
This is not an independent whole-Windows behavior or game oracle.

The next paired 77-byte routine tests object + 8, optionally calls an unknown
helper, then clears fields and returns. The actual pointer is NULL. Its path has
19 operations, including the return; four operations (marker store, argument
move, helper call and post-call pointer store) are skipped. Forensic v1's static
20-operation estimate is preserved and corrected by the separate v2 inventory.
The unknown helper remains an explicit unsupported stop. Investigation is
complete; preparation and independent qualification are in progress.

## Remaining product gates

Complete title initialization, graphics initialization, the original first scene,
interactive and extended gameplay, private playable-package publication and signed
iPhone delivery remain unverified. Original archive/resource and graphics/material
bindings still require integration. ARM64 compilation alone is not iPhone delivery.
120 FPS, at most 10% whole-app phone workload and five-hour thermal stability
remain unmeasured. The two-hour gameplay deadline was missed.

The current original-entry consumer creates `jn_prepared_win32_create()` without
installing a title catalog. In `PreparedWin32.c`, that constructor seals an empty
volume with a NULL provider. `jn_prepared_win32_install_files()` can replace it
before the first guest API call, and `PreparedFiles.h` has a synchronous,
bounded exact-range provider interface. Existing file/catalog fixtures qualify
that native abstraction, not original GTA resource reads.

Installing metadata alone will not complete the path: the current Win32 backend
has no CreateFile/ReadFile/GetFileSizeEx/SetFilePointerEx dispatch implementation.
Its CloseHandle path currently owns synchronization objects. Actual reached file
requests need independently checked Windows semantics and typed file handles,
along with an account/content-bound provider. The older Swift cloud-file path
does not automatically connect to this consumer. Keep the original module path
`C:\GTA5\GTA5.exe` consistent with any later mounted catalog. No provider, file API
or catalog behavior was added during this read-only review.

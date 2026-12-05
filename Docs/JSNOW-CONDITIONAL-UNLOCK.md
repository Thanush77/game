# Original GTA: the reached table-release wrapper

19 November 2026. This follows the Invention Plan's pages 6/9 and the original
scene-before-playable-upload gate. No original GTA frame has been produced.

## Completed original-entry result

`Reports/local/jsnow-gta-intake-20261109/gta-hash-insert-indexed-startup-v1/receipt.json`
is complete. It passes the prepared insertion path and compares all 31,867
previous handled API records, with the real retained backend and unchanged
18-billion/four-million follow-up/1,485-native/1,500-process limits.

- 14,504,089,065 native-budget units; 31,874 API dispatches; 31,871 handled records.
- Four new handled calls: two enters and two leaves of the existing inner
  allocation lock. The independent retained-contract/import audit passes and
  rejects five altered controls.
- No interpreter, API-trace truncation or wall-limit stop.
- Next actual `CODE_CHANGED` stop: `0x1412e7f98`.
- Native execution took 641.898221 seconds, versus 927.584251 in the preceding
  completed continuation. Linking took 212.785124 versus 649.576659 seconds.
  These are observed Mac startup times under different host conditions, with a
  linker cache and a lookup change. They are not a controlled speed attribution,
  gameplay FPS, phone utilization or thermal measurements.

The returned node pointer is consistent with the latest real allocator result.
The node/table heap contents were not captured here; advancing past the routine
does not independently prove its complete data structure against Windows.
The earlier slower insertion attempt remains interrupted/incomplete.
See [the insertion and lookup investigation](JSNOW-HASH-INSERT.md).

## What the new boundary means

In simple terms: GTA has put an item into its lookup table, and has reached the
little function that releases the table's lock. This is initialization, before
we have observed the game's graphics or a playable world.

The current body has six instructions and 21 paired captured bytes:

```text
4883ec28 48833900 7406 ff15fcc35e00 4883c428 c3
```

It reserves 40 stack bytes, tests the first QWORD of RCX's object, conditionally
calls `LeaveCriticalSection`, restores the stack and returns. Its actual import
cell is `0x1418d43a4`; captured target `0x7fff00001066` matches the retained
manifest/backend binding. The current object is `0x142c52928`, and its captured
40 bytes have a nonzero first QWORD. The prior real trace contains its successful
initialization at handled record 921 and its enter at record 31,865, without a
subsequent leave of this outer lock. The inner allocation lock is separate.

The stack's actual return token is `0x141303b9b`. The corresponding previously
prepared guarded call is at `0x141303b96`; its target agrees with this body.
That caller's bytes were not copied anew by the latest post-stop reader.
`conditional-unlock-investigation-v1.json` keeps that distinction explicit.

## Smallest justified change and checks

`gta-conditional-unlock-code-v1` adds only this captured code version using
existing instruction emitters. It preserves the original image/assets, earlier
functions, admitted roots, checked division extension, target lookup, real
backend and live code/permission guards. No lock is artificially released and
no API response is fabricated. The actual backend must perform the release.

The first caller-check attempt retained the Enter wrapper's different call
displacement in its exact-byte fixture and rejected it before comparison. The
fixture now uses the actual release-wrapper bytes; the failed receipt remains.
`conditional-unlock-qualified-v2` passes 256 controlled-import Intel caller
comparisons and 24 rejected cases at both sanitized O1/O3; it compares registers,
XMM state, defined flags, varied fixture MXCSR, object gaps and stack bytes.
It also checks 124,957 dispatch probes per optimization and compiles both changed
groups for ARM64 iOS. Its callee is a fixture-only ABI contract model, never
linked into GTA and not an independent Windows lock implementation.

`gta-conditional-unlock-startup-v1` completed at 08:42 UTC. It compares all
31,871 earlier handled records and adds 116 native-budget units/two API dispatches,
including the actual release followed by another enter of the outer lock. The
independent new-tail audit passes. The next actual stop is UNSUPPORTED at
`0x141303b04`, an existing unsigned-division form not admitted at that site.
See [the next investigation and current run](JSNOW-HASH-LOOKUP.md). This establishes
a startup continuation, without a completed game initialization or frame.

The next work is ordered: pass this reached requirement with correct original
behavior, inspect the next actual stop, then complete original initialization,
graphics and a controllable first scene. Complete private package delivery,
physical HALLOW/iPhone gameplay and quality/FPS/whole-phone-workload/five-hour
thermal qualification remain separate, unachieved milestones.

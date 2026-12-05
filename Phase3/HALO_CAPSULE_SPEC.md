# Original guest capsule v1

Implemented in `Capsule.swift`. Sorted JSON envelope:

| Field | Validation |
|---|---|
| schema | Exactly 1 |
| runtime / runtimeVersion | `halo-tiny-vm` / 1 |
| contentKind | `original-guest-program` |
| version | Positive integer |
| program | Base64 JSON guest program, at most 32 KiB |
| sha256 | Lowercase digest of program bytes; must match |

Envelope is at most 64 KiB. Program validation precedes execution. The original
capsule is 420 bytes. The package records guest instructions/data and runtime
requirements; it cannot replace the app's native interpreter binary.
Native runtime changes go through normal app updates. A general PC emulator's
downloaded guest content needs its own policy and compatibility qualification.

Integrity is not authenticity. A self-consistent hash does not establish a
trusted publisher. Before offering arbitrary libraries, add signature/trusted
index verification, account ownership checks, revocation/version rollback
rules and a manifest of allowed files and byte totals.

`HallowArenaTelegram.roundTrip(..., capsule: true)` uses a distinct synthetic
reference/export/receipt, so it does not overwrite earlier engine or Arena
references. It uploads only this original guest, verifies remote completion,
evicts only its disposable test copy, downloads and compares exact bytes and
SHA256, then the bundled interpreter loads the restored program.
The live result belongs in `Evidence/iphone-telegram.json` when observed.

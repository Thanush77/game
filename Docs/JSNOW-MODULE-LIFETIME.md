# JSNOW: module references and deferred callback release

Subsequent continuation: [serialized guest worker execution](JSNOW-SERIALIZED-WORKERS.md).
The core has since changed to share process ownership across bounded workers.
This report and its v2 proof remain bound to the earlier recorded sources;
DLL/threadpool/lifetime integration is still incomplete.

6 November 2026. This implements the internal lifetime bookkeeping needed by
the GTA startup's next requested service, FreeLibraryWhenCallbackReturns. It is
an original C runtime component, not another change to the startup observer.
It is **not yet connected to a Windows DLL loader or guest worker dispatcher**.
No new Windows export is advertised and no original-game result is advanced.

The product remains native JSNOW with Telegram as the permanent game/engine/save
store and only necessary local state. Cache migration remains unfinished. This
continuation does not install anything or delete phone/account/game/save data.

## Contract and implementation

Microsoft distinguishes a [borrowed module handle](https://learn.microsoft.com/en-us/windows/win32/api/libloaderapi/nf-libloaderapi-getmodulehandlew)
from an acquired reference. A lookup does not increment the count.
[FreeLibrary](https://learn.microsoft.com/en-us/windows/win32/api/libloaderapi/nf-libloaderapi-freelibrary)
decrements a reference and, on the last release, detach precedes unmapping.
[FreeLibraryWhenCallbackReturns](https://learn.microsoft.com/en-us/windows/win32/api/threadpoolapiset/nf-threadpoolapiset-freelibrarywhencallbackreturns)
defers that module operation until callback completion. These contracts motivate
the component; the checks below are not an independent Windows conformance run.

`jsnow/Windows/PreparedModuleLifetime.c/.h` now implements:

- A process-owned registry with 32 module records and 64 active callback records.
  The trusted loader registers only an already validated, mapped and attached
  ordinary module. This registration does not perform PE admission or attachment.
- Borrow without acquiring, explicit acquired-reference increments, and release
  of a reference. Counts cannot underflow or overflow. Module ranges must be
  nonempty, page-aligned, within the canonical bound and nonoverlapping.
- A distinct callback token tied to a trusted worker identity. The dispatcher
  may begin a record only after actual worker callback entry, and complete it
  only after return/finalization. The component does not establish these events.
  One active callback per worker is supported; nested dispatch remains a stop.
- Transfer of responsibility for one existing acquired reference to callback
  completion, without a hidden AddRef. Normal releases cannot consume that
  reserved reference. This is an internal safety constraint; malformed caller
  reference ownership is rejected rather than claimed as a Windows error result.
- A last-release ticket that first requires confirmed detach, then confirmed
  unmap. Acknowledgments require the exact module generation and ticket, in
  order. The callback token retires when callback completion is recorded, even
  when the loader still has detach/unmap work to perform.
- Nonreused identities shared across module generations, callback instances and
  unload tickets. Reusing a module base cannot revive a stale internal key.
  The finite DWORD identity namespace saturates without wrapping. IDs are not
  host pointers, Windows HMODULE bit encodings or a TP_CALLBACK_INSTANCE layout.
- Explicit failure for wrong/stale/foreign identities, worker mismatch, repeated
  deferred requests, busy phases, capacity/identity exhaustion and wrong-order
  completion. Failed operations preserve registry state and caller outputs.
  Destroy refuses to discard live mappings, callbacks or unfinished tickets.

```mermaid
stateDiagram-v2
    [*] --> Attached: trusted loader confirms attachment
    Attached --> Attached: borrow / acquire / release with references left
    Attached --> DetachPending: last reference released
    DetachPending --> UnmapPending: loader confirms actual detach
    UnmapPending --> [*]: loader confirms actual unmap
```

This is serialized loader/dispatcher state. It does not add guest threads or
process-wide memory ordering. Callers must use the process execution lock and
runtime-owned worker IDs, not mutable guest TEB fields. Only the identity allocator
is designed for concurrent access across separate registries.

Acknowledgments do not run DllMain or unmap memory. The trusted loader must
perform those actions and handle exceptions/reentrancy before acknowledging.
There is no rollback of partially executed guest detach code and no automatic
retry that would safely repeat it. Pinned/data-only modules, dependency cycles,
process termination, repeated-request Windows semantics and guest callback
exceptions are not established by this component. Future adapters must preserve
those unsupported boundaries.

## Verification and scope

`Reports/local/jsnow-m6-20261105/module-lifetime-v2/receipt.json` retains the exact
sources, commands, logs and hashes. Both O1 and O3 qualification runs pass under
ASan/UBSan and warnings as errors. The checks cover normal and rejected state
transitions, unchanged outputs, borrow/reference accounting, retained callback
obligations, base reuse, 32/64-record capacity, foreign ownership and exact-once
callback/ticket retirement.

An owned native fixture uses a real anonymous host mapping and a host callback
thread. Its data remains accessible while the callback is held, the other
acquired reference can be released, and the reserved last reference cannot be
stolen. After the callback writes its final data and returns, the fixture performs
its detach action and actual munmap, then acknowledges each step once. This is
host-memory teardown ordering, **not translated DllMain or a Windows worker**.
The final v2 fixture uses a separate callback body and dispatcher: completion
happens after the body actually returns. The earlier v1 fixture only marked the
end of its body inside the host-thread function; its sources and passing receipt
are retained, without using that marker as proof of a function return.

Four host allocator test threads use separate registries and check 3072 unique
identities. This does not qualify concurrent access to one registry or guest
parallelism. Private, final owned-test fault injection saturates the actual
allocator and tests the reference ceiling; pending obligations and outputs remain
intact on exhaustion. The allocator is not rewound. Disposal of the owned fault
fixture is separate from the production destructor, which correctly refuses
incomplete teardown. No game state is injected.

The actual component also compiles to an ARM64 iOS static archive, with a checked
C++-compatible header. This is compilation evidence, not installation, signing,
worker execution or GTA gameplay. The component is not linked into the current
GTA startup path. Production PreparedPE/Win32/address-space files are unchanged
and checked against the latest original-game receipt; another identical long
GTA replay would not exercise this new component and was not performed.

Reproduce in a fresh directory on the sole build lane:

```sh
python3 Scripts/check_jsnow_module_lifetime.py \
  --output Reports/local/jsnow-m6-20261105/module-lifetime-FRESH
```

## Remaining integration, in order

1. Provide a real process-owned DLL loader with admitted mappings, dependencies,
   entry/attach completion and actual detach/unmap. Connect registry tickets to
   those operations. Internal registration cannot substitute for the loader.
2. Provide worker execution with shared process memory/handles and separate
   CPU/stack/TEB/TLS/FLS, real queue/cancellation/completion ownership and guarded
   guest code. Connect callback begin/return to those actual dispatcher events.
3. Bind guest callback instances and HMODULE handles to the registry through
   checked Win32 adapters. Only then qualify and register the callable export.
   Actual GTA body arguments are still unknown; its trace only requests the name.
4. Continue original-entry execution through reached requirements, then actual
   graphics/gameplay and the signed iPhone path. Retain the minimal-local-storage
   and user-flow requirements throughout integration.

The last verified GTA boundary stays at `0x141816c2a`,
GetProcAddress(FreeLibraryWhenCallbackReturns), 49 attempts/48 handled,
14,500,575,529 native-budget/0 interpreted. No complete initialization, game frame,
interactive or extended GTA gameplay, iPhone title deployment, max-settings/
120FPS/battery/long-session heat result is established. N4 stays open.

Final source/artifact/document inventory:
`Reports/local/jsnow-m6-20261105/module-lifetime-evidence-v1.json`.

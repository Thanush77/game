# GTA's reached FLS registration

8 November 2026. The completed original-entry replay
`Reports/local/jsnow-m6-20261108/gta-captured-thunk-startup-v1/receipt.json`
reaches an actual FlsAlloc call with callback address 0x141808674. FLS is a
numbered storage box: the game gets a box number, stores a pointer in it, and
can register a function to clean up that pointer later. Registering the function
and actually calling it are separate requirements.

The exact captured thunk runs under the existing permissions/live-byte guards.
It reaches the real resolved FlsAlloc address 0x760011b0 at 0x141816970;
its fallback import is TlsAlloc and was not forced. The original replay records
14,500,575,913 native-budget units, zero interpreted units and 77 API calls.
The last call rejects the non-null callback; the original game is not patched.
The 773.980291353-second Mac diagnostic cost is not FPS or phone performance.
`captured-thunk-transition-v1.json` compares the preceding 76 calls and the
defined final register/stack transition with captured-clock conditioning.

## Implemented subset and explicit limits

The trusted owner can now declare a primary-thread-only FLS registration profile
before API execution. This creates real allocated slots, retains the exact
callback address and initializes associated values to zero. FlsGetValue and
FlsSetValue read/write the existing real per-thread storage. No success-only
slot, fabricated callback execution or silent TlsAlloc fallback is added.
The default undeclared profile retains its earlier explicit rejection.

This is not a full FLS callback implementation. If FlsFree requires a callback
because stored data is nonzero, it stops explicitly before changing the slot or
data. Normal ExitProcess and raw entry return are guarded before DLL detach and
again before committing process exit. Pending cleanup stops with the actual
callback address; the data is retained. Zero-valued cleanup needs no callback
and can complete. Invalid or non-executable callback pointers stop before
registration. No callback body has executed through this new service.

The profile rejects existing/future guest workers. The core exit guard has an
immutable owner function/context, cannot re-enter guest code, and is not a
guest export. These are explicit investigation restrictions; they do not qualify
general multithreaded GTA execution, fibers or callback delivery. Cancelling a
diagnostic may destroy its process; that is not a successful normal cleanup.
Memory permissions, original image bytes and stale-code checks remain intact.

Microsoft documents the [allocation contract](https://learn.microsoft.com/en-us/windows/win32/api/fibersapi/nf-fibersapi-flsalloc),
[freeing behavior](https://learn.microsoft.com/en-us/windows/win32/api/fibersapi/nf-fibersapi-flsfree)
and [callback lifetime](https://learn.microsoft.com/en-us/windows/win32/api/winnt/nc-winnt-pfls_callback_function).
The current subset stops where required callback delivery is not implemented.
It does not substitute the pinned Wine implementation for a Windows oracle.

## Independent qualification

`fls-registration-sdk-v1/receipt.json` under the same report root records:

- O1 and O3 ASan/UBSan/warnings-as-errors: 22 real Windows-SDK imported/resolved
  cases and four core exit-guard cases per build. Required free, explicit exit
  and raw-return cleanup all reject without losing callback data. Over-range,
  unmapped, data-page and non-executable-page callbacks are rejected as scoped;
  a null callback remains valid and needs no cleanup function.
- All 51 prior native-entry observations and all 20 lock SDK/three worker
  observations remain identical per build.
- A real ARM64 static archive compiles. This is compilation evidence, not a
  signed iPhone game or permission to deliver arbitrary generated code.

The bounded original replay in `gta-primary-fls-startup-v1/` was intentionally
stopped after the creator corrected the native direction. The receipt remains
INCOMPLETE with its SIGTERM cause; the full64m/first-write comparisons completed,
but no final original FLS registration/next-boundary result exists. Independent
SDK fixtures do not establish actual GTA registration. The branch is parked.

Startup completion, original graphics, real interactive GTA, iPhone deployment,
120 FPS/max settings, at most 10% CPU/GPU and five-hour heat remain unqualified.
All calculations performed by JSNOW on a phone count as that phone's work;
storing packages or results in Telegram does not move those calculations there.

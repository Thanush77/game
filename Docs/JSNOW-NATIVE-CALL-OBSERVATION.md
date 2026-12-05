# GTA startup: observe native calls before implementing callback cleanup

6 November 2026. The creator prioritizes actual native GTA compatibility with
Telegram as the permanent game/engine/save store. Local storage should retain
only necessary runtime/account/catalog/unsynchronized data, with working data
kept transient wherever practical. The cache policy is a requirement, not a
completed cache migration. No phone upload, login, save or cache was deleted.

The latest completed original-game boundary remains the request for
FreeLibraryWhenCallbackReturns at`0x141816c2a`. Looking up that function is not
executing it. This continuation improves the evidence needed before handling
actual callback/module arguments; it does not add an empty cleanup function.

## What was missing and what changed

The observer named imported calls but left dynamically resolved calls unnamed.
It also retained only RCX/RDX/R8/R9, missing stack-passed arguments. Those gaps
would hide a real native-entry failure or the parameters of a six-argument API.

The diagnostic wrapper now records target address and entry RSP. It correlates
a native address with a previous observed, handled GetProcAddress result and
retains that lookup's call number and module handle. The name source is explicit:
`import`, `observedGetProcAddress`, `ambiguousLookup` or `unobserved`. Library
names are not guessed for native entries. This is lookup correlation, not an
independent parsed-export validation or general dynamic-DLL lifetime oracle.

Only complete bounded ASCII names can supply the correlation. Conflicting names
or module handles for the same address remain ambiguous; ordinal, failed,
unterminated, inaccessible, NULL or non-ASCII names do not invent a function.
Unobserved calls still reach their original backend. The existing import metadata
has priority. The trace remains bounded to128 entries; exhaustion still forwards
the backend and preserves an explicitly identified named-module stop. Native
admission identification requires an unambiguous observed lookup; this diagnostic
is not a general admission/security barrier for arbitrary aliases or DLL reuse.

Two additional raw stack slots are read independently through guest access
checks. The core has pushed the return address before invoking the backend, so
the candidate fifth/sixth slots are RSP+40/+48, following the Win64 homes. This
matches Microsoft's [x64 ABI](https://learn.microsoft.com/en-us/cpp/build/x64-calling-convention?view=msvc-170).
Each slot records address, readability and overflow; unavailable values serialize
as null, not a fabricated zero. A captured slot is not proof that a function has
that many arguments. Existing four-register arguments and all guest checks remain.

No production CPU, Win32 handler, graphics backend, executable, prepared game
code, instruction/page guard or callback implementation changed. The observer
is a Mac diagnostic wrapper. It does not provide an iOS runtime or new processors.

## Independent checks

Evidence root: `ROOT/Reports/local/jsnow-m6-20261105/`.

- `startup-observer-v9-native/receipt.json`: existing observer checks plus an
  independent controlled memory/backend fixture. Wrapped and direct dispatch
  produce identical full modeled CPU and memory changes. Accepted and rejected
  calls forward once. Alias/module conflicts, invalid names, separate denied/
  missing stack slots, overflow, native named-module withholding and trace
  exhaustion are checked under ASan/UBSan/Werror. The v8 attempt retained a test
  serializer's missing initial JSON key; the actual C assertions had passed,
  and v9 corrects the fixture output without loosening runtime checks.
- `native-observation-pe-v1/receipt.json`: a Windows-SDK-built x64 executable
  resolves and actually invokes CreateSemaphoreExW through the real checked
  runtime. Four register arguments are0/2/3/0; actual stack slots are flags0 and
  access0x1f0003. Valid direct/observed sessions both exit0 at35 native budget
  counts/5 API calls/0 interpreted. The reserved-flags1 version stops in both
  sessions at21 native/3 APIs/0 interpreted, before its success/exit path. The
  observer identifies the rejected native entry and captures flags1. The current
  core's indirect-rejection status remains ABI4, distinct from imported
  UNSUPPORTED9; this known diagnostic defect is not fixed or hidden here.
- `observation-schema-v2/receipt.json`: legacy comparisons retain every original
  field and discard only the six explicitly named added diagnostic fields.
  Mutations of API results/handling/PC/arguments/output and guest flags are still
  detected; all six incomplete added schemas reject, and unknown future fields
  remain compared. Inputs are not modified. This does not forgive a register,
  memory, API-result or original-control-flow difference.

The first original-replay attempt stopped during the short observer comparison:
the old whole-JSON comparison saw the six new fields as a difference. Its raw
records prove all original fields identical. That failed attempt is preserved.
The repaired driver accepts this exact metadata-only case only with qualified
observer behavior, unchanged source/harness/manifest, sealed host binary and
existing original-function/guard qualifications. It reruns the short comparisons;
the original-entry replay still starts from scratch, not a guest checkpoint.

## Original GTA comparison

The completed fresh replay is `gta-startup-native-observer-v2/receipt.json`.
`native-observation-result-v1/receipt.json` validates the raw result and captures
all49 calls in an expanded TSV. Runtime/core/Win32 sources, original executable,
prepared translation/assets, entry, code guards and limits are unchanged.
No guest checkpoint or skipped original instruction is used. The diagnostic
host binary was reused only after the exact metadata-only repair was checked;
all original-function and guard qualifications remain bound to that binary.

| Observation | Previous write-fence replay | Current observation replay |
|---|---|---|
| Native budget count |14,500,575,529|14,500,575,529|
| Interpreted instructions |0|0|
| API attempts / handled |49 /48|49 /48|
| Final address |`0x141816c2a`|`0x141816c2a`|
| Missing export |FreeLibraryWhenCallbackReturns|FreeLibraryWhenCallbackReturns|
| Newly captured candidate stack slots |0|98readable /0unavailable|
| Reentry elapsed seconds |655.732|652.644|

All41 original baseline states/API results and the meaningful first-write state
match. Normal64million/45second and diagnostic18billion/1500second limits and the
original rewrite counter14,500,559,494 are unchanged. The replay captures the
same16,035post-rewrite budget counts and15handled export lookups; their returns
match the independently parsed qualified module. The wall-time difference is
uncontrolled and is not an FPS or speedup claim. No new native service body or
worker is invoked by GTA. This is **better observation of the same startup
boundary**, with zero additional native budget count, not further initialization.

The final fifteen other GPRs and flags match the prior run; RAX differs:
`0x9a4645715969` previously,`0xdab67f2c82dd` now. It is not reported as an exact
whole-register match. `native-observation-local-state-v1` inspects four original
guard-bound XOR instructions and neighboring lookup values in each run. All
four infer one consistent operand at`0x141e7d680` within their own run:
`0x9a4633714b99` before,`0xdab6092c902d` now. Defined XOR flags agree in both.
Clock and randomized EncodePointer results are variable between executions;
the exact origin of this XOR operand difference was not independently captured.
The operand values are inferred from API/register observations, not direct
memory reads. This local consistency is not an independent Windows/whole-CPU
oracle and is not used to certify complete startup behavior.

## Next implementation order

1. **Callback ownership and deferred DLL release.**
   [FreeLibraryWhenCallbackReturns](https://learn.microsoft.com/en-us/windows/win32/api/threadpoolapiset/nf-threadpoolapiset-freelibrarywhencallbackreturns)
   associates a module with the current callback's completion. JSNOW has no
   active threadpool callback instance or worker lifecycle. The current main-
   thread CRT/TLS callback helper is not that Windows object. A valid instance
   must originate from real dispatch, belong to its process/worker and remain
   valid until completion; an arbitrary guest pointer cannot stand in for one.
2. **Loaded-module lifetime.**
   [FreeLibrary](https://learn.microsoft.com/en-us/windows/win32/api/libloaderapi/nf-libloaderapi-freelibrary)
   participates in per-process reference accounting and detach/unmap on the last
   release. GetModuleHandle does not acquire a new reference. JSNOW's immutable
   built-in kernel32 metadata does not supply a dynamic DLL loader, dependency
   references or detach lifetime. Implement and test these foundations with an
   owned tiny DLL before publishing a callable cleanup export.
3. **Worker and completion integration.**
   [Windows thread pools](https://learn.microsoft.com/en-us/windows/win32/procthread/thread-pools)
   run callbacks on workers. Shared process image/heap/handles must coexist with
   separate worker CPU/stack/TEB/TLS/FLS and explicit queue/pending/running/return
   ownership. An immediate main-thread call or success-only cancellation cannot
   substitute. Concurrent writers also require revisiting the current one-
   executor write-fence scope. Qualify callback return, wait/close ordering,
   cancellation, wrong/stale/foreign instances and module release exactly once.
4. **Remaining reached execution and deployment.**
   Keep native-call rejection diagnostics, positive-stack/SEH, reached opcodes/
   modules/DirectX and signed iOS-safe code delivery as separate requirements.
   Full title preparation and real game I/O must qualify before Play is enabled.

Wine's [independent implementation](https://github.com/wine-mirror/wine/blob/master/dlls/ntdll/threadpool.c)
retains cleanup on its callback instance and processes it after the callback and
finalization step. This supports the lifetime distinction; it is not a Windows
oracle or permission to copy a layout into a guest pointer. Repeated requests,
callback exceptions and loader-lock/reentrancy details need additional evidence
before their unsupported paths are accepted. No Wine code was incorporated in
the new diagnostic. Five primary-source snapshots/hashes are retained under
`native-observation-reference-v1`.

In simple language: JSNOW can now write down which helper the game called and
what it asked, including two things previously hidden on the stack. The next
helper says, "Put this library away after my worker finishes." We need the real
worker and library bookkeeping before we can carry out that promise.

Actual GTA callback-instance/module values have not been observed, because the
original has only requested the function's address. Do not invent them, erase
the pending action or return fake success. This is the remaining implementation
boundary, not proof of complete initialization or gameplay.

| Milestone | State |
|---|---|
| Partial original startup | Same lookup boundary; complete added call/stack observation |
| Complete initialization | Unverified |
| GTA graphics / frame | Unverified |
| Interactive / extended GTA gameplay | Unverified |
| iPhone GTA deployment | Unverified |
| Max settings /120FPS /battery /long-session heat | Unverified |

The final source/artifact/document inventory is
`owned-startup-native-observation-evidence-v1.json`. Failed fixture/comparison
attempts and prior source-bound reports are retained. The minimal-local-storage
preference is recorded in HALLOW-PRODUCT-FLOW.md; its cache migration is still
unfinished. This continuation performed no iPhone install/launch, live Telegram
operation, account/save/upload change, cleanup, charge or paid allocation.

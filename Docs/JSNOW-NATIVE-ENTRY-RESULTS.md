# Checked Windows-service returns

8 November 2026. JSNOW now keeps a service's exact failure reason without
weakening its call-stack checks. This is runtime correctness work, not game
initialization, graphics, gameplay or a phone resource measurement.

Think of each Windows service as a worker. Previously, if a worker said “that
memory cannot be read,” one calling route changed the answer into “the call was
made incorrectly.” Another route kept the reason but lost the address. That
made the next real compatibility problem harder to identify.

## What was corrected

The imported and dynamically resolved routes now use one checked return path.
It first verifies the exact saved stack pointer, a readable return slot and the
original return token. An equal token copied to another stack address is not
accepted. Damaged or unreadable return frames still stop explicitly.

With an intact frame, the service's terminal status and stop target survive
unchanged, including target zero and a handler that incorrectly returns handled
after setting an error. A reasonless rejected operation becomes UNSUPPORTED at
the requested service. A normal Windows BOOL FALSE result remains a handled
operation; it is distinct from the backend rejecting a call.

Backend invocation is synchronous and has no resumable service protocol. A
backend-created BUDGET stop is therefore a terminal internal ABI error. Previously
the imported route could retry it with another pushed frame. Instruction-slice
budgeting outside invocation remains unchanged.

Only a handled operation with no error consumes its return frame and advances
the guest. Rejection cannot start queued callbacks or continue the caller.
Actual or deferred process exit also prevents queued callback activation, after
the same stack/error checks. Unknown/interior service pointers and modified
import bindings remain rejected; their admission conditions are unchanged.

The core/header and the two active locale SDK expectations changed. Original
GTA bytes, generated translations, memory permissions and stale-code checks did
not change. This is not a Windows kernel change, dynamic native code delivery
or a new GPU.

## Evidence

`Reports/local/jsnow-m6-20261108/native-entry-results-v2/receipt.json` compares the
same source-built51-observation fixture against the frozen preceding core and
the corrected core at O1/O3 under ASan/UBSan and warnings-as-errors. All51 current
contracts pass at each optimization;33 observations differ from the old core.
The old observations remain raw evidence and are not asserted correct. Every
terminal repeat is unchanged, with no extra invocation or continuation.

Coverage includes exact/nonzero/zero error targets, missing reasons, callback
errors, copied/corrupt/unreadable return frames, rejected targets, ordinary FALSE
results, queued success/rejection, actual exit and genuine deferred exit through
the public empty linked-loader lifecycle. The latter covers no mapped DLL/TLS
notification ordering. The native token in this fixture is controlled; actual
GetProcAddress behavior is covered separately by the SDK regressions.

The initial v1 attempt stopped before compilation because it expected a boolean
instead of the existing integer zero skipped-instruction count. The schema check
was corrected; that failed receipt is retained. No failed run was relabeled.
ARM64 iOS core/archive compilation passes separately; no app was installed.

`native-entry-sdk-v1/receipt.json` recompiles16 existing SDK regression builds
with the corrected core: current supported locale validation and prior default
locale, time, locale-information, date, comparison, enumeration and semaphore
behavior. All result fields match their previous qualification except the two
explicitly corrected rejection classifications. Their input/output and LastError
checks still pass. Historical receipts and sealed old sources remain untouched.

The source-built fixture has no independent native Windows oracle. Its purpose
is to establish JSNOW's internal call protocol, whose failure behavior is now
explicit in PreparedPE.h. The independent read-only review found no additional
material issue in the imported/native/tail/built-in/queued/deferred paths reviewed.

## Original title and next requirement

Before this core correction, a fresh unchanged original GTA run passed the
qualified IsValidLocaleName lookup and reached GetProcAddress(LCMapStringEx) at
0x141816d92. Its full result is in `gta-valid-locale-startup-v1/receipt.json`.
The subsequent core correction has its own bounded original-state comparison;
do not treat the preceding full trace as execution by a different core hash.

`native-entry-startup-v1/receipt.json` freshly rebuilds the actual core/backend,
observer and host against the sealed original translation objects. Only the
header's explanatory comment changed; declarations, layout and compiler inputs
for those reused objects are verified. The independent20function cases/377calls
and five memory/code guard cases pass again. The entire64million recorded result
and first-write result (1,416,551,981native-budget units), including all available
register/memory/API observations, match the preceding core. Costs3.725772338s and
96.150125007s are diagnostic times, not FPS or a performance comparison.
The full14.5b boundary was not replayed with this later core; the receipt says
so explicitly. The optional full-run checker now also requires the actual prior
boundary/target and no wall-limit stop before labeling it reached; early sample
equality alone is insufficient. That optional mode was not run here.

`native-continuation-final-v1.json` seals the locale/body tests, original lookup
advance, positive/negative transition analyses, corrected-core observations,
SDK regressions and bounded original comparison. Its144 current source hashes
match; the four intentional source differences from the earlier full original
trace are explicit. Every gameplay/phone/resource/FPS/thermal flag stays false.

The next actual missing API is locale-aware string mapping. Existing raw NLS
data can support qualified case transforms and sort keys, but these require
separate UTF-16/byte-count contracts, data bounds and real SDK tests. The lookup
does not reveal which mapping flags the game will later call. No stub export,
guessed case conversion or sort key is installed. Valid unimplemented modes
must remain explicit stops. See [the current startup report](JSNOW-OWNED-STARTUP.md).

No GTA frame, full title initialization, phone deployment,10%resource result,
120FPS/max-settings or five-hour thermal/battery qualification is established.

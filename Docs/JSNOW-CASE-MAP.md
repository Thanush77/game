# GTA startup: next text worker and complete call capture

**Latest actual result:** `gta-case-map-startup-v1` completes in 557.813 seconds
at 14,500,581,208 native-budget units / 134 dispatches, with all 131 backend
records retained and no truncation. Its actual selected route is the previously
resolved LCMapStringEx, not LCMapStringW. The next stop is its invocation at
`0x14181b87d`: NULL user-default locale, lowercase flag 0x100, 256 input words
at 0x7000f630, NULL output and zero output capacity. The service rejects because
the test process has no default locale configured. Its implementation remains
unchanged. See [the explicit profile correction](JSNOW-DEFAULT-LOCALE-PROFILE.md).

`case-map-transition-v1.json` verifies the 128 available previous records and 34
states, plus five altered-evidence controls. The new full trace directly records
the size/output conversion calls numbered 129 and 130, followed by the declined
mapping call 131. Those rows belong to this fresh trace; the older truncated raw
receipt is preserved without filling its holes. Notes below describe the prior
starting boundary and the diagnostic expansion.

10 November 2026. The exact prefixed return passed in the actual original-entry
GTA replay. The next actual instruction boundary is `0x14181b830`, with RDX
`0x100`, a 256-unit source at `0x7000f630` and an original text-helper caller.
The case-mapping role is an inference from the static caller and flags. The
next Windows API request is not established yet.

The run completed in 611.931 seconds at 14,500,581,189 native-budget units and
133 API dispatches. The old observer retained only 128 backend records. Its
truncation flag caused the raw launcher report to remain INCOMPLETE. The
separate `repeat-return-transition-v1.json` verifies the actual captured data,
125 previous backend records and 34 representative states, and rejects five
altered-evidence controls. It explicitly leaves full call-trace coverage false.
Unrecorded calls and their results are not reconstructed from the counter.

Evidence root: `Reports/local/jsnow-gta-intake-20261109/`.

## Smallest next step

`PreparedStartupObserverExpanded.h` is the old diagnostic header with only its
record capacity changed from 128 to 1,024. The versioned C file changes only
the included header name. The original files remain untouched. The fresh Mac
harness uses that header consistently. This is diagnostic storage, not a game
service, a phone runtime change or a larger instruction budget.

`expanded-observer-v1` compares old and expanded observers at sanitized O1/O3
using the existing independent forwarding/native-correlation fixtures. All
serialized results match. Actual overflow still forwards or rejects calls
correctly and retains the explicit named-module barrier. Snapshots, raw stack
slots and lookup provenance remain read-only. Expansion does not recover any
records missing from the old run; another original-entry replay is required.

`gta-case-map-model-v1` supplies a 1,024-byte bounded arithmetic-model candidate.
The requested candidate's first 32 bytes match the actual new stop exactly.
Its generic `actual32BytesMatch` field concerns the earlier model anchor; the
new preparation separately checks this requested address and capture. Bytes
beyond the actual 32 remain unexecuted candidates, each requiring its live byte
and execute guard before use.

The next preparation preserves the original image/assets, unchanged older
instruction semantics and the 2,825 byte-identical projection functions. New
function bodies keep their full CPU-state copies. The next replay keeps the
18-billion instruction ceiling, 1,485-second observation wall bound, 1,500-second
process deadline and 100,000-instruction post-target allowance. It starts from
the original entry point and records the missing calls directly.

No wider text conversion or speculative Windows API is implemented from this
incomplete trace. The existing reverse converter's ASCII-only scope is a
possible later requirement, not a verified reached request at this boundary.

No GTA initialization, graphics, first scene, interactive play, complete bake,
private prepared upload, phone GTA or performance/thermal milestone follows.
The PDF's Mac first-scene smoke test remains required before prepared upload.
USB is not needed for this investigation.

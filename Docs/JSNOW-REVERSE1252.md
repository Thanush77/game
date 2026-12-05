# GTA startup: directly representable Windows1252 output

**Completed replay update — 10 November.**
`gta-reverse1252-startup-v1/receipt.json` records 638.007 seconds,
14,500,583,201 native-budget units, 144 dispatches and 141 untruncated backend
records. Call 133 now returns 256 with error 0. Actual uppercase query/output
calls 139/140 subsequently return 256 with error 0. Call 141 is a later
WideCharToMultiByte request at the same `0x141812b38`, with destination
`0x7000fb60`; it remains unsupported. The transition analysis matches 132
prior handled records / 34 states and rejects five altered-evidence controls.
The complete source buffer for the later request was not separately captured;
best-fit mapping is a reference-backed hypothesis, not a measured offending
character. No best-fit implementation is included in this checkpoint.

The creator then requested a PDF/path review. That review made no new runtime
change or replay; see the [full-pipeline comparison](JSNOW-GTA-PREPARATION.md#pdf-alignment-review--10-november).
The pending replay text below records the earlier pre-run checkpoint.

10 November 2026. The actual explicit-locale replay passes both lowercase
mapping calls and next stops at WideCharToMultiByte, original address
`0x141812b38`. Its observed first six arguments are code page 1252, flags 0,
source 0x7000f420, count 256, destination 0x7000fa60 and byte capacity 256.
The current adapter accepts only ASCII words; non-ASCII directly representable
Windows1252 characters require real conversion.

In simple terms: GTA has turned text into Unicode, checked its characters and
made a lowercase table. Now it needs the table converted back to its Windows
byte format. This is actual original-game startup, not a replacement game loop.

## Smallest implementation

The existing forward Windows1252 mapping is now also searched in reverse.
ASCII keeps its identity fast path. Every other word must match one of the
remaining 128 direct entries, then produces that exact byte. An unmatched word
still stops; no invented replacement byte or best-fit result is returned.
Termination checks the complete UTF-16 word. Existing page/profile selection,
flags/default-pointer restrictions, 4,096-unit bound, query mode, exact parameter
errors, short-buffer/overlap rejection, thread errors and session ownership stay
in force. Output is still published only after the complete bounded snapshot
and checked destination are available. No original game asset is patched.

The [Microsoft conversion contract](https://learn.microsoft.com/en-us/windows/win32/api/stringapiset/nf-stringapiset-widechartomultibyte)
distinguishes input word counts, output byte counts, terminated strings and size
queries. The qualified subset deliberately leaves other modes as explicit stops.

Evidence root: `Reports/local/jsnow-gta-intake-20261109/`.

- `reverse1252-before-v1` seals the prior Win32 source and actual reached call.
- `reverse1252-call-v1.json` verifies six observed arguments and a conditional
  literal-code proof for the two optional NULL pointers. Nineteen exact guarded
  instruction encodings and an intraprocedural dominator check over 206 nodes
  bind the zero stores to this call. Four altered controls reject. The higher
  argument words and full 512-byte source were not independently sampled; the
  report explicitly states the control-flow assumptions of that inference.
- `reverse1252-v1` binds all 256 input words to the primary Microsoft/Unicode
  mapping receipt. At each sanitized O1/O3 level, 22 SDK cases, seven profile
  configuration cases and 40 direct/rejection cases pass. Added coverage is
  eight imported/resolved SDK cases, six complete-CPU cases and three rejected
  cases. This includes every direct entry, embedded NULs, terminated non-ASCII,
  maximum length, unaligned/source-read-only/query handling, unchanged state,
  source/output sentinels, and late unmapped or inaccessible words.
- All retained ASCII/error/ownership cases and five prior core guards pass.
  A partial ARM64 static archive compiles; this is not a signed phone game.
  The earlier Omega rejection remains meaningful: the primary reverse table has
  a best-fit O for Omega, which this direct-only subset still rejects.

The next original-entry replay is `gta-reverse1252-startup-v1`. It keeps the
explicit en-US test profile unchanged, the same prepared code and 1,024-record
observer, original byte guards and execution limits. Comparison requires all
132 prior handled records to match and separately verifies the now-supported
call's exact identity/result. Frozen sources must remain unchanged while it runs.

This does not establish a complete GTA initialization, graphics, first scene,
interactive game, full bake, private prepared upload or iPhone result. The Mac
first-scene gate remains required before prepared upload; 120FPS/max quality,
phone-power and five-hour thermal targets remain unqualified. USB is not needed
for this continuation.

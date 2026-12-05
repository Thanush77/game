# GTA startup: real bounded wide-to-byte text conversion

9 November 2026. The original GTA environment helper requests
WideCharToMultiByte at0x1418095ac. Its observed eight arguments are CP_ACP0,
flags0, the42-byte UTF-16 block at0x72001fb0,21input units, NULL output/zero
capacity and two NULL default-character pointers. JSNOW previously stopped
explicitly at that import; no conversion result had been supplied.

## Implemented subset

The runtime now implements actual ASCII-to-Windows1252 byte conversion.
CP_ACP requires an explicit owner-selected virtual1252profile before any API;
an unknown profile is unsupported. Explicit1252also selects this implemented
subset. No Mac encoding is queried or inherited. Other pages, nonzero flags,
default/used-default pointers and non-ASCII characters remain explicit stops;
this is not a complete1252fallback/best-fit or general Unicode conversion.

Positive input lengths convert exactly that number of UTF-16 units, including
embedded zeros. A -1length scans through the first zero and includes it. The
scan is bounded to4096units with checked memory and address-overflow rejection.
Every input unit is validated and snapshotted before output changes. A zero
capacity returns the actual required byte count without reading/writing the
output buffer. Sufficiently sized, writable, non-overlapping output receives
exact converted bytes, preserving later sentinel bytes, LastError and unrelated
registers/flags. DWORD/int ABI arguments use their correct low32bits; pointers
and the last four stack arguments retain their full64-bit values.

Zero/invalid lengths, negative capacity and exact equal non-query source/output
pointers get checked ERROR_INVALID_PARAMETER results. Unsupported/unknown modes,
inaccessible/overflowing input or stack, unterminated/over-limit input, read-only
output, partial overlap, query aliases, NULL positive-capacity output and short
output remain explicit stops. In particular, Windows can partially write an
undersized buffer; this prototype does not invent an atomic Win32 failure or
claim partial-write/default-character behavior it has not established. An
unwritable TEB error slot cannot be reported as a successful error response.

## Direct evidence

Evidence root: `Reports/local/jsnow-gta-intake-20261109/`.

`wide-conversion-before-v1/manifest.json` retains both prior Win32 sources and
binds them to the actual environment startup and transition analysis.
Only PreparedWin32.c/.h change runtime behavior. The qualified fixture is
source-built with real Windows SDK declarations; it runs through JSNOW on the
Mac, not independently on Windows.

`wide-conversion-v1/receipt.json` qualifies, at each O1/O3 with ASan/UBSan:

- 14actual PE cases: the exact environment block, non-terminated positive input,
  embedded zeros, -1termination, empty text, all128ASCII values and4096units,
  each through explicit1252and owner-configured CP_ACP. Imported and resolved
  queries plus actual writes execute, with output/guard bytes verified.
- 7configuration cases and31direct/rejected cases: exact CPU/flags/LastError,
  ignored query output, low32-bit argument interpretation, unknown profiles,
  character/mode/pointer/length/capacity/stack errors, process identity and
  read-only output/error rejection.
- Environment regressions rebuilt against this runtime retain their five PE/
  22configuration/16direct results. Five unchanged-core memory/permission/stale-
  code/session guards still pass.
- A partial ARM64iOS static archive compiles. It is not a signed/installed
  HALLOW update, completed GTA adapter or phone performance measurement.

## Actual original-entry replay

`gta-local-wide-conversion-startup-v1/receipt.json` completes655.377seconds,
14,500,577,220native-budget units/103API dispatches, zero interpreted instructions.
The actual query returns21, the original HeapAlloc request is21bytes and returns
0x72001fe0, the second conversion returns21, and the original matching release
of0x72001fb0 returns1. All preserve LastError0. Checked post-stop memory at
0x72001fe0 matches all21ASCII bytes, including the block's two zero terminators.
The old42-byte wide range is no longer readable. A later allocation can reuse
an address; this is not proof of universal stale-pointer detection.

`wide-conversion-transition-v1.json` checks sealed inputs/sources/artifacts,
96prior backend records with checked clock/cookie/actual QPC-slot conditioning,
34prior representative states, actual query/conversion arguments, output bytes
and release. Five changed-evidence controls reject. Default pointers are checked
by the sealed runtime but are not directly exposed in this API recorder's two
stack-slot captures. Full final-state Windows equivalence is not proven.

The next reached CODE_CHANGED0x141809000 is inside the initialization routine
called at0x1417f7e4c, target0x141808fe8. The old one-byte node expects D4and
requires a new window. Actual captured code starts E8036F0000 (a call to
0x14180ff08). The guard stops before executing a stale translation. The next
task is preparing and checking that actual code window/callee, not fabricating
another API response or bypassing the guard. No complete game initialization
or GTA frame has been produced.

`gta-local-wide-conversion-startup-v1` declares virtual ACP1252 before guest
APIs. It keeps the exact original image/generated objects, entry, guards and
18b ceiling/1485s native/1500s process deadlines. It restores no checkpoint
and skips no original instruction. Its harness changes only the explicit ANSI
profile and checked read-only post-stop capture of any actual conversion output.

The unchanged20-case/377-call generated-function proof binary is sealed and
reused, avoiding an identical rebuild; its object/source hashes and five core
guards are retained. This is proof-artifact reuse, not a guest-state shortcut.
Its sources/artifacts and original input are sealed after the completed run.
The sole build/run lane is free. The phone may remain disconnected.

No GTA initialization, graphics, frame, complete baked package/private upload,
iPhone GTA,120FPS/max-quality/10%or five-hour heat milestone is demonstrated by
the fixture or the prepared runner.

## Contract references

Microsoft's [WideCharToMultiByte contract](https://learn.microsoft.com/en-us/windows/win32/api/stringapiset/nf-stringapiset-widechartomultibyte)
defines lengths, sizing, buffer behavior and the eight arguments. Its
[code-page table](https://learn.microsoft.com/en-us/windows/win32/intl/code-page-identifiers)
identifies1252as Windows Western European. The
[Microsoft1252mapping hosted by Unicode](https://www.unicode.org/Public/MAPPINGS/VENDORS/MICSFT/WINDOWS/CP1252.TXT)
confirms the ASCII identity subset. These are contract/mapping references,
not a Windows gameplay oracle or measured GTA performance.

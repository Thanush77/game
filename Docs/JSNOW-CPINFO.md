# GTA startup: Windows1252 code-page metadata

10November2026. The actual GTA startup requests GetCPInfo(1252,0x7000fea0)
at0x1418105cbafter its real availability check returns1. JSNOW now implements
this reached metadata contract. It remains Mac preparation, not GTA graphics,
a completed baked game or phone gameplay.

## Defined behavior and scope

[GetCPInfo](https://learn.microsoft.com/en-us/windows/win32/api/winnls/nf-winnls-getcpinfo)
fills the fields of [CPINFO](https://learn.microsoft.com/en-us/windows/win32/api/winnls/ns-winnls-cpinfo).
For the explicit Windows1252profile, MaxCharSize is1, DefaultChar is the two
bytes3F00and all12lead-byte entries are zero. CP_ACP(0)uses that same configured
profile. Other pages or an unknown profile stop; the service does not manufacture
an invalid-page answer or inherit the Mac's locale.

The Windows SDK fixture asserts CPINFO's size20, field offsets0/4/6and array
widths2/12. Only18bytes contain defined fields. The implementation validates
that entire writable span before publication, writes those fields and leaves
the two trailing ABI padding bytes and surrounding memory alone. Non-null
unreadable/read-only/overflowing outputs stop before writing; this is an explicit
safe unsupported-memory boundary, not full Windows exception delivery.

A NULL output with known profile returns BOOL0and writes87to the checked
calling-thread error cell. If that cell is not writable, no fabricated API error
is returned. A successful non-aliasing output preserves the existing error value
and all CPU state except the BOOL return in RAX. Preservation is JSNOW's behavior,
not a claim about every Windows volatile register. No worker-service expansion
or conversion/locale functionality is silently added.

The existing converter still supports its qualified ASCII1252subset only.
Correct metadata does not imply full text conversion or locale compatibility.

## Independent data reference

windows1252-reference-v1.json pins the Wine project's generated c_1252.nls at
commit78e52205d9b9ac1c7e6f55fc613b882f1ad093d9,66082bytes, SHA-256
e2634ee32da7977d762d2d45be2053309ee718572a7d8bb0034180dc1b0b6b76.
Its26-byte header is interpreted with the same commit's
[primary generator](https://github.com/wine-mirror/wine/blob/78e52205d9b9ac1c7e6f55fc613b882f1ad093d9/tools/make_unicode).
The SBCS header identifies page1252, max size1, default3Fand no lead-byte ranges.
The test runner constructs its expected18field bytes from that separate header
and checks the actual PE output. No Wine runtime, implementation or full NLS
file is copied into JSNOW. This read-only reference is not an executed Windows
oracle; the raw header/hash/reference URL are retained.

## Qualification and original-game evidence

Root: Reports/local/jsnow-gta-intake-20261109/.

cpinfo-before-v1 seals the exact prior Win32 source, raw and independently
verified code-page replay and its transition before this runtime change.
cpinfo-v1retains a fixture symbol macro mismatch; it did not qualify a service.
The corrected cpinfo-v2/receipt.json passes, at each ASan/UBSan O1/O3mode:

- 3source-built PE cases: CP_ACP, explicit1252and NULL output, using imported
  and GetProcAddress-resolved calls.
- 4direct cases: UINT-width handling, aligned/unaligned output, full unrelated
  CPU state, padding/neighbors and the documented NULL error.
- 11rejections: unknown pages/profile, invalid/overflowing/short/read-only
  outputs, unwritable error cell and foreign session ownership.

The earlier conversion/error/page-query regressions and five core guards pass;
a partial ARM64 archive compiles. These are service fixtures, not a signed app,
a deployed iPhone test or evidence of any requested game FPS/heat target.

The completed original availability run executes14,500,577,727native-budget
units/121API dispatches in1360.261s. Its raw receipt remains INCOMPLETE because
of an old comparator's missing security-cookie condition. A separate sealed
recovery checks the exact cookie XOR RSP against both saved stack words,
compares116prior backend records/34states and rejects five altered controls.
No raw data is modified and no native execution is repeated for that correction.
Use gta-code-page-startup-v2/verified-receipt.json and code-page-transition-v2.json;
do not label its raw launcher receipt successful.

`gta-cpinfo-startup-v1/receipt.json` completes the original-entry replay in
945.786 seconds, with 14,500,577,734 native-budget units and 121 API dispatches.
The actual `GetCPInfo(1252, 0x7000fea0)` returns 1, preserves LastError 0 and
leaves all 18 expected field bytes in the captured stack. The original game
then calls its internal routine at `0x1417fa3d0` with destination `0x72002018`,
fill byte 0 and count 257. Its old prepared bytes are stale, so the live-byte
guard stops before that routine executes. This is a preparation requirement,
not a failed metadata call or completed initialization.

`cpinfo-transition-v1.json` checks 117 prior backend records and 34 prior
representative states, the actual metadata call/output and six altered-evidence
controls. The seven-unit advance is not a throughput or FPS measurement. The
same original image, entry, guards, settings and 18b/1485s/1500s limits remain.
Initialization, graphics, first scene, complete bake/private upload, iPhone GTA,
120 FPS/max-quality/10% and five-hour qualification remain unfinished.

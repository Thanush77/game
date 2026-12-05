# Preparing connected GTA startup routines together

10 November 2026. The connected original-entry replay completed in 730.107 s,
with 14,500,579,244 native-budget units /126 dispatches. It advanced 1,423 units
and five dispatches beyond the memory-fill run. Four new backend records are
GetCPInfo, GetLastError, FlsGetValue and SetLastError. The fifth dispatch stops
before the unavailable MultiByteToWideChar backend is called. There is still
no completed initialization or GTA frame.
Evidence root: `Reports/local/jsnow-gta-intake-20261109/`.

The raw replay receipt remains INCOMPLETE because the report comparator tried
to inspect an outer saved cookie beyond the final384-byte stack sample. Native
output is unchanged. `verified-receipt.json` and sealed report-recovery-v1 verify
the literal nested worker prologue, two captured return tokens and actual RBP
cookie against the independent captured-clock formula. Ten altered controls
reject. `connected-transition-v1.json` compares118prior backend records/34states
and rejects five further changes. No native run was repeated to recover the
report; no unavailable stack bytes were invented.

## Bounded discovery instead of repeated window-edge stops

The next actual 32-byte capture contains a direct call to `0x141810040`.
The versioned enclosing-window preparer extends the existing 2 KiB view at
RVA `0x180ff08` to 4 KiB. It checks the new actual capture at offset 2,226 and
requires every old overlap byte to match. This includes the direct callee
without claiming its bytes were separately captured in execution.

The connected-window tools inspect that prepared call graph and add bounded
views for three direct callees, then two worker callees:

| Caller region | Statically named target |
|---|---|
| `0x141810040` routine | `0x14181e20c`, `0x141812b8c`, `0x14180b850` |
| `0x14181e20c` wrapper | `0x14181e0a4` |
| `0x141812b8c` wrapper | `0x1418128bc` |

The `0x14180b850` bytes compare the stack cookie and contain a return/failure
path. That check is preserved; no successful return is fabricated. Directory
names such as `character-fallback-model-v1` are staging labels, not verified
function names or evidence that an error path was taken.

All added bytes come from the independently qualified arithmetic model with
its original captured anchor. They remain candidates: each instruction must
match live guest bytes and execute permission before running. The original
executable, assets and guest state are not replaced by those views. No newly
unimplemented API is made to return success.

`gta-codepage-connected-code-v2` contains 4,564 partial nodes and 53 views /
37,457 candidate bytes. The existing limits remain 64 views, 65,536 total bytes
and 4 KiB per merged view. Only 2,825 byte-identical functions retain the prior
projection proof; every new function keeps the full state copy.

## Next requirements: keep actual and static evidence distinct

1. **Actual:** MultiByteToWideChar at `0x14181e102`, page1252,
   flags1(MB_PRECOMPOSED), source`0x7000f960`, explicit256bytes, NULL output and
   zero capacity. This is a size query. Only32source bytes are finally sampled;
   do not claim the full256-byte buffer was captured. The implementation must
   convert arbitrary supported bytes, not return256unconditionally.
2. **Implemented and independently qualified:** `multibyte-v1` supplies the
   configured1252/CP_ACP subset, flags0/1, positive lengths and -1including the
   terminator, query/output with up to4096input bytes. Both sanitized O1/O3 pass
   28source-built PE cases,5direct cases,27explicit rejections and4parameter
   errors; all256mapping facts come from the primary Microsoft table. Prior
   reverse-conversion, last-error, page and metadata tests pass. Partial ARM64
   compilation passes; this is not an installed phone runtime. GetStringTypeW
   remains a static possible next requirement, unimplemented. While this replay
   runs, character-type-reference-v1.json reads the existing pinned Wine NLS
   through two bounded traversals agreeing on65536BMP entries. It preserves
   all256Windows1252word facts and rejects three changed sources. This is a
   reference, not execution evidence or a Windows API oracle.
3. **Static instructions:** REP-prefixed RET (`F3 C3`) and LOCK XADD remain
   explicit unsupported stops in this preparation. Qualify their correct
   behavior if execution reaches them; do not remove stack/permission checks
   or replace the original cookie check.

For the possible conversion requirement, Microsoft's
[API contract](https://learn.microsoft.com/en-us/windows/win32/api/stringapiset/nf-stringapiset-multibytetowidechar)
distinguishes explicit byte lengths from NUL-terminated input and counts output
in UTF-16 units. Its
[Windows-1252 mapping](https://www.unicode.org/Public/MAPPINGS/VENDORS/MICSFT/WindowsBestFit/bestfit1252.txt)
contains 256 MBTABLE entries, including five control mappings that a strict
Python CP1252 codec rejects. `windows1252-mapping-reference-v1` preserves the
primary text, source hash and independently parsed 512-byte UTF-16 table hash
`0048a1d8df12622c52e110e4bd0b4da053b1e0be5ba70d92c0233763d1be53f9`.
The reference is mapping data, not an executed Windows API oracle. Native
source changed only after the run was recovered and the old source sealed in
multibyte-before-v1. Original bytes and permissions remain guarded.

The PDF's first-scene gate remains: keep the prepared package private and do
not upload it before the original first scene passes on the Mac. Graphics,
interactive GTA, iPhone delivery, 120 FPS/max-quality/10% power and five-hour
qualification are all still separate, unfinished milestones.

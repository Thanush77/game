# Reached GTA character classification

**Latest actual result:** gta-character-type-startup-v1 completes in 618.628
seconds at 14,500,579,433 native-budget units / 128 dispatches. The actual
classification returns 1 / LastError 0. The original cookie checker then reaches
its successful two-byte return, which needs exact instruction support. See
[the current return boundary](JSNOW-REPEAT-RETURN.md). Earlier notes below
describe the classification implementation and its prior starting boundary.

10 November 2026. The original stack-helper continuation completes572.155s,
14,500,579,419native-budget units/128dispatches. It advances159units/two dispatches
beyond the previous stop. Original code returns from its stack helper and the
actual MultiByteToWideChar output call at0x14181e1b1returns256, LastError0.
The256byte source is0x7000f960; destination0x7000f640, capacity256UTF16units.
Next actual GetStringTypeW at0x14181e1c8requests CT_CTYPE1(1), that converted
source,256units and output0x7000fc60. No graphics initialization/frame follows.
Evidence root: Reports/local/jsnow-gta-intake-20261109.

stack-probe-transition-v1 compares123prior backend records/34states and rejects
five altered controls. The actual source's first32bytes remain unchanged. The
observer samples a fixed0x7000f800+384range, not a range following the new RSP.
It captures the converted last32words (00e0..00ff); this agrees with a sequential
initializer hypothesis, but the corresponding source tail was not separately
captured. The complete512byte converted buffer was not sampled. The initial
inspector's incorrect moving-sample assumption is retained in
stack-probe-analysis-attempt-v1; it was corrected before publishing the result.

## Smallest supported service

PreparedCharacterType.inc supplies only CT_CTYPE1and the256Unicode words produced
by the qualified Windows1252converter. No locale-dependent host classifier or
Wine runtime implementation is used. A sorted immutable table comes from pinned
existing Wine NLS data; unknown types/characters stop before any output write.

Positive counts classify exactly that many words, including embedded NUL.
Any negative count includes the terminator, following the Microsoft contract;
bounded scanning stops if no terminator appears within4096words. Count0is an
explicit unsupported mode. Exact input/output aliases and NULL source return
0/error87 through checked thread error memory. Other overlap, unreadable input,
unwritable/short output, unsupported characters and foreign sessions stop.
Outputs contain one16bit word per input unit; adjacent bytes and successful-call
LastError/other CPU fields remain unchanged. No unsupported selector receives
invented valid flags or a fake successful response.

The primary [API contract](https://learn.microsoft.com/en-us/windows/win32/api/stringapiset/nf-stringapiset-getstringtypew)
specifies selectors, UTF16word counts, negative termination and flag meanings.
character-type-reference-v1 traverses the pinned existing NLS encoding in two
bounded ways, agreeing on65536BMP entries and preserving the256selected words.
Three changed sources reject. These are a versioned reference, not an executed
Windows API oracle or proof for every Windows version/Unicode character.
Data/source provenance and LGPL2.1-or-later notices follow the existing casing
and collation data; see ThirdParty/licenses/jsnow-character-types/NOTICE.md.

character-type-before-v1 seals the old Win32 source and actual reached boundary.
The generated immutable data is sealed in character-type-data-v1.json. The new
source-built SDK fixture/tests cover both import/resolved routes, all256words,
explicit/terminated/empty/maximum input, upper argument bits, unaligned access,
stack tails, sentinels, rejected modes, permissions and session isolation.
character-type-v1 passes at each sanitized O1/O3level:8source-built PE cases,
4direct cases,23explicit rejections and2parameter errors, including all256words.
Prior reverse/forward-conversion, last-error, page-query and CPINFO regressions
and five core guards pass. Partial ARM64 compilation passes; this is not a signed
phone game build. gta-character-type-startup-v1 is the sole original-entry
continuation, retaining original bytes, guards and18b/1485s/1500s/100k limits.

This continues actual startup compatibility. It does not complete GTA initialization,
graphics, gameplay, full asset integrity/bake, private prepared upload, iPhone
delivery,120FPS/max settings/~10%phone power or the five-hour heat target. The
PDF first-scene Mac smoke test remains mandatory before uploading the prepared
package. The iPhone is not needed yet.

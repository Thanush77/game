# Locale-information investigation after date formatting

Current result,7November: this investigation's bounded query/SDK implementation
now qualifies. The original replay passes GetLocaleInfoEx and reaches
GetTimeFormatEx0x141816d38:14,500,575,574native-budget/0interpreted,58attempts/
57handled. Neither body/actual selector ran. See [the implementation and actual
transition](JSNOW-LOCALE-INFO.md) and [next time-format plan](JSNOW-TIME-FORMAT-PLAN.md).
The initial investigation below is retained as history,not the current boundary.

7 November2026. The completed gta-date-startup-v1 receipt now confirms
GetProcAddress(GetLocaleInfoEx) at0x141816d1a as the next actual boundary, after
GetDateFormatEx resolves0x760013a0. Counts:14,500,575,569native-budget/0interpreted,
57API attempts/56handled,16,075post-rewrite; same original/guards/limits. Neither
body ran. No locale-information export, result or game frame is added by this
investigation. Actual requested selectors remain unobserved.

In simple language, the game may ask for a setting such as a language name or
number-writing rule. Some answers are text; others are small numbers or raw
binary records. Treating all of them like text gives incorrect sizes and data.

## Contract and evidence

[GetLocaleInfoEx](https://learn.microsoft.com/en-us/windows/win32/api/winnls/nf-winnls-getlocaleinfoex)
has four Windows arguments: locale name, selector/flags, output pointer and
signed UTF-16 capacity. Zero capacity queries size and ignores the output
pointer. Ordinary text includes a terminal NUL. Numeric information normally
has decimal text form, with language-ID exceptions using hexadecimal. A
RETURN_NUMBER request writes a DWORD and reports two WCHAR units. FONTSIGNATURE
instead returns a LOCALESIGNATURE binary record; sizes still use WCHAR units.
Preferences and default-locale selection must be deliberate. A raw data field
alone is not proof of the correct API answer.

The [constant definitions](https://learn.microsoft.com/en-us/windows/win32/intl/locale-information-constants)
separate selectors from combinable flags. Bind admitted values to actual SDK
assertions. Verify numeric/string applicability and special genitive flags
before implementing a selector. Do not guess constants from names or copy a
consumer that merely ignores unrecognized high bits.

Retained Wine sources provide a bounded compatibility reference in
`get_locale_info`, `locale_return_data`, `locale_return_number`, GetLocaleInfoEx
and `test_GetLocaleInfoEx`. Published reference cases distinguish neutral en
from en-US, preserve LastError for successful size queries, and reject short
buffers/unknown names. Some older Windows alternatives are explicitly marked;
do not report them as an executed current Windows oracle.

## Actual existing fields

`Scripts/inspect_jsnow_locale_info_data.py` reads only the pinned existing
794,914-byte pack. `locale-info-data-inventory-v2.json` under the7November
report set records987rows,16raw numeric fields and20text fields perrow, plus
32-byte font signatures. It pins the pack, producer, consumer, header, tests
and license sources. This is not an API implementation or installation profile.

Raw neutral language and default-language fields differ in175rows. The consumer
selects a default-language value for some neutral queries. Do not return the
raw name-index LCID or language member indiscriminately; alias marker bits are
not application language IDs. Named/invariant/default and actual requested
selector need a qualified selection policy. Keep the actual locale identity
introduced by the date component rather than inferring it from a shared sort ID.

Font signatures have a length prefix and32binary bytes without a required text
terminator. The first inspector attempt incorrectly required a terminal NUL for
that binary field and rejected it. The old source is retained in
locale-info-inspector-before-v1.py; the corrected inventory separates binary
extents from UTF-16 strings. Do not decode the blob as text or add a NUL to it.
No runtime was changed by this correction.

The local reference marks localized display names with a localization FIXME
and returns English data. English/native fields exist in the pack; actual
UI-localized output needs a separately established UI-language/resource model.
Do not copy that FIXME as successful localization. Date-environment configuration
currently declares no date overrides; it does not silently establish currency,
number or UI preferences for every future NLS selector.

## Ranked next implementation requirements

| Rank | Required behavior | Current gap | Smallest correct work | Independent check |
|---|---|---|---|---|
| 1 | Correct typed payload and size | No query engine; text/DWORD/blob differ | Immutable typed result with exact WCHAR size, bounded materialization and no output writes on error | SDK string/number/font-structure layout and flag assertions; size-zero ignored pointer, exact/short buffers and non-text payload bytes |
| 2 | Select the right admitted data for a real selector | Raw fields are inventoried; derived/neutral/alias selection is not qualified | Pin a deliberate supported selector table, validate field types and producer/consumer transformations | Primary en/en-US name/parent/reference cases, numeric formatting, known code pages and neutral/default distinctions |
| 3 | Actual locale/default identity | Date rows and sort IDs exist; API defaults and every selector relationship remain to qualify | Reuse explicit owner locale identity, retain named/invariant/system/user distinctions and reject missing policy | US/UK differences, aliases, unknown names, configuration atomicity and unchanged comparison/date behavior |
| 4 | Real preferences and localization | No general NLS override/UI-resource model | Baseline NOUSEROVERRIDE support first; explicit immutable owner profile for ordinary queries; stop valid unsupported localized/override behavior | Baseline versus configured profile, missing-policy stops and no guessed host/UI values |
| 5 | Correct Windows execution and memory handling | No adapter or callable export | Four-register SDK fixture, signed lower-DWORD capacity and validated selector width; copy private complete payload before checked commit | Imported/resolved calls, bad/read-only/cross-page output, number/blob counts, LastError, untouched ignored output and actual ARM64 compilation |

The lookup is now confirmed. Implement and independently qualify the highest-
priority understood subset before the next original replay. A valid unimplemented selector remains an explicit
unsupported stop, not a zero/English/empty-string success. Unsupported selectors
and invalid inputs are different cases. Register no speculative later export.
Rerun the unchanged original from entry, retain budgets/guards and compare actual
traces after independent qualification. Passing the lookup is not a body call,
completed initialization or interactive gameplay. No USB is needed for this plan.

# Date-formatting investigation after weighted comparison

Follow-up: [JSNOW-DATE-FORMAT.md](JSNOW-DATE-FORMAT.md) records the qualified
component and actual SDK adapter; the fresh original replay now passes the
date lookup and reaches the confirmed [locale-info requirement](JSNOW-LOCALE-INFO-PLAN.md). The plan
below is retained as preceding investigation. Its weekday-array labels are
incorrect in the historical inventory: the actual pack is Sunday-first; the
new generator normalizes it explicitly. Single-y remains a documented stop.

7 November 2026. The completed gta-comparison-startup-v1 receipt now confirms
GetProcAddress(GetDateFormatEx) at 0x141816cfc as the actual next boundary,
after CompareStringEx resolves to 0x76001390. Counts: 14,500,575,564 native-budget
instructions, 0 interpreted, 56 API attempts/55 handled, 16,070 post-rewrite.
Same limits/original bytes/guards. Neither comparison nor date-format body ran.
No formatter, date export or game result was added by this investigation.

In simple language: putting words in order and writing a calendar date need
different information. US English and UK English can sort the same way but
write the same date differently. We must keep both pieces of information.

## Expected contract

[GetDateFormatEx](https://learn.microsoft.com/en-us/windows/win32/api/datetimeapi/nf-datetimeapi-getdateformatex)
takes seven Windows arguments. It accepts a supplied SYSTEMTIME or current
local date, optional format picture, named/default locale and option flags.
The seventh argument is reserved and must be NULL. A zero output capacity
queries the required UTF-16 size including NUL. Successful writes report that
size; errors return zero and LastError. Date fields need validation, the weekday
needs recalculation and time-of-day fields are ignored. Locale-specific month
names may need grammatical forms. A size query is not permission to dereference
an ignored output buffer.

[SYSTEMTIME](https://learn.microsoft.com/en-us/windows/win32/api/minwinbase/ns-minwinbase-systemtime)
has eight 16-bit fields, 16 bytes total. The documented year range starts at
1601 and ends at 30827. Copy through guest permissions before reading fields.
Use checked leap-year/day arithmetic rather than a host date normalizer that
silently changes an invalid date into a different valid date.

[Format pictures](https://learn.microsoft.com/en-us/windows/win32/intl/day--month--year--and-era-format-pictures)
define weekday/month names, numeric fields, quoted literals and eras. Its
description of a single y differs from the GetDateFormatEx remarks; Wine's
retained formatter chooses a two-digit year for both y and yy. Resolve that
edge case from stronger behavior evidence or retain an explicit supported-subset
boundary. Do not turn a documentation conflict into an assumed Windows result.

## Read-only existing data inventory

`Scripts/inspect_jsnow_datetime_data.py` reads the exact existing locale.nls,
SHA-256 `868e5d3a3f115c2649706f566f9741aa3e2c6927c10b3f07d5e4c76b0e403115`.
It verifies the retained producer/header layouts, referenced extents, UTF-16
terminators, name/row mappings and expected day/month array cardinalities.
`Reports/local/jsnow-m6-20261107/datetime-data-inventory-v1.json` retains all
extracted records and source hashes:

| Observed pack property | Value |
|---|---:|
| Existing pack bytes | 794,914 |
| Locale rows / name index entries | 987 / 1,127 |
| Calendar records | 23 |
| Rows whose first calendar is Gregorian, ID 1 | 969 |
| Rows whose first calendar is Persian, ID 22 | 16 |
| Rows whose first calendar is Thai, ID 7 | 2 |
| Rows with separate genitive month names | 121 |
| Longest inventoried date picture | 36 UTF-16 units |

These are pack properties, not Windows-installation defaults or formatter
qualification. Alias names can share rows, so name counts differ from row
counts. Example actual defaults in the pack are M/d/yyyy for en-US and
dd/MM/yyyy for en-GB. Russian October has distinct standalone and genitive
forms. Reading layouts and localized patterns must also be retained.

The existing Wine get_date_format reference explicitly logs alternate-calendar
support as unimplemented and proceeds. It uses a fixed output[256] with write
paths whose bounds cannot simply be assumed safe for a guest-controlled format.
Do not copy either behavior into the JSNOW adapter. Calendar identifiers describe
distinct systems, not merely different month names; see Microsoft's
[calendar reference](https://learn.microsoft.com/en-us/windows/win32/intl/calendar-identifiers).

## Ranked implementation dependencies

| Rank | What the game would need | Current gap | Smallest correct next step | Independent check |
|---|---|---|---|---|
| 1 | The actual selected locale's date data | Comparison configuration stores user/system sort IDs; several locales share one sort ID | Preserve a real admitted locale identity alongside sorting selection; never infer date data by reversing a sort ID | en-US/en-GB equal sorting selection with distinct date formats; alias/default configuration atomicity and late-change rejection |
| 2 | Valid date, correct weekday and explicit calendar behavior | No native date-format/calendar service | Bounded Gregorian civil-date core first; explicitly stop valid unimplemented calendars instead of claiming Gregorian output is equivalent | Primary 1601/2002 vectors, leap centuries, invalid days/months/year limits, supplied wrong weekday and ignored invalid time fields; independent arithmetic oracle |
| 3 | Accurate picture expansion and required size | No native formatter | Bounded two-pass UTF-16 formatting with checked literal quoting, names/genitives and exact NUL accounting; retain explicit stops for unresolved picture/layout behavior | Reference English vectors, Russian grammatical forms, exact/short/zero buffers, long pictures, empty/quoted/escaped pictures and output guards |
| 4 | Windows caller arguments and failure semantics | Seven-slot reader now exists but no date adapter | Actual SDK seven-argument fixture, checked SYSTEMTIME/format/output copies, reserved/flag validation and LastError handling | Imported/resolved calls, 64-bit seventh argument, negative lower-DWORD capacity, unreadable/cross-page/read-only memory, no writes on explicit rejection |
| 5 | User preferences and current local date | Sorting defaults alone do not define calendar preferences, date overrides or timezone | Owner-selected immutable virtual locale/preferences plus an explicit shared clock/timezone policy; no undocumented host fallback | Configured defaults/overrides, NOUSEROVERRIDE behavior, captured-clock case around a local midnight, missing configuration stops |

Named admitted data and a qualified Gregorian subset can be implemented before
every calendar. Such a subset must stay explicit: valid unsupported behavior
is an unsupported stop, not ERROR_INVALID_PARAMETER, a dummy successful date or
a guessed current time. Register a callable export only after its actual
supported behavior independently qualifies. No speculative later NLS exports.

After implementation and independent qualification, rerun the original from entry in a fresh
directory using unchanged instruction/deadline limits. Compare every available
prefix state, real API return, final registers/defined flags and return stack.
Passing a lookup still differs from GTA invoking the formatter or completing
startup. No iPhone, live Telegram, game patch, checkpoint, paid host or cleanup
is required for this investigation.

# Native Windows date formatting

7 November 2026. JSNOW now has bounded Gregorian formatting and an actual
seven-argument GetDateFormatEx adapter. The completed fresh original GTA replay
passes its date-function lookup and reaches GetLocaleInfoEx. No date body, game
frame or iPhone performance result has been observed in GTA.

In simple language, the game can ask Windows to turn a date into text. We now
provide the supported behavior with real calendar arithmetic and language data.
US and UK English keep their different date formats even though they share
sorting rules. Unknown settings are not replaced with an invented answer.

## Actual implementation

`PreparedDate.inc` is original, portable C with no host locale/time/file access.
`build_jsnow_date_data.py` produces immutable typed metadata from the existing
checksum-pinned Wine pack through the retained bounded inspector. The 987 rows,
1,127 names and 55,036-unit deduplicated UTF-16 pool retain data provenance.
`ThirdParty/licenses/jsnow-date/NOTICE.md` records attribution and scope.

The selected model supports Gregorian dates from 1601 through 30827, leap-year
validation, independently calculated weekdays, ignored supplied weekday/time
members, numeric dates, localized weekday/month names, grammatical month forms,
quoted literals, UTF-16 size queries, exact output sizing and bounded writes.
Year/month and month/day selections use the real SDK flags. Format pictures
are limited to 4,096 UTF-16 units and output to 65,536 including NUL. Core errors
leave output and required-count destinations unchanged. An overlapping native
picture/output range is rejected; guest pointers never reach this parser.

Two passes validate/count before materialization. The guest adapter separately
copies its picture, takes one supplied/provider date snapshot, builds the
complete private result, checks the actual output range and commits only the
required bytes. It does not read or write unused output capacity. A zero-capacity
query ignores the output pointer. Allocation failures return error 8; short
capacity returns 122, invalid parameters 87 and invalid flags 1004. Success
preserves LastError. Stack arguments five through seven retain all pointer bits;
the Windows INT capacity uses its signed lower DWORD.

`configure_locales` now keeps both admitted sort IDs and actual locale rows,
with atomic pair validation. All 1,127 name associations are checked against
the existing comparison model. `configure_date_environment` explicitly selects
an immutable virtual profile without user date overrides and an optional
trusted local-date provider. Configuration is rejected after process admission.
The provider is a synchronous native owner interface, not guest code. A NULL
provider permits supplied dates only. Explicit named NOUSEROVERRIDE requests
can use baseline data without that environment; other missing preference,
default-locale or current-date configuration stops unsupported. The Mac's date,
timezone and preferences are not silently substituted. This interface is not
yet wired to the production app's locale/clock owner.

Valid but unqualified behavior stops explicitly: non-Gregorian and alternate
calendars, layout-mark options, era presentation and unquoted single-y. The two
primary single-y descriptions conflict; the implementation does not guess.
The underlying reference's alternate-calendar FIXME is not copied as success.
The actual kernel32 candidate export is ordinal 59, RVA 0x13a0, native entry
0x760013a0; earlier 58 addresses are unchanged. Guards and worker allowlists
are unchanged. No executable, asset, certificate or security path was patched.

API contract references: [GetDateFormatEx](https://learn.microsoft.com/en-us/windows/win32/api/datetimeapi/nf-datetimeapi-getdateformatex),
[SYSTEMTIME](https://learn.microsoft.com/en-us/windows/win32/api/minwinbase/ns-minwinbase-systemtime)
and [format pictures](https://learn.microsoft.com/en-us/windows/win32/intl/day--month--year--and-era-format-pictures).
The expected English/Japanese reference cases also remain in the retained Wine
tests. These references do not establish full Windows or GTA compatibility.

## Qualification and corrections

Receipts are under `Reports/local/jsnow-m6-20261107/`.

| Receipt | Direct evidence | Limit |
|---|---|---|
| date-core-v4/receipt.json | O1/O3 ASan/UBSan/Werror; 2,059 Python-calendar date/weekday cases, 2,042 formatting cases per build; three primary Windows-reference examples; exact/short/zero buffers, long pictures, literals, language forms, rejected modes and unchanged outputs; reproducible generated data | Native selected-model evidence, not a live Windows oracle |
| date-adapter-v2/receipt.json | O1/O3 actual Windows SDK calls: 37 imported/resolved cases and 14 explicit stops per build; actual flag/layout assertions; reserved 64-bit argument, locale identities, configured clock and missing-policy stops, two forced allocation failures, guarded and cross-page output | Component evidence, not GTA invoking the body |
| date-adapter-v2/receipt.json, legacyRegressions | Six freshly compiled current-core/backend comparison, locale and six-argument semaphore runs; prior 58 exports checked with an independent LLVM reader | Affected regressions, not every repository test |
| date-adapter-v2/libJsnowDate-arm64.a | Actual core/backend/prepared SDK fixture compile into ARM64 archive | Compilation only; no signed app, install or phone run |

The first native runs exposed a real inventory-label error: pack weekday arrays
are Sunday-first, although the historical inspector called them Monday-first.
The producer and consumer confirm the order. The generator now explicitly
rotates them to the formatter's Monday-first model. v1/v2 failed receipts are
retained. v3 passed that correction's native checks but used incorrect numeric
date flags. The first SDK adapter build caught those wrong values and missing
Windows-10 declarations; its alignment spelling was also corrected. Shared
constants now have assertions against the actual SDK definitions, and v4/v2
qualify the corrected native/adapter versions. Do not reuse v3 as current flag
qualification. No live Windows process was executed.

## Original replay and next evidence

`gta-date-startup-v1/receipt.json` completed from the unchanged original entry.
Admission verifies the qualified component, actual comparison predecessor and
exact backend/header/locale-identity delta. The same 18-billion instruction
ceiling, 1,500-second deadline, 1,485-second native wall bound and 100,000-instruction
follow-up remain. No checkpoint, skipped instructions or raised ceiling.
All110 frozen source files matched at completion.

| Observed original result | Comparison predecessor | Current date build |
|---|---:|---:|
| Native-budget instruction count | 14,500,575,564 | 14,500,575,569 |
| Interpreted instructions | 0 | 0 |
| API attempts / handled | 56 / 55 | 57 / 56 |
| Instructions after rewrite entry counter 14,500,559,494 | 16,070 | 16,075 |
| Final GetProcAddress request | GetDateFormatEx | GetLocaleInfoEx |
| Final original address | 0x141816cfc | 0x141816d1a |

Actual call56 returns0x760013a0 for GetDateFormatEx. Call57 requests
GetLocaleInfoEx, name0x141ba9bb8, and stops explicitly. Neither the date nor
locale-information body ran in GTA. The five-unit delta includes the next
unsupported call attempt. One requested lookup genuinely passes; complete
initialization is not established. The767.655569910-second diagnostic cost is
not a game FPS or independent processor-throughput result.

Both recorded calls invoke GetProcAddress with module0x76000000 in RCX.
Call56 has name pointer0x141ba9ba8 in RDX; call57 has0x141ba9bb8. R8/R9 are
zero in both. The actual name bytes and successful entry are retained in the
receipt. The final unsupported lookup preserves the captured cookie-encoded
RAX while reporting its explicit stop. These are lookup arguments; the seven
date arguments and locale-information selector are still unobserved in GTA.

Fresh20function cases/377original calls and five memory/code-guard checks pass.
The full64-million prefix and first-write records match their references;
all34pre-final deep snapshots match the comparison predecessor exactly. The
prepared image still has2,920operation records/47static unsupported records;
those static records are not47executed stops.

`date-original-transition-v1.json` checks captured clock/ID/stack-derived cookie
arithmetic, both pointer encodings,23lookup-encoding transitions, every other
field in the first55API records, final registers/defined XOR flags and actual
pushed return0x141816d20. Undefined auxiliary carry is not assumed. This is
bounded trace-conditioned consistency, not an independent Windows oracle.
`date-analysis-negative-v1/receipt.json` rejects corrupted clock, flag and
return-stack copies after accepting the actual unmodified transition. Previous
analyzer source is preserved under date-before-v1; original receipts are intact.

## Next actual requirement

[JSNOW-LOCALE-INFO-PLAN.md](JSNOW-LOCALE-INFO-PLAN.md) ranks the now-confirmed
GetLocaleInfoEx requirement. Raw read-only inventory records987locale rows with
16numeric fields,20text fields and32-byte binary font signatures perrow.
175neutral rows have different raw/default language IDs. Selection semantics,
string/DWORD/blob sizing, preference policy and actual SDK behavior need
independent qualification. UI-localized names require a real UI/resource model;
do not copy a localization FIXME returning English as universal success.
No locale-information export or fabricated result was added. Actual requested
selectors remain unobserved.

The original input remains the historical extracted46,263,280-byte GTA5.exe,
SHA-256 `e5db0e8a1f8f6d743c09fcf95973197b9b49645dfd95b4ed15d8c7a7ba9de3f7`.
This is not a full PC installation or a live Telegram launch. Current upload
content identity, native TDLib/session/Play binding, writable durable saves,
production locale/date-owner wiring and signed new-code delivery remain open.
No phone/live Telegram/paid resources or game/account/upload/save/cache cleanup.
All build/execution/device lanes are free, sources thawed; USB is not needed
for the next Mac-side requirement. Aggregate date-startup-evidence-v1.json
seals current sources, qualification, actual result and analysis receipts.

Startup execution, complete initialization, graphics, interactive gameplay,
extended gameplay, iPhone deployment and performance/battery/thermal qualification
remain separate. No game frame,120FPS,maxsettings or sustained cooling claim.

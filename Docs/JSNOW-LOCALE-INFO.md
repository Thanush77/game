# Native Windows locale-information queries

7 November 2026. This work implements a bounded GetLocaleInfoEx query and checked
four-register Windows adapter. It follows the actual original GTA lookup stop
recorded in gta-date-startup-v1. Component qualification and the new original
replay are tracked below; neither component code nor a function lookup is a GTA
frame, completed initialization, phone run or performance measurement.

In simple language, the game asks for a setting, such as a language name. Some
answers are words, some are numbers, and one is a small binary record describing
fonts. The implementation supplies the right kind and size of answer and checks
that the game has given it writable space. It stops when it does not know the
answer, instead of pretending that an empty or English answer is correct.

## Implementation and deliberate limits

PreparedLocaleInfo.inc is original portable C without host locale/preferences,
network, clocks or filesystem access. Its immutable data generator reads the
existing pinned Wine pack through the preserved inspector. Attribution is in
ThirdParty/licenses/jsnow-locale-info/NOTICE.md. The generated records have 987
actual locale rows,19 text fields,16 numeric fields and32-byte font signatures.
The37 admitted selectors are19 text queries,17 numeric queries (two selectors
share country data) and FONTSIGNATURE. A single selector table is checked against
actual Windows SDK constants. The largest admitted text has58 UTF-16 units
including NUL; native materialization is bounded to512 units.

The generator implements explicit consumer transformations: neutral ILANGUAGE
selects the default language, INEUTRAL inverts the raw non-neutral member, and
first weekday converts Sunday-first data to Monday-zero API values. Unicode-only
code pages return CP_ACP/OEMCP/MACCP sentinels0/1/2 instead of incorrectly exposing
raw65001. Language numbers normally use four-digit hexadecimal strings; EBCDIC
text uses the retained consumer's minimum three digits, other numbers decimal.
RETURN_NUMBER instead produces four little-endian bytes, counted as two WCHARs.
Font signatures are exactly32 binary bytes/16 WCHARs; they have no text NUL.
Text answers include their terminal NUL. No Mac locale or process code-page
configuration is substituted.

Native errors leave output and required-count destinations unchanged. The guest
adapter materializes a complete private payload, validates only the required
output bytes, and commits them together through the existing checked memory
model. It never hands a guest pointer to the native query engine. A zero-capacity
query ignores the supplied output pointer, successful calls preserve LastError,
short buffers return122, invalid parameters87 and invalid flags1004. Capacity is
the signed lower DWORD of the fourth register. Pointer arguments retain64 bits.
Earlier59 builtin export addresses remain unchanged; the candidate's60th export
GetLocaleInfoEx has RVA0x13b0/native entry0x760013b0. Memory/stale-code checks and
worker allowlists are unchanged; no original executable or asset is patched.

User/system defaults require the existing trusted locale configuration. Named
canonical locales, invariant empty name and case/underscore normalization use
actual row identities rather than shared sort IDs. Other aliases/custom-sort
names stop explicitly because the current date-row mapping alone cannot preserve
their distinct SNAME/SSORTLOCALE semantics. Ordinary number/currency preference
queries without NOUSEROVERRIDE stop; the existing date-only profile does not
establish general user preferences. UI-localized names, unimplemented selectors,
genitive/calendar queries and sort-name selection remain explicit unsupported
stops. No registry override or UI-resource model is invented. There is no new
successful English fallback or zero-value stub for those requests.

The primary contracts are Microsoft's
[GetLocaleInfoEx](https://learn.microsoft.com/en-us/windows/win32/api/winnls/nf-winnls-getlocaleinfoex),
[locale selectors](https://learn.microsoft.com/en-us/windows/win32/intl/locale-information-constants),
[RETURN flags](https://learn.microsoft.com/en-us/windows/win32/intl/locale-return-constants)
and [default code-page selectors](https://learn.microsoft.com/en-us/windows/win32/intl/locale-idefault-constants).
Retained Wine producer/consumer/tests provide additional version-bounded
compatibility references. They are not a live Windows oracle.

## Qualification

Receipts reside in Reports/local/jsnow-m6-20261107. locale-info-v2/receipt.json
qualifies O1/O3 ASan/UBSan/Werror:36,536 independent raw-field expected payload
cases,68 SDK imported/resolved calls and12 explicit unsupported/access stops per
build. Actual SDK assertions bind all37 selectors, the flag bits, DWORD/WCHAR
and LOCALESIGNATURE sizes. Core queries, exact/short output, unchanged sentinel
bytes, neutral/default distinctions, Unicode-only code pages, lower-DWORD signed
capacity, ignored size-query pointer, read-only and cross-page text/DWORD/blob
writes are covered. Eight freshly rebuilt current-core/backend date/comparison/
locale/semaphore regression runs pass. Prior59 export entries remain stable.
Actual ARM64 core/backend/prepared Windows fixture compilation produces
libJsnowLocaleInfo-arm64.a; this is compilation evidence, not a signed phone app.
All88 frozen qualification sources match. No live Windows oracle ran.
The initial locale-info-v1 run caught a fixture mistake: a DWORD zero expected
buffer had only one WCHAR. ASan rejected that out-of-bounds test read. The fixture
now supplies the actual two-word buffer. Failed receipt/logs/sources are retained.
This was a test expectation error; the query payload had the correct two words.

## Original replay

gta-locale-info-startup-v1 completed from the unchanged original entry. All120
frozen sources match. Exact added backend delta is checked against the actual
date predecessor and retained locale-info-before-v1 snapshot. The18b instruction
ceiling,1500s process deadline,1485s native wall and100k follow-up cap are unchanged.
No original patch,checkpoint,skip or limit increase. Diagnostic elapsed time is
779.758488688seconds; this is not a throughput or FPS qualification.

| Actual original result | Date predecessor | Locale-info build |
|---|---:|---:|
| Native-budget units | 14,500,575,569 | 14,500,575,574 |
| Interpreted instructions | 0 | 0 |
| API attempts / handled | 57 / 56 | 58 / 57 |
| Units after rewrite-entry counter14,500,559,494 | 16,075 | 16,080 |
| Final GetProcAddress request | GetLocaleInfoEx | GetTimeFormatEx |
| Final original address | 0x141816d1a | 0x141816d38 |

Actual call57 receives module0x76000000 and name pointer0x141ba9bb8, with R8/R9
zero. It resolves GetLocaleInfoEx to0x760013b0 and preserves LastError0. Call58
has the same module,R8/R9 and name pointer0x141ba9bc8 for GetTimeFormatEx; it
stops explicitly with status9,not a fabricated failure or function result.
These are GetProcAddress arguments. No locale-info LCType or actual time-format
arguments/body invocation has been observed. At the final call site,the game
has encoded the last returned function with its startup cookie; preserving that
RAX on an unsupported stop is expected,not evidence that the query returned a
nonsensical numeric answer. The real pushed return address is0x141816d3e.

The five-unit delta is four intervening original instructions plus the next
unsupported call attempt. The admitted straight-line lookup instructions and
captured arguments show one genuine resolver boundary passed. They do not show
that the game world has initialized. No new unsupported instruction was executed;
the preparation still contains2,920 operations and47 static unsupported records.
Those47 are not47 executed errors. The explicit missing function remains the
resolver's GetTimeFormatEx request.

Fresh20 native function cases/377 original function calls and five memory/code
permission guards pass. The full64m prefix and first-write records match the
reference. All34 pre-final deep snapshots match the date predecessor exactly.
locale-info-original-transition-v1.json independently recalculates the captured
FILETIME/QPC/IDs/stack-derived cookie,two pointer encodings,24 lookup encodings,
all other fields of the first56 API records,and final defined XOR flags/registers
and stack return. Undefined AF is excluded. locale-info-analysis-negative-v1
accepts the actual evidence and rejects three corrupted clock/flags/return-stack
copies. This is trace-conditioned consistency and regression evidence; no full
Windows execution oracle is available. Changing IP/counters alone is not used
as proof of correctness. locale-info-raw-oracle-audit-v1.json also rechecks the
historical expected field data against a fresh pinned inspector: all987 records
and provenance match,as do all88 qualified sources.

## Ranked remaining work

1. Actual reached GetTimeFormatEx lookup: implement a real bounded time formatter,
   explicit virtual time preferences/current-time provider,and checked six-argument
   SDK adapter. Independently verify ranges,12/24-hour formats,AM/PM,quotes,
   suppression punctuation,zero/short/exact output and protected guest buffers.
   See [the next plan](JSNOW-TIME-FORMAT-PLAN.md). No time export has been added.
2. Actual query arguments: when a body is reached,compare its requested locale,
   selector and flags with the qualified subset. UI localization,user overrides
   and alias-specific identity must be implemented from evidence or stop explicitly.
   Static later GetUserDefaultLocaleName/IsValidLocaleName/LCMapStringEx/package
   lookups are leads only,not observed body calls or permission to add stubs.
3. Continue reached modules/instructions/graphics with independent behavior
   checks. Production NLS/clock binding,live Telegram range/Play integration,
   durable saves and signed code delivery remain separate unresolved work.

The component's default-name checks qualify canonical owner profiles; generic
alias-preserving default profiles are not established. No game frame,full game
initialization,interactive/extended GTA gameplay,signed phone deployment,
max-settings/120FPS,battery or sustained-heat qualification follows from these
receipts. Permanent games/saves remain targeted at Telegram; only necessary
execution data belongs locally. No phone/Telegram/game/account/save cleanup was
performed. All lanes are released and sources thawed; USB is not needed for the
next Mac-side compatibility requirement. locale-info-startup-evidence-v1.json
seals this result; earlier date evidence remains unchanged history.

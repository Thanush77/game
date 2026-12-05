# Native Windows weighted string comparison

7 November 2026. This implements the real service behind the confirmed original
GTA startup lookup for CompareStringEx. The completed fresh original replay
passes that lookup and reaches GetDateFormatEx. No GTA comparison body, game
frame or iPhone performance result is established by these checks.

In simple language, this function puts words in the order expected by a
particular language. Turkish and English, for example, treat the letter I
differently. Returning an arbitrary answer would let the game continue with
incorrect information. JSNOW now uses actual language-specific sorting rules.

## Implementation and boundaries

`jsnow/Windows/PreparedCollation.inc` adapts Wine's weighted comparison routines
with retained LGPL2.1-or-later notices and corresponding source. The bounded
native engine uses immutable, generated typed arrays from the existing pinned
Wine NLS data. It handles primary/secondary/case weights, expansions,
contractions, word/string sorting, numeric digits, locale exceptions,
kana/width, reversed diacritics and Jamo/Hangul for the admitted data model.
It does not consult the Mac's locale, filesystem or registry.

`Scripts/build_jsnow_collation_data.py` pins the input hashes and the exact
producer-linked Microsoft sorting reference. It resolves 1,127 locale names
to 75 sort GUIDs, retaining aliases and parent/alternate relationships. It
checks referenced weight pages and expansion chains; admitted expansions have
at most three leaves. Five Azeri mappings deliberately change from a shared
compression GUID to the producer's later exception GUID. These ordered
overrides are recorded rather than rejected or silently discarded. This
generator consumes specific pinned inputs, not arbitrary untrusted NLS packs.

The model is version 0x60305. It is a selected compatibility model, not proof
of equivalence to every Windows release. The separately downloaded Microsoft
reference is research input, not embedded verbatim into the app. Licensing and
modifications are recorded in `ThirdParty/licenses/jsnow-collation/NOTICE.md`.

`PreparedCompareString.inc` provides the actual Windows guest adapter:

- Read all nine arguments through checked registers and stack slots. Arguments
  five through nine use RSP+40, +48, +56, +64 and +72 with overflow and page checks.
- Copy UTF-16 inputs through the guest memory model; never pass a guest pointer
  directly to the host comparator. A negative Windows INT requests a terminated
  string; nonnegative lengths include embedded NULs.
- Limit each input to 65,536 UTF-16 units. Over-limit and unterminated inputs
  stop explicitly. Allocation failure returns the real out-of-memory error;
  partial sorting results are not reported as success.
- Resolve named/invariant locales from the pinned model. User/system defaults
  require an atomic trusted-owner configuration before the first guest call.
  Missing configuration remains an explicit unsupported stop, not a guessed
  Mac default. Unknown names return ERROR_INVALID_PARAMETER.
- Validate the public flag mask 0x0803103f, reserved pointer and lParam.
  Unsupported flags return ERROR_INVALID_FLAGS. Non-NULL NLSVERSIONINFO remains
  explicitly unsupported; it is not ignored.
- Return CSTR_LESS_THAN, CSTR_EQUAL or CSTR_GREATER_THAN only after successful
  comparison, preserving LastError on success. Invalid pointers retain explicit
  access failure; input buffers are not modified.

The actual kernel32 table appends CompareStringEx as ordinal 58, RVA 0x1390,
native-dispatch address 0x76001390. Earlier 57 exports keep their addresses.
Memory permissions, changed-code rejection and worker allowlists remain in force.
No game executable, asset or protection check is patched.

## Independent component evidence

Receipts are under `Reports/local/jsnow-m6-20261107/`.

| Receipt | Direct evidence | Limit |
|---|---|---|
| collation-v3/receipt.json | O1 and O3 ASan/UBSan/Werror; 36 primary Turkish vectors, extra ordering/input cases, 1,000 fixed-seed mixed-script properties and all 12 exercised allocation-failure points per build; byte-identical data regeneration; ARM64 compilation | Native selected-model checks, not a live Windows oracle |
| comparison-v1/receipt.json | O1 and O3 actual nine-argument SDK fixture; 86 imported/resolved cases per build; eight explicit rejection cases; slots 5–9 and invalid/overflow/cross-page reads; atomic defaults; LastError/input preservation | Guest API qualification, not GTA calling the body |
| comparison-v1/receipt.json, legacyRegressions | Four fresh current-core/backend locale and six-argument semaphore regression runs, O1/O3; actual earlier export tables checked | Targeted affected behavior, not every repository test |
| comparison-v1/libJsnowComparison-arm64.a | Actual core, backend and prepared fixture compile into an ARM64 archive | Compilation only; no signing, install or phone run |

Reference expected values come from the retained Wine locale tests; old Windows
alternative results are not substituted into the selected vectors. The 1,000
mixed-script property cases check consistency and cannot replace a Windows
oracle. No independent Windows process was executed for this qualification.

Initial collation-v1 failed a signedness warning, retained in its output. The
loop index was corrected. v2 passed the earlier separate-source layout; v3
qualifies the current included implementation. The generator's first overly
strict interpretation of Azeri override rows was corrected before generating
the admitted data. Failed evidence remains preserved.

## Original startup replay

`gta-comparison-startup-v1/receipt.json` completed from the unchanged original
entry. The same 18-billion instruction ceiling, 1,500-second process deadline,
1,485-second native wall bound and 100,000-instruction target follow-up remain.
No checkpoint, skipped guest instructions, original patch or increased ceiling.
Exact comparison/predecessor source admission and all 95 frozen files passed.

| Observed original result | Locale predecessor | Current comparison build |
|---|---:|---:|
| Native-budget instruction count | 14,500,575,559 | 14,500,575,564 |
| Interpreted instructions | 0 | 0 |
| API attempts / handled | 55 / 54 | 56 / 55 |
| Instructions after rewrite entry counter 14,500,559,494 | 16,065 | 16,070 |
| Final GetProcAddress request | CompareStringEx | GetDateFormatEx |
| Final original address | 0x141816cde | 0x141816cfc |

Actual call 55 resolves CompareStringEx to the implemented entry 0x76001390;
call 56 requests GetDateFormatEx, name at 0x141ba9ba8, and stops explicitly.
Neither comparison nor date-format body was invoked by GTA. The five-unit
increase includes the new unsupported-call attempt; it is one genuine passed
lookup, not completed initialization. The 879.974211138-second diagnostic run
is not gameplay FPS or an independent CPU throughput benchmark.

Fresh 20 function cases/377 original calls and five memory/code-guard checks
pass. The complete 64-million prefix and first-write records match their
references. All 34 pre-final deep samples match the locale predecessor exactly.
There are still 2,920 admitted operation records and 47 static unsupported
records; static records do not mean 47 dynamically executed stops.

`comparison-original-transition-v1.json` verifies captured clock/ID/stack-derived
cookie arithmetic, both pointer encodings, 22 lookup-encoding transitions,
every other field in the first 54 API records, final registers/defined XOR
flags and actual pushed return 0x141816d02. Undefined auxiliary carry is not
assumed. This is bounded trace-conditioned consistency, not a Windows oracle.
`comparison-analysis-negative-v1/receipt.json` rejects independently corrupted
clock, flag and return-stack copies. The new reusable checker first accepts
unmodified evidence; its own locale regression also passes. Older analyzer
source and prior receipts remain preserved.

The input remains the historical extracted original GTA5.exe, 46,263,280 bytes,
SHA-256 `e5db0e8a1f8f6d743c09fcf95973197b9b49645dfd95b4ed15d8c7a7ba9de3f7`.
This is not a full PC game installation or a live Telegram/HALLOW launch.
Current upload byte identity still requires the authenticated provider path.

## Next actual requirement and milestone status

[JSNOW-DATE-FORMAT-PLAN.md](JSNOW-DATE-FORMAT-PLAN.md) ranks the now-confirmed
GetDateFormatEx requirement. Existing read-only data inspection finds 987 locale
rows/1,127 names, 23 calendar records, 121 rows with genitive month names, and
18 rows with a non-Gregorian first calendar. No date formatter/export was added.
The smallest correct next work is preserving actual locale identity separately
from sort GUIDs, explicit calendar/preferences/clock policy, bounded formatting
and seven-argument SDK qualification. The primary single-y picture descriptions
conflict; resolve or retain that as an explicit unsupported subset. Do not copy
Wine's alternate-calendar FIXME or unchecked fixed-output writes as success.
Actual GTA date-body arguments remain unobserved.

Startup execution, complete initialization, graphics, interactive gameplay,
extended gameplay, iPhone deployment and performance/battery/thermal qualification
remain separate milestones. No completed game initialization or game frame,
120 FPS, max-settings or long-session cooling result is claimed here.
Live native TDLib/session/Play binding, durable writable saves and signed
new-code delivery remain open. The build/execution/device lanes are free and
sources thawed; no iPhone/live Telegram/paid/data cleanup occurred. USB is not
needed for the next Mac-side requirement. Aggregate evidence is recorded in
`comparison-startup-evidence-v1.json` in the same local report directory.

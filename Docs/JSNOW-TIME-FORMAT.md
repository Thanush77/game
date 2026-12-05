# Native Windows time formatting

7 November 2026. This implements the GetTimeFormatEx requirement reached by the
original GTA startup in gta-locale-info-startup-v1. The native core and actual
six-argument Windows adapter are separate qualification stages. The fresh GTA
replay and next boundary will be recorded below after component qualification;
no lookup, fixture or ARM64 compilation is a game frame or phone FPS result.

In simple language, the game asks Windows to turn a clock time into words.
The answer must use the correct clock style, language and punctuation. We now
provide that behavior, check the output space, and stop when the required time
settings or clock source have not been configured.

## Implementation

PreparedTime.inc is original portable C. It has no host clock, locale, registry,
network or filesystem calls. PreparedTimeData.inc contains time patterns and
AM/PM markers from the existing pinned Wine/CLDR/Unicode pack; the generator
pins the retained inspector and retains attribution in
ThirdParty/licenses/jsnow-time/NOTICE.md. There are987 rows and a deduplicated
1,751-unit UTF-16 pool. The existing date-row mapping supplies locale identity;
there is no second conflicting locale-name lookup table.

Supported behavior includes h/hh12-hour and H/HH24-hour time, m/mm minutes,
s/ss seconds, t/tt locale markers, repeated-token clamping, quoted text and
doubled apostrophes, unclosed quotation, all four SDK time flags and their
combinations. Force24-hour formatting retains a marker unless suppression was
also requested. Date fields are ignored; all four time members are validated,
even if the output picture hides them. Milliseconds must be0..999 but are not
printed. Invalid hours/minutes/seconds/milliseconds return87. Unknown flags
and NOUSEROVERRIDE with a custom picture return1004. Native picture length is
bounded to4,096 units and output to65,536 including NUL. A valid over-bound
request stays explicitly unsupported rather than overflowing or truncating.

Counting and writing use the same parser. Suppression retains the position of
the last numeric field so it removes the proper punctuation and surrounding
literals. Intermediate text can be longer than the final answer after removal.
The writing pass never stores beyond the final validated length, even during
that temporary prefix. Native errors leave the caller's output/count unchanged;
short buffers return122. Supplied time fields are copied, allowing native time/
output overlap without changing later values. Native picture/output overlap is
rejected; the guest adapter safely copies its input picture first.

The guest adapter handles four register arguments and actual stack slots5/6.
The sixth argument uses its signed lower DWORD; pointers retain64bits. It takes
one supplied/configured time snapshot, copies the bounded picture, constructs
the complete result privately, validates the actual required output bytes and
commits only those bytes. Zero capacity ignores the output pointer, including
an otherwise inaccessible one. Success preserves LastError; either allocation
failure returns8. Read-only, cross-page or invalid pointers stay access stops
without partial output. Unterminated/over-bound pictures remain explicit stops.

configure_time_environment declares an independent immutable virtual time
profile without user overrides, plus an optional synchronous native local-time
source. Date configuration alone does not enable it. Configuration is atomic
and rejected after process admission. NULL source permits supplied times only;
NULL SYSTEMTIME needs a real configured source and captures it once. Missing,
failed or invalid provider snapshots stop explicitly. Named baseline
NOUSEROVERRIDE requests can use supplied times without that profile. No fixed
clock, Mac timezone, or unconfigured host preference is substituted. Production
app ownership of the profile/clock remains unwired.

The candidate's61st builtin export is GetTimeFormatEx, RVA0x13c0/native entry
0x760013c0. Earlier60 addresses are checked independently. Memory permissions,
current-byte/stale-code checks and worker allowlists are unchanged. No original
executable, game asset or certificate was patched.

Primary contract: [GetTimeFormatEx](https://learn.microsoft.com/en-us/windows/win32/api/datetimeapi/nf-datetimeapi-gettimeformatex)
and [time format pictures](https://learn.microsoft.com/en-us/windows/win32/intl/hour--minute--and-second-format-pictures).
Retained Wine producer/consumer/tests give concrete version-bounded reference
cases. They are not a live Windows execution oracle or universal title support.

## Qualification

Reports/local/jsnow-m6-20261107/time-core-v1/receipt.json qualifies the native
formatter at O1/O3 ASan/UBSan/Werror. Per build:174,807 format checks,24 retained
Windows-reference examples,all86,400 seconds with independent Python datetime/
12-hour expected values,and AM/PM markers for all987 locale rows. Exact/short/
query output,guard bytes,ignored bad dates,invalid time ranges,quotes,language
markers,long4,096-unit literal and suppressed prefixes,overlap and unchanged
error outputs are covered. The actual standalone formatter compiles for ARM64.
Generated data reproduces exactly. No live Windows oracle ran.

time-adapter-v1/receipt.json qualifies O1/O3 ASan/UBSan/Werror:63 actual SDK
imported/resolved cases and13 explicit stops perbuild. Static assertions bind
SYSTEMTIME size and all actual SDK flag bits/mask. Six-argument stack handling,
signed lower-DWORD capacity,ignored query output,real locale identity,independent
time policy,clock called once,provider failures,two allocation failures,protected
and cross-page output,overlapping guest fields/picture with output and a long
suppressed prefix at capacity1 are checked. Ten freshly rebuilt current-core
locale-info/date/comparison/locale/semaphore runs pass. An independent LLVM export
reader verifies all earlier60 entries and the real61st entry. Actual ARM64
core/backend/prepared SDK fixture compilation produces libJsnowTime-arm64.a.
All100 frozen qualification sources match; no signed app or phone run occurred.

## Original replay

gta-time-startup-v1 completed from the unchanged original entry. Admission binds
qualified behavior to the exact time-before-v1 backend/header predecessor. All132
frozen sources match. Same18b instruction ceiling,1500s process deadline,1485s
native wall and100k follow-up cap; no checkpoint,skip,patch or cap increase.
Diagnostic elapsed time was740.347471047seconds,not an FPS or performance claim.

| Actual original result | Locale-info predecessor | Time-format build |
|---|---:|---:|
| Native-budget units | 14,500,575,574 | 14,500,575,579 |
| Interpreted instructions | 0 | 0 |
| API attempts / handled | 58 / 57 | 59 / 58 |
| Units after rewrite-entry counter14,500,559,494 | 16,080 | 16,085 |
| Final GetProcAddress request | GetTimeFormatEx | GetUserDefaultLocaleName |
| Final original address | 0x141816d38 | 0x141816d56 |

Call58 requests GetTimeFormatEx at0x141816d38 with module0x76000000,name pointer
0x141ba9bc8,R8/R9zero. It returns the real qualified entry0x760013c0 and preserves
LastError0. Call59 has the same module,R8/R9 and name pointer0x141ba9bd8 for
GetUserDefaultLocaleName; it stops explicitly with status9. No actual time or
getter body was called,so their arguments remain unobserved. The captured final
RAX is the previous resolved entry XOR the actual startup cookie; retaining it
on this unsupported resolver stop is expected,not a fabricated getter result.
The real pushed return address is0x141816d5c.

The five-unit difference covers four intervening original instructions and the
next unsupported call attempt. The observed admitted straight-line lookup code
passes one actual requested address lookup. It does not show a game world.
No new unsupported instruction was executed; the prepared manifest remains
2,920operations/47static unsupported records. Static records are not executed
errors. The missing service is the resolver's GetUserDefaultLocaleName request.

Fresh20function cases/377original function calls and five optimized memory/code
guards pass. The entire64m prefix and first-write records match their reference;
all34pre-final deep snapshots match the locale-info predecessor exactly.
time-original-transition-v1.json checks captured FILETIME/QPC/IDs/stack-derived
cookie,two pointer encodings,25lookup encodings,every other field of the first57
API records,final registers/defined XOR flags and actual stack return. Undefined
AF is excluded. time-analysis-negative-v1 accepts the actual trace and rejects
three corrupted clock/flags/return-stack copies. This is bounded regression and
trace-conditioned arithmetic,not an independent full Windows execution oracle.
Changing IP/counters alone is never used as proof of correct execution.

## Ranked remaining work

1. Actual GetUserDefaultLocaleName lookup: real explicitly configured user-name
   snapshot and checked two-argument SDK adaptation. Existing immutable canonical
   names can provide it. Missing profile,aliases and unresolved edge semantics
   must not be replaced by English,empty or success-only results. Independently
   check exact/short output,LastError,pointer/capacity width and protected ranges.
   See [the next investigation plan](JSNOW-DEFAULT-LOCALE-NAME-PLAN.md).
2. When a body is reached,check its actual arguments against the qualified
   subset. Bind the real virtual locale/time profile and local clock in the
   production app. Date-only settings must not silently enable time preferences.
   Later static validator/mapping/package lookups are leads,not observed bodies
   or authorization to add fake successful exports.
3. Continue reached instructions/modules/graphics with independent semantics
   checks. Live TDLib/native session/Play,saves and signed new-code delivery remain
   separate unresolved work. The cached executable is not a full installed game
   or proof of byte identity with the user's current Telegram upload.

No complete initialization,graphics frame,interactive/extended GTA gameplay,
iPhone deployment,max-settings/120FPS,battery or sustained-heat qualification
follows from these results. Games/saves remain targeted at Telegram,with only
necessary execution state local. No phone/Telegram/account/game/save/cache data
was changed. All lanes are free and sources thawed; the next Mac-side requirement
does not need USB. time-startup-evidence-v1.json seals this result; previous
locale-info evidence remains unchanged history.

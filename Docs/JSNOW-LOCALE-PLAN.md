# Next locale requirement: evidence and implementation plan

Initial planning baseline, 7 November 2026. The original DLL-search replay confirmed the next
GetProcAddress(EnumSystemLocalesEx) at 0x141816cc0: 54 API attempts/53 handled,
14,500,575,554native-budget/0interpreted. This is its name lookup, not an
invocation of the locale body; actual callback/flags/LPARAM remain unknown.
Receipt gta-dll-search-startup-v1. At that planning baseline no locale export
had been registered; the follow-up below supersedes this baseline.

The exact prepared original code after the SetDefaultDllDirectories lookup
loads the ASCII name EnumSystemLocalesEx from0x141ba9b80 and calls GetProcAddress
at 0x141816cc0. Later prepared names include CompareStringEx, GetDateFormatEx,
GetLocaleInfoEx, GetTimeFormatEx, GetUserDefaultLocaleName, IsValidLocaleName
and LCMapStringEx. These static records establish potential future requirements,
not actual calls or permission to add speculative implementations.

In simple language: Windows gives a game a list of its supported languages and
regions. The game gets to inspect each entry and decide when to stop. Giving it
one made-up answer, or ignoring its request to stop, could break later startup.

## Implementation follow-up

The ranked locale iterator work below is now independently qualified by
`locales-v2/receipt.json`: two new O1/O3 sanitizer groups,32 legacy regressions
and ARM64 compilation. `Docs/JSNOW-LOCALE-ENUMERATION.md` describes its exact
scope, data provenance and preserved runner failure. EnumSystemLocalesEx is now
the actual57th supported export. This supersedes the earlier planning statement
that no export had been registered; it does not establish a GTA body invocation.
The completed fresh original replay passes the locale lookup and reaches
CompareStringEx at0x141816cde:55attempts/54handled,14,500,575,559native/0interp.
No locale/comparison body ran. Same bounds/prefix; see the implementation
report and JSNOW-LOCALE-COMPARISON-PLAN.md for the actual next work.

## What is established

Microsoft defines the actual [enumeration API](https://learn.microsoft.com/en-us/windows/win32/api/winnls/nf-winnls-enumsystemlocalesex)
and its [BOOL callback](https://learn.microsoft.com/en-us/windows/win32/api/winnls/nc-winnls-locale_enumprocex).
The callback receives a terminated UTF-16 name, classification flags and the
original LPARAM. Enumeration ends when the entries end or the callback returns
FALSE. Reserved must be NULL. The docs distinguish invalid parameters, invalid
flags and unavailable NLS data.

`Scripts/inspect_jsnow_nls_data.py` read the existing Wine-generated locale.nls
without modifying it. `locale-data-inventory-v1.json` seals the inspector,
actual data, producer, headers and supporting source/test/license hashes.

| Actual inventory | Value |
|---|---:|
| Data bytes | 794,914 |
| Locale rows | 987 |
| Name index records | 1,127 |
| Alias records omitted by this format's enumeration | 126 |
| Enumeration entries | 1,001 |
| Windows/specific flags33 | 651 |
| Windows/neutral flags17 | 335 |
| Alternate-sort flags4 | 15 |
| Maximum locale-name length in this file | 14 characters |

The inspector checks bounds, row references, string length/termination,
duplicate names, known format and neutral/specific classification. This is a
format/data inventory, not an independent Windows oracle or runtime proof. This
Wine-generated set does not claim to equal any particular Windows installation.
No data or third-party locale implementation was embedded in HALLOW. Preserve
Wine/Unicode/CLDR provenance and notices before shipping a derived pack.

Before this implementation, the core had64 queued callback records per frame
and modes for existing
TLS/window uses. It had no locale-specific early-FALSE enumeration mode. A full
unfiltered1,001-entry enumeration cannot be represented in that queue as-is.
The existing eight-deep nesting, process lease, guest code guards, real call/RET
and cancellation rules must remain intact.

## Ranked next steps

1. Confirmed: the original trace reaches this name. Keep title flags,
   callback address and LPARAM unknown until an actual body invocation is seen.
2. Establish a consistent supported locale-data model. Validate a pinned owned
   pack against the existing generated data/producer and SDK constants. Do not
   infer locale validity from a filename or use a fixed English-only result.
3. Add a typed bounded callback iterator: one callback at a time, real guest
   execution and RET, BOOL interpreted as its low 32 bits, original LPARAM,
   per-invocation UTF-16 buffer, and immediate stop on FALSE. Finishing the list
   must not require inflating the existing fixed queue or instruction ceiling.
   Nested calls must retain separate cursor/buffer state. Cancellation, invalid
   targets, removed execute permission and changed callback bytes must stop and
   release native-owned state; no host pointer goes into a guest argument.
4. Independently qualify normal imported/resolved SDK calls, the full entry set,
   flag filtering, early stop (first/middle/last), zero/upper-half BOOL values,
   nested calls, slice yields, empty selection, invalid reserved/flags/pointers,
   backend isolation, buffer lifetime and cancellation. Cross-check against
   Microsoft's contract and clearly identify any behavior lacking a Windows
   reference. The current Wine implementation is supporting evidence, not an
   infallible substitute for that contract (its invalid-flag behavior is not
   fully covered by its local primary test).
5. Register EnumSystemLocalesEx only after that real implementation qualifies.
   Refresh source-bound core/backend admission and replay the original with the
   same limits. Add comparison/date/locale-data services only when the actual
   title boundary and independent expected behavior justify them.

General dynamic DLL admission, live Telegram-to-C range/session ownership,
durable saves, signed iOS code delivery and qualified HALLOW Play integration
also remain. They are separate from this locale callback work. Full original
initialization, graphics, interactive/extended gameplay, iPhone deployment and
FPS/battery/thermals remain distinct unverified milestones.

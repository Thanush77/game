# Next locale-comparison investigation

7 November continuation: [JSNOW-COMPARISON.md](JSNOW-COMPARISON.md) records the
now-qualified component, actual SDK adapter and completed original replay.
It passes CompareStringEx lookup and reaches the confirmed date-format boundary;
[JSNOW-DATE-FORMAT-PLAN.md](JSNOW-DATE-FORMAT-PLAN.md) ranks the next work. The
text below is the preceding investigation and gap analysis, retained as history;
its statements that no implementation/export exists describe that earlier state.
Actual title comparison body arguments remain unobserved.

7 November 2026. This is preparation for a possible next requirement, not a
registered export, a completed comparison implementation or a GTA result.
The completed original receipt gta-locale-startup-v1 now passes
EnumSystemLocalesEx lookup and stops at GetProcAddress(CompareStringEx),
0x141816cde:55attempts/54handled,14,500,575,559native/0interp. No comparison or
locale enumeration body ran. Limits and original bytes remain unchanged.

The admitted original instruction records immediately following that lookup
load CompareStringEx and call GetProcAddress at `0x141816cde`. Static order is
not evidence that its body, locale, flags or two strings have been observed.
The completed trace confirms this is the new lookup boundary; actual comparison
arguments and body behavior remain unobserved.

`locale-static-lookups-v1.json` records the exact admitted LEA/call bytes and
initial-image name strings. After CompareStringEx it lists GetDateFormatEx,
GetLocaleInfoEx, GetTimeFormatEx, GetUserDefaultLocaleName, IsValidLocaleName,
LCMapStringEx and GetCurrentPackageId before this function's return. These are
eight potential future lookups, including the first comparison request; they
are not eight executed bodies or eight independently established blockers.

In simple language, this service puts words in the order that people in a
particular language expect. Comparing character numbers is not enough. Some
languages treat two letters as one sorting unit; others place an accented
letter somewhere different. Giving the game an arbitrary answer can send it
down the wrong path even if startup appears to continue.

## Contract and known gaps

Microsoft's [CompareStringEx contract](https://learn.microsoft.com/en-us/windows/win32/api/stringapiset/nf-stringapiset-comparestringex)
requires nine Windows arguments, checked UTF-16 strings, explicit or terminated
lengths, a named/default locale and comparison flags. Success returns one of
three ordering results; failure returns zero with an appropriate LastError.
Version information, reserved arguments and locale-dependent behavior must be
handled deliberately. The [sorting guidance](https://learn.microsoft.com/en-us/windows/win32/intl/handling-sorting-in-your-applications)
distinguishes linguistic sorting from ordinal comparison, describes word/string
sort differences, and explains why results can change with NLS versions.

The current backend stack helper reads arguments five and six only. It cannot
yet marshal this API's seventh through ninth arguments. Its supported-name
enumerator supplies names and classification flags, not collation weights,
locale-to-sort mapping or comparison semantics. Host-language strcmp or an
unqualified Apple locale call cannot fill those gaps faithfully.

The local Wine source provides a concrete compatibility reference in
`dlls/kernelbase/locale.c` (CompareStringEx, compare_string, get_language_sort),
`dlls/kernel32/tests/locale.c`, `tools/winedump/nls.c` and `tools/make_unicode`.
Its version/reserved handling includes diagnostic-only cases; do not silently
copy that behavior as if all documented inputs had been qualified.
The existing tests include historical Windows alternatives. Preserve the
distinction between an expected result for a selected model, a Wine reference,
and an independently executed Windows result.

## Existing data inventory

`Scripts/inspect_jsnow_sort_data.py` reads the existing sortdefault.nls without
changing or embedding it. `Reports/local/jsnow-m6-20261107/sort-data-inventory-v1.json`
seals the inspector, actual binary, format producer/consumer/dumper, test source
and Wine license files. The file contains:

| Inventory | Value |
|---|---:|
| Bytes | 3,380,468 |
| NLS version field | 0x60305 |
| Sort GUID records | 75 |
| Unique exception maps | 75 |
| Character expansions | 730 |
| Compression tables | 62 |
| Compression rows | 224,556 |
| Composition lengths present | 2 through 8 |
| Jamo records | 357 |

The inspector checks top-level ordering, GUID uniqueness/search order, record
bounds, all referenced exception pages, compression references and final tail.
UINT_MAX means no compression, as the actual producer/consumer specify. Its
first attempt rejected that sentinel; the corrected inventory accepts it as a
sentinel without reading a record. This is a partial format/data inventory, not
a complete malformed-pack validator, locale mapping, runtime or Windows oracle.
The SHA-256 of the existing data is
`2e58e6165d423c8764af40ebd30a9567e4ca710e230f93817e36df7bed3fd433`.

The official Microsoft Windows10 sorting reference was also retrieved from the
exact URL in the existing producer. Its21,156,033bytes match that producer's
pinned SHA-256, `81fcfa1e5ed3e3a94d329959ff7d97d522ddf9d653d2c4d6ddcccc5cd4df663f`.
`sorting-reference-v1/receipt.json` inventories453 explicit name rows/261unique
names with no conflicting mappings and no referenced GUID absent from the pack.
`producer-mapping-v2.json` additionally checks the producer's merged compression
GUID group rule; it finds one merged group and no changed name associations.
The first receipt is only raw preceding-GUID association. Neither receipt
validates parent/default fallback or an executing comparison. Redistribution
review remains outstanding for that separately downloaded reference; it was
not embedded into the runtime or an app.

Microsoft also documents the [weight-table schema](https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-ucoderef/227922dc-ca6e-4ed0-9347-0a4410d65ba4)
and [sort-key pseudocode](https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-ucoderef/a51f180f-df59-4e36-9c00-6814a6288429).
These provide an additional primary reference for independent implementation;
they do not turn the present inventory into runtime qualification.

## Smallest justified path

The next concrete requirements are ranked below. These are dependencies of the
one confirmed missing service, rather than speculative additional game APIs.

| Rank | Expected Windows behavior | Current JSNOW gap | Smallest correct improvement | Independent check |
|---|---|---|---|---|
| 1 | Receive all nine Win64 arguments with correct pointer/int widths | Stack helper stops after argument6 | Checked reads for slots5–9 at RSP+40,+48,+56,+64,+72, retaining overflow/permission failure | SDK-built nine-argument call; exact values, signed lower DWORD lengths, unreadable/cross-page/overflow cases and earlier5/6-slot behavior |
| 2 | Select a coherent locale, default and NLS version | Supported names exist; runtime sorting/default/parent/version model is absent | Admit the pinned mappings and explicit default policy; establish alias/parent/version semantics without guessing unknown locales | Independent published mappings, supported/unknown names, invariant/default/alternate selection, invalid reserved/version inputs |
| 3 | Return language-appropriate ordering for the selected model | No weighted comparison implementation | Bounded weight/expansion/contraction engine plus checked UTF-16 adapter; explicit stops for valid behavior not implemented | Primary examples and independent reference vectors, flags/lengths/Unicode edge cases, import/resolved calls, O1/O3 sanitizers |

1. Completed: the actual original boundary and complete before/after trace are
   preserved. Keep title comparison parameters unknown until a body call is seen.
2. Establish a consistent supported NLS model: name/parent/default/alternate-sort
   mapping, table version and comparison rules. Existing data and primary source
   tests provide a starting point. Do not substitute a different host model.
3. Add checked Win64 argument marshalling through argument nine, with integer
   width, address-overflow, unreadable/guarded-page and unterminated-string
   rejection. Reads must obey the same guest memory permissions as execution.
4. Implement the corresponding weighted comparison, with a bounded workspace
   and explicit unsupported paths for unimplemented valid behavior. Either
   independent implementation or correctly licensed reuse needs the same tests;
   retain source/license notices if Wine execution code is adapted. Do not
   register a success-only resolver entry or return a fabricated ordering.
5. Independently check equality/order, case/diacritic/width/kana, punctuation,
   numeric sorting, locale-specific contractions, embedded NUL and explicit
   lengths, supplementary/unknown code units, defaults/version arguments,
   invalid flags and LastError. Preserve version-dependent expected alternatives
   explicitly. Test both actual imported and GetProcAddress-resolved SDK calls,
   rejected guest memory and unchanged prior exports at O1/O3 with sanitizers.
6. Admit only that qualified source delta, then replay unchanged original input
   and bounds. A successful name lookup is distinct from a title comparison,
   completed initialization or a game frame.

If a mapping/rule cannot be established, record the exact missing evidence
instead of guessing a comparison result. General loader admission, live
Telegram range/session ownership, durable saves, signed iOS code delivery and
Play qualification remain separate requirements. No phone connection is needed
for this investigation.

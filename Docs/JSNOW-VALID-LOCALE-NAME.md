# Supported locale-name validation

8 November 2026. This is original-game compatibility work, not a GTA frame,
iPhone run or performance/thermal result.

The preceding original GTA startup reached `GetProcAddress(IsValidLocaleName)`
at `0x141816d74`. It had not called that function's body. JSNOW must provide a
real operation before returning its function address; inventing a successful
answer would only move the error somewhere else.

Microsoft defines [IsValidLocaleName](https://learn.microsoft.com/en-us/windows/win32/api/winnls/nf-winnls-isvalidlocalename)
as a check against the environment's supported locales. JSNOW uses the same
pinned immutable NLS name pack already used by its date services. The operation
checks actual membership, including neutral names and supported aliases; it
does not accept a string merely because it resembles a language tag. This is
JSNOW's supported environment, not a claim to reproduce every Windows machine's
custom locale configuration. Pack provenance and licences remain in
`ThirdParty/licenses/jsnow-date/NOTICE.md`.

## Implementation and qualification

`PreparedValidLocaleName.inc` reads checked UTF-16 guest memory, bounded to
85 WCHARs including the terminator. NULL, unsupported/non-ASCII names and
unterminated input return false. The empty invariant name is supported. Known
sort variants must match the supported index; an invented sort suffix is not
silently removed. Invalid/unreadable guest addresses stop explicitly. No user
locale profile, host locale, file or network operation is required. LastError
is deliberately preserved as JSNOW policy; the public API documents BOOL rather
than a LastError contract.

The export is appended at ordinal63/RVA0x13e0; the preceding62 addresses remain
unchanged. The original executable and assets are unchanged. Memory permissions,
original-byte checks and unsupported-instruction reporting remain enforced.

Evidence: `Reports/local/jsnow-m6-20261108/valid-locale-v1/receipt.json`.

- The independent oracle reads all1,127 supported names from the pinned raw NLS
  binary rather than the generated runtime lookup table.
- An actual source-built Windows SDK executable calls the API through both its
  import and a GetProcAddress result. O1 and O3 each verify6,806 successful/false
  result cases, eight SDK access rejections and eight separate precise direct
  access checks, under ASan/UBSan and warnings-as-errors.
- Cases include case/separator variants, invalid sort names, neutral/invariant
  names, missing/different user profiles, high64-bit pointers, overflow, unaligned
  reads, page tails, NOACCESS, non-ASCII input and bounded termination. Inputs and
  LastError remain unchanged.
- Fourteen recompiled current-backend regression runs retain earlier locale,
  date, time, comparison and semaphore behavior. ARM64 iOS static compilation
  passes; it is not an app installation.

The initial qualification records the then-existing resolved-entry ABI4
classification separately from the adapter's precise rejection. That core
limitation is now [corrected and independently qualified](JSNOW-NATIVE-ENTRY-RESULTS.md).
The subsequent16-build SDK regression retains all earlier results while requiring
the precise access/unsupported classification through both calling routes.
Historical qualification snapshots remain unchanged.

The parked unbuilt candidate and pre-change sources remain preserved. This
qualification does not replace a native Windows reference or establish that the
whole original program has correct Windows semantics. A fresh original startup
replay uses the previous18b instruction/1500second process/1485second native-wall
limits, unchanged guards and fresh guest state.

The completed original replay now passes the lookup, returning0x760013e0, and
reaches GetProcAddress(LCMapStringEx) at0x141816d92.14,500,575,589native-budget units,
0interpreted;61API attempts/60handled;16,095after the unchanged rewrite boundary.
Neither locale-validation nor mapping body was called.854.004223501seconds is
diagnostic cost, not gameplay FPS. Full64m and first-write states match; all34
pre-final samples match the preceding run. The separate transition analysis
checks the first59API records, captured-clock/cookie arithmetic,27lookup encoding
transitions, defined final flags/registers and the actual return token0x141816d98.
Three deliberately corrupted clock/flags/stack copies reject. This is bounded
trace consistency, not a whole-Windows execution oracle or GTA gameplay.

## Remaining delivery work

The library's current-upload identity, full title modules/assets, supported
runtime code delivery, original game initialization/graphics/input/saves and a
real phone session remain separate requirements. Permanent Telegram storage
does not mean zero transient RAM or zero TDLib download cache. All real CPU/GPU
work must be included in the10% target, and120 distinct rendered frames per
second and five-hour comfort/thermal behavior require actual device evidence.

# Time formatting after the locale-information lookup

Current result,7November: the bounded formatter/time profile and six-argument
SDK adapter now qualify. Fresh gta-time-startup-v1 passes GetTimeFormatEx and
reaches GetUserDefaultLocaleName0x141816d56:14,500,575,579native-budget/0interp,
59attempts/58handled. Neither body ran. See [the implementation/actual trace](JSNOW-TIME-FORMAT.md)
and [next user-name plan](JSNOW-DEFAULT-LOCALE-NAME-PLAN.md). The original plan
below is retained as history,not the current boundary.

7 November2026. gta-locale-info-startup-v1 now confirms the actual
GetProcAddress(GetTimeFormatEx) stop at0x141816d38,after GetLocaleInfoEx resolves
0x760013b0. Counts:14,500,575,574native-budget/0interpreted,58attempts/57handled,
16,080post-rewrite; same original/guards/limits. No time body/arguments were
observed. The read-only data research was prepared during that replay; its
original receipt keeps the pre-result research/reachability flags. No time
export has been added by this plan.

In simple language, this function turns a clock time into words. Different
languages put AM/PM in different places, and removing seconds must remove the
right punctuation too. Reusing date formatting blindly would produce mistakes.

## Established contract

[GetTimeFormatEx](https://learn.microsoft.com/en-us/windows/win32/api/datetimeapi/nf-datetimeapi-gettimeformatex)
has six arguments: name,flags,SYSTEMTIME,picture,output,signed UTF-16 capacity.
The final two use actual Windows stack argument slots5/6. The supplied date
members are ignored. Hours0..23,minutes/seconds0..59,milliseconds0..999 are
validated even when the selected output hides some of them. NULL time requires
one real configured local-time snapshot, not an invented fixed clock or a Mac
locale/timezone guessed on the guest's behalf. Zero capacity ignores the output
pointer and returns the required NUL-inclusive size. Invalid/short calls retain
explicit error reporting and protected guest pointers stay stops.

[Format pictures](https://learn.microsoft.com/en-us/windows/win32/intl/hour--minute--and-second-format-pictures)
distinguish h/hh12-hour,H/HH24-hour,m/mm,s/ss,t/tt. The function's primary page
specifies clamping repeated pictures to two, quote handling and removal of
surrounding separators for suppression flags. A forced24-hour picture does not
itself remove an existing AM/PM marker. The first-character marker option is
known to give ambiguous Japanese output; do not invent a different marker.
Bind TIME_NOMINUTESORSECONDS,NOSECONDS,NOTIMEMARKER,FORCE24HOURFORMAT to the
actual SDK bits1/2/4/8 with assertions. NOUSEROVERRIDE plus a custom picture is
an invalid-flags case in retained Windows-reference tests. Unknown flags must
not be silently ignored. Retained Wine code uses a fixed256-word temporary and
may partially write short output; JSNOW should use a checked bounded private
payload and commit only a complete validated result, preserving safety.

## Existing data and reference examples

Read-only time-plan-data-inventory-v1.json and time-format-data-plan-v1.json
under Reports/local/jsnow-m6-20261107 pin the retained inspector/pack,987rows,
default and short-time pictures and AM/PM strings. Maximum first default picture
is22UTF-16units; maximum AM/PM markers11/13units; no missing markers in this pack.
US uses h:mm:ss tt,UK HH:mm:ss,Japanese H:mm:ss. Actual row identity remains
necessary even when locales share sorting rules. Native date metadata does not
yet include time pictures/markers; no second conflicting locale-name table is
needed. Existing date-only configuration does not establish time preferences or
a valid current-time provider; those policies require an explicit owner model.

Retained kernel32 test_GetTimeFormatEx cases give concrete expected outputs,
including08:56:13,quoted separators,hidden seconds,duplicate tokens,midnight12/0,
PM markers,forced24-hour13:56:13 PM and unusual quote strings. Those are version-
bounded published reference cases, not an executed independent Windows oracle.
The suppression behavior requires state about the last emitted numeric token;
removing only the current token or stripping punctuation globally is incorrect.

## Next concrete implementation order, if the actual stop is confirmed

1. Original portable native time formatter with copied bounded UTF-16 picture,
   exact count/materialization, real range checks and pinned time/marker data.
   Establish quote and suppression semantics with retained reference cases;
   explicitly stop any ambiguous valid mode until understood.
2. Trusted immutable time-preference profile and local-time source configured
   before process admission. Do not broaden the existing date-only profile or
   read a host process's preferences as if they were the guest's.
3. Actual SDK six-argument imported/resolved fixture, signed lower-DWORD capacity,
   non-truncated pointers, query/short/exact/error cases, ignored bad date fields,
   invalid time members,current-clock snapshot,allocation failure and guarded
   read-only/cross-page/overlapping input-output ranges. O1/O3 sanitizers and
   fresh current-core date/locale/comparison regressions,actual ARM64 compile.
4. Publish a real callable export only after that subset qualifies. Preserve
   all earlier addresses; unchanged original entry/limits/guards and compare
   snapshots/API records/captured clock state in a fresh directory.

Original GetLocaleInfoEx LCType and later time body arguments remain unobserved.
No phone/USB is needed for this Mac-side requirement. Initialization,graphics,
interactive/extended gameplay,deployment,FPS/maxsettings,battery/heat stay separate.

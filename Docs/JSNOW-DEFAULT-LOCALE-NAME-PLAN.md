# User-default locale-name investigation

Historical compatibility reference,7November: the creator restored Telegram-side
heavy execution and parked native-phone expansion. The completed Mac diagnostic
resolves GetUserDefaultLocaleName and stops at IsValidLocaleName0x141816d74;
neither body ran. These reference plans are not the selected next product task.
See Docs/HALLOW-PRODUCT-FLOW.md and Docs/JSNOW-MILESTONES.md.

7 November2026. Completed gta-time-startup-v1 confirms the actual
GetProcAddress(GetUserDefaultLocaleName) stop at0x141816d56,after GetTimeFormatEx
returns0x760013c0. Counts:14,500,575,579native-budget/0interpreted,59attempts/
58handled,16,085post-rewrite; same original/guards/limits. Neither body or actual
getter arguments were observed. No locale-name export/default configuration is
added by this investigation. The read-only research began during that replay.

In simple language, this call asks which language-and-country setting the
virtual Windows user selected. It must return that setting,not the Mac's
language or a hardcoded English answer. The actual production owner still needs
to supply the profile; a lookup address alone cannot choose it.

## Contract and existing state

Microsoft's [GetUserDefaultLocaleName](https://learn.microsoft.com/en-us/windows/win32/api/winnls/nf-winnls-getuserdefaultlocalename)
uses two arguments: output pointer and signed WCHAR capacity. A successful
return counts the terminal NUL; LOCALE_NAME_MAX_LENGTH is the recommended buffer
bound. The documented failure is ERROR_INSUFFICIENT_BUFFER for insufficient or
NULL output. Preserve actual pointer width and signed lower-DWORD capacity.
Do not borrow assumptions about every zero/negative/null combination from the
different GetLocaleInfoEx adapter.

The existing owner configure_locales keeps actual user/system row identities
and independent sort IDs. en-US/en-GB can share sorting rules but have different
names. Immutable canonical names already exist in the checked typed query model.
No new name database or Mac/phone settings query is needed. Missing owner
configuration must stay explicitly unsupported. Configuration remains immutable
after process admission. Generic alias-preserving defaults/custom-sort profile
semantics have not been qualified; retain canonical-profile scope unless those
semantics are separately established.

The retained Wine implementation delegates to get_locale_info(user_locale,
user_lcid,SNAME,...). Its generic materializer treats zero length as a size query
and has weaker NULL/negative guards than a safe guest adapter. No direct
GetUserDefaultLocaleName test was found in the retained kernel32 locale.c
reference. A borrowed implementation is not an executed Windows oracle. Do not
silently claim exact zero/negative/null error semantics from that delegation.
Qualify established positive-size behavior first; unresolved valid edge modes
must remain explicit stops until their behavior is established.

## Smallest justified implementation, after an actual reached stop

1. Real canonical user-name snapshot from the explicitly configured virtual
   locale row. No guessed default; no use of shared sort ID as locale identity.
2. Two-argument SDK fixture, imported and GetProcAddress-resolved paths. Real
   en-US/en-GB/tr-TR values, query/no-query behavior kept distinct, exact/short
   capacity, LastError and canaries,64-bit pointer/signed-capacity handling.
   Bad/read-only/cross-page output must not partially write. Missing profile and
   unqualified edge/profile modes must stop explicitly.
3. Preserve old exports/guards and actual default/comparison/date/time behavior;
   current-core regressions and ARM64 compile. Publish only a real qualified
   subset,then unchanged-limit original replay and complete trace comparison.

A later IsValidLocaleName lookup is a separate static lead. Its primary
[contract](https://learn.microsoft.com/en-us/windows/win32/api/winnls/nf-winnls-isvalidlocalename)
asks whether a locale is supported/installed,not whether it selects a default.
Retained reference cases accept en-US,en,invariant and canonical custom sorts,
reject malformed/unsupported names,and reject NULL USER_DEFAULT and the system-
default sentinel. Reusing the date helper blindly would wrongly accept those
sentinels as configured defaults. These tests are reference cases,not a live
Windows run. No speculative validator export is added here.

No body arguments or game initialization/frame/FPS/phone/thermal result is
established. USB is not needed for this Mac-side compatibility investigation.

# Native Windows user locale name

Current direction,7 November: the creator restored Telegram-side heavy
execution as the first requirement. Native iPhone execution development is
parked as a product path. This file retains compatibility research; it does not
prove offloaded execution. See [the current product requirement](HALLOW-PRODUCT-FLOW.md)
and [milestone0](JSNOW-MILESTONES.md). No Telegram executor is established.


7 November 2026. Implements the actual GetUserDefaultLocaleName lookup reached
by gta-time-startup-v1. This is a Windows compatibility component, not a GTA
frame, full startup, phone run or performance result. See
[all milestones](JSNOW-MILESTONES.md).

In simple language, the game asks, “Which language and country did this Windows
user choose?” JSNOW reads the virtual user's real configured setting. British
English and American English keep different names even when they share sorting
rules. It does not guess the answer from the Mac or silently choose English.

## Implemented contract

Microsoft's [GetUserDefaultLocaleName contract](https://learn.microsoft.com/en-us/windows/win32/api/winnls/nf-winnls-getuserdefaultlocalename)
specifies two arguments, WCHAR capacity and a success count including NUL.
Positive-size short/NULL output returns zero with ERROR_INSUFFICIENT_BUFFER122.
This documentation does not independently establish every zero/negative/null
combination. Zero/negative capacities therefore remain explicit unsupported
stops in this bounded implementation; no borrowed GetLocaleInfoEx rule is used.

PreparedUserLocaleName.inc obtains the actual user's locale row from the
immutable process profile and materializes its canonical SNAME using the
existing checked typed query. It uses a private85-WCHAR buffer and validates
all required guest bytes before one exact copy. Capacity uses signed lower32
bits; pointers keep all64bits. Success preserves LastError. Protected, bad and
cross-page output cannot partially commit. It allocates no new database or
host buffer and performs no host-locale/network/filesystem query.

configure_locales records whether the chosen name denotes that row's canonical
profile. ASCII case and separator variations normalize on both sides, including
the real canonical es-ES_tradnl name. Generic custom-sort/renamed aliases remain
unsupported for this getter; selecting such a profile does not silently return
a different canonical name. Existing comparison/date alias selection still
works. Failed configuration leaves both old identity and canonical eligibility
unchanged; reconfiguration after process admission remains rejected. Missing
production profile configuration is not repaired by a guessed value.

The appended62nd kernel32 export has RVA0x13d0/native entry0x760013d0. Earlier61
export ordinals and RVAs must remain stable. No game bytes, page permissions,
code guards, worker allowlist or dynamic native-code policy changed.

## Qualification and retained attempts

user-locale-name-v6/receipt.json is complete under Reports/local/jsnow-m6-20261107:

- O1/O3 ASan/UBSan/Werror:987 canonical profiles,1,990 imported/resolved SDK
  cases and20 explicit rejected cases per build. Each rejection also has a
  separate precise direct-adapter check before its session is discarded.
- All12 current-core time/locale-info/date/comparison/locale/semaphore
  regressions pass. Earlier61 export addresses and ordinals remain stable.
- Actual ARM64 iOS archive compilation passes; this is not a signed app.
- All104 qualification source hashes match. No live Windows oracle was run.

Archived final Mac compatibility diagnostic,7November: the original executable
passes GetProcAddress(GetUserDefaultLocaleName),return0x760013d0 at0x141816d56,
and stops at the actual IsValidLocaleName lookup0x141816d74.14,500,575,584native-
budget/0interpreted,60attempts/59handled,16,090post-rewrite. Neither body ran.
808.640618390seconds is diagnostic cost,notFPS. Same original/18b/1500s/1485s-
native-wall/100k followup/guards; no skipped instructions/checkpoint/game patch.
All136 frozen sources match. Fresh20 function cases/377 calls and five guards
pass; full64m/first-write and34pre-final snapshots match. Captured clock/cookie,
26lookup encodings,all other first58API fields,defined flags/registers and real
return0x141816d7a check. Three corrupted clock/flags/return-stack copies reject.
This is trace consistency,not an independent whole-Windows oracle or game frame.

All lanes released; no phone was used. The creator restored Telegram-side heavy
execution while this diagnostic was finishing. The next selected product gate
is a real Telegram executor,not another on-device compatibility API. The
IsValidLocaleName boundary is archived research only.

The actual getter lookup uses module0x76000000 and name0x141ba9bd8; the next
name is0x141ba9bf8. Both have RSP0x7000ff38. These are GetProcAddress arguments,
not arguments to the getter/validator bodies. Final encoded RAX is explained by
the captured cookie; it is not a result from an unhandled call.


The fixture is compiled against actual Windows SDK declarations and goes through
both imported and GetProcAddress-resolved execution. An independent raw pinned
NLS inventory supplies987 expected canonical names, including invariant and
neutral names. That inventory comparison is not a live Windows oracle.

Earlier attempts are preserved: v1/v2 exposed the canonical underscore
comparison defect; v3/v4 exposed an existing native-entry diagnostic difference;
v5 rejected a signedness warning in the test. The underscore comparison and
test warning are corrected without disabling warnings or dropping profiles.

The existing core maps a rejected resolved native-entry callback to ABI4,
whereas an imported call preserves ACCESS/UNSUPPORTED. This component does not
change that core or pretend its classification is exact. The fixture separately
checks each adapter's precise rejection in a fresh session, then checks that
both actual SDK paths stop without output, continuation or LastError mutation.
The native-entry classification limitation remains a separate core issue.

## Remaining requirements, ranked by evidence

1. Selected product gate: actual Telegram-side game execution. No current
   component or Mac run meets it. Native expansion is parked. The archived
   original compatibility boundary is IsValidLocaleName0x141816d74; its
   supported-name/sentinel reference is in
   [the validation investigation](JSNOW-LOCALE-VALIDATION-PLAN.md).
2. Native-entry failure classification: the checked core stops rejected resolved
   callbacks as ABI4 even when the handler recorded ACCESS/UNSUPPORTED. A future
   core fix must preserve the reason and valid return-stack checks, with actual
   imported/resolved success/rejection/stack-corruption fixtures and all affected
   callback/loader/worker regressions. This handler does not alter that core.
3. Production locale/clock ownership: a real application owner must supply the
   immutable virtual user/system settings before any guest API. Canonical names
   do not establish all user preferences. Missing state remains a stop; never
   hardcode an English fallback or guess from this Mac.
   Read-only owner audit finds creation in
   jsnow/Graphics/PreparedDirectXGame.mm and jsnow/Tests/PreparedGameApp.swift;
   neither currently configures NLS/date/time. The former is still the bounded
   pong.exe adapter, not a GTA adapter. Future production integration should
   configure a validated app-owned profile before session admission, carry it
   across that session and provide real clock callbacks with owned lifetimes.
   Do not configure this Mac's settings during a GTA diagnostic to force a pass.
4. Unestablished zero/negative capacity and generic alias semantics: obtain
   independent authoritative evidence or a Windows reference run before adding
   those valid edge modes. Keep explicit stops until then. Do not extrapolate
   another API's error behavior.

Actual GTA getter arguments and body execution have not yet been observed.
Production profile ownership, complete initialization, graphics, interactive/
extended gameplay, signed title delivery, live Telegram integration, save
continuity and phone FPS/heat qualification remain separate open milestones.

## Execution-location clarification

The creator reiterated the minimal-phone-computation goal while the original
replay was running. This component and startup experiment execute on this Mac's
physical CPU. A native iPhone deployment would execute game instructions and
rendering on the phone's CPU/GPU. Telegram stores content; this implementation
has no Telegram-side game executor. Recording this experiment does not solve
that execution-location requirement or authorize calling it offloaded gameplay.
No phone installation is performed by this work.

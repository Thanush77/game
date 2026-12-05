# GTA startup: explicitly configure the process locale

**Actual result:** `gta-default-locale-startup-v1` completes in 607.169 seconds
at 14,500,581,308 native-budget units / 136 dispatches, with 133 backend records
and no truncation. Both the size query (call 131) and real lowercase output
(call 132) return 256 with LastError 0. The next actual request, call 133, is
WideCharToMultiByte at 0x141812b38. The profile correction passes its reached
boundary; no runtime C or original game byte changed during that replay.

`default-locale-transition-v1.json` compares 130 earlier handled records and
34 states, separately checks the formerly declined call's exact identity and
successful result, and rejects five altered controls. The new result advances
100 native-budget units and two dispatches. See [the reached reverse converter](JSNOW-REVERSE1252.md).
Older notes below describe the original stop and qualification.

10 November 2026. The complete case-map replay reaches actual LCMapStringEx
at `0x14181b87d`. Its NULL locale requests the process user's default locale.
JSNOW's existing `jnc_locale` correctly rejects that request while its owner
has left the NLS profile unconfigured. This is missing process setup, not a
missing mapping function or evidence that a failed mapping should return success.

In simple terms: GTA asks, “Which language rules should I use?” This test had
never selected those rules. The correction selects an explicit language profile
before the virtual Windows process starts, then uses the existing real mapper.

The actual call has flags 0x100 (lowercase), 256 UTF-16 words at 0x7000f630,
NULL destination and zero destination capacity. The native lookup is tied to
the real earlier GetProcAddress record 61. The C adapter's earlier stack/mode
checks pass; its distinct unsupported target 0 agrees with the unconfigured
user-default branch. No unobserved full 512-byte source snapshot is invented.

The [Microsoft mapping contract](https://learn.microsoft.com/en-us/windows/win32/api/winnls/nf-winnls-lcmapstringex)
allows the user-default locale and a zero-capacity size query. The
[locale constants](https://learn.microsoft.com/en-us/windows/win32/intl/locale-name-constants)
define that selection as a user preference, distinct from UI language.

## Minimal correction and qualification

The next owned-startup harness calls the existing configure_locales service with
user `en-US` and system `en-US` before execution. This is a **declared test input**;
it is not an observed Windows setting or an inference from the Mac, iPhone or
code page 1252. The report records the previous unconfigured state and the new
profile explicitly. No runtime C, prepared instruction, game byte, permission,
stale-code check or original execution limit changes.

`default-locale-profile-v1` rebuilds the existing SDK mapping fixture against
current sources, with additional exact default-query/output cases. At each
sanitized O1/O3 level, 113 imported/resolved cases, 51 explicit rejections and
six direct stack cases pass. Four added profile cases cover all 256 selected
Windows1252 words; four owner/rejection checks retain unconfigured stopping,
invalid-profile atomicity and late-change rejection. Expected lowercase words
use explicit independent ASCII/Latin ranges and four named exceptional capitals,
with input words bound to the primary Windows1252 mapping reference. This is
not an executed Windows API oracle.

The next replay uses unchanged prepared objects and the 1,024-record observer.
Its prefix comparison checks all 130 earlier handled records, then separately
requires the exact formerly declined call identity and a real 256-unit result
with unchanged LastError. Only that understood call outcome may change. The
new selected profile is recorded as a controlled input change, not silently
attributed to an instruction fix.

Evidence is under `Reports/local/jsnow-gta-intake-20261109/`. Keep frozen sources
unchanged during `gta-default-locale-startup-v1`. There is no GTA frame or complete
initialization yet. Full bake, Mac first-scene smoke test, private prepared
upload, phone GTA and 120FPS/max-quality/phone-power/five-hour qualification
remain separate. No USB action is needed yet.

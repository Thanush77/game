# Supported locale-name validation investigation

Historical compatibility reference,7November: the creator restored Telegram-side
heavy execution and parked native-phone expansion. The completed Mac diagnostic
resolves GetUserDefaultLocaleName and stops at IsValidLocaleName0x141816d74;
neither body ran. These reference plans are not the selected next product task.
See Docs/HALLOW-PRODUCT-FLOW.md and Docs/JSNOW-MILESTONES.md.

7 November 2026. Read-only preparation for the static IsValidLocaleName lookup
after GetUserDefaultLocaleName. No validator export is implemented here; an
actual original replay must confirm this as the next reached requirement.

The primary [IsValidLocaleName contract](https://learn.microsoft.com/en-us/windows/win32/api/winnls/nf-winnls-isvalidlocalename)
returns BOOL for whether the supplied name denotes an installed/supported
locale. This is a query against the virtual operating system's supported set,
not a request to select the user's default. No user profile is required merely
to validate a supported named locale.

Retained reference tests in ThirdParty/downloads/madeira/wine/dlls/kernel32/
tests/locale.c, test_IsValidLocaleName, accept en-US, en, es-es, de-DE_phoneb,
case/separator variants and the invariant empty string. They reject malformed
DE_de+phoneb, unsupported zzzz, NULL USER_DEFAULT and the SYSTEM_DEFAULT string.
Some old-version cases are marked broken; these are reference expectations,
not a Windows oracle executed by JSNOW. Keep that distinction in qualification.

The existing immutable NLS pack supplies987 locale rows and1,127 indexed
canonical/alias names. The read-only datetime inventory retains the independent
name-to-row source; jn_date_locale already performs bounded case/separator
normalization against the generated index. A validator can reuse this supported
set without inferring physical Windows installation or inventing locales.
Do not reuse jnd_guest_locale: it resolves default sentinels and would accept
inputs the validator must reject. Do not strip custom-sort identity and report
an unknown sort as valid merely because its base locale exists.

If the original reaches this boundary, the smallest implementation is a checked
UTF-16 guest-name snapshot, explicit sentinel handling, lookup against the
qualified supported index and a genuine BOOL result. Test actual imported and
resolved SDK calls; independent indexed names, unknown/malformed/non-ASCII
names, max-length/unterminated buffers, full pointer width, protected/unmapped
input, LastError behavior and profile independence. Preserve page/code guards,
old export addresses and current services. Compile the actual adapter for
ARM64; keep original replay bounds unchanged.

LastError details and unqualified input modes must be established from primary
contracts/reference evidence or remain explicit stops. Existing native-entry
failure classification is ABI4 for rejected callbacks; independently verify the
adapter's actual stop reason and never present the broad code as exact.

LCMapStringEx and GetCurrentPackageId are later static leads. Neither is an
actual current stop yet, and neither should receive a speculative success export.
Case conversion/collation and package identity need their own actual behavior.

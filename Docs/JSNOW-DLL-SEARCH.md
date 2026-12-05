# Process DLL search for native JSNOW

7 November 2026. The observed original GTA prefix requests
`GetProcAddress(kernel32, "SetDefaultDllDirectories")` at `0x141816ca2`.
That is a request for a function address; the title has not yet called this
function's body. Its actual search flags and directory requirements are unknown.

In simple language: a DLL is a box of functions. This Windows setting tells the
program which cupboards to look in. It must actually change which box is found;
answering “done” while ignoring the setting would send the game down a wrong path.

## Implementation and limits

`PreparedDllSearch.inc`, included by the actual Win32 backend, owns process-local
search flags and a filesystem candidate finder. The real kernel32 entry is
ordinal 56/RVA `0x1370`; earlier 55 names/ordinals/entry addresses remain unchanged.
The original executable, guest permission model and instruction-byte guards
are unchanged.

- The setter accepts the four documented APPLICATION_DIR, USER_DIRS, SYSTEM32
  and DEFAULT_DIRS flags and their combinations. DEFAULT expands to the other
  three. Zero, DLL_LOAD_DIR and other bits return BOOL 0/LastError 87 without
  changing policy. A valid request returns BOOL 1, preserves LastError, and
  replaces this process's policy. DWORD ignores the upper register half.
- Native owners configure the actual guest application and System32 directories
  before any guest API call. Both must be real directories in the installed
  sealed guest namespace. No path is invented from a host directory. Failed
  configuration changes nothing; duplicate/late configuration and replacing a
  filesystem after configuring its paths reject.
- The filesystem stage searches application before System32 when requested.
  User directories are genuinely empty: AddDllDirectory/SetDllDirectory are not
  implemented or silently accepted. Explicit search flags override defaults.
  Before a successful setter, unflagged standard Windows search explicitly
  rejects. No current-directory, PATH, host-file or network fallback exists.
- Exact catalog file index, size and canonical guest path are returned without
  fetching payload. File bytes still need normal provider validation and exact
  prepared-image admission. A directory, unsupported path, cyclic/dangling link
  or failed provider must not become a successfully loaded DLL.
- This is the filesystem stage, **not general LoadLibraryEx**. The owner must
  handle loaded modules, KnownDLLs, API sets, redirection/SxS and dependency
  context before invoking this stage. These mechanisms are not implemented by
  this addition. Simple ASCII `.dll` names and existing bounded C: paths only;
  other names/modes remain explicit stops. No references or dynamic code are
  manufactured.
- The setter remains outside the limited worker service allowlist. Backend
  process ownership, valid LastError memory, cancellation and provider read
  reentrancy are checked before policy mutation.

The general runtime still supplies an empty diagnostic namespace unless its
native owner installs/configures a real catalog. A successful policy setting
alone does not claim that any DLL was found, admitted or initialized.

Microsoft specifies the flag meanings and order in
[SetDefaultDllDirectories](https://learn.microsoft.com/en-us/windows/win32/api/libloaderapi/nf-libloaderapi-setdefaultdlldirectories)
and distinguishes earlier loader factors in
[DLL search order](https://learn.microsoft.com/en-us/windows/win32/dlls/dynamic-link-library-search-order).
Its remark about not removing default directories conflicts with observed
replacement behavior encoded in Wine's primary
[module tests](https://github.com/wine-mirror/wine/blob/master/dlls/kernel32/tests/module.c)
(`test_SetDefaultDllDirectories`: USER → SYSTEM32 → APPLICATION → DEFAULT).
This original implementation follows that tested replacement behavior. The
Wine test source is supporting behavioral evidence; we did not execute a new
independent Windows oracle on this Mac or copy Wine implementation code.

## Qualification

`Scripts/check_jsnow_dll_search.py` builds owned Windows SDK sources and runs
the actual native backend under O1/O3 ASan/UBSan and warnings-as-errors. It checks:

1. Normal imported and GetProcAddress-resolved setter calls in a source-built
   Windows executable, including invalid flags and LastError preservation.
2. All15 valid flag combinations against an independent expected-selection
   table, explicit override, empty user paths, absent files, rejected names,
   directories, link aliases/cycles/dangling targets and unchanged error outputs.
3. Two real compiled `choice.dll` files in different guest directories. Their
   actual provider bytes are selected, validated against their prepared image,
   mapped/linked and initialized by the bounded existing loader. A real guest
   indirect export call returns 11 from the application DLL or 22 from System32.
   A trusted pre-entry policy call selects the bounded prelinked set; the SDK
   setter then also executes normally. This is not dynamic guest LoadLibrary.
4. Failed reads leave output unchanged; corrupt bytes and the other prepared
   DLL's descriptor cannot pass admission. No candidate is executed merely
   because its filename matched.
5. Backend/process isolation, invalid LastError memory, forbidden worker calls,
   cancellation, immutable filesystem configuration and no provider reentry.
6. Existing real symbolic-link/provider behavior against this changed backend,
   and LLVM inspection that earlier 55 builtin exports keep their entries.
7. Actual ARM64 iOS compilation of the core/backend/prepared fixtures, separately
   from a signed app, device installation or gameplay.

Receipts are fresh directories under `Reports/local/jsnow-m6-20261107/`.
`dll-search-v1` retains a fixture helper-name collision at compilation;
`v2` retains rejection of a fixture that used the deferred-image constructor
without initializing its loader. The fixture uses the normal constructor now.
`v3` completed before the final independent expected-table/reentrancy tightening.
The current-source qualification `dll-search-v4/receipt.json` passes all six
O1/O3 check groups and the ARM64 archive compilation. It is not live Telegram
or a GTA/gameplay/device result.

## Actual original result

`gta-dll-search-startup-v1/receipt.json` finished from the unchanged original
entry under the existing 18-billion-instruction/1,500-second limits. Its diagnostic elapsed time is
775.219304125 seconds; this is not a gameplay speed/FPS measurement.

| Observation | Previous filesystem run | New DLL-search run |
|---|---:|---:|
| Native instruction-budget count | 14,500,575,549 | 14,500,575,554 |
| Interpreted instructions | 0 | 0 |
| API attempts / handled | 53 / 52 | 54 / 53 |
| Count after original rewrite entry | 16,055 | 16,060 |
| Final original address | 0x141816ca2 | 0x141816cc0 |
| Unhandled name lookup | SetDefaultDllDirectories | EnumSystemLocalesEx |

Actual call 53 is GetProcAddress at 0x141816ca2, module 0x76000000 and string
0x141ba9b60. It now returns real entry 0x76001370, with LastError unchanged 0.
Call 54 is GetProcAddress at 0x141816cc0, name0x141ba9b80
`EnumSystemLocalesEx`, and explicitly stops unsupported. The actual setter body
has not run in GTA. Its flags, application paths and future locale callback
arguments remain unknown. No new unsupported instruction or execution error
was reached before this explicit unsupported-service stop.

Fresh independent 20 function cases/377 actual function calls and five optimized
memory/code-guard cases pass. The complete 64-million and first-rewrite recorded results
match the sealed historical corrected-stack runs without projection; all 34
pre-final deep snapshots match the immediately preceding filesystem run.
`dll-search-original-transition-v2.json` compares every other first 52 API field
and checks captured clock/security-cookie arithmetic. Final RAX is the resolved
entry XOR that cookie; defined XOR parity/sign/zero/carry/overflow flags agree
(AF is undefined and not assumed). Module/name registers agree with actual API
arguments, and the guest stack contains real return address 0x141816cc6.
These checks establish bounded trace consistency, not full Windows equivalence.

The analyzer's older source is preserved under its matching receipt hash.
`dll-search-analysis-negative-v1/receipt.json` confirms corrupted clock, defined
flag and pushed-return evidence all reject. No original input/asset patch,
checkpoint restoration, skipped guest instruction, increased ceiling or
permission/stale-code relaxation was used. The count rises by five including
the next failed call; this is one genuinely passed lookup, not completed game
initialization or five new fully completed gameplay instructions.

## Next real requirement

The confirmed next request is locale enumeration. Existing data contains 1,001
non-alias entries; the current callback queue has 64 fixed records and no typed
early-FALSE enumeration mode. [The locale implementation plan](JSNOW-LOCALE-PLAN.md)
ranks data/model admission, a bounded real callback iterator, independent SDK
qualification and a later same-limit original replay. Its format inventory is
not a locale runtime or Windows oracle. No locale export/stub was published.

Original-title initialization, graphics, interactive play, extended play,
iPhone deployment and 120 FPS/battery/thermal qualification remain separate and
unverified. The Telegram range-reader entry and C provider/session ownership
are also not yet joined into a live native game session. No USB is required for
the next Mac-side compatibility work. The sole lane is released.

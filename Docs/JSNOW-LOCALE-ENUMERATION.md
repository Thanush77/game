# Real locale enumeration through native JSNOW

7 November 2026. This implements the service whose name the original GTA startup
requests at `0x141816cc0`. The fresh original run, `gta-locale-startup-v1`, now
passes that lookup and reaches CompareStringEx at `0x141816cde`: 55 API attempts /
54 handled. It has not invoked either locale or comparison function body.
Component verification and original-title execution must stay separate.

In simple language: the game asks Windows for its list of languages and regions.
JSNOW now walks an actual supported list and calls the game's own code for each
entry. The game can say “stop.” Its callback actually executes; this is not a
made-up successful response or a substituted game scene.

## Implementation

`PreparedBoolEnumeration.inc` adds a typed BOOL iterator to the checked core.
It holds one pending callback and one saved caller frame, regardless of list
length. The ordinary 64-call queue and eight-level nesting limit are unchanged.
A trusted producer supplies guest arguments, never host addresses. Every callback
uses real guest entry/RET, normal stack/home space, code permission and exact-byte
checks. Low32 bits of BOOL determine continuation. Early FALSE and exhaustion
restore the API caller's saved result. Producer failure, an overrun of its declared
limit, invalid callback code, cancellation and changed/NX instructions stop
explicitly. Accepted producer state is disposed once on completion or abandoned
session release; rejected state remains caller-owned.

`PreparedLocales.inc` supplies the concrete EnumSystemLocalesEx adapter and an
immutable supported-name model. It has separate per-invocation cursor, flags,
LPARAM and a 170-byte writable guest buffer. Callback modifications affect that
buffer, not the supported data; the next item overwrites it. Nested calls use
different active buffers. Internal allocation kind is separate from guest CRT
and process-heap allocations. Completion/early stop/cancel/error/guest exit free
native cursor and buffer ownership without executing a fake callback return.

The actual kernel32 named entry is ordinal57/RVA`0x1380`; previous56 entry values
are retained. It supports the documented input classification flags and preserves
LPARAM and LastError on successful enumeration. NULL callback/non-NULL reserved
returns FALSE/87; unsupported input flag bits return FALSE/1004. Unknown non-NULL
code targets stop through the core. The limited worker-service allowlist is not
expanded. Full locale formatting, comparison, custom/replacement locale
installation and a complete Windows NLS implementation are not claimed.

## Data and provenance

`PreparedLocaleData.inc` contains only the generated names/flags from the existing
reviewed Wine-generated locale.nls inventory: 1,001 entries, comprising 651
specific, 335 neutral and 15 alternate-sort entries. Alias records are excluded.
This runtime's set does not claim to equal every Windows version or installation.
There are no supplemental/replacement records in this modeled set; selecting
SUPPLEMENTAL alone is a genuine empty enumeration, not a fabricated locale.

The original inspector and pinned `build_jsnow_locale_names.py` generator retain
input identity and reject changed/unreviewed inventories. Qualification rebuilds
the table and compares every byte. Original executable/assets are unchanged.
Wine/Unicode/CLDR provenance and license texts are retained in
`ThirdParty/licenses/jsnow-locale-data/`. No Wine locale execution code is copied
into the new iterator/adapter. This work does not install or redistribute a game.

Microsoft specifies [EnumSystemLocalesEx](https://learn.microsoft.com/en-us/windows/win32/api/winnls/nf-winnls-enumsystemlocalesex)
and its [BOOL callback](https://learn.microsoft.com/en-us/windows/win32/api/winnls/nc-winnls-locale_enumprocex).
The SDK fixture checks real DWORD/BOOL/WCHAR layout and classification constants.
The existing Wine data/producer is a data reference; no new Windows oracle ran.

## Completed component verification

`Scripts/check_jsnow_locales.py` runs an owned SDK-compiled Windows executable
through the actual native backend. Python computes an independent ordered digest
of every UTF-16 name and flag from the pinned inventory. O1/O3 ASan/UBSan/Werror
runs check all 32 legal flag combinations and five stop positions, including
crossing the old queue boundary at65 entries, full delivery, imported/resolved
calls, nested mutable-buffer isolation and a callback with nonzero upper RAX but
FALSE low DWORD. Producer failure/overrun, queued/active cancellation, depth
limits, real guest ExitProcess, changed/NX code and foreign/worker rejection
are checked. No FPS or original-title qualification follows.

`Reports/local/jsnow-m6-20261107/locales-v2/receipt.json` records both successful
O1/O3 sanitizer runs, all 32 existing public callback-release, static TLS/loader,
namespace, unload and DLL-search/symbolic-link regression runs, and ARM64
core/backend/fixture archive compilation. The first 56 named exports retain
their exact previous entries. ARM64 compilation is not iPhone deployment.

The earlier `locales-v1` stopped after the two new groups and 30 regressions
because its runner assumed a reused symbolic-link fixture lived in the
DLL-search output directory. That failed receipt and runner are retained.
The corrected runner verifies every sealed artifact and unchanged runtime/test
source before carrying those completed results into v2; it then builds/runs
the final two regressions and compiles the ARM64 archive. The reused successes
are explicitly attributed to v1, rather than described as repeated executions.

After component qualification, original admission compares the precise new
core/header/backend regions with the sealed actual predecessor. All other
runtime bytes, original preparation/guards and independent startup checks must
remain unchanged. A fresh original-entry replay keeps18b/1500s, no patch,
checkpoint restoration, skipped instructions or increased limits. Only its
receipt may establish a newly passed original lookup or actual next boundary.
`gta-locale-startup-v1` is the completed fresh replay. Its first admission
attempt rejected the changed core/header at the preparation identity check
before any build or original execution. `locale-replay-admission-v1` preserves
that driver and failure. The check now uses the already verified exact locale
predecessor for those two dependencies; original preparation bytes, operations,
all other source identities and safety limits remain checked.

## Original result and comparison

The new original-entry run completes within the unchanged18b/1500s bounds:

| Recorded state | DLL-search predecessor | Locale continuation |
|---|---:|---:|
| Native-budget instructions | 14,500,575,554 | 14,500,575,559 |
| Interpreted instructions | 0 | 0 |
| Attempted / handled API calls | 54 / 53 | 55 / 54 |
| Original rewrite-entry counter | 14,500,559,494 | 14,500,559,494 |
| Instructions after rewrite entry | 16,060 | 16,065 |
| Final resume address | 0x141816cc0 | 0x141816cde |
| Requested name at final stop | EnumSystemLocalesEx | CompareStringEx |

Call54 is GetProcAddress(kernel32=`0x76000000`, name=`0x141ba9b80`); it returns
the real supported locale entry `0x76001380`, preserving LastError0. Call55 is
GetProcAddress with the same module and name pointer `0x141ba9b98`, whose captured
bytes contain CompareStringEx. It stops explicitly unsupported, preserving
registers and LastError instead of manufacturing a missing-export fallback.
The final RSP is`0x7000ff38`, and the actual stack contains return`0x141816ce4`.
Flags514 and encoded RAX agree with the admitted original XOR and captured
cookie. These are lookup arguments, not unknown locale/comparison body arguments.

The trace contains GetSystemInfo1, VirtualQuery12, VirtualProtect12,
GetSystemTimeAsFileTime1, GetCurrentThreadId1, GetCurrentProcessId1,
QueryPerformanceCounter1, GetProcessHeap1, EncodePointer2, GetModuleHandleW1
and GetProcAddress22. Full arguments/results and register/memory snapshots are
retained in the receipt; no EnumSystemLocalesEx body call appears.

Fresh20 function cases/377 calls and five optimized memory/code-guard checks
pass. Entire64m and first-write recorded states match the sealed corrected
baseline. All34pre-final deep snapshots match the predecessor. The common
admitted preparation retains2,920 operations and47 static unsupported records;
those records are not47 executed failures. The actual final failure is the
unsupported name lookup, not an instruction-budget, wait or repeating-loop stop.
No original bytes, instruction semantics, checkpoint or safety limits changed.
The1146.624670444seconds elapsed is diagnostic startup cost, not a frame rate.

`locale-original-transition-v1.json` independently checks the captured clock/
cookie arithmetic, two pointer encodings,21 lookup-encoding transitions,
every other field in the first53API records, final defined XOR flags/registers
and actual pushed return. `locale-analysis-negative-v1` rejects three corrupted
clock/flag/return variants. This explains the bounded trace differences; it is
not an independently executed Windows oracle or whole-program equivalence proof.

This is genuine progress past one previously blocked name lookup: five more
counted instructions with the same ceiling. Complete initialization, graphics
and a game world remain unobserved. The next ranked work and concrete data
references are in [the comparison plan](JSNOW-LOCALE-COMPARISON-PLAN.md): checked
nine-argument ABI/memory access, consistent locale/default/version selection,
then independently qualified weighted comparison. No guessed comparison or
success-only export was added. The sole lane is released; sources are thawed.

Original initialization, graphics, interactive/extended gameplay, iPhone
installation,120FPS and battery/thermal qualification remain unverified.
No iPhone connection is needed for this Mac-side implementation step.

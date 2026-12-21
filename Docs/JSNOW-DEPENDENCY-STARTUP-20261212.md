# Original dependency initialization: 11–12 December 2026

This advances the original-library compatibility dependency for GTA. It does
not demonstrate GTA gameplay. The main GTA entry has not been replayed: its
latest verified stop is still `bink2w64.dll!BinkStartAsyncThread` at
`0x140dbb7a2`. These new runs use a tiny owned process to initialize three
unchanged original DLLs in the normal loader order, on this Mac's CPU.

In simple terms, the game needs some helper libraries before it can start.
We are teaching JSNOW the exact Windows operations those helpers request.
Finding and fixing those requests makes the helpers get further; it does not
mean the game has reached its first picture.

## Contract and investigation

Rechecked Invention PDF pages 1, 2 and 9 and the current preparation checklist.
HALLOW/Telegram remains the product route, with one-time Mac preparation. The
first-scene smoke test still precedes playable package delivery. No scenery,
generic simulation, GTA Play entry, phone installation or cloud GPU was added.
The 120-FPS, ≤10% workload and five-hour heat requirements remain targets.

The existing single-library probe cannot correctly initialize Bink alone:
the exact input imports `launc.dll!launc` and `asiloader.dll!asiloader`. All
three prefer the same address. Dropping a dependency or pretending its
initializer succeeded would invalidate the result. Instead, the existing
data-only DIR64 placement maps them at `0x180000000`, `0x190000000` and
`0x1a0000000`, preserving original executable bytes and loader order.

The bounded diagnostic explicitly selects an owned command line/module path,
empty environment, ANSI 1252, en-US locale, a sealed historical Mac CPUID
profile and supported primary-only FLS/critical-section profiles. These are
diagnostic choices, not measurements of the GTA launch environment or iPhone.
The runtime ceiling stays one million native-budget units and ten seconds;
the process deadline stays thirty seconds. Budget units are not physical
instruction counts, game-frame counts or FPS.

## Implemented, independently checked changes

1. **Observed roots in relocated DLLs.** Preparation now admits bounded code
   windows only if they equal the original executable-section bytes. Existing
   provenance, root, relocation and runtime permission/byte guards remain.
   Owned tests cover execution, missing coverage, changed code and revoked
   execution permission at O1/O3 with ASan/UBSan; ARM64 compilation also passes.
   The corrected target lies on a separate page so the rejection test reaches
   the intended instruction. Three existing default preparation profiles emit
   byte-identical generated sources against the sealed previous compiler.

2. **The reached XGETBV query.** Exact `0f01d0` reads an explicitly configured
   virtual OS XCR0 of 3 (x87/SSE), after a CPU profile advertising XSAVE and
   OSXSAVE. It does not read host XCR0 implicitly or implement AVX context
   state. Unknown indexes, masks, late configuration and unsupported profiles
   stop. O1/O3 checks each cover 135 accepted states, 9 rejections and 147
   configuration checks; a read-only Intel instruction comparison and ARM64
   compilation are separate evidence.

3. **Two exact API-set contracts.** Optional, pre-dispatch mappings resolve
   `api-ms-win-core-synch-l1-2-0` and `api-ms-win-core-fibers-l1-1-1` to JSNOW's
   actual mapped kernel32 host. `LoadLibraryExW` supports this bounded route
   with NULL hFile and flags `0x800`; `FreeLibrary` balances actual acquired
   host references, retaining the process's original reference. Borrowed
   handles do not acquire references. Unknown names/flags/searches/exports and
   unowned releases remain explicit stops. Returned critical-section and FLS
   addresses invoke real existing services, with real state round trips.
   O1/O3 checks cover the new aliases, shared reference counts, isolated
   processes and rejection behavior. Existing module/catalogue checks pass.
   Primary-only FLS cleanup/worker restrictions are unchanged; this does not
   implement fiber switching or a complete Windows loader/API-set schema.

4. **The reached original indirect helper.** Actual launc execution selected
   the original `FF E0` helper at RVA `0x258f0`. Preparation preserves those
   bytes and the original fallback pointer/load-configuration metadata. The
   normal registered-target, return-frame and byte/permission checks still
   run. No game pointer or protection check is patched. The retained export
   at RVA `0x1020` gained explicit byte-guard metadata; its effects did not
   change. The strict admission comparison rejects unrelated changes.

5. **The reached memory-indirect tail jump.** Original launc subsequently
   stopped at `0x1900166a2`, bytes `48ff25f7fc0000`. The referenced data cell is
   not an import-table slot. Preparation now lowers only canonical
   `48 FF 25 disp32` through the existing checked eight-byte memory read and
   indirect jump. It never guesses the stored target. Existing import-table
   tails remain on their stronger binding-check path. Other prefixes remain
   unsupported by this addition. Owned O1/O3 sanitizer runs pass ten modes
   each: positive/negative displacements, actual API invocation, missing code
   coverage, changed bytes, non-executable code, unreadable pointer, damaged
   return, unregistered gate, unprepared code and post-map pointer mutation.
   ARM64 compilation passes. Regeneration changes seven canonical tail
   descriptions only; the other operation effects and image metadata match.

Microsoft's [API-set loader description](https://learn.microsoft.com/en-us/windows/win32/apiindex/api-set-loader-operation),
[LoadLibraryExW](https://learn.microsoft.com/en-us/windows/win32/api/libloaderapi/nf-libloaderapi-loadlibraryexw),
[FreeLibrary](https://learn.microsoft.com/en-us/windows/win32/api/libloaderapi/nf-libloaderapi-freelibrary)
and [GetModuleHandleW](https://learn.microsoft.com/en-us/windows/win32/api/libloaderapi/nf-libloaderapi-getmodulehandlew)
define the host/refcount distinctions used here. Intel's
[Volume 2A, JMP and RIP-relative addressing](https://cdrdv2-public.intel.com/929353/253666-093-sdm-vol-2a.pdf)
defines the ordinary instruction behavior. References guide implementation;
they do not validate this entire library against Windows.

## Observed original-library progress

Receipts are under `Reports/local/jsnow-bink-initializer-20261211/`.
Every row below is the owned-root diagnostic, not the original GTA entry.

| Observation | Native-budget units | API counter | Actual boundary |
|---|---:|---:|---|
| chain-observation-v1 | 173 | 4 | XGETBV at `0x190012ffe` |
| chain-observation-v2 | 237 | 5 | synchronization API-set LoadLibraryExW |
| chain-observation-v3 | 269 | 6 | missing prepared helper `0x1900258f0` |
| chain-observation-v4 | 328 | 8 | fibers API-set LoadLibraryExW |
| chain-observation-v5 | 360 | 9 | non-IAT RIP-relative tail at `0x1900166a2` |
| chain-observation-v6 | 466 | 12 | unprepared original initializer `0x19001a118` |
| chain-observation-v7 | 480 | 12 | next original initializer `0x19001a164` |
| chain-observation-v8 | 486 | 12 | uncovered direct callee `0x190016a64` |
| chain-observation-v9 | 520 | 12 | next initializer `0x19001ee28` |
| chain-observation-v10 | 542 | 12 | next table initializer `0x19001a150` |
| chain-observation-v11 | 564 | 12 | critical-section wrapper `0x19001ec98` |
| chain-observation-v12 | 2,362 | 46 | allocation initializer `0x190021b84` |
| chain-observation-v13 | 9,273 | 120 | missing GetCommandLineW at `0x19001e661` |
| chain-observation-v14 | 11,134 | 129 | unsupported `F2 73 17` at `0x190025698` |
| chain-observation-v16 | 11,138 | 129 | unsupported `F2 C3` at `0x1900256bf` |
| chain-observation-v17 | 11,209 | 131 | unsupported `F2 75 12` at `0x1900123c7` |
| chain-observation-v18 | 12,734 | 134 | localization API-set LoadLibraryExW at `0x19001e9ab` |
| chain-observation-v19 | 17,657 | 144 | `LOCK XADD [RDX], EAX` at `0x19001dcbd` |
| chain-observation-v20 | 17,862 | 146 | InitializeSListHead at `0x19001299f` |
| chain-observation-v21 | 17,896 | 146 | original C initializer `0x19001c92c` |
| chain-observation-v22 | 18,233 | 150 | next original C-table entry `0x190022c0c` |
| chain-observation-v23 | 18,357 | 151 | GetModuleFileNameW at `0x19001da7c` |
| chain-observation-v24 | 18,438 | 152 | exact kernel32 LoadLibraryExW at `0x19001e9ab` |
| chain-observation-v26 | 18,457 | 153 | GetProcAddress for AreFileApisANSI at `0x19001ea60` |

All rows map/link/schedule the complete graph successfully. No row above
completes dependency initialization (`loaderInitialized=0`, attached mask 0).
V6 passes the memory-tail stop and actually invokes FlsAlloc with callback
`0x19001446c`, receiving slot 1. It then resolves FlsSetValue and successfully
stores `0x190034220` in that slot. All twelve API records are handled. The
later stop is a checked jump through the same original helper to an uncovered
function at `0x19001a118`, with RAX holding that exact target.
The v5 trace contains nine actually handled API records, no overflow, and a
real `FlsAlloc` address returned by GetProcAddress. The dynamically resolved
InitializeCriticalSectionEx call has no IAT binding index; its registered
target is nevertheless handled. A sentinel binding index must never be used
as an array index or counted as an unimplemented API.

The first four handled calls initialize a security cookie using real process/
thread identifiers and time/counter values. Later calls resolve the exact
contracts and function addresses, and initialize an actual critical section
at `0x190034308` with spin count 4000/flags 0. The final v5 registers include
RAX `0x760011b0` (FlsAlloc), RCX `0x19001446c` (candidate callback) and
RSP `0x7000fe88`. This is consistent with resolving a function and preparing
to dispatch it. Changing addresses alone would not prove correctness. The
complete arguments/results and terminal byte snapshots remain in raw receipts.

## Command line, prefixed control transfers and state investigation

The reached `GetCommandLineW` now returns a stable, process-owned, read-only
UTF-16 snapshot of the explicitly supplied raw ASCII line, preserving quotes,
spaces, tabs and NUL. The profile accepts at most 1,023 ASCII bytes; general
Unicode launch input remains unsupported. The snapshot stays independent of
writable ANSI/CRT cells. Unknown launch state and exhausted storage stop;
guest writes/free/reallocation are rejected. O1/O3 ASan/UBSan each pass five
raw-input cases and thirteen rejections, plus existing ANSI command-line,
API-set and module checks. ARM64 compilation passes separately. Ownership and
lifetime follow Microsoft's
[GetCommandLineW contract](https://learn.microsoft.com/en-us/windows/win32/api/processenv/nf-processenv-getcommandlinew).

V14 receives that string and performs real code-page 1252 queries and a
256-byte MultiByteToWideChar conversion. Its next stop, `F2 73 17`, is JAE in
the original stack-check helper. Only canonical `F2 73 disp8` is admitted;
the runtime requires explicitly configured XCR0=3 before ordinary branching.
Unknown MPX state or enabled bounds state stops. V16 then restores the
helper's R10/R11 and stack pointer before the reached `F2 C3` near return.
That exact encoding now uses the same inactive-MPX prerequisite and the
existing checked return-frame/target path. Other prefix forms stay unsupported.
Intel's [Volume 1, Appendix E.4/E.5.3](https://cdrdv2-public.intel.com/843827/253665-sdm-vol-1-dec-24.pdf)
specifies the inactive state and prefixed control behavior. Neither addition
patches original instructions or skips a protection check.

Final combined qualification is
`jsnow-bnd-jae-20261212/qualification-v5/receipt.json`: O1/O3 each pass 130
accepted JAE states/six rejections, 65 accepted return states/six rejections,
and existing XGETBV checks. Read-only Intel comparisons cover 64 JAE and 64
return states. Four generated/runtime-test units compile for ARM64 iOS.
These are instruction results, not game or phone performance results.

V17 returns through the original helper, performs a second 256-byte conversion
and successfully calls GetStringTypeW for 256 UTF-16 characters. It stops at
canonical `F2 75 12` (JNE), not a failed API or execution budget. The same
inactive-MPX prerequisite now covers exact `F2 75 disp8`, using the ordinary
ZF condition and signed target. `jsnow-bnd-jne-20261212/qualification-v1`
passes O1/O3 with 130 accepted states/six rejected states each, 64 read-only
Intel comparisons, ARM64 compilation and the existing prefix regressions.
`chain-prepare-v19` changes exactly two prior F2 JNE stops and adds 77 reachable
descriptions (14,914 total under the unchanged 16,384 cap). The second changed
site was statically reachable; it is not separately claimed executed.

The API counter includes core built-ins as well as backend calls. V13 has
117 backend records (116 handled, then the missing wide command-line API)
and a three-call core counter gap; v14 has 126 handled backend records and
the same gap, without trace overflow. V16 adds bounded per-step core tracing
and directly reconciles all 129: 126 backend records plus three core
GetStdHandle requests at `0x19001cced`, for stdin/stdout/stderr. The owned
diagnostic supplies its existing stdout capability, not a complete Windows
console. Earlier receipts are not rewritten to invent missing snapshots;
the normalizer explicitly marks any unreconciled historical counter gap.
V17 similarly reconciles 131 as 128 backend records plus three core built-ins.
V18 reconciles 134 as 131 backend records (130 handled, then the explicit
unsupported localization contract) plus those three built-ins. The actual
UTF-16 name is `api-ms-win-core-localization-l1-2-1`, hFile is NULL and flags
are 0x800. This is normal API-set routing, not a need to patch original code.

V12 reaches original allocation initializer `0x21b84..0x21c29`, whose 165-byte
extent matches `.pdata`. Preparation v15 emits 45 additional descriptions,
then its Python list/set comparison fails. It remains INCOMPLETE. Independent
v16 admission verifies those already-generated artifacts against original
bytes, prior effects, metadata allowlist and unit seals. Observations v13/v14
use that admitted preparation, rather than skipping its initializer.

Later original initialization changes four of the 34 cookie-table words.
The observer records 34 initial writes at `0x19001ee4e` and four later XCHG
writes at `0x19001ea8a`, without overflow. The source-bound
`initializer-word-write-audit.json` decodes the latter using the original
rotate/XOR sequence and matches same-run GetProcAddress targets for
InitializeCriticalSectionEx, FlsAlloc, FlsGetValue and FlsSetValue. Thirty
cookie words and the first initializer's stored pointer remain correct.
This explains those earlier observed state changes; it does not prove
whole-function Windows equivalence. Later LCMapStringEx resolution adds a
fifth cached pointer, leaving 29 cookie words in v20 and subsequent runs.

`defined-api-prefix-comparison-v2.json` verifies that previously handled
backend prefixes retain their route, symbol and defined register arguments:
116 records from v13 to v14, then 126 from v14 to v16 and v16 to v17. This
does not compare nondeterministic timer/identity results, undefined registers,
unrecorded historical built-ins, or fifth/sixth stack arguments. Those limits
remain explicit; this comparison is not a Windows behavior oracle.

Qualification v1 mistakenly marked the owned process fixture as a DLL; v2
omitted the existing compiler's `completed=1` accounting field from expected
state. V3 corrects those tests. The first return test expected BUDGET after a
root return, while the existing runtime correctly reports OK/exit; v5 fixes
that expectation. No production guard was relaxed for these harness errors.
Observation v15 compiled a changed descriptor under a new name but retained
the old numbered link object. The registered-target guard correctly stopped
at `0x1900256b2`. `rejected-observation-v15-audit.json` excludes that run as
evidence for the new graph. V16 links both changed units at their real
numbered positions and checks all replacements before execution. Raw failed
attempts remain retained.

## Localization and the reached atomic reference count

An independent pre-dispatch opt-in maps only exact
`api-ms-win-core-localization-l1-2-1`, with optional `.dll` and case folding,
to the actual existing kernel32 host. It uses the same acquired-reference
counter as the earlier synch/fibers aliases. The existing LCMapStringEx
implementation is unchanged. Unknown names, versions, search flags, foreign
state, unowned frees and unimplemented exports remain stops. This is a bounded
schema choice, not a physical DLL or complete Windows-version mapping claim.
Microsoft's [API-set list](https://learn.microsoft.com/en-us/uwp/win32-and-com/win32-apis)
documents LCMapStringEx in this contract's historical versions.

`jsnow-localization-api-set-20261212/qualification-v1` passes 25 backend calls
and fourteen rejected cases at both O1/O3, including actual nine-argument
LCMapStringEx uppercase conversion through the resolved function, LastError,
shared references and process isolation. Existing wide/ANSI command-line,
fibers and module checks also pass. ARM64 compilation is separate evidence.
V19 then actually loads the alias, resolves LCMapStringEx and uses it for four
256-character lower/uppercase operations, with real WideCharToMultiByte
conversions. All 141 backend records are handled; three built-in calls bring
the counter to 144. Attachment is still incomplete.

The next original instruction is exactly `F0 0F C1 02`, with RDX
`0x190033310` and EAX `0xffffffff`. It atomically adds to a four-byte reference
count, returns the previous value in zero-extended EAX and sets addition flags.
The compiler's existing exact RCX form now also admits this exact RDX form,
with identical private-image/stack/heap restrictions, alignment, checked read
and write permissions, object bounds, and sequentially consistent atomic
operation. Other encodings remain unsupported. The original namespace binds
image bounds to the actual auxiliary DLL. Intel's
[XADD definition, Volume 2D](https://cdrdv2-public.intel.com/858449/334569-088-sdm-vol-2d.pdf)
specifies the value exchange, sum, flags and atomic prefix.

`jsnow-locked-rdx-xadd-20261212/qualification-v2` uses 512 Intel vectors;
O1/O3 each match 1,536 complete CPU/memory cases and reject ten bad addresses.
Sixteen other encodings are rejected; the existing RCX lowering is identical
to its sealed prior source. Four hand-assembled owned PE programs check the
full preparation/runtime path for success, null, unaligned and external
addresses. ARM64 compilation passes. These PE fixtures are explicitly owned
raw programs, not a Windows SDK compilation or a Windows-process oracle.
V1 passed the native cases but its historical cross-compiler path was absent;
that failure remains retained. No compiler download or game file alteration
was needed. Original regeneration v20 changes only the reached atomic stop,
adding 25 descriptions (14,939 total under the same 16,384 static limit).

## Evidence, retained failures and remaining work

### Empty queue header and the next C initializer

V20 passes the exact RDX atomic reference-count operation and reaches
`InitializeSListHead` at `0x19001299f`, with RCX `0x1900341b0`. The address is
16-byte aligned. Its old zero bytes are not evidence that a no-op would be
correct. The API must actually initialize a potentially non-empty header.

An explicit pre-dispatch, once-only `modern_slist` profile now selects JSNOW's
contemporary x64 opaque-header representation: depth, sequence, next pointer
and reserved bits start empty. It validates the complete aligned 16-byte
writable guest object, then clears it. The VOID API invents no success code
and preserves registers and LastError. Unknown profiles, invalid/misaligned,
read-only, unmapped, short and freed objects stop before any write. Queue
push/pop/flush/depth APIs remain unsupported.

Microsoft's [API contract](https://learn.microsoft.com/en-us/windows/win32/api/interlockedapi/nf-interlockedapi-initializeslisthead)
describes an opaque header and no return value. Its current
[SDK x64 layout](https://github.com/microsoft/win32metadata/blob/main/generation/WinSDK/RecompiledIdlHeaders/um/winnt.h)
exposes HeaderX64. This explicit representation choice is not a claim that
every Windows version returns the same raw bytes: Wine's legacy Header16
selector differs, and no native Windows differential run occurred. The
reference record preserves that distinction. Invalid-pointer cases are
explicit runtime stops, not a claim to reproduce native exception delivery.

`jsnow-slist-head-20261212/qualification-v1` passes at O1/O3 under ASan/UBSan:
130 initialized/repeated cases and 16 rejected invocations each, starting
from arbitrary old bytes and checking adjacent bytes, LastError, process
ownership, page protection and exact heap-object bounds. Existing wide/ANSI
command-line, localization, FLS and builtin-module checks pass. Runtime and
test compile for ARM64 iOS; that is not phone execution. The preceding
baseline correctly rejected the missing export before implementation.

V21 executes the real initializer call, then reaches an unprepared original
C initializer through the original `FF E0` helper: target `0x19001c92c`.
The original `.pdata` gives its exact 287-byte extent ending at `0x1ca4b`.
`chain-prepare-v21` adds 71 descriptions (15,010 total), retaining all prior
operations exactly. V22 then executes it, making a real 4 KiB heap allocation
and initializing three critical sections before reaching the next table
entry, `0x190022c0c`. No allocation result, initializer return, table pointer
or branch was patched. Remaining source-bound C-table coverage is tracked
separately from observed completion.

The observed C table is `0x263d8..0x263f8`, with eight-byte entries. Its
original loop uses RBX as its cursor and RDI as its end. Original table bytes,
their DIR64 before/after records, exact loop instructions and `.pdata`
extents justify preparing the two remaining functions (23 and 112 bytes).
The reached wrapper's direct callee at `0x1e28c` was already prepared and
is reused. `chain-prepare-v24` adds 40 descriptions (15,050 total under the
same 16,384 cap), retaining previous supported effects. This is static
coverage, not a claim that both functions completed.

V23 reaches GetModuleFileNameW through the existing original callee, with
hModule=NULL, output `0x7000fc60` and capacity 261 WCHARs. All preceding
services remain handled. The owned process path is explicitly configured;
it must not be replaced with this Mac diagnostic's physical path or GTA's
guessed launch arguments. The wide module-path implementation extends the
existing ASCII identity contract to UTF-16 with real buffer/truncation
semantics. It validates the complete actual output extent before writing,
handles unaligned guest output, and preserves the explicitly selected spelling.
Non-primary handles, unknown identity, zero capacity and unsupported identity
forms remain stops. O1/O3 each pass 100 copies and 35 rejected cases, alongside
the existing ANSI, SList, command-line, API-set and module checks; ARM64
compilation is separate evidence. V24 returns 26 WCHARs for the owned path,
then actually requests UTF-16 `kernel32`, NULL hFile and flags 0x800.

The separate, pre-dispatch kernel32-load profile now accepts only that already
mapped builtin host, with optional `.dll` and case folding. It does not search
files, manufacture another DLL or skip any original initializer. Acquired
references share the existing API-set host counter; borrowed lookups acquire
none, paired frees retain the initial mapped builtin. Default-off, unknown
names/flags/exports, malformed guest strings and foreign-state requests remain
stops. O1/O3 each pass 48 calls including 32 rejections and actual invocation
of the returned stateful lock function; coupled regressions and ARM64
compilation pass. A read-only review found no concrete correctness issue.

V26 actually handles that host load and reaches GetProcAddress for
`AreFileApisANSI`. Its 153-counter total reconciles 150 backend records (149
handled) plus three core calls, without overflow. Dependency attachment is
still incomplete. Observation v25 never ran: a driver inserted a compiler
define before `clang` in the `xcrun` command. The corrected driver uses a fresh
v26 output and preserves the failed receipt. No execution budget was raised.

The C-table driver has two rejected preflight versions: v22 read volatile R8
instead of cursor RBX; v23 placed a final-set assertion inside the table loop.
Both stopped before generating code or running a guest. Their rejected drivers
and receipts remain. V24 checks the real preserved cursor and exact original
loop, and verifies that the direct callee already exists rather than adding
duplicate coverage. No runtime or guest register was changed to fit a test.

Qualification directories:

- `jsnow-relocated-roots-20261211/qualification-v3` and
  `default-compatibility-v1`.
- `jsnow-xgetbv-20261211/qualification-v1`.
- `jsnow-synch-api-set-20261211/qualification-v2`.
- `jsnow-fibers-api-set-20261212/qualification-v1`.
- `jsnow-bink-initializer-20261211/guarded-tail-qualification-v3`,
  `rip-tail-qualification-v3` and `chain-prepare-v6`.
- `jsnow-wide-command-line-20261212/qualification-v1`.
- `jsnow-bnd-jae-20261212/qualification-v5`.
- `jsnow-bnd-jne-20261212/qualification-v1`.
- `jsnow-localization-api-set-20261212/qualification-v1`.
- `jsnow-locked-rdx-xadd-20261212/qualification-v2`.
- `jsnow-slist-head-20261212/qualification-v1`.
- `jsnow-wide-module-path-20261212/qualification-v1`.
- `jsnow-kernel32-load-20261212/qualification-v1`.

Earlier failed harness attempts are retained: a missing link unit, a
shared-page rejection fixture, a wrong regression folder, a nonexistent test
CPU member, an owned raw-byte offset, and an API count omitting the owned
root's ExitProcess. Original preparation v4's comparison rejected the two
new guard metadata fields; the narrower v5 admission verifies their exact
meaning without regenerating or changing their artifacts. RIP-tail v1 revoked
a shared data page too early; v2 expected a memory-read target value that the
existing ACCESS convention does not report. Both corrected tests retain the
same production runtime guards.

Original observations v4/v5 completed, then their Python formatters failed
on a dynamic binding sentinel and a macro looked up in the wrong header.
Historical receipts are not rewritten. `summarize_chain.py` verifies the raw
observation against its receipt and archived source hashes before naming calls;
`chain-observation-v5-normalized.json` preserves the historical formatter
failure and the valid guest result separately. No repeated guest run was
needed to fix that formatting.

The reached initializer is exactly seventeen original bytes: LEA of a local
address, MOV storing that pointer, MOV AL,1 and RET. `chain-prepare-v7` adds its
four guarded instruction descriptions and preserves every previous operation
exactly. Its input/placement/imports/permissions and execution limits remain
unchanged. V7 actually returns from that initializer; v8's bounded read-back
finds its expected stored pointer `0x1900331a0` at `0x190034540`. The observer
checks that these terminal reads leave guest CPU state unchanged.

The next observed function has a 61-byte original `.pdata` extent
(`0x1a164..0x1a1a1`). `chain-prepare-v8` preserves all prior operations and adds
its body plus five explicit uncovered direct-callee stops. V8 reaches the
first one. Those five unconditional direct callees contain only checked
MOV-to-global and RET operations, with exact original lengths 8/8/29/8/8.
`chain-prepare-v10` prepares them together, replacing exactly five uncovered
placeholders and adding eight other instructions. All previously supported
operations match exactly; the result has 14,444 descriptions under the same
16,384 static cap. The five calls are statically justified by the observed
caller, not each claimed observed before the next run. The interrupted v9
preparation remains INCOMPLETE: it was stopped to correct the immediate
observation binding before admission. No generated artifacts from v9 are used.

V9 executes the five direct callees and reaches a 49-byte initializer whose
original `.pdata` bounds are `0x1ee28..0x1ee59`. V10 executes that initializer,
including its existing checked REP STOSQ lowering. The terminal read-back
contains 34 of 34 words matching the same run's source cookie word at
`0x190033028`; the first initializer's stored pointer also remains correct.

The observed loop at `0x1eee5..0x1eefe` reads the first pointer of each 16-byte
record, calls the original helper, tests AL and advances the cursor to the
observed end. `chain-prepare-v12` admits eight remaining original primary
initializers from that exact table (387 code bytes). Seven extents match
original `.pdata`; the remaining original leaf is exactly `B0 01 C3`.
Original table pointers and their actual DIR64 before/after records verify in
`initializer-table-admission-audit.json`. No cleanup slot, initializer result
or new behavior is invented. Some existing operations gain explicit byte-guard
metadata only; their effects stay identical. V11 reaches an uncovered wrapper
at `0x19001ec98` with its real arguments: critical section `0x190034960`,
spin count 4000 and flags 0.

`chain-prepare-v14` adds one bounded static direct-call layer from those table
bodies: six original `.pdata` functions, 237 additional instruction descriptions,
replacing six uncovered stops. All other old records match exactly. The result
has 14,783 descriptions under the unchanged 16,384 cap. This is static coverage,
not six claimed completed calls. V13 was rejected at preflight before preparing:
its expected set mistakenly included a nested callee, outside that one layer.
The failed driver and explicit preflight record are retained.

`defined-api-prefix-comparison-v1.json` compares observations v5–v10: earlier
handled API route/name/symbol/defined-register-argument prefixes are identical.
It does not compare undefined volatile registers, timer payloads or prove full
Windows equivalence. Next: inspect the run through the table/direct-call layer
and implement further reached behavior only when expected behavior is established.
Public CreateThread, suspended-start/resume counts, thread handles/lifetime,
DLL/TLS notifications and blocking synchronization are still major dependencies
of Bink's original call. Internal serialized workers are not public Win32
threads; CreateSemaphoreA already exists and must not be re-added as a stub.

Milestones remain separate: dependency/startup execution, full game
initialization, graphics initialization, interactive gameplay, extended
gameplay, iPhone deployment, then FPS/workload/battery/thermal qualification.
None of the last six is completed by these diagnostics.

Only completed, rebuildable `original-chain-probe` executables from v1–v7 were
removed to recover 2,368,279,840 bytes. `completed-probe-cleanup.json` records
each verified receipt hash, file hash and size. All original inputs, raw logs,
receipts, source snapshots, object caches and application/account/save data
remain. The historical executable hashes describe artifacts at run time;
those seven binaries are intentionally no longer retained.

A second exact cleanup removes only completed, sealed rebuildable probe
executables v8–v13, recovering another 2,036,666,360 bytes. Its per-file hashes,
sizes and receipt hashes are in `completed-probe-cleanup-v2.json`. Raw logs,
receipts, sources, object caches, original files and app/account/save data
remain. Subsequent equally bounded cleanup v3 removes v14–v18 probe executables
(1,706,533,264 bytes), and v4 removes v19–v21 (1,025,544,768 bytes). All four
cleanup receipts retain per-file hashes and prior execution-receipt hashes.
Total removed is 7,137,024,232 logical file bytes, not a claim of identical
physical APFS recovery. Newer observations and all source/object caches remain.

## Ordered next gates

| Priority | Concrete requirement | Current behavior | Smallest correct next work and independent check |
|---|---|---|---|
| 1 | Complete original DLL initialization | Real execution reaches additional uncovered code; no successful attach yet | Admit only justified original coverage, retain exact prior effects, then inspect the actual next stop; qualify any new instruction/API against a reference and rejected cases |
| 2 | Run the original Bink worker request | Main GTA still stops at BinkStartAsyncThread | Implement actual public thread creation/lifetime, suspend/resume and blocking-wait semantics as reached; owned programs must prove scheduling, state visibility, teardown and rejected handles before GTA replay |
| 3 | Honor callback/cleanup requirements | Primary-only FLS deliberately stops before unsupported cleanup/worker behavior | Establish required callback ordering and lifetime, then execute actual callbacks with owned multi-slot/thread cases; never force allocation failure to skip them |
| 4 | Complete original game and graphics initialization | No original GTA frame | Continue source-bound main-entry execution only after dependencies qualify; verify real renderer/device/resource/draw behavior independently |
| 5 | Deliver real interaction and persistent state in HALLOW | No original-title Play entry | Verify game input, audio, vehicles/characters/world state and save restoration, then first-scene/package/Telegram/HALLOW delivery gates |
| 6 | Qualify the requested phone experience | Unmeasured for GTA | Separate unique native/presented frames and total app CPU/GPU/Neural Engine usage, battery and sustained five-hour temperatures/throttling; preserve quality while profiling actual bottlenecks |

These are dependencies, not a claim that six isolated patches finish GTA or
that compatibility fixes guarantee the final performance targets.

The separate retained checked-interpreter native app has broader Windows/DXMT
coverage and historical original intro/loading output. Its first qualified
graphics-continuation successor run is the current immediate phone experiment;
the recovery, changed development-signing identity/memory allowance and actual
preparation boundaries are tracked in
[the native recovery report](JSNOW-NATIVE-RECOVERY-20261212.md). Neither that
engine's historical presents nor this engine's startup counters may be reported
as newly qualified gameplay, combined FPS or universal AAA compatibility.

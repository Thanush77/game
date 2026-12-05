# GTA startup: its own executable path

10 November 2026 (IST). The original GTA entry has passed the reached LOCK
XADD instruction. Its next request is `GetModuleFileNameA(NULL, buffer, 260)`
at `0x14180901e`; the observed writable buffer starts at `0x142f764f0`.

In simple terms, GTA asks, “what is my full filename?” JSNOW needs to answer
from its own virtual Windows loader identity, rather than give GTA the Mac's
path or guess a path from the raw command line.

## Defined implementation

The trusted owner explicitly sets an ASCII C: primary-image path before any
guest API invocation. The path keeps its exact spelling/case, has at most 259
bytes, and must match the already selected program's basename. Invalid or late
configuration changes nothing. This is loader identity; it creates no virtual
file or dependency, and does not read a physical Windows installation.

`GetModuleFileNameA` admits NULL or the actual main-image base. It checks the
bytes it will really write and the thread's LastError storage before copying.
A sufficient buffer receives the complete NUL-terminated path and its length
excluding NUL; modern success sets LastError to zero. A short nonzero buffer
receives capacity-minus-one bytes and a NUL, returns capacity and sets error122.
DWORD size arguments ignore their upper register bits. Unrelated CPU state,
surrounding memory and rejected outputs stay intact.

Unknown/DLL handles, zero-size/version-specific errors, Unicode, alternate
drives, extended/UNC paths, ambiguous path components and output aliasing
LastError remain explicit unsupported modes. There is no guessed success or
host pointer/path exposure. The native ARM64 path uses the same checked core.

The independent source-built Windows fixture uses real imported SDK functions
and the mapped kernel32 export/GetProcAddress path. Each O1/O3 ASan/UBSan build
passes three complete fixture executions, 15 full-state direct cases, 12
rejected calls and 23 configuration controls. It covers exact/short/one-byte
buffers, case retention, the maximum path, upper DWORD bits, read-only/null/
overflow pointers, corrupt LastError state, process isolation and late changes.
The existing raw command-line checks and five core guards pass. Partial iOS
ARM64 compilation passes; this is not an installed GTA phone runtime.

Evidence: `Reports/local/jsnow-gta-intake-20261109/module-filename-v1/` and
`module-filename-before-v1/`. The former retains exact current sources, both
sanitized logs, original SDK PE, prepared code, the intentional diff and ARM64
archive. No independent Windows execution of GTA or this fixture is claimed.

## Original-entry continuation

`gta-module-filename-startup-v1` completes in 620.637 seconds. It uses the
same original executable, prepared code, byte/execute guards and existing
18-billion-unit / 1,485-second observation / 1,500-second process limits. The
owner explicitly selects virtual loader path `C:\GTA5\GTA5.exe`: a new controlled
input, not a path observed from Windows or borrowed from the Mac. The raw launch
line, locale and environment remain unchanged.

Actual call 144 at `0x14180901e` returns 16 / error 0 for the observed NULL
module and 260-byte buffer. All 143 earlier backend records and representative
states match under the retained clock/cookie conditions; five altered evidence
cases reject. `module-filename-transition-v1.json` binds the comparison.
The total is 14,500,590,169 native-budget units, 147 dispatches and 144 backend
records: 42 more units and one additional handled record. Dispatch count stays
147 because the unaccepted import was already counted at the previous stop.

The next actual stop is CODE_CHANGED at `0x1418133b0`, whose captured bytes begin
`8b d1 41 b9 04 00 00 00 45 33 c0 33 c9 e9 72 ff ff ff`. The original caller
entered another startup helper with RCX = 0x47. These instructions arrange
arguments and jump back to `0x141813334`; the surrounding candidate code tests
character-table bits. That is consistent with classifying a command-line
character, not evidence of a game world or completed CRT initialization.

`gta-primary-argument-model-v1` supplies a 512-byte bounded model view starting
at `0x141813330`. The 32 newly captured bytes match exactly at offset 128.
Its generic anchor check refers to the older `0x14382abbb` reference; the new
preparation separately checks this current capture and offset. The other 480
bytes are unexecuted candidates requiring live instruction/execute guards.

`gta-primary-argument-code-v1` adds that containing window, retains unchanged
instructions outside it, and inherits 2,825 byte-identical qualified projection
functions. Partial discovery is 4,743 instructions. The static INT 29 fail-fast
path remains an explicit unsupported stop; it has not been shown taken or
silently skipped.

That original-entry run completes in 595.091 seconds at 14,500,591,166
native-budget units, 174 dispatches and 171 backend records. It passes this
helper, handles 27 further Windows calls and reaches CODE_CHANGED at
`0x141809277`. Relative to the previous run that is 997 more units and 27 calls.

Its **raw receipt remains INCOMPLETE** because the old report compared a returned
frame's stack cell as though it still held a cookie. Its terminal value is 4,
matching a later captured API shadow-space word. Nothing requires a returned
frame's old contents to survive normal stack reuse. Native output, original game
and raw receipt remain unchanged.

`primary-argument-transition-v2.json` separately reproduces that exact historical
assertion, checks the actual global cookie against independent clock/cookie
arithmetic, verifies the literal prologue and call-time RAX, and compares all
144 prior records and representative states. Six altered evidence cases reject,
including wrong RAX/global/prefix/limits. A synthetic condition case shows that
a retired outer slot need not retain its old word. Actual artifact hashes still
bind every raw byte; no real evidence is edited for that condition fixture.
This repairs reporting, not guest behavior.

The next actual 32-byte capture anchors a 1,024-byte candidate view at
`0x141809277`. `gta-argument-cleanup-code-v1` retains unchanged earlier semantics
and 2,825 exact projection functions; partial discovery is 4,847 instructions.
Its static INT3 stop stays explicit. `gta-argument-cleanup-startup-v1` owns the
sole next lane, with the qualified global-cookie comparison and unchanged
original entry, owner path/locale/environment/files and safety limits.

Startup, full initialization, graphics, interactive gameplay, phone deployment
and performance/thermal qualification stay separate.

## Actual next read boundary

`gta-argument-cleanup-startup-v1` completes in 644.955 seconds with
14,500,592,372 native-budget units, 202 dispatches and 199 handled backend
records. `argument-cleanup-transition-v1.json` verifies the previous 171 records
and 34 representative states, plus six altered-evidence controls. The advance
is 1,206 units and 28 handled calls. No instruction ceiling was increased.

The actual stop is JN_PREPARED_ACCESS at `0x1418081f1`, original bytes `48 8B 10`
(`MOV RDX,[RAX]`). RAX is `0x72001ff0`, RBX `0x72001fe0`; eight bytes were
requested. Surrounding original code performs aligned word-wise string
scanning. This alone does not establish whether the pointer/data are correct,
the allocation has ended or the checked access reaches padding.

`heap-observer-v1` qualifies an offline diagnostic translation unit that includes
the unchanged private runtime source. It records at most 256 allocation rows
and six 128-byte native heap ranges after guest execution stops. Guest read
admission is recorded separately; raw padding is not made readable. O1/O3
ASan/UBSan runs retain process-heap and core regressions, reject invalid/output
alias cases and compare the whole owner and backing heap before/after capture.
No observer is added to the shipping engine or called by guest code.

`gta-heap-observation-v1` restarts the identical original entry/profile/safety
limits with compiled translation objects reused by hash. Only after its normal
result is printed does it record this read-only snapshot and compare the guest
CPU. The required next evidence is the actual allocation identity, bytes/NUL
position and source provenance. The replay is active; no runtime semantics,
original asset, requested-size check or memory permission is changed.
The selected [one-time preparation / Telegram / native HALLOW path](JSNOW-GTA-PREPARATION.md)
remains unchanged.

Behavior references: [Microsoft GetModuleFileNameA](https://learn.microsoft.com/en-us/windows/win32/api/libloaderapi/nf-libloaderapi-getmodulefilenamea)
and [Wine's original module tests](https://github.com/wine-mirror/wine/blob/master/dlls/kernel32/tests/module.c).
They define/check the API contract; they do not establish JSNOW gameplay.

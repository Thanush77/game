# M3 prepared Windows executable

## Real DirectX game preparation, 4 November

The real small DirectX game now plays on iPhone with creator-confirmed controls
and Exit. Current prepared input33809instructions; current device build
20261104130210/PID22740. Manual233330957native/0interpreted instructions and
4683actual GPU frames. Canonical evidence:
`Reports/local/jsnow-m5-20261102/directx-game-device-receipt-v1.json`.
This is the bounded M5 game demonstration, not AAA120 or long-heat qualification.

Trainraider/Pong's source-built Windows PE (original gameplay/rendering retained;
portable build adaptations recorded separately) is prepared as independent
512-instruction native groups. Resource trees, load configuration/guard target
pointers, relative-switch bounds and callback continuations are checked. The
diagnostic maximum is explicitly selectable up to65,536instructions, default
8,192. Unrecognized indirect targets and unsupported instructions remain stops.
No general exception dispatcher or dynamic DLL loader is implied.

Build-time decoding uses one bounded persistent host decoder. Separate native
translation units and sealed per-unit reuse avoid the earlier monolithic C++
startup build's excessive compiler memory. Reuse binds the generated source,
ABI/floating helper headers, compiler, options and object bytes. There is no
decoder or executable-code generation in the signed iPhone application.

`PrepareFloatingInstructions.py` emits operations backed by
`../Windows/PreparedFloatingPoint.h`. The admitted finite/normal scalar and
packed operations preserve upper lanes, host floating state and guest MXCSR
exception flags. NaNs, denormal operands/results and non-default modes stop;
this is intentionally not complete SSE semantics. Current physical x86 SSE
reference and prepared-PE/ARM64 evidence is in
`Reports/local/jsnow-m5-20261102/directx-floating-emitter-v8/receipt.json`.
Moves, logical masks, lane shuffles, integer multiply/bit/shift operations and
private single-guest-thread LOCK INC/DEC support have been extended from the
real game's executed stops. Shared GPU atomic memory remains unsupported.

The original Windows game is checked unchanged against its preparation input.
Current diagnostic native runs do not establish general upload-time AOT,
permitted delivery of arbitrary new native code, AAA120 or long-session heat.
The Tetris/M3/M4 evidence below retains its original source/build versions.

## Original Windows game extension

Latest installed guarded build:20261102154240/PID19859. Thirteen Windows variants,
303runtime checks and ARM64 archives pass, including rejection of a forged
tail-import return before a service call. Six actual game boards match the prior
phone/host output. Current receipt:
`Reports/local/jsnow-m5-20261102/prepared-game-update-device-receipt.json`.
Manual confirmation remains attached to the earlier preserved build with
byte-identical UI/control source; a new manual test is not claimed.

The current implementation also prepares the unchanged Boxedwine64 Windows
Tetris executable (2,010 discovered instructions). It plays on the physical
iPhone through the native compatibility backend, with creator-confirmed controls.
Six automatically rendered boards exactly match the host; a separate manual
session renders eleven frames and exits normally. Final evidence:
`Reports/local/jsnow-m5-20261102/prepared-game-device-receipt.json`.
This GDI game is intermediate; it does not qualify a real DirectX game, AAA120
or sustained low heat. See `../Windows/PREPARED-WIN32.md`.

PE validation now permits up to96sections/8,192discovered instructions within
the existing16MiB file/image bounds. Checked DIR64 relocations discover code
pointers while guest virtual addresses retain the preferred image base. Static
TLS templates, index/vector/TEB and ordered process-attach callbacks are private
to each session. Version1 unwind metadata can name checked exception handlers;
exception dispatch and chained unwind remain unimplemented. Metadata admission
does not claim exception execution support.

New instruction emission covers checked GS loads, integer extensions/narrow
operations, CMPXCHG/XCHG, multiplication, register BT, bounded REP moves/stores,
selected XMM data moves/logical/interleave operations and fninit's admitted state.
It does not provide general floating-point/SIMD coverage. Guest instruction
counts refer to original instructions executed through generated native code,
not a count of physical ARM64 instructions.

`--backend-imports` admits named imports for explicit backend handling; names and
libraries are preserved in metadata. A backend must implement a called service
or execution stops. Default console preparation still rejects unknown imports.
`--partial` is an explicit diagnostic option: unsupported instructions become
identified terminal stops, never interpreter fallback. Its smaller native-block
calls keep diagnostic compilation bounded on the Intel Mac. A partial package
is not general-game readiness; the current game's discovered instructions have
zero such stops. Relative switch tables and relocation/RIP references supply
validated targets; runtime indirect branches cannot invoke guest pointers as
host functions.

Queued guest callbacks preserve native continuations across execution slices.
Stack cookies and shadow-space alignment stay checked, including import tail
thunks returning through callback gates. Host original-game runs at quotas
1/7/127/8192 match;13malformed metadata controls and279existing runtime checks
pass. The officially signed diagnostic contains compiled native code and the
exact original game, with no interpreter or runtime code generation.

## Persistent native sessions

The prepared runtime now owns execution state in an opaque `JNPreparedSession`.
`jn_prepared_session_create` checks the exact original PE and allocates a private
image, stack and CPU. It copies the backend callbacks; the caller retains the
backend context until the session is destroyed. `jn_prepared_session_step` runs
between one and `JN_PREPARED_MAX_SLICE` original instructions. `BUDGET` means
the slice yielded and can be continued. Generated native dispatch resumes at
the saved, validated instruction boundary, including inside nested functions.
Registers, flags, stack, mutable image bytes and cumulative output/API counters
are retained. The old `run` entry points deliberately retain their single-slice
100,000-instruction limit.

The owner can pause by withholding further steps, and resume by stepping the
same session. `jn_prepared_session_cancel` is irreversible and can be called
from another thread while the session remains alive. Cancellation is observed
at the next instruction boundary; an in-flight native service finishes first.
Completed, cancelled and faulted sessions retain their terminal result without
re-executing calls. Reentrant/concurrent stepping returns `BUSY` without reading
mutable execution state. The owner must serialize session destruction with all
step/cancel calls and keep the backend context alive. This is in-process state,
not a portable save-state format or an integrated app Pause/Exit control.

Verification covers different slice sizes across actual CALL/RET/import paths,
interleaved independent sessions, a backend callback table whose original is
overwritten, reentrant calls, cancellation inside a service and terminal-state
idempotence. An owned Windows arithmetic program writes intermediate sums to
its image across 800,021 native instructions; it intentionally exceeds the old
one-shot limit. These are session semantics checks, not gameplay or a thermal
benchmark. The fresh build receipt is recorded by the sequential builder.

Verified results are at `Reports/local/jsnow-m5-20261102/prepared-sessions-v1/`:
12 Windows variants, 279 ASan/UBSan checks and all ARM64 archives. Physical
build20261102141929 runs the unchanged Windows D3D11 sample through59slices and
58yields; all96GPU image hashes exactly match its prior one-shot run. Receipt:
`Reports/local/jsnow-m5-20261102/prepared-sessions-device-receipt.json`.

The M4 extension adds checked native backend calls, ordinary Win64 unwind
metadata validation, compiler-padding NOPs, 32/64-bit conditional moves and known
import tail thunks. Ten host ASan/UBSan variants and their ARM64 archives pass at
`Reports/local/jsnow-m3-20261102/prepared-backend-v4/`. The backend-free console
entry point remains available. Unsupported APIs require an explicit backend and
are not silently treated as successful calls. See
`../Graphics/PREPARED-D3D11.md` for the narrow Windows graphics sample.

`PreparePE.py` reads an unchanged AMD64 PE as data, validates its sections and
named imports, and discovers reachable instructions from its entry point. The
pinned Blink decoder decodes those bytes during preparation. The existing jsnow
integer emitter then generates native C, with connected branches emitted as
native control flow. Clang compiles that code for the execution platform before
application signing.

`PreparedPE.c` supplies confined image/stack memory and three Windows services:
GetStdHandle, WriteFile and ExitProcess. WriteFile copies the bytes requested by
the Windows program into a bounded output buffer. The phone UI displays that
actual output. Its expected string is a validation condition, not the source of
the displayed result. Neither the generated runtime nor its phone application
links an x86 decoder/interpreter or generates executable code while running.

The first input is the repository-owned `Tests/Fixtures/JsnowPreparedHello.S`,
built as an ordinary Windows executable with kernel32 imports. Preparation
discovers 18 reachable instructions. Its successful path executes 16 original
instructions and three native Windows service calls. The host verification also
prepares a different message, an invalid output handle and a read-only byte-count
pointer; each follows its own original control flow and expected output/exit.
Eight fresh runtime contexts per variant plus input mutation/length/null controls
pass under ASan/UBSan. Unsupported UD2, overlapping instruction boundaries,
unknown imports and an invalid entry are rejected during preparation.

The function-call extension also prepares direct nested calls, register and
memory function-pointer calls, PUSH/POP (including extended registers) and RET.
RIP-relative references to executable code add preparation roots. Indirect calls
can reach only discovered instruction boundaries or the admitted import tokens;
the runtime never casts a guest pointer to a native function pointer. RET checks
the prepared return-site table. A nested accumulation routine verifies its actual
result and preservation of RBX/R12 before Windows output proceeds. Invalid
function pointers and forged return addresses stop with control/ABI errors.
Eight variants pass host ASan/UBSan and each builds as an ARM64 iOS archive at
`Reports/local/jsnow-m3-20261102/prepared-functions-v3/`. This extension's phone
demonstration is separate from the earlier baseline demonstration below.

These results establish a bounded M3 console translation component. They do not
establish general uploaded-game preparation, full Win32 support, shader
preparation, gameplay, 120 FPS or sustained thermal behavior. The current Mac
is Intel; its native host run is not an Apple Silicon run. Separate ARM64 iOS
objects are built for the physical phone demonstration. An accepted PE must
exactly match the original input bound into its prepared package.

Current limits include a 16 MiB PE, 8,192 statically discovered instructions,
the admitted integer/XMM subset and validated native control-flow targets.
Core kernel32 services can be extended by an explicitly supplied backend.
POP RSP, undiscovered indirect code, general COM/Win32, general floating-point,
DLL/exception execution and full process termination remain unsupported.
Default strict preparation rejects unsupported reachable code; explicit partial
diagnostic preparation records terminal stops instead.
there is no silent interpreter fallback in this M3 path. The existing larger
Wine/Metal interpreter runtime remains separate. No GTA launch is involved.

The native output is currently linked and officially signed during development.
Automatic preparation during arbitrary user uploads, a permissible signed-code
delivery strategy, and connection to the main HALLOW Play lifecycle remain
future integration work. This document does not mark those parts complete.

Build receipts and raw logs are under
`Reports/local/jsnow-m3-20261102/prepared-hello-v4/`. The sequential host/ARM64
builder is `Scripts/build_jsnow_prepared_hello.py`; the officially signed phone
builder is `Scripts/build_jsnow_prepared_hello_ios.py`. Preserve earlier
incomplete attempts and original game/account/save data.

The iOS builder's `--case indirect-functions` selects that exact case's original
PE, sealed preparation manifest and verified ARM64 archive. A missing case archive
cannot fall back to the baseline archive. No updated diagnostic is installed by
either builder.

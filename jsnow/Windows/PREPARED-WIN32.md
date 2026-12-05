# Prepared Windows game compatibility backend

## 4 November: real DirectX game and held input

Current diagnostic is source-built GPL DirectX Pong, build20261104130210,
PID22740. Creator confirms visible ball movement, held paddle controls and Exit.
Native Windows startup/window callbacks/CRT and the composed Metal backend now
complete real game sessions. Canonical receipt:
`Reports/local/jsnow-m5-20261102/directx-game-device-receipt-v1.json`.
The older Tetris builds and their exact manual/automatic evidence remain below.

The window layer supports bounded Unicode registration/creation, logical icon
resources, creation-time window-procedure replacement, user data, paint, normal
close/destroy/quit and dispatch continuation. CRT additions include bounded
wide startup, aligned allocation/reallocation/memory, logical module/export
lookup and high-precision clock services. The backend router assigns separate
heap/graphics memory owners and does not fall through after rejection.

`jn_prepared_win32_key_state` queues WM_KEYDOWN/WM_KEYUP; `close` queues WM_CLOSE.
The input queue is locked independently from the single guest execution thread.
Legacy `key` remains key-down-only for the confirmed Tetris path. These APIs do
not replace the Windows game's own keyboard state, window callbacks or logic.
Original Tetris still retains all six prior phone board hashes at four quotas
under current source.17native runtime variants/399sanitizer checks and ARM64
archives pass. Full Win32/DLL/thread/exception coverage, AAA120/long heat and
general customer upload/Play/save integration remain unfinished.

## Earlier Tetris qualification (historical)

Latest installed build: **20261102154240**, PID **19859**. Tail-import returns
now undergo the same prepared-return/callback-gate validation without consuming
the callback continuation before the service call. The forged-return control
stops before any API; 13 variants / 303 runtime checks and ARM64 archives pass.
Current receipt: `Reports/local/jsnow-m5-20261102/prepared-game-update-device-receipt.json`.
All six boards match the earlier phone/host output. The following manual-play
evidence belongs to preserved build 20261102152815; UI/control source is unchanged.

The original Windows Tetris executable bundled with the pinned Boxedwine64
repository now runs through prepared native JSNOW on the iPhone. Original game
source, GPL licence and PE are preserved and included in the diagnostic bundle.
The game owns board state, collision, rotation, scoring and its event loop.
There is no separate replacement game in the Swift app or backend.

`PreparedWin32.c` supplies bounded guest allocations and startup/CRT services.
Guest heap addresses are virtual capabilities resolved through checked memory;
they are never cast to host pointers. Freed allocations stop resolving. The
single guest thread has its own TEB, TLS template/vector and critical-section
state. General guest threads are not implemented.

`PreparedGDI.c` supplies one bounded Windows class/window, message dispatch,
timers, keyboard events, paint lifetimes, DCs/bitmaps/brushes, fills, text and
SRCCOPY blits. Handles are typed and validated; selected bitmaps cannot be
deleted. Image dimensions, counts, rectangles and guest arguments are checked.
Win64 DWORD arguments ignore unspecified upper stack-slot bits. `PreparedText.m`
draws Latin1 text through CoreText; its font differs from Windows. This is a
bounded service subset for the admitted game, not full GDI/USER32 compatibility.

`JNPreparedGDIHooks` borrows a complete RGBA frame during `present`. The receiver
must copy bytes it keeps. Hook context remains alive until the execution owner
has stopped and destroyed the backend. The host checker supplies a deterministic
clock; phone play uses the monotonic clock and actual sleep. Keyboard events
use a locked bounded queue. Configure hooks before execution. Only key enqueue
is intended concurrently with guest execution; destroy only after joining it.

The runtime queues guest callbacks instead of recursively running the CPU on a
native service stack. A callback's validated return gate restores its saved
continuation, permitting yields inside window procedures, initialization arrays
and static TLS startup. Callback policies:0preserves the import's result,
1returns/stops on a nonzero CRT initialization result,2applies supported window
creation return checks,3returns the final window-procedure result. Callback
queues/depth/targets and guest stack cookies are bounded and checked.

The diagnostic Swift UI displays captured game pixels and sends Windows keys
from touch buttons. Its automatic mode is an input verification sequence;
manual mode runs independently and was confirmed by the creator. Six rapid
computed frames do not establish six distinct screen refreshes. Hashing,
capture and diagnostic UI overhead are not a final optimized display path.

Evidence: `Reports/local/jsnow-m5-20261102/prepared-game-device-receipt.json`.
Official build20261102152815/PID19831: automatic27886translated instructions,
0interpreted,423APIs, six board hashes matching host; manual36012translated,
1380APIs,11frames/4.50677seconds, exit0 and no debugger. Creator confirms arrows,
rotation, drops and Exit. All209previous diagnostic document paths remain.
Main HALLOW and its game/account/save data were not modified; no Telegram
operation occurred. Short thermal0 is not a long-session qualification.

Host ASan/UBSan game runs with quotas1/7/127/8192 match. The existing12variant,
279check runtime suite and ARM64 archives still pass. Thirteen malformed
PE/TLS/import/unwind/relocation controls reject. Earlier incomplete attempts
remain, including the callback tail-import ABI fault repaired without patching
the game.

The backend does not yet supply general DLL loading, complete SEH, arbitrary
CRT/TLS termination, complete locale/text input, multi-threaded Windows APIs or
general game compatibility. Missing services stop explicitly. The GDI game is
an intermediate milestone; a real DX9/DX11 title, upload-time preparation,
permitted signed-code delivery, main-app Play/save integration and AAA maximum
settings/120FPS/long-session heat targets remain unfinished.

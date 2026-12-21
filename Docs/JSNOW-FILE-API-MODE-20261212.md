# Process-wide filename mode: 12 December 2026

JSNOW now implements `AreFileApisANSI`, `SetFileApisToANSI` and
`SetFileApisToOEM` in its existing Windows compatibility backend. These services
hold real process state; the query is not a constant-success stub. This closes
an understood service gap in owned tests. It does **not** establish that the
last original-library stop has been passed, because no original library or game
was executed during this work.

In simple terms: Windows lets a program choose between two filename alphabets.
JSNOW now remembers that choice, shares it with the program's registered worker
threads, and answers when the program asks which alphabet is selected. This
does not implement a game's driving, people, weapons or physics.

## Implementation and scope

- Appended kernel32 gates 91–93; prior export addresses remain unchanged.
- Each `JNPreparedWin32` starts with ANSI selected, following the documented
  Windows default. An atomic process-owned selector holds subsequent changes.
- Registered worker services see the same selector. A backend rejects another
  process's CPU before the selector can change.
- The BOOL query returns 1 or 0. VOID setters define no return value; this
  backend deliberately preserves guest registers and flags. That is a backend
  invariant, stronger than a guarantee made by the Windows calling convention.
- Thread-local LastError values remain separate and unchanged by these calls.
- Filename support remains ASCII only. ASCII is unchanged by the supported
  ANSI/OEM selection. Extended filenames still stop; no OEM character mapping,
  locale inheritance, console encoding or general conversion was added.
- `GetACP` and the explicit raw command line are independent of filename mode.
  Selecting OEM does not manufacture a missing ACP profile.
- Worker testing is serialized. An atomic field does not qualify concurrent
  access to the entire existing backend.

The reference contracts are Microsoft's
[AreFileApisANSI](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-arefileapisansi),
[SetFileApisToANSI](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-setfileapistoansi)
and [SetFileApisToOEM](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-setfileapistooem).

## Evidence

`Reports/local/jsnow-file-api-mode-20261212/qualification-v2/receipt.json`
records the current sources, commands, results and artifact hashes.

| Check | Observed result |
|---|---|
| Owned service/session fixture, O1, ASan/UBSan | 511 counted checks, 4 counted rejections; no sanitizer failure |
| Same fixture, O3, ASan/UBSan | 511 counted checks, 4 counted rejections; no sanitizer failure |
| Existing owned builtin-module/router regression | 2 sessions, 24 backend calls; module bounds, export lookup and foreign-process checks pass |
| ARM64 iOS | Backend and fixture compile separately; no app link or device run |
| Independent read-only review | No important findings; source/artifact hashes rechecked |

The fixture exercises actual builtin export lookup, repeated mode transitions,
process isolation, shared worker state, distinct thread-local error sentinels,
unchanged ASCII module paths and command line, unknown ACP rejection and
continued rejection of unimplemented `CreateThread`. It uses original owned
metadata/session fixtures, not game, launcher or auxiliary-library bytes.

Two fixture setup errors were found before qualification: the selected program
name did not initially match the requested module path, and the worker entry
was initially absent from the owned code-target set. Both fixtures were fixed;
neither runtime guard was relaxed. The corrected pre-implementation fixture
then stopped at the missing filename-service resolution as expected. The
failed binaries are retained in `qualification-v1/`; they are not passing
qualification evidence.

Reproduce sequentially, after checking the sole build lane and live processes:

```sh
python3 Scripts/check_jsnow_file_api_mode.py \
  --output Reports/local/jsnow-file-api-mode-20261212/qualification-NEXT
```

The output directory must be fresh. The driver preserves compiler/runtime
diagnostics and rejects source changes during qualification. Original game
files, signing, Telegram accounts and phone data are untouched.

## Actual project boundary

The historical dependency observation still stops at GetProcAddress for
`AreFileApisANSI`; this change has not replayed it. It deliberately does not
advance the repack's auxiliary loaders or perform protection bypasses. The
original EXE recovery experiment remains parked.

The selected prepared-world path still lacks the actual GTA behavior provider.
No game initialization, graphics initialization, GTA frame, interactive GTA,
phone deployment, 120 FPS, maximum-quality equivalence, <=10% workload or
five-hour heat milestone is completed here. See
[the behavior boundary](JSNOW-PREPARED-GTA-BEHAVIOR-20261212.md).

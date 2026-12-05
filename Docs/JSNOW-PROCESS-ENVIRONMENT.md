# GTA startup: explicit Windows process environment

9 November 2026. GTA's original startup reaches GetEnvironmentStringsW at
0x141809555. JSNOW now implements a bounded, explicit process environment and
its matching returned-copy lifetime. This is compatibility work on the Mac;
it is not complete GTA initialization, a game frame or iPhone gameplay.

## Implemented behavior

The owner configures a block before the first guest API. It contains exactly
terminated UTF-16 name/value strings and a final empty string, with a maximum
of4096code units including terminators. Names are printable ASCII, sorted and
unique under ASCII case folding. Values may contain Unicode scalar values,
including surrogate pairs, empty values and additional equals signs. Invalid
surrogates, missing/extra termination, duplicate/reversed names, missing equals
signs, empty names and over-limit/late configuration reject without changing
the previous snapshot. An explicitly empty block is different from unknown
state. The owner input is copied before publication and may alias the previous
snapshot safely. Unicode variable names and hidden per-drive aliases are not
implemented; they do not get guessed sorting or fake support.

GetEnvironmentStringsW returns a new guest allocation for each live query.
Contents come from that process's snapshot, independently of CRT cells, host
environment and earlier query buffers. Each result is readable only within its
exact requested bounds; writes through checked guest memory reject. The process
owns the snapshot; the caller releases each returned copy with the matching
FreeEnvironmentStringsW. Ordinary HeapFree and CRT release cannot consume it.
Valid release returns nonzero and retires guest access. Invalid, null, interior,
wrong-kind, already-freed and foreign CPU/backend releases stop explicitly;
they do not claim an undocumented Windows invalid-pointer error code.

Capacity exhaustion returns NULL with the runtime's ERROR_NOT_ENOUGH_MEMORY
diagnostic through the checked TEB error slot. An unwritable error slot rejects
without changing the CPU or allocation records. Successful calls preserve
LastError, unrelated registers and flags. An unknown environment remains an
explicit unsupported stop. Existing heap slots may be reused: a numerical pointer
alone cannot identify an old lifetime after its address is legitimately reused.
The CPU/backend process identity enforces session ownership even where separate
sessions use identical virtual addresses. This is a serialized subset, not a
complete Windows environment/update/thread implementation.

## Direct evidence

Evidence root: `Reports/local/jsnow-gta-intake-20261109/`.

- `environment-before-v1/manifest.json` preserves the two Win32 sources and binds
  their baseline to the completed command-line startup/transition analysis.
- `environment-v1/receipt.json` qualifies five actual source-built Windows PE
  cases at each O1/O3 with ASan/UBSan: empty, one entry, multiple sorted entries,
  Unicode values, and maximum-length block. Imported and resolved get/free APIs
  run; the fixture copies actual string bytes before freeing two live results
  and keeps a third result to verify independent lifetime and read-only bounds.
- Each level also checks22configuration cases and16direct/rejected behaviors,
  including copying/aliasing, process separation, stale release, allocation-kind
  rejection, all256heap records exhausted and unwritable error output.
- The existing command-line fixture is rebuilt against this runtime and retains
  its six PE/eleven configuration/five direct results at both sanitized levels.
  Five unchanged-core permission/stale-code/session guards also pass.
- `libJsnowEnvironment-arm64.a` compiles for ARM64iOS. It is a partial static
  compilation artifact, not a signed/installed HALLOW or a running GTA adapter.

The tests run source-built Windows binaries through JSNOW on the Mac. They use
real Windows SDK declarations, not an independently executed Windows oracle.
Original GTA and account/save assets are not changed.

## Actual GTA continuation

`gta-local-environment-startup-v1` completes in690.504seconds with
14,500,577,131native-budget units/100API dispatches, zero interpretation. Its
actual GetEnvironmentStringsW returns0x72001fb0 and preserves LastError.
A checked post-stop read captures all42bytes of the declared nonempty block.
The original program scans it and reaches WideCharToMultiByte at0x1418095ac;
that API remains an explicit unsupported stop. The matching release is not yet
called by this GTA prefix. No complete initialization or game frame is shown.

`environment-transition-v1.json` checks the sealed source/artifact/input
bindings,95prior backend records with clock/cookie/actual QPC-slot conditioning,
34prior representative states, the original78-unit scan, all final general/
vector registers/defined flags and248shared final stack bytes. Five tampered
byte/pointer/count/return/skip controls reject. This is trace-conditioned
consistency, not independently established whole-Windows/game equivalence.

The selected virtual environment contains exactly `JSNOW_RUNTIME=JSNOW`, not an inherited Mac
environment, fabricated Windows installation directories or an empty shortcut.
This identifies the runtime; it is not a complete Windows desktop profile.
Additional legitimate settings need actual game/file requirements before use.

The harness changes only this explicit pre-launch declaration and a checked
read-only post-stop capture of the returned environment bytes. The previous
loop, original entry/image/instructions, memory/byte guards,18b ceiling and
1485s native/1500s process deadlines remain. No checkpoint is restored, no
original instruction is skipped, and no new guessed successful API is supplied.
Only PreparedWin32.c/.h change runtime behavior. Its source/artifact freeze is
verified after completion. The lane is free; USB is not required yet.

## Reached text-conversion requirement

The already prepared original helper scans the wide block at0x14180956d,
0x141809577 and0x141809581, then contains WideCharToMultiByte at0x1418095ac.
The completed replay reaches this exact query. Its actual registers/stack and
direct42-byte memory observation establish CP_ACP0, flags0, source0x72001fb0,
21UTF-16 units, NULL output/zero capacity and two NULL default pointers. No
conversion result has been supplied. The original positive-length count includes
the entry and both zero terminators, not merely a zero-terminated first string.

The [WideCharToMultiByte contract](https://learn.microsoft.com/en-us/windows/win32/api/stringapiset/nf-stringapiset-widechartomultibyte)
has eight parameters. The first four are register arguments; the later four
are actual stack values, not guessed register candidates. Positive input length
includes exactly that many code units, including embedded zeros; a -1 length
includes the first terminator. A zero output capacity queries required bytes
without accessing the output buffer. CP_ACP means the selected virtual system
ANSI code page, not the Mac encoding. Unsupported code pages, flags, fallback
semantics or inaccessible pointers must not become fake successful conversion.
Establish an explicit profile and independent successful/rejected cases before
feeding results to original GTA. Insufficient-buffer partial writes and default
character reporting require their own known behavior; do not guess them from
a successful ASCII size query. No conversion API has been implemented yet.

## Contract references

Microsoft documents the current-process block and matching release in
[GetEnvironmentStringsW](https://learn.microsoft.com/en-us/windows/win32/api/processenv/nf-processenv-getenvironmentstringsw)
and [FreeEnvironmentStringsW](https://learn.microsoft.com/en-us/windows/win32/api/processenv/nf-processenv-freeenvironmentstringsw).
Its [environment construction guidance](https://learn.microsoft.com/en-us/windows/win32/procthread/changing-environment-variables)
specifies name/value encoding, sorting and explicitly supplied child-process
environments. Those references define API contracts, not GTA behavior or FPS.

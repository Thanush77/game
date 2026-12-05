# GTA rewritten startup: coverage, identities and clocks

Latest work: [the process-heap and pointer-encoding report](JSNOW-PROCESS-HEAP.md).
The original heap import described below is now passed in an actual full replay.
The following investigation retains its earlier boundary and evidence; it is not
a claim that GetProcessHeap is still missing from the current backend.

5–6 November 2026. Native JSNOW with Telegram storage remains the selected direction.
This is original-executable startup work on the Mac. Game initialization,
graphics, gameplay, iPhone execution, FPS and sustained thermals remain separate.

## What the game actually reached

Think of JSNOW as a translator. The game rewrites some of its instructions during
startup. Translating more of those exact new instructions lets it get farther;
the translator must still check that every step matches the game in memory.

The first expanded actual run (`gta-startup-code-version-v4/receipt.json`) starts
from the original entry, completes the original rewrite and reaches its changed
code at exactly **14,500,559,494 native instructions**, matching the earlier run.
It then executes **15,845** further original instructions, including a real call
to `GetSystemTimeAsFileTime`, and reaches `kernel32!GetCurrentThreadId`.

| Observation | Earlier 64-byte view | Expanded actual view |
|---|---:|---:|
| Total native instructions | 14,500,559,513 | 14,500,575,339 |
| Interpreted instructions | 0 | 0 |
| Post-rewrite instructions | 19 | 15,845 |
| Attempted Windows API calls | 25 | 27 |
| Resume address | `0x14382abf9` | `0x14180945a` |
| Boundary | Incomplete `660f` prefix | Missing `GetCurrentThreadId` |

At the new boundary, live bytes begin `ff1584af0c00`: an indirect imported call.
It is a function with no parameters; leftover argument registers are not inputs.
The import token is `0x7fff0000106e`. The call instruction has pushed its return
address; RSP is `0x7000ff98`. The core counts the rejected attempt as API call27.
The observer records26 dispatched calls because the backend rejects the missing
service before invoking it. This distinction is retained rather than hidden.

Call26 writes the real FILETIME to `0x7000ffd8`. That value is visible in the
final captured stack, although this older observer did not separately capture
the API's eight-byte output. Updated observation now records these outputs.

This is genuine progress to a new original-program/API boundary. It is not a
complete independent Windows execution oracle. Exact live bytes and the reached
API narrow the diagnosis; changing PCs and larger counters alone do not prove
all Windows behavior or complete game initialization.

## Smallest runtime changes

- Each session owns a unique DWORD process/thread identity pair for its current
  one-process, one-serialized-thread model. IDs stay stable across slices and
  differ between sessions. Allocation saturates instead of wrapping into aliases.
  The x64 TEB ClientId cells agree with those identities. These are guest IDs,
  not extra processors or invented compute performance.
- `GetCurrentThreadId` returns the reached thread's identity. Its immediately
  adjacent startup call, `GetCurrentProcessId`, returns the matching process ID.
- The following `QueryPerformanceCounter` call uses the real host monotonic
  clock, expressed in nanoseconds. `QueryPerformanceFrequency` reports the same
  counter's unit: 1,000,000,000 counts/second. That number is not a CPU frequency
  or GPU throughput. Clock/overflow failures remain explicit unsupported stops.
  Invalid eight-byte output ranges stop with ACCESS before a write.
- The diagnostic observer captures eight-byte FILETIME/counter/frequency outputs
  without changing backend results. It also retains final code bytes and vector
  registers. A snapshot before the first backend call may legitimately lack a
  retained CPU reference; it is unavailable, not fabricated as zero.

Expected API contracts were checked against Microsoft's
[thread ID](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-getcurrentthreadid),
[process ID](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-getcurrentprocessid),
[counter](https://learn.microsoft.com/en-us/windows/win32/api/profileapi/nf-profileapi-queryperformancecounter)
and [frequency](https://learn.microsoft.com/en-us/windows/win32/api/profileapi/nf-profileapi-queryperformancefrequency)
documentation. The x64 ClientId layout was checked against Wine's
[NT structure definitions](https://github.com/wine-mirror/wine/blob/master/include/winternl.h).
These references specify behavior; they do not certify JSNOW gameplay.

## Preparation and guard changes

The compiler retains the original static graph and places an explicit required-
coverage stop at a newly discovered edge beyond supplied code views. It no longer
tries to decode unrelated old bytes there. Original-byte guards still run on such
stops; versioned instructions retain their immutable expected-byte guards and NX
checks. Unknown bytes are never silently executed.

The first expanded preparation uses30windows /11,776candidate bytes /
296version-bound nodes. Its actual executed path must pass live guards; static
nodes and untaken branches are not execution evidence. Two address-taken
destinations remain uncovered, and are not assumed to be executed code.

Follow-up preparation also covers the observed saved return `0x1417f7f15` and
bounded CRT helpers:34 normalized windows /21,245candidate bytes /
1,420version-bound instruction-or-stop nodes,2,627total nodes. Adjacent model views
are coalesced only within the existing4KiB bound, with every contributing receipt
sealed. Overlapping candidate bytes must agree. Original executable and initial
loaded binary assets remain identical. Remaining static stops are not all proven
reachable; no opcode is implemented just because a data address resembles code.

## Verification completed before the follow-up replay

| Evidence | What it checks |
|---|---|
| `startup-services-v4` | 7 owned source-built Windows PE cases,14sessions under ASan/UBSan; stable/separate IDs, TEB coherence, real host-clock brackets and frequency; null/read-only/cross-bound output rejection for both clock APIs |
| `code-versions-v5` | 10 owned version cases and5legacy permission/stale-code/session cases under ASan/UBSan;4source-side malformed-window rejects; actual success and explicit rejection remain intact. The final source inventory also seals the compiled Win32/GDI/text providers |
| `startup-observer-v5-clock` | Clock outputs and existing diagnostics preserve backend dispatch/results, rejected/unreadable state and bounds under ASan/UBSan |
| Actual expanded native replay | All41 prior baseline states/APIs, exact first-write result,20original-function cases /377calls /7ACCESS rejections; exact stop/resume and wide quota; final code/vector observation |

The first identity fixture used an address-size-override GS intrinsic outside the
current instruction subset. That failure is retained in `startup-services-v1`;
the owned fixture now uses explicit64-bit GS reads. No such original GTA
instruction was patched or ignored, and that encoding remains unsupported.

Earlier discovery decoder rejection and diagnostic vector/timing preflight
rejections remain preserved. They are not reported as successful GTA runs.
Source-identical compiled units and completed qualifications can be reused with
recorded hashes; an actual original-game replay still starts from entry, with no
checkpoint restore, injected model state, patched check or skipped instruction.

## Follow-up replay

`gta-startup-code-version-v6` now confirms the service fix in original GTA.
All 29 API calls are handled: call27 returns thread ID2, call28 process ID1,
and call29 writes a real counter to `0x7000ffe0` and returns success. The
FILETIME and counter outputs are captured directly. QueryPerformanceFrequency
is independently qualified by fixtures; this GTA prefix has not called it.

The native counter reaches **14,500,575,367**,15,873past the rewrite entry,
then stops ACCESS at **`0x1417f7d60`**. Its live bytes `48895c2410` store RBX at
`[RSP+16]`. RSP is `0x7000fff8`, making the requested eight-byte store start at
`0x70010008`, beyond the unchanged stack end `0x70010000`. The faulting operation
has consumed its diagnostic instruction allowance; counters are not a claim
that a faulting instruction completed normally.

The memory guard is correct. Initial process entry omitted the caller's32-byte
home area. Fixed initialization places the return gate at stack-top minus40,
with all four homes above it and entry alignment still8mod16. It does not extend
stack bounds or change the original game. Microsoft's
[Win64 calling convention](https://learn.microsoft.com/en-us/cpp/build/x64-calling-convention?view=msvc-170)
and [stack layout](https://learn.microsoft.com/en-us/cpp/build/stack-usage?view=msvc-170)
define this caller-provided space, including for functions without parameters.

`entry-homes-v2` reproduces ACCESS with the sealed old core, executes the same
owned PE successfully with the corrected core, and still rejects a write above
the four homes. All three cases and the five legacy guards run under ASan/UBSan.
The old and fixed success-case executable hashes are identical. The corrected
initial RSP is `0x7000ffd8`.

`gta-startup-stack-v1` executes the original64million-instruction prefix with
25APIs and the same final PC `0x143509914`. `startup-stack-reference-v1` independently
matches all41 raw snapshots,210captured memory windows and compared flags with
corrected initial state. It rejects an intentionally wrong expected register.
API replies/shared initialization condition this CPU comparison; it is not an
independent Windows loader or API oracle. No snapshot is blindly rebased.

The subsequent full actual replay passes the former caller-store fault and stops
at **`kernel32!GetProcessHeap`, `0x141808ca0`**. Native counter
**14,500,575,394**,15,900past rewrite entry, zero interpreted instructions,
30attempted APIs /29handled APIs. Live bytes `ff155eb70c00` identify the imported
call; it takes no parameters. RSP `0x7000ff68` includes the attempted call's return
address. Stale RAX `0x140000180` is not a returned heap handle.

The underlying `gta-startup-code-version-v7` guest observation completed, but its
driver's final validation used the old pre-home-layout API trace and rejected
changed stack addresses. The failed receipt/logs remain untouched. A fresh
`startup-entry-assessment-v1` validates the preserved raw result against the
corrected, source-bound baseline, checks archived/current sources, host, prepared
assets and reused object digests, and seals this actual new boundary. The driver
now uses the corrected baseline when explicitly qualified entry homes are enabled.
This is a transparent validation correction, not a new execution or rewritten
success receipt. All original work starts from entry; no state is injected.

A source audit also found an inherited critical-section owner literal1, inconsistent
with runtime-assigned thread IDs. The owner now uses the actual guest thread ID.
`critical-identity-v1` reproduces the old mismatch, checks nested acquisition/
release across two sessions with different IDs, and retains rejected unowned leave:
3cases /6sessions under ASan/UBSan. Only that backend line changes; the actual GTA
path above calls no critical-section service. This follow-up correction is
independently qualified, not claimed as an additional GTA observation. The
[upstream ownership implementation](https://github.com/wine-mirror/wine/blob/master/dlls/ntdll/sync.c)
also identifies owners by thread ID. Current backend source compiles for ARM64
(`critical-identity-arm64-v1`); this remains compilation, not phone deployment.

The instruction ceiling remains18billion. First-write timings of78.56s,81.16s
and100.76s expose build/load variation. The latter projects1280.41s for the whole
cap, justifying a1500s outer/1485s internal diagnostic profile for the expanded
build. The earlier expanded actual replay took923.83s. These are startup
diagnostic times, not frame latency or FPS. Normal upper bounds of 64 million instructions / 45 seconds
remain unchanged. The larger time profile is for known original rewrite work,
not a new completion claim or instruction-count-only milestone.

## Remaining qualification

| Milestone | Current evidence |
|---|---|
| Startup execution | Partial original startup;29APIs handled; corrected entry passes old fault and reaches process-heap import |
| Complete game initialization | Not verified |
| Graphics initialization | Not verified |
| Actual interactive GTA gameplay | Not verified |
| Stable extended gameplay | Not verified |
| iPhone deployment of this GTA build | Not deployed; partial ARM64 compilation only |
| FPS, battery and long-session heat | Not qualified |

1. Implement a coherent Windows process-heap interface at the actual boundary
   below. Keep captured arguments, outputs, registers and memory distinct from
   model candidates and static possibilities.
2. Continue only understood instructions/imports/modules with independent checks.
   One prepared version per address remains a limitation; newly installed iOS
   code delivery/signing is still required for arbitrary uploaded titles.
3. Complete initialization, graphics and interactive gameplay, then extended play,
   iPhone deployment and separate FPS/battery/thermal qualification. None of
   these is demonstrated by this startup report. Play remains qualification-gated.

## Boundary comparison and current-source scope

| Evidence | Native counter | APIs attempted / handled | Final boundary |
|---|---:|---:|---|
| Historical v11 | 64,000,000 | 25 /25 | BUDGET, `0x143509914`; earlier runtime/initial stack |
| Earlier code-version-v1 | 14,500,559,513 | 25 /25 | Incomplete code window, `0x14382abf9` |
| Expanded code-version-v4 | 14,500,575,339 | 27 /26 | Thread-ID import, `0x14180945a` |
| Service-fix code-version-v6 | 14,500,575,367 | 29 /29 | Missing caller homes causes ACCESS, `0x1417f7d60` |
| Corrected entry, raw code-version-v7 + entry-assessment-v1 | 14,500,575,394 | 30 /29 | Process-heap import, `0x141808ca0` |
| New independent-prefix baseline | 64,000,000 | 25 /25 | BUDGET, `0x143509914`; qualification, not further startup |

Every row has zero interpreted instructions. The historical v11 and corrected
baseline are not claimed byte-identical; the entry ABI legitimately differs.
The last full native replay took
671.38 seconds, with an85.39-second first-write diagnostic. These observations
include the full original rewrite and are not gameplay performance measurements.
The earlier raw v7 driver validation failure remains visible; the assessment
separately verifies its actual execution instead of changing that receipt.

Current source qualifications are `startup-services-v4`, `code-versions-v5`,
`entry-homes-v2`, `critical-identity-v1`, `critical-identity-arm64-v1`,
`startup-stack-reference-v1` and `startup-observer-v5-clock`. The current driver
has the final comparison correction. Current Win32 differs from the actual GTA
run by one independently qualified owner-ID line in an unreached critical-section
service. No claim of another full GTA replay after that line is made.

## Ranked next requirements

| Priority and evidence | What the game needs / Windows behavior | Current JSNOW boundary | Smallest correct work and independent check |
|---|---|---|---|
| 1 — actually reached | CRT initialization requests its process's default heap; its handle must identify an owned heap usable by allocation APIs | `GetProcessHeap` is unsupported. The existing4MiB/256record CRT allocator is not yet a Windows heap interface | Define process ownership and handle lifetime, checked allocation/free/resize and requested-size metadata; qualify SDK-built PE fixtures for handle stability/isolation,16-byte alignment, reuse/zeroing, failure and unsupported modes |
| 2 — model correctness prerequisite, not a newly reached call | Heap size/error/flag semantics must agree across the API family | Allocation records retain rounded capacity, not separate requested length; SEH-generating heap modes are not implemented | Track requested length separately, preserve data on failed resize and define supported flags/explicit stops. Verify zero/small requests, growth/shrink, overflow/exhaustion, stale/wrong ownership and error-state behavior before returning success |
| 3 — potential later startup work, not yet execution evidence | CRT helpers may request environment, locks, module/file metadata; dynamic calls need real destinations | Static candidates alone do not identify the next executed requirement. Original Windows loading/module equivalence remains unverified | Observe the next actual call/state; implement only established behavior and use owned independent fixtures. Preserve legitimate DRM/security boundaries and original files |
| 4 — separate product architecture | New title preparation must reach a qualified signed native runtime in the installed app | One code version per address; arbitrary newly uploaded code delivery/signing and automatic Play integration remain unfinished | Qualify a supported signed delivery strategy and the original title before enabling Play. Compilation and uploaded bytes alone do not establish playability |

Microsoft defines the [default-process-heap handle](https://learn.microsoft.com/en-us/windows/win32/api/heapapi/nf-heapapi-getprocessheap),
[allocation/flags/alignment](https://learn.microsoft.com/en-us/windows/win32/api/heapapi/nf-heapapi-heapalloc)
and [requested-size behavior](https://learn.microsoft.com/en-us/windows/win32/api/heapapi/nf-heapapi-heapsize).
HeapAlloc and HeapSize failure do not set LastError; a generic allocator failure
response would not establish those contracts. A full runtime heap model and its
cross-operation behavior have not yet been qualified. No dummy heap handle or
success-only heap API was added to get past this boundary.
Where Windows leaves invalid-pointer behavior undefined, tests must identify
JSNOW's explicit checked-rejection policy rather than invent a Windows guarantee.

## Reproduce the qualified follow-up

From ROOT, use a fresh output folder. Existing sealed local evidence is required;
the command replays original startup from entry and can take many minutes. It
does not restore a game checkpoint or bypass the long original rewrite.

```sh
python3 Scripts/check_jsnow_owned_startup_optimized.py \
  --observation Reports/local/jsnow-m6-20261105/gta-startup-v16-scan-continuation \
  --baseline Reports/local/jsnow-m6-20261105/gta-startup-stack-v1/receipt.json \
  --first-write Reports/local/jsnow-m6-20261105/gta-startup-first-rewrite-v1/receipt.json \
  --fixtures Reports/local/jsnow-m6-20261105/startup-phase-fixtures-v1/receipt.json \
  --phase-evidence Reports/local/jsnow-m6-20261105/startup-phase-analysis-v1/analysis.json \
  --prepared-version Reports/local/jsnow-m6-20261105/gta-reentry-code-version-v7/receipt.json \
  --code-version-checks Reports/local/jsnow-m6-20261105/code-versions-v5/receipt.json \
  --startup-services-checks Reports/local/jsnow-m6-20261105/startup-services-v4/receipt.json \
  --observer-checks Reports/local/jsnow-m6-20261105/startup-observer-v5-clock/receipt.json \
  --entry-homes-checks Reports/local/jsnow-m6-20261105/entry-homes-v2/receipt.json \
  --stack-prefix-reference Reports/local/jsnow-m6-20261105/startup-stack-reference-v1/receipt.json \
  --followup-instructions 100000 --profile-deadline 1500 \
  --timing-evidence Reports/local/jsnow-m6-20261105/gta-startup-code-version-v5/receipt.json \
  --timing-preparation Reports/local/jsnow-m6-20261105/gta-reentry-code-version-v6/prepared/manifest.json \
  --reuse-translation-objects Reports/local/jsnow-m6-20261105/gta-startup-code-version-v5 \
  --reuse-preparation Reports/local/jsnow-m6-20261105/gta-reentry-code-version-v6/prepared/manifest.json \
  --reuse-object-evidence Reports/local/jsnow-m6-20261105/gta-startup-code-version-v6/receipt.json \
  --output Reports/local/jsnow-m6-20261105/gta-startup-code-version-NEXT
```

The current source-bound service/version/home receipts are fresh after the
critical-owner correction. The original completed GTA observation precedes that
one-line correction in an unreached service; its scope remains explicit above.
`startup-entry-assessment-v1` and the final evidence ledger preserve that distinction.

All local evidence is under `ROOT/Reports/local/jsnow-m6-20261105/`. Earlier
canonical documents are retained in `startup-code-coverage-documentation-before-v1`.
Original SHA-256 remains
`e5db0e8a1f8f6d743c09fcf95973197b9b49645dfd95b4ed15d8c7a7ba9de3f7`.
Game/account/upload/save data and the intended HALLOW workflow are preserved.

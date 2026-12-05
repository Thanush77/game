# GTA environment text: the reached word-read boundary

10 November 2026. This directly addresses the original GTA startup path needed
before the PDF's first original scene. The selected path remains one-time Mac
baking, private Telegram storage, then native JSNOW inside HALLOW. No GTA frame,
complete initialization, phone run or quality/FPS/power/heat result follows.

**Latest continuation:** `gta-memory-crt-startup-v1` passes the reached release
wrapper, calls HeapFree for the live `0x72001fe0` process allocation and receives
1. It reaches CODE_CHANGED at `0x141816e70` with RCX `0x141b9fa08` after
14,500,592,776 native-budget units / 205 dispatches / 202 handled records in
609.505 seconds. `memory-crt-transition-v1.json` checks all201prior records,
34states and six altered controls: +35budget units / +1dispatch. There is no
wall-limit or truncated-trace result and no relaxed runtime/code guard.

`gta-crt-lock-model-v1` is a bounded4KiB candidate atRVA0x1816000, matching the
actual32stopped bytes atoffset3696. The helper's literal instructions inspect
the current image's MZ/PE32+ headers and section properties; the directory's
"lock" label is not a verified lock requirement. The other4064bytes are
unexecuted model candidates. `gta-crt-lock-code-v1` prepares5,040partial
instructions with2,825exact inherited projections and no new static unsupported
stop. `gta-crt-lock-startup-v1` owns the sole next build/run lane; its unchanged
source closure is frozen. This advances startup, not game graphics or gameplay.

## What the actual stopped process contains

The unchanged original entry reproduces the same checked failure in 657.702
seconds: 14,500,592,372 native-budget units, 202 dispatches, 199 handled records,
and original `MOV RDX,[RAX]` at `0x1418081f1`. RAX is `0x72001ff0`.
`gta-heap-observation-v1/receipt.json` and its separate heap snapshot are under
`Reports/local/jsnow-gta-intake-20261109/`.

The offline observer runs after the normal result is printed. It compares the
whole guest CPU, native owner and backing heap before/after observation. It
does not expose an introspection API in the shipping runtime or feed bytes to
guest execution. Raw backing bytes are explicitly distinct from guest-readable
bytes. Original input, native runtime sources and safety limits stay unchanged.

Actual call 98 allocates 21 requested bytes at `0x72001fe0`, backed by a private
32-byte rounded allocation. Calls 97/99 size/convert the declared UTF-16
environment into that destination; call 100 frees the separate wide copy.
The final requested bytes match `JSNOW_RUNTIME=JSNOW` plus two zero bytes,
with the first zero at offset 19. This block remains live and process-owned.
It is distinct from the 25-byte argv allocation later returned at `0x72001fb0`.

The original string routine reads aligned words. Its third word starts at offset
16 and includes the zero at 19, but the eight-byte load also includes three
bytes of this allocation's own backing padding. JSNOW currently rejects the
whole load because it extends beyond the 21-byte requested length. The prior
readable word and final R9/RDX/RCX values agree with the literal original
word-scan arithmetic. A changing instruction address alone is not this proof.

`heap-fault-analysis-v1.json` binds actual source/output hashes, all 199 API
records, final register state, allocation metadata, declared/converted text and
the exact guarded read. Six changed-evidence controls reject. This establishes
the narrow requested-size versus machine-word issue; it is not a general
Windows execution oracle or proof that startup will otherwise complete.

## Smallest proposed compatibility policy

The trusted loader may explicitly enable bounded aligned process-heap word
reads before any guest API. The default stays strict. The enabled policy admits
only an eight-byte read aligned to eight bytes whose start is inside a live
process allocation's requested object and whose end is inside that same
allocation's actual rounded backing. It returns the actual retained bytes,
including nonzero padding; it does not substitute zeroes or change registers.

This is an explicit partial guest memory policy, not an assertion that every
Windows heap has JSNOW's layout. [HeapAlloc](https://learn.microsoft.com/en-us/windows/win32/api/heapapi/nf-heapapi-heapalloc)
specifies aligned memory of at least the requested size;
[HeapSize](https://learn.microsoft.com/en-us/windows/win32/api/heapapi/nf-heapapi-heapsize)
documents the requested length. Neither establishes JSNOW's particular padding
layout or a general right to access adjacent allocations.

The option preserves requested lengths, HeapSize, all write bounds, free/shrink
lifetime checks, separate CRT/environment ownership, process isolation and
code/execute guards. It does not authorize padding-only starts, arbitrary
unaligned/two/sixteen-byte loads, free memory, cross-allocation spans or the
entire 4MiB arena. No game address, string name or caller is special-cased.

## Implementation and independent qualification

`PreparedWin32.c/.h` add only this owner-selected read option; the default stays
disabled. `heap-word-before-v1` seals both previous sources. The new setter
rejects NULL owners, unknown values and changes after the first guest API.
No program, instruction, allocation length or API result is patched.

`heap-word-reads-v3` qualifies the policy at O1 and O3 with ASan/UBSan. Each
level checks 126 fresh/reused/shrunk allocation cases, 1,283 admitted and 2,409
rejected spans, 505 native Intel word comparisons and seven configuration
cases. Full CPU bytes remain unchanged by each memory lookup. A reused backing
filled with nonzero 0xA5 verifies that padding is actually read, not fabricated.
CRT/environment bounds, freed blocks, logical sizes and writes remain checked.

Five separately source-built Windows PEs execute the real translated MOV through
PreparedPE. Across both optimization levels and disabled/enabled profiles, 20
runs distinguish the supported read from padding-only/unaligned starts, an
out-of-size write and a freed read. Only the supported enabled fixture exits
normally and emits the expected actual word. All other runs stop with ACCESS
before output. Original strict process-heap regressions retain two processes /
1,103 backend calls each; unchanged code/core guard checks remain. The changed
backend also compiles for ARM64 iOS; this is compilation, not device evidence.

Initial diagnostic v1 asserted that session creation had already bound the first
API owner; the API had not yet run. v2 incorrectly expected this fixture's
unexported GetEnvironmentStringsW to resolve via the builtin lookup. Both
attempts remain raw INCOMPLETE. The fixture now invokes GetProcessHeap before
the late-configuration check and imports the environment function through its
declared fixture IAT. Neither correction changes the runtime policy.

## Actual original GTA continuation

`gta-heap-word-startup-v1` completes in 694.458 seconds with 14,500,592,576
native-budget units, 204 dispatches and 201 handled backend records. The original
string-read fault is passed. Two subsequent HeapAlloc calls request 16 and 20
zero-initialized bytes and receive actual distinct allocations. The next result
is CODE_CHANGED at `0x1417fa8d8`, not another read fault or missing API.

`heap-word-transition-v1.json` verifies all previous 199 backend records and 34
representative states, the explicit changed read profile, unchanged original
code/owner inputs/limits, 204 additional units and two additional dispatches.
Six altered controls reject. This is genuine bounded startup progress; it does
not establish complete initialization, graphics or gameplay.

The next actual 32-byte capture begins `40 53 48 83 EC 20 48 85 C9` and matches
the corresponding bounded model view. `gta-environment-copy-code-v1` prepares
this 256-byte window, retaining 2,825 exact qualified projected functions,
4,880 partial instructions and all old outside-window semantics. The other
224 bytes remain model candidates subject to live instruction/execute guards.
No unsupported stop appears in this new window; that is not a full-program
coverage claim or evidence the whole helper has already executed.

`gta-environment-copy-startup-v1` owns the sole next build/run lane. It restarts
the original entry, retaining the now-qualified read profile and exactly the
same command line, locale, environment, files and safety limits. It never
restores a guest checkpoint or skips original instructions. No USB step is
currently needed. The first original scene remains the product gate.

## Copy context passes; next original CRT region

`gta-environment-copy-startup-v1` completes in 1,085.563 seconds with
14,500,592,741 native-budget units / 204 dispatches / 201 handled records.
It passes the copy context and reaches CODE_CHANGED at `0x141802ab8`, an
adjacent pointer/heap-release routine entered with RCX `0x72001fe0`. There are
165 additional units and no new API records. `environment-copy-transition-v1`
compares all 201 prior records / 34 states and rejects six altered controls.

The initial standalone comparer incorrectly reused the policy-only requirement
that preparation manifests stay equal. A new code window necessarily changes
that manifest. The failed inspector and reason are retained separately under
`environment-copy-analysis-attempt-v1`; native receipts/output stay unchanged.
The corrected comparison binds the new manifest/recipe to its exact capture,
previous preparation, unchanged original image and outside-window semantics.
It does not waive arbitrary changed code or rerun the native process.

The next actual 32 bytes match a bounded 4KiB model view starting at RVA
`0x1802800`, at offset 696. This prepares nearby related CRT code together;
the other 4,064 bytes are unexecuted candidates requiring their original live
byte/execute guards. `gta-memory-crt-code-v1` retains 2,825 exact projected
functions and has 4,935 partial instructions; its new view has no static stop.
Preparation stays within the existing 64 windows / 64KiB / 65,536 discovery
bounds. `gta-memory-crt-startup-v1` owns the next original-entry build/run with
unchanged runtime/profile/limits. No checkpoint, game patch or USB operation.

The copy run was slower than the previous build. A read-only two-second Mac
host sample again finds dispatch/memory/code guards hot, without establishing
the cause or an optimization gain. The safety limits remain unchanged. These
Mac observations do not measure phone power, game FPS or cooling.

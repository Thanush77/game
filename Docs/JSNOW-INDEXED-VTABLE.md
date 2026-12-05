# Original GTA: type selector passes; object initializer coverage next

**Run-status update, 13 November, 19:20 IST:** the first object-initializer
replay stops at the existing wall limit before the old observation anchor:
8,495,405,056 native-budget units / 25 API calls. It does not reach or verify
the prepared initializer. The Mac power log records clamshell sleep at18:38:33,
maintenance sleep afterward, and lid-open wake at19:16:30. The Python elapsed
measurement is459.213826s; this must not be substituted for the native wall
clock. `object-host-sleep-investigation-v1` preserves the log and raw bindings.
The binary, harness, runtime and limits are unchanged. A fresh original-entry
run in `gta-object-init-startup-v2` now reuses the exact sealed binary without
rebuilding or restoring a guest checkpoint. Display/idle sleep assertions are
active while the Mac lid stays open. The iPhone is not needed for this run.
The earlier successful selector continuation remains the latest verified startup
progress. No GTA gameplay, phone performance or thermal milestone is completed.

**Latest, 13 November — original type selector passes; next object initializer prepared:**
The original-entry selector run completes in **699.950296 seconds**, at
**14,502,406,267 native-budget units / 25,726 API dispatches / 25,723 handled
records**: **+6,378 units / +139 calls**. All 25,584 earlier API records compare
by the qualified signatures, pointer relationships and earlier checkpoint.
No interpreter, truncated trace or wall stop occurs. GTA passes the original
type selector and several subsequent initializer paths, then reaches
**CODE_CHANGED 10 at `0x1412b2d18`**.

The failed raw comparison remains preserved. GTA now makes another real
`QueryPerformanceCounter` call (25694), after `QueryPerformanceFrequency` (25693).
The historical checkpoint checker incorrectly required one clock in the whole
future trace. A separate scoped proof compares only the 18,098 API records that
existed at the retained checkpoint; it still verifies the same eight saved
clock bytes and all other checkpoint state. Later calls remain in the raw trace.
The scoped helper rejects ten alterations; full reconciliation rejects ten
more and verifies the full established prefix. No game was rerun for this repair.
The reported 1,000,000,000 counter units/second describe the timer's unit, not
CPU/GPU speed or a gaming-performance result.

The new original caller at `0x140463df5` returns to `0x140463dfa` and passes
writable object address `0x141f6f940`. Two matched code views show a 30-byte,
eight-instruction initializer: install the original virtual-method pointer,
write `0xffff` to offsets 8 and 10, return the object's address. It uses existing
instruction support and checked memory access. Original assets remain intact.

Fresh matched-page preparation keeps all **44,134** prior scalar bodies and
125 prior groups exact, adds 70 instructions, and replaces two captured
missing-code placeholders: **59,058 operations / 127 groups / 368 windows /
1,301,777 captured bytes**. The second placeholder is an already discovered
adjacent method; it is not claimed reached. O1/O3 sanitizer builds each match
the eight-instruction constructor against unchanged Intel bytes in 64 cases,
including unaligned objects, exact output and preserved neighboring bytes.
Nine memory/code/budget cases reject per build; AF is excluded from the hardware
flag oracle because OR leaves it undefined. The fixture stack/object/guards are
owned models, not full Windows or original-entry execution. All 59,073 dispatch
routes and ten corrupted-preparation controls pass per build. ARM64 compile only.

The fresh object-initializer replay reuses126objects and builds three; linking
completes342.258672seconds. Original-entry native execution is running under
the same global/window limits. Actual passage through this initializer is pending.
Complete game/graphics initialization, GTA gameplay, iPhone deployment,
120 FPS, ≤10% phone work and sustained low heat remain unqualified.
No iPhone connection is needed yet.

Evidence for the latest boundary is in `Reports/local/jsnow-gta-intake-20261109/`:

- `gta-cutscene-selector-startup-v2/receipt.json` retains the original raw failure,
  execution data, exact runtime/source bindings and native limits.
- `prefix-checkpoint-clock-qualified-v1/receipt.json` establishes the earlier
  checkpoint's API scope and rejects altered saved state or clock outputs.
- `selector-semantic-reconciliation-v1/receipt.json` verifies the current prefix
  while preserving the raw receipt, later clocks and unrelated comparison checks.
- `selector-progress-investigation-v1.json` independently records the actual new
  boundary, registers, stack/caller, 139 new calls and captured memory/code.
- `gta-object-init-code-v1/receipt.json` and `object-init-qualified-v1/receipt.json`
  bind original capture, prior code preservation, literal constructor execution,
  memory/guard failures and dispatch checks.

Highest concrete requirement: admit and execute the reached original object
initializer. No new API or instruction-emitter behavior is needed for it.
Further object/module/instruction requirements must come from actual execution;
original graphics and first-scene capture remain later gates.

## Actual vector continuation and reached type selector — 13 November

**Earlier, 13 November — vector initializer passes in original GTA:**
The original-entry run completes in **755.159659 seconds**, at
**14,502,399,889 native-budget units / 25,587 API dispatches / 25,584 handled
records**. It adds 384 units and ten API calls. All 25,574 prior records and
the retained one-million-unit checkpoint compare. The new XMM state is
consistent with passage through the two original `UNPCKLPS` instructions;
GTA proceeds through the following lock initialization and into `CutSceneStore`
setup. No interpreter, truncated trace or wall-bound stop occurs.

The next actual guard is **CODE_CHANGED 10 at `0x1416223dc`**. An old one-byte
missing-code placeholder expected `26`; two admitted 4 KiB observations agree
on original live code beginning `40534883ec20`. Its original caller is
`0x1400032ed`, return `0x1400032f2`, with type argument 20 and a captured
`CutSceneStore` string. The guard correctly prevents using stale preparation.

The smallest next step is original code coverage. No runtime/API behavior
changes: the captured helper chooses a pointer by type through signed branches.
Its complete 144-instruction/569-byte routine now matches unchanged Intel bytes
for 132 cases per O1/O3 sanitizer build, covering types 0–32, two flag seeds
and high argument bits. Four unsupported inputs retain the original outbound
call and explicit stop; eight memory/code/budget cases reject. The fixture uses
owned stack/guard plumbing and is not an original-entry or full Windows oracle.
All 59,003 routes per build and ten altered-preparation controls pass.
ARM64 compilation is separate evidence, not a phone deployment.

`gta-cutscene-selector-code-v1` retains all 44,020 previous scalar bodies and
124 prior groups byte-for-byte, replaces only the reached placeholder and
adds 143 instructions: **58,988 operations / 126 groups**. The previous vector
extension, original assets, roots, runtime, permissions and execution bounds
stay intact. The next original-entry replay reuses125objects, builds three and links in
226.820670seconds. The original-entry native execution is running with unchanged
18b/1485s/1500sglobal limits and the qualified2Mwindow. Complete game/graphics initialization, interactive GTA, iPhone
play, 120 FPS, ≤10% phone work and sustained low heat remain unqualified.
No iPhone connection is needed yet.

Evidence:

- `gta-unpack-low-startup-v1/receipt.json`: successful original-entry run,
  exact prior API-prefix comparison, current snapshots and final guard.
- `unpack-progress-investigation-v1.json`: sealed independent inspection of
  final state, actual original caller, API tail and captured windows.
- `gta-cutscene-selector-code-v1/receipt.json`: matched private code coverage;
  the previous offline vector extension is inherited without modification.
- `cutscene-selector-qualified-v1/receipt.json`: literal generated routine,
  byte-identical Intel execution, supported/unknown input results, guard cases,
  dispatch routes and unchanged prior semantics. Only the fixture stack/guards
  are owned models; production behavior is unchanged.

Next-ranked boundaries: first the reached missing selector code; then whatever
actual original call/instruction/import follows its return. Complete startup,
original graphics resources and a first Mac scene remain later gates. No
speculative Windows API implementation or larger execution allowance is added.

## Actual continuation and next understood instruction — 13 November

**Current, 13 November — original seeded-table routine returns; next vector instruction qualified:**
The original-entry continuation completes in **1,027.333970 seconds**, at
**14,502,399,505 native-budget units / 25,577 API dispatches / 25,574 trace records**.
It adds 115,895 units and 7,476 calls, exactly 2,492 thread-data getter triples.
All 18,098 earlier records and the retained one-million-unit checkpoint compare.
It reaches **UNSUPPORTED 9 at `0x14194e19f`**, original `UNPCKLPS` (`0f14c8`),
in the next initializer. The current stack return is `0x141804ff4`; the original
seeded-table routine has returned. No interpreter, truncated trace or wall stop.

The raw run retains its failed comparison receipt: the old adapter paired new
clock values with the previous run's dates. A separate sealed reconciliation
corrects only that comparison interval and rejects ten corrupted inputs. No
game execution was repeated for this reporting fix, and raw data stays intact.

The narrow register-form vector translation now matches Intel in 5,120 state
cases per O1/O3 sanitizer build, including 640 alias cases per build, NaN bit
patterns, flags, MXCSR and other registers. Unsupported prefixes/memory forms
stay unsupported. ARM64 compilation is separate evidence, not a phone run.
Fresh preparation preserves every prior scalar body and admits three old vector
stops plus twelve captured successor instructions: 58,845 operations / 125 groups.
The new preparation passes10corruption rejections and58,860routes in each O1/O3
sanitizer build; existing core guard checks also pass. The fresh original-entry
replay builds five changed objects and reuses122. Its unchanged2Mwindow harness
links227.885000seconds; original-entry execution is running. Actual passage
through the vector initializer remains pending.
Full game/graphics initialization, interactive GTA, phone deployment, 120 FPS,
≤10% phone work and five-to-six-hour heat remain unqualified. No phone is needed
yet. See [the current startup investigation](JSNOW-INDEXED-VTABLE.md).

Evidence is under `Reports/local/jsnow-gta-intake-20261109/`:

- `gta-rng-window-startup-v2/receipt.json` retains the raw comparison failure
  and every unmodified trace/snapshot, with original execution bounds unchanged.
- `rng-window-semantic-reconciliation-v1/receipt.json` proves the own-run interval
  correction, earlier API signatures/literal repeated calls, narrow saved-QPC-cell
  comparison and ten corruption rejections. It does not repair or replace raw data.
- `rng-window-progress-investigation-v1.json` inspects actual final registers,
  stack/caller, image/XMM probes and 2,492 additional getter triples. The full
  output table and final TLS seed were not read; control passage is not a proof
  that every unsampled state byte or every startup instruction matches Windows.
- `unpack-low-qualified-v1/receipt.json` contains the Intel/bit-model/state checks
  and 13 rejected forms; existing UNPCKLPD and related operations remain exact.
- `gta-unpack-low-code-v1/receipt.json` binds original captured bytes and the
  offline extension. The active old compiler and all runtime sources stay intact.

`UNPCKLPS` interleaves the low two 32-bit lanes without floating-point arithmetic
or SIMD floating exceptions, as specified by the
[Intel instruction manual, volume 2B, UNPCKLPS](https://www.intel.com/content/dam/www/public/us/en/documents/manuals/64-ia-32-architectures-software-developer-vol-2b-manual.pdf).
The reached register-only subset uses a temporary to handle aliased operands.
Memory/REX/prefix forms outside this new subset are not silently admitted.
Original code guards run before each translated operation, including both vector
instructions in the newly discovered part of this initializer.

This is genuine control-flow progress into the next initializer, not a GTA frame.
The highest concrete blocker is now that vector instruction; the next step is
qualified original-entry execution with its smallest correct translation. Other
unsupported instructions and unknown code/API paths remain explicit stops.

## Earlier one-million-window execution — 13 November

`gta-rng-table-startup-v1` completes in **824.453640seconds**, at
**14,502,283,610native-budget units /18,101dispatches /18,098handled records**.
It adds **265,194units /17,109dispatches**. All989earlier records compare by the
qualified signatures/clock/pointer rules. No interpreter, trace truncation or
wall-bound stop occurs. Three objects build and123reuse; linking394.177265s.
These are Mac startup measurements, not game FPS or iPhone performance.

The actual result is **BUDGET5**, at`0x1418087aa`, exactly1,000,000units beyond
its existing observation anchor. RDI=2851, RSI=0x142bef450, RAX=0x2b946195,
RBX=0x2b940000, RCX=0x6195. The new calls are5703each ofGetLastError,
FlsGetValue andSetLastError; all are handled and retain zero error state.
FlsGetValue uses index1 and returns0x72001000, correlated to actual named lookup
36. Its records retain the observed-GetProcAddress provenance; this does not
claim an independent export-image oracle.

`rng-table-progress-investigation-v1.json` seals the actual receipt/runtime,
registers, stack, captures and limits. Independent unsigned recurrence from the
original observed seed1 gives exactly the last combined word and both halves
for2851iterations. Actual finalimageProbes[1] additionally reads32bytes at
0x142bef450: all eight initial words match that recurrence, recorded in
`rng-first-eight-words-witness-v1.json`. The full16,392-byte table and final TLS
state were not sampled. This is bounded original arithmetic/state evidence,
not a completed table, game initialization or a GTA scene.

### Why a larger diagnostic window is justified

The captured original routine has4096fixed iterations before its final bounded
seed-specific rejection step. The actual1Mwindow ends after2851iterations,
leaving1245, rather than reaching a compatibility error. `rng-window-qualified-v1`
checks this measured reason, the actual repeated calls, stack save and independent
random-register relation;12corrupted call/state/binary/bound cases reject.
Its private2Mstage header and harness retain the exact old1Mboundary as an
intermediate checkpoint. O1/O3 sanitizer checks each pass10owned prepared-PE
cases with all slice states and guest memory compared, plus10quota/checkpoint
boundary cases. Original game bytes, generated instructions, Win32 runtime,
CPU profile,18binstruction ceiling,1485snative wall and1500sprocess deadline stay.
This is an observation-policy change, not extra processing power or a game fix.

The next comparison must verify the old checkpoint and all17,109new repeated
API records, then inspect the real successor to this table. It must not claim
that a larger counter alone is gameplay or success. `gta-rng-window-startup-v2`
is the next fresh output; its combined driver is running qualification first.
All126game-code objects are eligible for exact reuse; the changed diagnostic
harness still requires linking. No guest checkpoint is restored or instruction
skipped; execution restarts at the original entry.

### Precise checkpoint and comparison correction

The actual old checkpoint contains the startupQueryPerformanceCounter output
from call29, retained at0x7000ffc0. That eight-byte value varies across launches.
`rng-checkpoint-clock-qualified-v1` verifies the real retained cell, accepts an
owned different-clock/API-output pair and rejects nine unrelated or mismatched
state/output changes. Every other checkpoint field remains literal. Both raw
clock cells and API outputs stay recorded; there is no blanket memory mask.

The first window preflight is deliberately stopped before any build or game
execution. Its source snapshot/status remain in`rng-window-preflight-refinement-v1`.
The correctedv2comparer also sends only the first989API records through historical
prefix validators after comparing the next17,109records literally. It retains
all raw records and executed counters; this avoids repeatedly copying irrelevant
late dictionaries through the old validators. No measured speed gain is claimed.
The global/window bounds, command and qualified harness changes are validated
before any historical policy-only comparison view is constructed.

### Constructor-table witness and limits

`table-startup-witness-v3.json` cross-checks the saved table cursor with the
captured target and adjacent original loop return. A stale saved word at
0x1419b23e8 selects a different initializer; the matching current word is
0x1419b23f8, selecting0x14194e08c. Original LEA instructions establish a raw
8062-slot range from0x1419b0ed8to0x1419c0ac8, including a captured leading null.
The previous preparation range starts8byteslater and contains8061slots. The
matching slot is676in the raw range,675in the preparation range. These are
positions, not counts of verified completed initializers or percentages of game
completion. Both earlier failed inference sources are retained. This evidence
is consistent with the reached original caller, not a whole-program oracle.

Complete initialization, graphics initialization, an original GTA frame,
interactive play, stable extended play, physical iPhone deployment and
quality/FPS/power/five-to-six-hour heat qualification remain separate and false.
No iPhone connection or private-game upload is appropriate before the first
original Mac scene and delivery gates in the selected PDF are satisfied.

## Previous result and table requirement — 13 November

The larger registration batch passes in `gta-registration-page-startup-v1`:
**14,502,018,416 native-budget units / 992 dispatches / 989 handled records**,
in **776.842608 seconds**. This adds **5,791 units and 140 dispatches**. All 849
previous API records compare according to the qualified signature/clock/pointer
rules. Runtime, observer, original input and native limits remain unchanged;
there is no interpreter, trace truncation or wall-bound stop. Four objects build,
121 reuse; host linking takes 299.894566 seconds. These are Mac startup timings,
not game FPS or phone performance.

The added calls are 20 lock entries, 20 exits, 38 pointer encodes, 38 decodes,
19 heap-size queries and five lock initializations. The latter pass the actual
0x3e8 spin request under the declared single-CPU profile and produce observed
40-byte unlocked records. Each heap query returns 0x400 for allocation
0x72003560. `registration-page-progress-investigation-v1.json` independently
seals the actual receipt/runtime and records final state, raw API additions,
stack and captures. The result contains no original GTA scene.

### Reached table initialization

The next actual guard is **0x1412eede8**, with stack return **0x1412ea096**,
matching original CALL **0x1412ea091**. Final RDX=0x142bef450, R8=1,
RCX=0x141f25ec9, RSP=0x7000ff38. Two admitted 4 KiB views agree. The first
116 bytes preserve registers, initialize the existing CRT generator from R8D,
fill 4,096 words from pairs of 15-bit values, then generate a further word below
0x303eee84 and store the final marker 4095. The supplied object pointer is not
used by this routine; RDX selects its output. This description is inferred from
captured original code, not a sampled completed live table.

Its original seed helper at0x1417f91ac and random helper at0x1417f9180 are in a
previous captured CRT window. The latter already prepares. Both obtain the
existing per-thread data through0x1418087a8; the random state is the DWORD at
thread-data+28. Their original unsigned recurrence is214013*state+2531011,
with the upper15bits returned. There is no newly invented game random routine,
API stub, changed executable, root, instruction emitter or runtime service.

`gta-rng-table-code-v1` admits the matched4KiB capture:58,833operations /
124groups /366windows /1,293,585bytes. It adds39addresses, upgrades only two
old missing-coverage placeholders in group55 and appends123. All43,993old
scalar bodies and122other groups remain exact. The current65536static-operation
cap,4251roots, live-code/permission checks and native bounds remain.

`rng-table-qualified-v3` copies all50selected original dispatch bodies and30
scalar functions literally into a controlled native routing wrapper. It executes
the full116-byte initializer plus the original seed/random arithmetic. Only the
thread-data getter is explicitly modeled with owned TLS memory; original getter
APIs are not claimed exercised by that fixture. At each O1/O3 ASan/UBSan level,
12positive cases check every output byte, canaries, TLS bytes/final seed, saved
registers/SIMD, final flags and register results. Seeds include0,1,sign boundary,
allones and0x12345678; two extra tail retries are observed across those cases.
Fourteen rejections cover short/null/read-only output/TLS, null TLS result,
non-executable/changed code, budget and stack denial. Twelve altered-evidence
controls reject;58,848routes pass each. Group123compiles for ARM64 only.

The failedv1 harness omitted the original return dispatch label; failedv2
expected only the low random half in EAX, while the original OR instruction
returns the combined word. Both source snapshots/receipts remain. The corrected
owned expectation and wrapper do not change generated GTA instructions.

### Recorder requirement and next original run

The actual prefix already uses989of1024diagnostic records. This routine invokes
the existing CRT thread-data getter more than8192times, making that log too small.
`table-trace-capacity-qualified-v1` changes only a private diagnostic header's
capacity to32768; observer C and original source headers remain unchanged.
O1/O3 checks compare baseline/candidate CPU and memory effects, rejection
forwarding, trace overflow behavior, raw slots, unreadable reads and module
admission barriers. All four comparisons pass. The recorder occupies49,807,424
Mac bytes; this is diagnostic memory, not a new phone requirement or game cache.
The old stack-local owned fixture uses static test storage for both capacities;
the actual game harness already uses calloc. Guest/native execution bounds stay.

`rng-table-prefix-qualified-v1` now qualifies the989-call receipt comparison:
12altered binding, observer, coverage, required-argument, pointer/result and lock
cases reject; a deliberately unused register difference is accepted and retained.
`run_jsnow_rng_table_step.py` is building its fresh original-entry replay, with
three changed objects and123reused objects. Required arguments/results, own-run pointer
math and all five actual lock outputs remain checked. Unused/volatile raw
register differences remain recorded. The observer-capacity-only metadata view
is explicit; no API record, game state or command is replaced for comparison.
The source-bound previous1GiB proof-archive failure is not repeated; all original
comparison inputs stay loaded. Actual table execution is pending.

In simple terms, GTA has moved through more of its real setup and is now preparing
one of its data tables. The table's calculations work in a controlled check;
the original game must still pass that path. Complete initialization, original
graphics/scene, gameplay, phone deployment and all quality/FPS/power/long-heat
milestones remain unqualified. No iPhone connection is needed for this step.

## Previous original execution and captured batch — 13 November

`gta-list-registration-startup-v1` completes in **1,191.031681 seconds**, at
**14,502,012,625 native-budget units / 852 dispatches / 849 handled records**.
It adds 114 units and seven dispatches. The runtime, observer, original entry
and 18-billion-unit / 1,485-second native / 1,500-second process limits remain.
All 842 earlier records compare by the qualified signature/clock/pointer rules.
The next actual missing-code guard is `0x141307b14`; the final stack return
`0x1408fb0ee` matches original CALL `0x1408fb0e9`. RCX=`0x141ff3388`,
RDX/RBX=`0x1425491b0`, RSP=`0x7000ff08`. Three objects rebuild and 121 reuse;
host linking takes 453.159508 seconds. These times measure this Mac experiment,
not game FPS or iPhone performance.

The seven new calls are lock entry, two pointer decodes, HeapSize, two pointer
encodes and lock exit. The decoded allocation pointers are `0x72003560` and
`0x720037e0`; HeapSize returns 400 for the first. Raw unused and volatile
registers remain recorded. `list-registration-progress-investigation-v1.json`
seals the actual receipt/runtime, final stack and captures. The object probe
at `0x1425491b0` directly contains the ten bytes **TakPvw8NAS** at offset 20.
`registration-witnesses-v1.json` checks those bytes against the original alphabet
and default seed calculation, and confirms 3,972 overlapping code bytes match
between the name/list captures. Live seed globals and the live alphabet were
not sampled; this is constrained consistency evidence, not a whole-game oracle.

The 23-byte reached routine inserts the object into a second registry, increments
its total count and conditionally increments its enabled count. Rather than
admitting only that routine, `gta-registration-page-code-v1` prepares its matched
4 KiB capture: **58,794 operations / 123 groups / 365 windows / 1,289,489 bytes**.
It replaces only two missing-coverage placeholders, adds 121 addresses, changes
groups 2 and 55, and appends group 122. All 43,908 old scalar bodies and the
other 120 old groups are exact. Roots, emitters, runtime, permissions and native
execution bounds remain. This does not establish every routine in that page.

`registration-page-qualified-v1` passes 72 state cases and ten rejected cases
at each O1/O3 ASan/UBSan level using the full generated insertion routine and
owned memory. Cases check exact registry/object bytes, conditional/wrapping
counts, flags, saved registers/SIMD, null/short/read-only memory, NX/changed code,
budget and return-stack denial. Twelve corrupted-evidence cases reject;
58,809 routing cases pass at each level with explicit owned callee stubs.
Group 122 compiles for ARM64; this is not a phone installation.
`registration-page-prefix-qualified-v1` checks all 849 prior API records by
the existing signature rules and rejects six altered binding/result controls.

The combined `run_jsnow_registration_page_step.py` starts a fresh original-entry
replay using those proofs. Four objects rebuild; runtime and execution limits
stay unchanged. Its actual result is recorded above. A proposed lossless proof-memory archive
is **not used**: it exceeds its own 1 GiB bound, so the driver retains the full
comparison inputs and explicitly records the skipped optimization. No guest
state or safety bound changes. There is no claimed speed gain from that archive.

In simple terms, more of GTA's real setup instructions can now run, but it has
not drawn a game scene. Complete initialization, graphics, interactive gameplay,
stable extended play, iPhone deployment and quality/FPS/power/long-heat tests
remain separate unqualified milestones. The phone is not needed at this stage.

## Previous implementation — list registration, 13 November

The reached 121-byte routine now has exact native preparation in
`gta-list-registration-code-v1`: 58,673 operations / 122 groups / 364 windows /
1,285,393 captured bytes. Only the old missing-code entry in group 55 changes;
29 new addresses append in group 121. All 43,882 existing scalar bodies and
120 of 121 old groups remain exact. Original input, roots, emitters, runtime,
page/code guards and execution limits remain unchanged.

`list-registration-qualified-v1` passes 36 owned-state cases and nine rejection
cases at each O1/O3 ASan/UBSan level. The fixture executes the whole generated
routine, including the actual guarded first memory read: its scalar function
and dispatch body are copied literally into a sealed entry wrapper. It checks
first/subsequent registration, preserved unrelated flag bits, zero/nonzero
heads, count wrap, exact global/object byte changes, saved registers/SIMD,
null/short/read-only storage, denied reads, NX/changed code, budget and denied
return-stack reads. This is owned guest memory, not actual GTA global data.
Twelve changed-evidence controls reject. Routing checks pass 58,688 cases at
each optimization level with owned stubs; the appended group compiles for ARM64.

The new receipt adapter reuses the unchanged 842-call clock/pointer/signature
comparison and checks its own preparation/qualification/coverage bindings.
`run_jsnow_list_registration_step.py` qualifies that adapter, then starts the
original-entry replay in the same process. The source-bound input cache avoids
loading the full prior evidence twice; replay still verifies the saved proof
and source hashes. No guest checkpoint, instruction skip or larger limit is
introduced. The original list-helper replay has now completed; see the current result above.
The first scene, phone gameplay and every performance/thermal target remain pending.

## Latest actual continuation — name generator, 13 November

`gta-name-generator-startup-v1` completes in **701.780124 seconds** at
**14,502,012,511 native-budget units / 845 dispatches / 842 handled trace records**.
It passes the old captured-name-helper guard, adding **338 units / zero dispatches**,
and reaches a different CODE_CHANGED stop at **`0x141307a98`**. The final raw
receipt has no failure. There is no interpreter, trace truncation, wall-bound
stop, changed original game file or native-limit increase. All compiled runtime
sources are identical to the preceding timer run. Three objects rebuilt,
120 reused; the host link took 242.617325 seconds.

The prior 529-record semantic proof and signature-aware comparison of the next
313 calls both pass. The latter retains 179 records with raw differences:
91 have changed RAX results, 90 have changed argument registers and 46 have
changed pre-call RAX (categories overlap). The report proves encoded/decoded
pointer relationships against each run's own secret, compares required inputs
and returned original pointers/heap results, checks timer DWORDs and preserves
errors, guarded import identities and every raw value. Unused argument registers
and volatile/void-result state are not claimed equal. This is bounded API-prefix
comparison, not an independent Windows oracle for every guest state.

`name-generator-progress-investigation-v1.json` independently verifies the
sealed receipt/runtime sources and reuses its qualified comparison. It records
actual return `0x14130338b`, matching original CALL `0x141303386`→`0x141307a98`.
Final RCX/RBX=`0x141ff3388`, RSP=`0x7000fed8`, XMM0 is zero. These observations
are consistent with passage through the previously qualified helper; its ten
output bytes and final seed globals are not directly sampled and are not
claimed byte-verified in this original-game run. A changed address alone is
not the semantic proof.

### Next reached requirement: list registration

Two admitted 4 KiB views agree at `0x141307a98`. The first **121 bytes** form a
complete routine ending at `0x141307b10`. Existing preparation has only a
missing-live-code placeholder there. Sequential decoding shows only already
supported integer/memory/branch/return operations, with no imported or direct
callee. Its three flag tests refer to the same global bit. On the first call
it sets that bit and clears the count; it writes the previous head (or zero on
the first call) to object+32, makes the supplied object the global head, and
increments the 32-bit count. These are inferred code semantics, not sampled
actual final global values. No game output is substituted for this routine.

The smallest next implementation is exact admission of those 121 captured bytes
with all earlier supported operations, source bodies, globals, permissions and
stale-code checks intact. Independent cases should cover first/subsequent
registration, preserved unrelated flag bits, 32-bit count wrap, exact object
write boundaries, null/short/read-only memory, non-executable/changed code and
budget rejection; then replay from the original entry. Unknown future APIs or
instructions remain explicit stops. No speculative Windows service is required
by this routine. Direct globals/output observation may be added only if needed
and must preserve guest state and denied-read reporting.

The completed timer and name-generator runs are **startup execution** progress.
Complete initialization, graphics initialization, an original GTA scene,
interactive play, stable extended play, physical iPhone deployment and
quality/FPS/power/five-to-six-hour thermal qualification remain separate and
unachieved. No phone connection is needed for this next code-coverage task.

## Previous actual continuation — timer, 13 November

The original-entry timer replay completes in **775.291127 seconds**, at
**14,502,012,173 native-budget units / 845 dispatches / 842 handled API records**.
It adds **6,375 units / 313 dispatches**, including four actual
`winmm!timeGetTime` calls. No interpreter, trace truncation or wall bound occurs.
The next CODE_CHANGED stop is `0x1413055b4`, an old missing-live-code placeholder.
It is not complete initialization, a graphics initialization or a GTA frame.

The raw `gta-timer-startup-v1/receipt.json` remains INCOMPLETE. Its comparator
passed the immediate preparation model but supplied current “no new layout
change” flags to an ancestor that expects its historical layout-change flags.
This is a comparison metadata error. `timer-semantic-reconciliation-v1` proves
the timer's literal unchanged dispatcher, adapts only those two historical
metadata flags in a private comparison view, and verifies all 529 previous
records through the existing clock/cookie/pointer proofs. Eight deliberate
layout/runtime/qualification/pointer/error/argument/bound corruptions fail.
It changes no raw observation, command, game instruction or runtime behavior.
`timer-progress-investigation-v1.json` reuses that sealed proof, verifies all
actual runtime sources, and independently inspects the final stack and views.

The final stack top is `0x14130335c`, matching the original five-byte CALL at
`0x141303357`. RCX is `0x1425491c4`, RSP is `0x7000fed8`. Two admitted 4 KiB
captures agree at the new stop. The selected 215 bytes end at `0x14130568a`.
The original code initializes saved state when needed, produces ten values
using a 64-bit multiply/add generator, reduces each to a 62-entry alphabet,
and writes ten bytes. It uses the already prepared seed initializer at
`0x1412ea054`. Its scalar and MOVSS operations already have native emitters.
The actual output bytes have not been produced or sampled by this new run.

`gta-name-generator-code-v1` upgrades only the reached placeholder in group 55,
adds 54 addresses in new group 120, and preserves all 43,849 existing scalar
bodies and 119 of 120 old groups. It retains the same 4,251 roots and unchanged
compiler/runtime/ISA/native limits. Totals: 58,644 operations, 121 groups,
363 windows and 1,285,272 captured bytes.

`name-generator-qualified-v1` passes 16 owned-data cases and seven rejection
cases at each O1/O3 ASan/UBSan level. An independent unsigned multiply/add and
modulo oracle checks both initialization branches, varied seeds, exact ten-byte
writes, saved state and register/SIMD preservation. The initial unchanged RBX
push is pre-established, and the existing seed initializer is an explicit owned
callee model; those checks do not claim full runtime or actual GTA execution.
Twelve code/window/body/route/permission corruptions are rejected. Each native
route check exercises 58,659 routes with owned stubs; ARM64 compilation is
separate from phone deployment. `name-generator-prefix-qualified-v1` verifies
the earlier 529-record semantic comparison plus the next 313 API calls according
to their signatures. Required arguments, decoded pointers, heap results, guards,
errors and own-run pointer math remain checked; timers and unused/volatile raw
register differences are retained explicitly. Eight meaningful corruptions fail;
a deliberately changed unused no-argument timer register is accepted and its
raw difference retained. This is not whole-program Windows-equivalence proof.

`gta-name-generator-startup-v1` starts a fresh original-entry build/replay on the
sole lane. It preserves the timer runtime, observer and native limits and reuses
unchanged objects. That historical launch has now completed; see the latest result above. No
phone is needed until the original-scene and delivery gates are satisfied.

### Current next requirements

| Priority | Reached behavior and gap | Smallest correct next action | Evidence required |
|---|---|---|---|
| 1 | The actual seeded table runs but ends at its1Mobservation limit. | Complete the qualified2Mwindow replay and inspect the real successor. | Old1Mcheckpoint with precisely verified clock cell, all18098prior API records and unchanged game/runtime/global bounds. |
| 2 | Initialization and original graphics state remain incomplete. | Continue only understood original dependencies toward the first real scene. | Captured code/state, semantic/rejection checks and original-entry comparison. |
| 3 | No original GTA scene or target-performance result exists. | Qualify scene, private delivery and physical iPhone gameplay before acceptance claims. | Separate initialization, graphics, gameplay, deployment, quality/FPS/power and sustained thermals. |

## Previous actual continuation — 13 November

The array helper passes in original-entry GTA. `gta-pointer-array-startup-v1`
runs739.763220seconds, adding12,879units /178dispatches, to14,502,005,798units /
532dispatches /529backend records, all529handled. The new actual CODE_CHANGED
is`0x1412e3ad8`; there is no interpreter, trace truncation or wall-bound stop.
This demonstrates further initialization, not complete game initialization.

The raw run receipt stays INCOMPLETE because the newly written flat comparator
required clocks and pointer-secret-derived values to match literally between
launches. That comparison was too strict. It is not a game/runtime fix.
`pointer-array-semantic-reconciliation-v1` preserves the failed receipt and
separately verifies all351earlier records with the existing own-run clock,
cookie and rotation/XOR pointer proofs. It adds no new conditioning rule and
rejects8changed clock/encoding/result/error/argument/runtime/bound cases.
All unsupported checks and raw observations remain intact. An initial progress
message incorrectly blamed a trace cap; the actual529-record trace disproves
that and was corrected before any observer change.

The next reached code is the seven-byte import-tail jump
`48ff25750f5f00`. Its RIP-relative IAT address`0x1418d4a54` already identifies
`winmm.dll!timeGetTime`. Both live4KiBviews agree. The current stack return is
`0x140a92541`; no timer service call has yet been observed beyond this guard.
The exact admission replaces only that placeholder/group54, adds no operation
addresses or roots, and preserves the complete global entry dispatcher.

The isolated timer candidate uses the real host continuous clock, converted to
DWORD milliseconds with the documented wrap. It does not reset time at game
launch or manufacture successful calls. The implementation follows Microsoft's
[timeGetTime contract](https://learn.microsoft.com/en-us/windows/win32/api/timeapi/nf-timeapi-timegettime)
and Apple's [continuous-clock guidance](https://developer.apple.com/documentation/kernel/1646199-mach_continuous_time).
O1/O3 ASan/UBSan checks use an SDK-built Windows import, bracket real readings,
test32-bit wrap/conversion inputs and preserve nonreturn registers, flags and
LastError. ARM64 compilation is separate from deployment. Unknown WinMM
functions remain unsupported; this is not a complete multimedia DLL.

The initial timer-thunk preflight uses the wrong parent for a nested proof's
artifact paths, stops before output and is preserved separately. The first
thunk qualifier also rejects an expected section string with an extra blank
line; that failed receipt/source snapshot stays. The exact expected newline is
corrected without changing generated game code or runtime behavior.

## Previous actual result — 13 November

`gta-small-copy-startup-v2` completes in **769.746730seconds** at
**14,501,992,919 native-budget units /354dispatches /351handled records**.
All351prior records compare; the exact original-entry replay adds30units and
no API dispatch. Runtime/observer/native limits remain unchanged. This passes
the previous copier stop and returns into original initialization. The observer
does not capture the allocated string payload, so direct copied-byte equality
is not claimed. It produces no GTA frame or completed initialization.

The actual next CODE_CHANGED is **`0x14061ffe4`**, an old missing-live-code
placeholder, not an ignored guard. Current RCX is`0x3000008040`; stack return
`0x14089e945` matches the existing original CALL at`0x14089e940`. Two identical
4KiBviews contain a120-byte routine ending at`0x14062005b`. It compares16-bit
count/capacity fields, allocates a larger pointer buffer when they match,
copies existing pointer entries, frees the old buffer through an existing
callee, increments count and returns the next slot. Object count/capacity and
payload are not directly sampled at this stop; allocation success is not assumed.

The next concrete requirement is exact code admission for that helper. Its
existing allocation/free callees and word arithmetic support need no speculative
API or ISA changes. Unknown future paths remain explicit stops. Independent
checks use owned count/capacity/buffers and controlled callees; full GTA replay
must still establish the actual continuation. The preparation adds34addresses,
upgrades only the reached placeholder, preserves43,831old scalar bodies and
118of119old groups, and changes no roots/runtime/native limit. New totals:
58,590operations,361windows,1,285,050captured bytes. The first original scene,
private prepared delivery, physical-phone gameplay and performance/thermal
qualification remain separate unfinished milestones.

### Next requirements, ranked by the available evidence

| Priority | Original behavior / current gap | Smallest correct action | Independent check |
|---|---|---|---|
| 1 | CALL at14089e940 enters a120-byte helper whose old preparation is missing code. The original bytes read count/capacity, append a slot and grow/copy/free when full. JSNOW currently stops before its first instruction. | Prepare only those exact captured bytes with unchanged emitters and existing allocation/free callees; retain all guard and error paths. | Exact source/window delta, global routing, owned data/callee cases for both branches and rejection paths, then original-entry replay. |
| 2 | Current object fields and allocated string payload are not in the observer's permitted sample set. Register/control evidence cannot establish their exact contents. | Preserve this evidence limit; inspect subsequent captured state and add a bounded read-only guest observation only if required for the next compatibility decision. | Read failures remain failures; any future read must preserve guest CPU/result/memory and compare raw bytes, not inferred values. |
| 3 | Future allocator/free indirect targets, imports and graphics state have not been reached beyond this boundary. Static unsupported entries are not proof they will execute next. | Inspect the actual next stop before changing another API/instruction or claiming initialization. | Preserve the351-record prefix and compare runtime sources, native bounds, final registers, stack and execution error. |

`pointer-array-qualified-v1` passes14altered-evidence rejection cases and58,605
native routing cases at each O1/O3 sanitizer level. The actual new generated
helper tail passes10owned-data cases and7rejected access/guard/budget cases at
each level; allocation/free are controlled callees in this isolated fixture.
The first unchanged stack save is pre-established, so it is not claimed tested
as executed there. The group also compiles for ARM64 iOS, which is compilation
evidence only. The original-entry replay now builds three changed objects,
reuses119objects and links on the sole build lane. No native GTA result from
that new build is available yet.

**Historical replay status, 12 November:** the first copier replay stopped without a final
result. Its last logged progress is 6,187,495,424 units / 25 API calls; that log
does not reach the new copy path. The process and its exec session are absent,
and no exit code or termination cause is known. Its raw files and unchanged
receipt are preserved, with a separate artifact seal in
`small-copy-interruption-v1/observation.json`. A fresh
`gta-small-copy-startup-v2` retries the exact linked binary without rebuilding,
from the original entry and within the same native limits. Its process is
independent of the chat command session. No new startup result is claimed yet.

## Previous actual result:13-byte allocation succeeds; copier case is next

`gta-string-duplicate-startup-v2` completes in **889.033185seconds** at
**14,501,992,889 native-budget units /354dispatches /351handled backend records**.
All349previous records compare. It adds6,957units/two dispatches, passes the
old missing-code guard and enters the exact original94-byte routine. Actual
record350 requests13bytes at alignment1; record351 retains RAX`0x300000c040`.
Both are the original pool's Enter/LeaveCriticalSection calls with LastError0.

The new CONTROL is **`0x1417f81e1`→`0x1417f8300`**. Current R8/RBX=13,
RCX/R10/R11=`0x300000c040`, RDX=`0x141a340a8`, R9=`0x140000000`. The current
stack return`0x1402b7d63` matches the original copier call. The13-byte case
has not executed at this stop, so actual destination bytes/copy completion are
not claimed. The independent string investigator binds the raw result, runtime
and349-record comparison; no interpreter, trace truncation or wall stop occurred.

### Bounded case-family preparation and checks

The original`CMP R8,16` at`0x1417f8116` and unsigned JBE at`0x1417f811a`
select the0–16path. Its indexed32-bit load at`0x1417f81d6` reads the captured
17-entry table at`0x1417f81e3`; ADD uses the original image base before JMP RAX.
Actual entry13 resolves to`0x1417f8300`. All17targets and their bytes are already
in the existing live-code windows. No encrypted file bytes substitute for code.

`gta-small-copy-code-v1` adds17qualified roots/100instructions:58,556operations,
4,251roots, the same360windows/1,284,930bytes. All58,456old operation records,
43,782scalar bodies and118old C groups remain exact. New group118 contains the
copy cases. Default compiler/ISA/runtime and native execution limits remain.

`small-copy-functional-v2` executes those actual generated case bodies with
an owned bounded-memory/return backend. At each O1/O3 sanitizer level it checks
817positive cases (sizes/unaligned inputs/flags/zero),561overlap cases and131
rejected access, execution, changed-code and budget cases. A snapshot-of-input
byte oracle checks writes; return/flags/nonvolatile state and SIMD effects are
checked. This is isolated case behavior, not the full core, a Windows oracle,
a complete string operation in GTA or a game frame. Core permission/stack code
remains unchanged and retains its earlier qualification.

The initial owned fixture wrongly required XMM0 unchanged for every case.
Captured case16 explicitly loads16source bytes into XMM0. The failed fixture,
binary and log remain; the correction checks that exact source value, all other
SIMD registers and the unchanged control state. No engine code was changed.

`small-copy-qualified-v1` binds the controlled-case artifacts/inputs during
reuse, rejects14altered table/root/guard/body/prefix cases and executes58,571
routing/gate cases at both O1/O3 with owned stubs. The new group also compiles
for ARM64 iOS; that is not a signed application or phone run.
`gta-small-copy-startup-v1` begins original-entry replay with these bounded
targets but is interrupted before a final result; v2 reuses its sealed binary.
Both preserve the previous observer/runtime and execution limits. The
selected PDF path remains Mac preparation, private Telegram delivery and native
JSNOW on the phone. Full init, original GTA graphics/gameplay,120FPS,≤10%phone
work/power and extended low heat remain unqualified. No phone is needed now.


## Previous actual result: original constructor reaches its string duplication

`gta-remaining-initializers-startup-v3` completes in **943.685211 seconds** at
**14,501,985,932 native-budget units / 352 dispatches / 349 backend records,
all 349 handled**. This adds **7,301 units / four dispatches**; all 345 preceding
records compare. The exact sealed v2 binary is reused with unchanged runtime,
original entry, observer and 18b/1485s/1500s/1m-follow-up bounds. The larger
preparation is slower than the preceding smaller build; no speed/FPS improvement
is claimed from the new execution count.

New records346–349 are two EnterCriticalSection/LeaveCriticalSection pairs for
`0x141f1b498`. Their actual caller requests are24 and32bytes at16-byte alignment;
the leave calls retain RAX`0x3000008040` and`0x3000008060`, respectively, with
LastError zero. These support continued original allocation behavior, without
an independent Windows execution oracle.

The next actual CODE_CHANGED stop is **`0x1402b7d18`**. Its old preparation is
an explicit missing-live-code placeholder with original byte`d0`; current live
code starts`48895c2408`. Two identical checked4KiBreadouts agree. The guard
stays in force. Stack top`0x140815446` matches the return from the original
CALL at`0x140815441`. The saved initializer-loop return`0x141804ff4`, inner
return`0x14195b80c` and cursor`0x1419b1af8` support table entry387 in progress,
after259earlier entries of this batch. This is bounded stack/control-flow
evidence, not a complete independent trace of every callback.

RCX`0x141a340a8` points to captured **“Riots Tuning”** bytes. Sequential decoding
finds the reached routine ends after **94 bytes /29 instructions**. Its nullable
input path returns zero; the non-null path counts bytes, requests length+one,
copies the bytes and returns the allocated pointer. Its two direct callees,
`0x140001050` and`0x1417f8110`, already have prepared entries. No game behavior,
API result, executable or asset is patched to provide a string result.

`remaining-initializers-progress-investigation-v1.json` seals raw execution,
previous API comparison, runtime closure, current registers and stack evidence.
Complete initialization, an original GTA frame, interactive gameplay, phone
execution,120FPS,≤10%phone work/power and extended low heat remain unqualified.

### Exact94-byte continuation prepared

`gta-string-duplicate-code-v2` selects only94of the captured4,096bytes. The new
preparation has58,456operations /360windows /1,284,930bytes and the same4,234roots.
It adds28addresses and upgrades only the reached placeholder. All43,761prior
scalar bodies are identical;116of117prior groups remain byte-identical. Group29
changes only at the upgraded target, and group117contains the new addresses.
The hot groups17–19, instruction emitters, active compiler and runtime remain.
No further code capture is needed for this routine. Its actual result is pending.
`string-duplicate-qualified-v1` rejects16altered capture, guard, root, code,
limit and record346–349cases. O1/O3 sanitizer runs of the generated global
routing pass58,471cases each using owned stubs. The unchanged345-record parent
proof is reused by exact hashes. These tests are not execution of the game
instruction bodies. `gta-string-duplicate-startup-v1` starts original-entry
replay with the same runtime, observer and native bounds.
The v1 launch stops before compilation when an AC-only assertion observes the
Mac on98%battery; its receipt is preserved. The v2 driver records the actual
power source and prevents idle sleep on battery, adding the stronger system
assertion when AC is present. It does not change game state or native limits.
V2 compiles3objects and reuses117; its actual outcome remains pending.

The initial preparer is interrupted during preflight after detecting a leftover
metadata-list reset; it would have erased the coverage-upgrade report. Its source
and stop explanation are preserved under`string-duplicate-preparer-before-v2`.
The reset is removed before new output; v2 independently records the one actual
upgrade. The completed parent comparison is reused by exact receipt/source hashes
instead of recomputing the unchanged earlier history for preparation.


## Previous actual result: indexed accessor returns to the initializer table

`gta-pool-accessor-startup-v1` finishes in **623.401660 seconds**, adding
**1,755 native-budget units / seven dispatches** to reach **14,501,978,631
units / 348 dispatches / 345 trace records, all345handled**. All338previous
records compare. The actual runtime closure, original entry and native limits
remain unchanged;27 old/new translation groups are compiled or reused as bound
by the receipt. No original executable or game asset changes.

The additional calls are EnterCriticalSection, DecodePointer twice, HeapSize,
EncodePointer twice and LeaveCriticalSection. HeapSize returns256for the
actual callback-array allocation at `0x72002260`; the two decoded pointers are
`0x72002260` and `0x720022d0`. The registered callback is`0x14199e5a0`, and the
new encoded end corresponds to`0x720022d8`. This is on-exit registration during
startup, not a graphics call. LastError remains zero. The independent accessor
inspector binds the raw native output, previous comparison and runtime hashes.

The next actual CONTROL is **`0x141804ff2` → `0x14195b8b4`**: the existing
initializer-loop CALL RAX. RBX=`0x1419b12e0` selects the current pointer; RDI=
`0x1419c0ac8` is its end. The remaining63,464bytes contain**7,933unique non-null
pointers**, matching the preserved original image. Existing checked intake and
direct-dependency captures cover their entry bytes. The exact3,072-byte BINK
section tail covers the one entry whose full4KiBread was denied earlier; no
permission relaxation or new capture is needed.

Next prepare the remaining table as a batch within the existing isolated
8,192-root/65,536-operation profile. Keep each original callback and all
unsupported stops; captured entry bytes are not proof of complete functions or
correct whole-program Windows behavior. The complete game, original GTA frame,
phone deployment,120FPS,≤10%phone work/power and5–6hheat targets remain open.


## Bounded batch prepared from the existing live captures

`remaining-initializers-plan-v1` preserves a failed all 7,933-entry graph attempt:
it exceeds the existing 65,536-instruction ceiling. The limit is unchanged.
`remaining-initializers-plan-v2` selects the next 4,096 entries in their original
table order (4,234 total roots). It discovers57,962 partial operations, then
repairs 33 artificial instruction cuts using already captured contiguous bytes.
The final graph has58,428 operations /359 windows /1,284,836 bytes; the byte union
is identical to the prior capture union. Three genuinely short/unavailable
boundary stops and the other unsupported operations remain explicit.

`gta-remaining-initializers-code-v1` generates that exact graph. All 12,690 prior
instruction meanings and9,292 prior scalar bodies compare; all 27 previous group
files remain byte-identical. Of the prior operation metadata,663 window hashes
change because of realignment; no instruction bytes or semantics change.
Ninety new groups append to the prior layout (117 total). The batch adds no
runtime API, instruction emitter, game patch or native execution allowance.
Its 877 static unsupported stops are not all proven reached. In particular,
508 decoded`RET imm16=0`stops are a possible future requirement, not a reason to
skip instructions or assert startup completion. `remaining-initializers-qualified-v1` rejects 21 altered-evidence cases. The
actual generated global dispatcher passes 58,443 route/gate/return/denial cases
at both O1 and O3 under ASan/UBSan with owned stubs; these do not execute game
instruction bodies. `gta-remaining-initializers-startup-v1` begins the original-entry
replay using the same runtime and native limits. It reuses prior object files
and builds the 90 new cold groups as O3 native objects without ThinLTO to bound
linking cost. New actual execution evidence is pending.

## Build-mode investigation before the full replay

The first batch build completes: 91 new objects, 27 reused groups, and a
339.059290-second link. Its original-entry execution is intentionally stopped
with SIGTERM after the sparse log reaches 2,249,998,336 units / 25 dispatches.
The receipt remains INCOMPLETE, with the stop note and raw log preserved; it
establishes no new GTA startup boundary.

`entry-build-prefix-v1` then runs both sealed binaries sequentially to the same
reduced diagnostic ceiling of 562,499,584 units. The entire resulting guest
observation, including all 25 API records, registers and sampled memory, is
identical. The old build takes 41.346778 seconds; the new build takes 59.010871
seconds, a 1.427218 ratio. This is a matched-prefix build-speed comparison, not
new game coverage, a Windows oracle or an FPS measurement.

`gta-remaining-initializers-startup-v2` restores ThinLTO for the entry/metadata
object while reusing all 117 group objects. Its separate prefix diagnostic must
preserve the exact observation and establish material recovery before the
original 18-billion-unit full replay. The primary native limits are unchanged;
only the explicitly labelled diagnostic uses a smaller ceiling. Outcome pending.

### Entry-only experiment does not materially recover speed; full replay selected

The v2 entry-only link finishes in352.466599seconds, reusing117groups plus the
image object and compiling only the entry object. Its exact-state prefix is
56.334587seconds, a1.047507speed ratio over v1; the explicit1.2recovery gate
rejects it. That receipt stays INCOMPLETE and no full replay occurred there.
The exact registers, sampled memory and all25API records still match.

A separate hot-range prototype qualifies165,159target/gate/adjacent-invalid
routes at both optimization levels. Its range covers only159tail entries above
`0x143afaaeb`, outside much of the observed prefix. It is not applied to this
run. Its preparation and qualification are retained as an unused experiment.

`gta-remaining-initializers-startup-v3` reuses the exact sealed v2 binary for the
full original-entry continuation, with no rebuild, checkpoint or extra native
allowance. The build-speed recovery hypothesis is not accepted as a success;
correctness is supported by exact-state prefix comparison and the qualified
batch routing. Existing native bounds still constrain the full run. The receipt
separates reused build-command provenance from commands actually executed in v3.
Actual new callback execution and the next compatibility boundary are pending.

## Previous actual result: allocation continues, object accessor reached

The completed sealed-binary retry `gta-pool-unlink-startup-v2` runs for
715.922314 seconds and reaches **14,501,976,876 units / 341 dispatches / 338
handled records**. It adds 1,242 units and one dispatch to the previous
allocator run. All 337 preceding API records compare. Actual record 338 calls
`LeaveCriticalSection` at `0x1412df8e4` for the same `0x141f1b498` object;
RAX before/after is `0x3000004040`, with LastError zero preserved. The call
does not provide an independent post-lock object sample.

The first small-bin backing pointer at descriptor `0x141f19458` becomes
`0x3000004000`. The class-28 free-list head changes from `0x3000000010` to
`0x3000007ff0`; the captured root-node size becomes `0x3fd0`. Both captured
free-capacity words change from `0x1d1fffe0` to `0x1d1fbfd0`, a decrease of
`0x4010` (the `0x3ff0` backing request plus 32 bytes). These actual snapshots
support the original allocation/split path; they are not an independent
Windows oracle or qualification of every allocator behavior.

`pool-unlink-progress-investigation-v1.json` independently verifies raw output,
the compared prefix, actual runtime closure and exact reused-binary provenance.
The retry releases its temporary sleep assertion on completion. No instruction,
wall, process or follow-up limit changed; no checkpoint or rebuild was used.

The next actual stop is **CONTROL at `0x14130621a` → `0x1412e1efc`**. The
prepared call is `ff5068`, through offset 104 of vtable `0x141b4b9f0`. Its live
slot at `0x141b4ba58` contains the target. The target's captured nine bytes are
`4863c2488b44c108c3`: sign-extend EDX into RAX; load
`[RCX + RAX*8 + 8]` into RAX; return. Current RCX is `0x141f1f4d0` and EDX is
4, selecting address `0x141f1f4f8`. That address's value is not independently
sampled and is not invented. The current generic RBX probe is denied at
`0x71002000`; it is not evidence of this RCX object's contents.

The smallest next requirement is to admit this proven live target and prepare
its exact nine bytes using existing MOVSXD/load/RET support. Preserve all old
operations, guard and return behavior; test the target admission and rejected
evidence before replay. No new Windows API or guessed object value is needed.
Complete initialization, graphics, a GTA frame, phone gameplay and all requested
performance/thermal targets remain unfinished.

`gta-pool-accessor-code-v1` now adds exactly those three operations and one
actual entry root: 12,690 operations / 350 windows / 1,284,836 captured bytes.
Every previous operation and all 26 previous group files stay identical. The
new group is appended, retaining the existing fast route for old hot addresses.
`pool-accessor-qualified-v1` rejects twenty altered coverage, source, root,
API and limit cases. Actual O1/O3 ASan/UBSan global routing passes 12,705 cases
each with owned stubs; those stubs do not execute game instruction bodies.
`gta-pool-accessor-startup-v1` starts the original-entry replay with the same
runtime and native limits. The preceding sealed build provides the unchanged
object cache and old component-check binary, explicitly bound by its receipt;
new generated code gets its own routing qualification and compilation.
The actual accessor result is reported above; no phone was involved.

## Earlier allocator and helper investigation

**Earlier, 12 November:** `gta-allocator-continuation-startup-v1` finishes in
626.818987 seconds at **14,501,975,634 units / 340 API dispatches / 337 handled
records**. It adds 576 units, retains the compared 337-record prefix and passes
the guarded allocator entry at `0x1412e0dc0`. Its next actual guard is
`0x1412e62c8`. This is startup progress, not completed allocation or a GTA frame.
`allocator-progress-investigation-v1.json` verifies the raw result, compiled
runtime closure, comparison and final state. Native execution limits are unchanged.

The reached 48-byte helper unlinks a free block: update its preceding/following
links, or the size-class head when there is no preceding block. At this actual
stop RCX is descriptor `0x141f19190`, RDX is node `0x3000000010`, and R8 is class
28. The captured descriptor's class-28 head matches that node; its captured
header retains self-low32 16 and capacity `0x1d1fffe0`. Its saved return
`0x1412e0e81` matches the prepared direct call at `0x1412e0e7c`. The node's two
link values are outside the captured 32-byte root sample, so they and the
helper's result are not yet independently observed. See
`pool-unlink-input-investigation-v1.json` for the sequential decode and limits.

Fresh `gta-pool-unlink-code-v2` prepares this capture and two already-referenced
direct dependencies in the same page: 12,687 operations / 349 windows /
1,284,827 captured bytes. No new entry roots, instruction emitters or APIs are
added. The earlier v1 exact-single-placeholder expectation failed because those
two dependent stops were also covered; its source and failed output remain
preserved. `pool-unlink-qualified-v2` rejects twenty altered coverage, source,
gate, API and execution-limit cases. O1/O3 ASan/UBSan execute the actual global
dispatcher with owned group stubs: 12,702 route/gate/return/denial cases each.
This checks routing rather than game instructions. The full executor comparison
allows only the exact new group-25 case after comparing its address map; gate,
search, stop and return behavior remain identical. The v1 check's omitted
allowance for that new case and its source are preserved. All 8,979 prior scalar
bodies remain identical. `gta-pool-unlink-startup-v1` reused 23 translation
objects and built five; linking completed in 286.171687 seconds. The replay
stopped at its wall guard before the target, with 8,946,980,864 units / 25
dispatches at `0x1431ff640`. It establishes no new compatibility progress.

`pool-unlink-wall-investigation-v2` binds the raw result and two selected OS
power records. A 5,809-second clamshell sleep began at 08:03:57 IST; wake at
09:40:46 immediately precedes the recorded stop. The receipt's UTC span is
6,569.554847 seconds, while its Python process timer reports 445.073886
seconds. This supports a sleep-related wall stop; no timer or runtime bug is
inferred from the differing clock observations. Twenty-three shared sparse
progress checkpoints match the previous run, without a register/memory or
whole-prefix API comparison for this stopped attempt. The first timestamp-only
diagnostic filter also selected unrelated power entries and rejected before
writing data; that diagnostic failure remains preserved.

`Scripts/retry_jsnow_pool_unlink.py` starts `gta-pool-unlink-startup-v2` using
the exact sealed binary, original entry, observer, runtime and native limits.
No rebuild, checkpoint or longer allowance is used. The retry records reused
build commands as provenance separately from commands actually executed, and
holds a temporary system-sleep assertion while the Mac is on AC. Lid-close can
still suspend this Mac. Actual helper replay remains pending; no iPhone is involved.

12 November 2026. The latest verified original-entry Mac run passes the
forwarding function at `0x1412df684` and reaches the real allocation helper
`0x1412e0dc0`. This is startup progress toward the first original scene required
by Invention Plan page 9. It is not completed initialization or gameplay.

## Actual result

Evidence is under `Reports/local/jsnow-gta-intake-20261109/`.

| Run | Native result | Boundary |
|---|---|---|
| `gta-critical-default-startup-v2` | 618.745069 seconds; 14,501,975,002 budget units; 339 dispatches; 336 handled records | CONTROL at `0x14000130c` → `0x1412df684` |
| `gta-indexed-vtable-startup-v1` | INCOMPLETE, intentionally stopped after a slowdown; last log 5,624,995,840 units / 25 dispatches | New function not reached; no completed state comparison |
| `gta-stable-indexed-startup-v1` | 919.426994 seconds; 14,501,975,058 units; 340 dispatches; 337 handled records | CODE_CHANGED at `0x1412e0dc0` |
| `gta-allocator-continuation-startup-v1` | 626.818987 seconds; 14,501,975,634 units; 340 dispatches; 337 handled records | CODE_CHANGED at `0x1412e62c8` |
| `gta-pool-unlink-startup-v1` | Sleep-related wall stop; 8,946,980,864 units; 25 dispatches; no new continuation | BUDGET at `0x1431ff640`, before the observed target |
| `gta-pool-unlink-startup-v2` | 715.922314 seconds; 14,501,976,876 units; 341 dispatches; 338 handled records | CONTROL at `0x14130621a` → `0x1412e1efc` |

The completed retry adds **56 units and one API dispatch**. All 336 earlier
API records compare, with each process's actual pointer encoding checked before
normalization. Actual record 337 is `EnterCriticalSection` at `0x1412df81d`,
with object `0x141f1b498`. It is handled, preserves LastError zero and leaves
RAX at `0x141b4b1e0`. The object's post-call contents are not independently
sampled, so no new actual lock-object snapshot claim follows from that record.

`stable-indexed-progress-investigation-v1.json` independently verifies the
receipt/raw output, prefix, compiled runtime source closure and terminal state.
The runtime is the same isolated lock-mode candidate as the preceding run.
The original executable/assets, entry, observer, guest permissions, byte guards,
18-billion-unit ceiling and wall/deadline limits remain unchanged. No saved
checkpoint or original instruction is skipped. This uses the Mac CPU.

## What GTA is doing

The 15-byte forwarding body sign-extends R9D, selects an object from
`[RCX + RAX*8 + 8]`, loads its function table and jumps through offset 64.
The earlier live slot `0x141b4ba30` selected `0x1412df684`. Its extra dependent
entry `0x1412df7f0` was initially admitted from a preserved original-image slot,
explicitly labelled a static dependency rather than a current observed call.

The new actual API call is inside that dependent function. The final state is:

- RCX and RSI: `0x141f19190`, the allocation descriptor;
- RDX: `0x3ff0` bytes (16,368);
- R8: `0x4000` alignment (16,384);
- RDI: `0x141f19458`, the small-block bin at descriptor + `0x2c8`;
- RSP: `0x7000fe98`, with captured return word `0x1412df944`;
- the captured stack also retains returns `0x1412df87b` and `0x1413061bd`.

In simple terms, GTA tried a small allocation. Its pool now needs a larger,
aligned backing block. JSNOW followed the original forwarding/allocation code
and stopped at the next missing prepared body. The saved return words and
registers support that path; they are not an independent Windows execution
trace or proof of whole-game correctness. Owner+8 and the secondary vtable
slot are still not separately sampled at this current boundary.

Two admitted post-stop reads capture the same 4,096 bytes at `0x1412e0dc0`.
The existing preparation has an explicit one-byte encrypted-image placeholder
there (`e4`). The live body starts `48895c240848896c2410488974241857`.
The byte check correctly rejects the placeholder before executing it. No guard
is disabled and no original file is patched.

The actual helper clamps size/alignment to at least 16, rounds the size and
selects a size class. Its early BSR64/conditional-move operations already have
implementations. Its direct callee `0x1412e0028` has checked code in the earlier
`gta-memory-btr-startup-v1` capture at `0x1412dfc20`. That earlier code can be
prepared with provenance and live guards; it is not claimed to have been
independently captured again in the current run.

## Dispatch investigation and checks

The first entry admission added 153 operations to the previous 10,096. Its
regrouping rebuilt 21 translation objects. The stopped attempt's 18 sparse
instruction-count/address/API checkpoints match the earlier completed run;
registers and memory were not compared for that interrupted prefix.
See `indexed-layout-slow-prefix-investigation-v1.json`.

The stable layout retains all 20 previous generated group files byte-for-byte
and appends one group. All 10,249 operation records and 7,458 scalar bodies
stay unchanged. The retry rebuilds two translation objects and reuses 21.
This improves build reuse. Its 919-second native time is still longer than the
618-second baseline; complete native performance recovery is not established.
The one-second external Mac CPU stack sample is a diagnostic, not a phone/FPS
benchmark or an independent execution oracle.

`stable-indexed-layout-qualified-v3` binds the exact layout, compiled sections
and all old groups. Actual O1/O3 ASan/UBSan checks use the generated global
executor with owned group stubs: 10,264 route/gate/return/denial cases each.
These stubs do not execute game instructions. Fifteen corrupted source, scope
and prior-API cases reject. v3 reuses the sealed v2 native routing proof only
with identical prepared code, fixture and header; it does not rerun or recount
those native checks as new evidence.

A separate candidate, `gta-dispatch-lookup-fast-code-v1`, uses integer arithmetic
for old addresses outside the added cold-code range and the exact table within
it. All 21 instruction group files remain identical. Its separate
`dispatch-lookup-fast-qualified-v1` passes the actual generated C dispatcher at
O1/O3 ASan/UBSan (10,264 cases each) and rejects five changed inputs. **No full
GTA native speed improvement is measured for this candidate.** It was not
substituted into the completed original-entry retry.

The earlier preparer prefix-length and immutable-operation guard-check errors
remain in their failed/source artifacts. The first layout checker also retained
an omitted compiled-section equality control; the next version strengthens the
check. No original/native output was edited to accept a failed control.

## Next concrete requirement

1. Prepare the actual allocator and its already captured direct dependency,
   preserving all old instruction semantics, guards and group bodies. Fresh
   work is `gta-allocator-continuation-code-v3`: 12,261 operations / 348 windows /
   1,282,023 captured bytes. It preserves all previous scalar bodies. Only base
   group 1 changes to replace an explicit coverage stop; 19 base groups and the
   three hot groups remain identical. The v2 equality-scope failure and its
   source remain preserved. Preparation is not execution evidence.
2. The independent `allocator-continuation-qualified-v1` checks that union and
   all 337 prior records, rejects 17 altered cases, and executes the actual new
   global dispatcher under O1/O3 ASan/UBSan: 12,276 routing/stop cases each with
   owned stubs. The new original-entry run is
   `gta-allocator-continuation-startup-v1`; its completed outcome is recorded
   above. Only its
   compile deadline increases to 600 seconds after the measured prior 270.967s
   link and added 2,012 operations. All native execution limits remain unchanged.
3. Qualify and replay the captured free-list helper; compare the prior prefix
   and actual memory/return evidence. Continue only the next actual understood
   instruction/API/module requirement.
4. Finish original initialization and graphics bindings for the first GTA scene.
5. Qualify private Telegram delivery, interactive HALLOW gameplay and saves.
6. Measure quality, simulation/rendered/generated/presented FPS, all iPhone
   CPU/GPU/power/battery use and five-to-six-hour thermal behavior.

Complete initialization, graphics initialization, actual interactive gameplay,
extended stability, iPhone deployment and the requested 120 FPS / at-most-10%
phone-work/low-heat result are separate **unfinished** milestones. All JSNOW
phone work uses the physical phone. No iPhone connection is needed yet.

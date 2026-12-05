# Original GTA allocation consumer — arithmetic continuation

**11 November latest verified result:** GTA's first pool completes its fifteen
free-list groups and original return path, and GTA starts a second pool. The
latest original-entry replay advances 276,435 units and eighteen handled calls
to **14,501,559,494 native-budget units / 260 dispatches / 257 handled records**.
All first-pool metadata/object/return stores remain checked; the two callback
registration paths and the new real allocations/protections are independently
checked. The actual stop is the exact 1m follow-up observation budget inside
the second initializer at **0x1412e40ad**, an already-supported instruction.
No execution error or new missing API was reached. See [the current evidence](JSNOW-ALLOCATION-METADATA.md).
Complete GTA initialization, a GTA frame, phone gameplay, 120 FPS, 10%-usage/power
and extended heat remain unqualified. Earlier entries preserve historical states.

**Earlier 11 November checkpoint:** the original constructor passes both table loops.
Its actual replay advances 501 units with 235 prior records preserved; all 2,120
explicitly written object bytes and shared flag 5 are checked. Next actual guard:
0x1412e3ce4. Its captured helper needs memory-operand DIV, now qualified against
Intel, real guest permissions and owned PE dispatch. The next 322 original bytes
are prepared within unchanged capture/execution bounds; the original-entry
replay is active. See [the current evidence and limits](JSNOW-MEMORY-DIVIDE.md).
No original GTA frame, phone run or performance/heat result is claimed.

11 November 2026. This work follows the Invention Plan's first original scene
on the Mac before prepared-package upload. PDF pages 6, 8 and 9 and the current
full-pipeline checklist were rechecked. No phone installation or gameplay claim.

The last completed original-entry result, `gta-vm-wrapper-startup-v1`, passes
the real VirtualAlloc and VirtualProtect calls and stops at `0x1412e5118`.
Its captured next routine contains BSR RAX,RBX at `0x1412e51b1` and IDIV ECX at
`0x1412e5251`. Adding those operations addresses a concrete initialization
dependency. It does not provide a renderer, complete the game, or establish a
percentage of phone use.

## Smallest implemented subset

Only `jsnow/Compiler/PrepareInstructions.py` changes. Runtime C, the original
game files, CPU profile, existing permissions and stale-byte guards stay intact.
The previous compiler is frozen in `consumer-arithmetic-before-v1` with the
previous capture/preparation hashes. Older receipts remain unchanged and resolve
their historical compiler hash against that snapshot.

- Bare register BSR r64,r64: copy the source before writing an aliased
  destination; for nonzero input return the highest set-bit index. ZF reports
  zero input. No call to a count-leading-zeros builtin is made on zero.
- Bare register IDIV r32: form the signed 64-bit EDX:EAX dividend and signed
  32-bit divisor, truncate the quotient toward zero and retain the dividend's
  sign on the remainder. Successful EAX/EDX writes clear their upper 32 bits.
  Check zero divisors and quotient overflow before mutating either register;
  include INT64_MIN/-1 so C signed division never invokes undefined behavior.

Memory operands, other widths and prefixes outside the admitted encodings remain
explicit unsupported stops. Guest divide-error exception delivery is not
implemented; divide errors stop explicitly with the input register/flag state
preserved. BSR's other arithmetic flags, zero-input destination and IDIV flags
are architecturally undefined. Preserving them is a deterministic JSNOW choice,
not a claim they match a particular Intel execution. Definitions are checked
against Intel's [instruction reference](https://www.intel.com/content/www/us/en/developer/articles/technical/intel-sdm.html).

## Independent qualification

`Reports/local/jsnow-gta-intake-20261109/consumer-arithmetic-v3/receipt.json`
binds source hashes, commands, outputs and artifacts:

- At both O1 and O3, 24,576 BSR vectors cover all 256 source/destination
  register pairs: 24,320 nonzero results and 256 zero/ZF cases.
- At each optimization, 6,144 IDIV vectors cover all 16 divisor registers,
  including EAX/EDX aliases: 4,347 successful results and 1,797 actual Intel
  divide faults. Only defined Intel outputs are compared. The complete JSNOW
  register/flag state is checked for allowed changes and fault preservation.
- 3,006 unsupported encodings reject. Nine source-built Windows fixtures pass
  through actual preparation/session execution under ASan/UBSan, including
  signed remainders, overflow/zero stops and execution-slice resumption.
- The emitted forms compile for ARM64 iOS. This is compilation evidence, not
  physical-phone execution or a performance result.

Attempts v1 and v2 are retained. The first checker omitted a required runtime
include from its copied source closure; the second duplicated an expected-status
keyword while recording a successful fixture. Neither was a product runtime
fix. v3 reuses sealed O1/O3 oracle binaries from v2 only after exact source,
decoder, compiler and binary checks, and reruns both binaries. Its owned-PE
fixtures and ARM64 output are freshly built.

## Original continuation

`gta-consumer-arithmetic-code-v1` reuses the same 56 observed windows, totaling
64,996 bytes, and the same roots and original binary assets. It replaces only
the two qualified arithmetic stops, discovers 6,821 partial instructions and
retains all prior supported operations and 2,825 previously qualified projected
function bodies exactly. Newly reached functions retain the original full-state
copy. Other unsupported instructions remain visible in the manifest.

`Scripts/replay_jsnow_consumer_arithmetic.py` restarts from the original entry;
it does not restore a checkpoint or skip original instructions. The existing
18-billion-unit/1,485-native-second/1,500-process-second limits remain. The
post-stop observer additionally reads the original object's first 1,024 bytes
and the live memory-clear branch word at `0x142f7660c`, under ordinary checked
reads, without changing CPU/result/snapshot state. Prior prefix and allocation/
protection records must still compare.

## Completed original result

`gta-consumer-arithmetic-startup-v1` finishes native execution in 663.287390
seconds: 14,500,594,000 native-budget units, 236 dispatches and 233 handled
backend records. This is 345 more units and seven more calls than the last VM
wrapper capture. There is no interpreter, wall-limit or trace truncation.
These elapsed times describe a Mac diagnostic, not phone/FPS throughput.

Its raw driver receipt retains `INCOMPLETE`: after execution the reporting code
passed the 226-record capture to a helper deliberately qualified for the older
223-record CPUID capture. The helper rejected the wrong prefix length. This is
a reporting failure; no execution or success status was rewritten. The separate
`consumer-state-investigation-v1.json` uses the correct qualified anchor and
checks records 224–226 separately, preserving the raw failure and all artifacts.

`consumer-arithmetic-evidence-v1.json` seals the five completed qualification,
preparation, raw-run, investigation and next-forwarder receipts after rechecking
every listed artifact and current source digest. It explicitly retains the raw
reporting assertion and the unexecuted status of the next forwarder.

That investigation checks all 223 earlier API records/34 representative states,
the last three allocation/protection/lock records, and 67 actual object fields.
Twelve altered copies of the evidence reject. The checked allocation header is
actually in the VM backing, and the last legal page and NOACCESS tail agree with
the earlier capture. This establishes concrete initialization progress:

- The original object stores allocation `0x3000000000` and aligned header
  `0x3000000010`; usable size is `0x1d1ffff0`.
- Eight table entries store divisors 16 through 128, with quotients
  1019, 509, 339, 254, 203, 169, 145 and 127 for dividend 16304. Empty-list
  pointers are zero. This agrees with the captured IDIV helper's dataflow.
- The BSR-selected bucket is 28 and contains the aligned allocation header.
  The initial block size is `0x1d1fffe0`; related counters/lists match the
  captured consumer's writes.
- The live memory-clear branch word is 2. This captures previously missing
  branch state; complete volatile-register equivalence of that routine and an
  independent Windows whole-program oracle are still not claimed.

Seven additional actual calls perform EnterCriticalSection, two DecodePointer
calls, HeapSize, two EncodePointer calls and LeaveCriticalSection. They are
handled with LastError 0 preserved. Merely handling them does not qualify every
possible behavior of those APIs or complete game initialization.

## Next exact boundary

The new stop is CODE_CHANGED at `0x1412e9a1c`, with live RCX `0x800000`.
The first seven captured bytes, `33d2e90d020000`, mean XOR EDX,EDX followed by
a direct jump to the already prepared allocation wrapper at `0x1412e9c30`.
The guard correctly refuses the previously uncovered translation; this is not
an actual failed allocation. The wrapper's potential request for this input is
8 MiB plus its trailing 4 KiB page, **not yet an observed API call**.

`gta-vm-forwarder-code-v2` admits only those seven exact captured bytes. It keeps
the previous operations, original assets, roots and 2,825 projected bodies,
totaling 57 windows/65,003 bytes and 6,822 partial instructions within the same
65,536-byte bound. No compiler/runtime or native execution limit changes.
This forwarder is prepared, not replayed or marked passed. The first preparation
attempt used an absolute-address field where the preparer requires a bounded
RVA and provenance digest; it rejected that input before code generation.
The failed v1 receipt remains; v2 uses the capture-bound provenance correctly.

The next replay must anchor the existing comparison at its qualified
223-record capture, check records 224–226, and verify/compare the seven later
calls with independently checked pointer-encoding relationships. Do not silently
mask changed encoded arguments or reuse the raw driver's known length error.

Startup execution, complete initialization, graphics initialization, interactive
gameplay, extended play, iPhone deployment and FPS/power/thermal qualification
remain separate milestones. None follows from arithmetic qualification alone.

## Forwarder actually executed — 11 November

`consumer-prefix-comparison-v1.json` checks the correct 223-record anchor and
all records 224–233. It establishes the process's actual pointer-codec seed
before conditioning five opaque fields: two DecodePointer inputs, two
EncodePointer results and their one carried RAX value. The decoded pointers,
original operands, call addresses/imports, LastError, other registers, memory
and remaining trace fields stay strict. Fifty altered-evidence controls reject;
five derived late-seed fixtures test that relationship without claiming new
original-game runs.

`gta-vm-forwarder-startup-v1` completes native execution in 748.525750 seconds:
14,500,594,037 native-budget units, 238 dispatches and 235 handled records.
This is 37 additional units and two real API calls, not a ceiling increase.
There is no interpreter, wall bound or trace truncation. Runtime, compiler,
CPU profile, invocation and original entry remain unchanged.

| Record | Actual original request | Actual JSNOW result |
|---|---|---|
| 234 at `0x1412e9c6b` | VirtualAlloc(NULL, 0x801000, MEM_RESERVE\|MEM_COMMIT, PAGE_READWRITE) | `0x301d210000`, LastError 0 |
| 235 at `0x1412e9c8d` | VirtualProtect(0x301da10000, 4096, PAGE_NOACCESS, 0x7000ff08) | 1, old protection 4 actually written, LastError 0 |

Post-stop queries show the 8 MiB committed read/write range and the protected
4 KiB tail. Checked first/last legal samples are zero; reading the tail fails.
The earlier allocation, 67 object fields and table/header checks remain valid.
These observations describe JSNOW's memory model, not an independent Windows
initial-memory oracle.

The raw receipt remains `INCOMPLETE` because a reporting `KeyError: 'finishedUTC'`
occurs after native execution. The driver had not populated the timestamp before
calling the timestamp-bound comparator. `vm-forwarder-investigation-v1.json`
uses the saved final timestamp and raw native output to establish the actual
result, with ten altered-evidence rejections; no raw status/output is rewritten.
`vm-forwarder-driver-before-v2/manifest.json` binds the exact old driver. The
current driver places that timestamp before comparison. This reporting-only
fix does not justify repeating an otherwise completed native run.

## Current actual initializer boundary

The next guard is at `0x1407d7380`, reached by the original direct call at
`0x1400010d0`. Its return address `0x1400010d5` is captured on the real guest
stack. Incoming RCX is `0x141f19168`; the 17 original bytes are
`33c04889014889410848894110488bc1c3`: XOR EAX,EAX, three 64-bit zero stores
through RCX, return RCX in RAX, RET. These are existing qualified operations;
no new API, special success stub or skipped instruction is justified.

`gta-zero-initializer-code-v1` adds only that exact routine, with all previous
supported operations, entry roots, assets and 2,825 proven projected bodies
retained: 58 windows/65,020 bytes/6,827 partial instructions. The same 65,536-byte
window bound remains. Other unsupported operations stay explicit.
`vm-prefix-comparison-v1.json` qualifies all 235 earlier records and rejects
fourteen altered cases. The new original-entry replay adds a post-stop checked
24-byte object sample, preserving CPU/result/session-snapshot invariance:

```sh
python3 Scripts/replay_jsnow_zero_initializer.py \
  --prepared Reports/local/jsnow-gta-intake-20261109/gta-zero-initializer-code-v1 \
  --comparison-checks Reports/local/jsnow-gta-intake-20261109/vm-prefix-comparison-v1.json \
  --output Reports/local/jsnow-gta-intake-20261109/gta-zero-initializer-startup-NEXT
```

The first such replay is now complete. Its result and the next boundary follow.
No original GTA scene, gameplay, iPhone result or FPS/power/thermal target is complete.

## Initializer and caller actually pass

`gta-zero-initializer-startup-v1` completes in 775.825162 seconds at
14,500,594,054 native-budget units/238 dispatches/235 handled records. It advances
the predicted 17 units without another API call. All earlier 235 records compare;
there is no interpreter, wall-bound or trace truncation. Original entry, runtime,
compiler, CPU profile, original bytes and execution limits remain unchanged.

`zero-initializer-investigation-v2.json` checks the six-instruction initializer
and eleven-instruction immediate caller path. It verifies all final general
registers, defined arithmetic flags, unchanged XMM values, the new return word
`0x140001108`, unchanged VM observations and the sampled object:
`[0x301d210000, 0, 0]`. Thus the caller has installed the actual allocation
pointer after the initializer's zero stores. Twelve corrupted-evidence cases
reject. This is bounded dataflow/trace consistency, not a Windows oracle or an
independently recorded trace of all seventeen individual instructions.

The first inspector assumed the shared constructor flag was zero and rejected
final EAX 5. The original earlier OR at `0x14000107c`, stored at `0x140001091`,
sets mask 1 in the same `0x141f1b4c0` word. Preserving it and setting mask 4
explains final EAX 5 and even parity. The inspector was corrected; the native
result and runtime were not changed. Its first source/failed assumption are
frozen in `zero-initializer-analysis-before-v2`. The prior flag word was not
directly sampled, and all intervening memory writes are not independently
proven; the report explicitly retains those limits.

## Ranked next requirements

1. **Execute the now-captured constructor at `0x1412ddf9c`.** Actual incoming
   RCX is `0x141f1b4d0`, EDX is 8192 and R8D is `0x10000000`. Its 176 original
   bytes install an original image pointer, clear fields and initialize two
   bounded record/table loops before calling `0x1412e3ce4`. Its operations use
   existing supported lowering; no additional Windows API stub is justified.
   The next replay must inspect the actual object fields and original return
   path, while retaining the full earlier API comparison and memory guards.
2. **Obtain live bytes and behavior for `0x1412e3ce4`.** It is a direct call in
   this captured body, but that target's live bytes are not yet available.
   Do not assign it an API name or invent a successful return. The next bounded
   original-entry replay must reach/capture it before implementation or a claim
   that this constructor completes. Any newly needed instruction/API behavior
   needs its own independent successful and rejected cases.
3. **Connect original runtime draw state to the verified mesh/shader inputs.**
   [The mesh input work](JSNOW-GTA-VERTEX-INPUTS.md) accepts 40 original-stage
   layouts and reads back 405 diagnostic fetch cases, but does not supply the
   original camera/world/lighting/instance values, texture/sampler bindings,
   render state or an indexed original draw. These must come from original
   runtime/data behavior; placeholder values cannot qualify the first scene.
4. **Complete the title's startup, prepared delivery and phone qualification.**
   Keep full initialization, first original Mac scene, actual interactive play,
   Telegram prepared-package delivery, iPhone execution, maximum-quality/120FPS/
   phone-work and 5–6-hour thermal checks as separate gates in the full-pipeline
   checklist. None is passed by constructor work or a diagnostic GPU probe.

`gta-adjacent-constructors-code-v2` prepares the actual 176-byte body and the
adjacent 18-byte constructor, which has a known original caller at `0x140001131`.
Both captured entries are admitted together, excluding unused padding. Their
following live bytes agree with the existing neighboring window. The result
has 59 windows/65,214 bytes/6,872 partial instructions, retaining original assets,
entry roots, prior supported operations and 2,825 proven projected bodies. Only
the two uncovered stops change. Neither constructor is executed by preparation.

The first constructor preparation generated those same correct code windows,
but copied the prior initializer's report totals/labels. It remains an
unqualified historical report in `gta-adjacent-constructors-code-v1`, with its
writer frozen in `adjacent-constructors-preparer-before-v2`. The corrected v2
derives counts from the manifest and records the actual constructor inputs.
`constructor-and-vertex-evidence-v1.json` checks and seals eleven completed
current records, including retained diagnostic failures and historical source
resolutions. All lanes are released; the next step still requires Mac-side
original startup/first-scene preparation, not an iPhone gameplay test.

# Original GTA type-zero factory continuation

19 November 2026. This is original startup work for the PDF pages 6/9 Mac first
scene and private baked-package path. It has produced no original GTA frame,
phone gameplay or requested performance/thermal qualification. Original game
files, assets, accounts and saves remain unchanged.

## Reached requirement and ranking

The completed nullable-slot replay advances 410 native-budget units, compares all
33,103 earlier handled API records and stops at `0x1407d5bdc`. It has no new API
calls. Thirty-seven shared checkpoints have equal registers, flags, vectors and
image probes. Four stack-word differences across three samples are exact recorded
QPC outputs at their own addresses. Their separate proof rejects eight altered
controls; it does not hide differences or prove every intervening write.

The next concrete requirements, in priority order, are:

1. Prepare the reached type factory and its type-zero initializer chain with
   correct original branches, allocation ABI, object stores and scalar floating
   operations. The actual selector is zero. No new Win32 API is required by this
   captured local code. Its real allocation result has not yet been observed.
2. Inspect the next original state after this chain. Other type initializers and
   two conditional callbacks remain unqualified; do not replace their behavior.
   The current constructor clears the child pointer, which skips these callbacks
   on the selected path. This is path reasoning until original replay observes it.
3. Connect correct title file APIs/typed handles and a verified account/content-bound
   archive provider. The current startup consumer still has an empty catalog and
   no CreateFile/ReadFile/GetFileSizeEx/SetFilePointerEx dispatch. Metadata alone
   does not supply original game reads.
4. Complete actual initialization and connect original resources, live draw state,
   materials and shader bindings to produce the first original scene.
5. Qualify signed iPhone code delivery, the private package, HALLOW gameplay/saves,
   requested graphics/FPS, total phone workload and five-hour thermal behavior.

In simple terms, GTA is choosing which kind of object to create, getting a box of
memory for it, and filling its fields. For type zero the box needs 232 bytes.
The constructor clears eight records; the last four-byte record ends exactly at
byte 232. Its float helper compares values with zero, selects which values to
keep, and conditionally clamps and scales them. This sets up original game data;
it is not a rendered game frame.

## Captured code and preparation

Evidence is under `Reports/local/jsnow-gta-intake-20261109/`.
`type-factory-investigation-v1.json` binds the completed original entry capture,
caller/stack/selector, exact current bytes, original function metadata, frozen
emitters, and the snapshot-difference proof.

| Routine | Start | Bytes | Instructions |
|---|---|---:|---:|
| Factory | `0x1407d5bdc` | 331 | 90 |
| Type-zero constructor | `0x1407d2e50` | 83 | 25 |
| Argument wrapper | `0x1407d66e0` | 43 | 8 |
| Scalar field initializer | `0x1407d6a3c` | 134 | 40 |

All required forms have existing emitters. Five four-byte scalar literals remain
uncaptured and are read dynamically at runtime; no guessed values are baked.
The existing floating-point implementation accepts its declared finite/default-
MXCSR subset and explicitly stops outside that subset. This work does not extend
IEEE exception modes, NaNs, infinities or denormal support.

Preparation v1 rejected a window overlap before generation. The failed recipe and
source are retained. The constructor is already inside an older 4 KiB window;
all 83 current bytes match. v2 reuses that window and adds only three new windows /
508 bytes. It preserves original roots, prior supported operations, scalar state
projections, runtime, emitters and all byte/permission guards.

Normal production discovery first produces 125,490 operations under unchanged
limits. `jsnow_preparation_scope.py` retains all old nodes, the selected chain and
ten explicit unprepared-callee nodes. It discards 224 newly discovered operations
outside that scope. Excluded entry bytes/guards remain; they gain no behavior.
Five altered scope controls reject changed old code, missing admitted nodes,
blocked-old overlap, unclosed edges and guard-byte disagreement.

`gta-type-factory-code-v2` has 125,266 operations, 467 windows and 1,514,471
captured bytes. Only old group 43 changes; 172 new nodes occupy group 294,
including the ten explicitly unsupported callee entries. No new roots or runtime
instruction semantics are admitted.

## Independent qualification

`type-factory-qualified-v4/receipt.json` passes O1 and O3 with ASan/UBSan and
warnings treated as errors. Each build checks:

- 2,049 complete selected-chain cases against the exact original Intel bytes,
  including the captured register seed and independently varied literal inputs.
- 128 allocation-failure cases, 576 allocation handoffs for all nine selectors,
  and 256 invalid-selector returns.
- 504 isolated rejected code, execute permission, budget, memory and bounded
  float/MXCSR cases, checking state and host environment preservation.
- 125,281 entry-routing cases across 295 groups.

An independent object oracle checks the vtable word, zero fields, eight record
stores, flag mask and finite scalar/clamp results, including surrounding canaries.
The allocator is an explicit owned fixture contract with volatile clobbers. It
qualifies caller behavior under that contract, not GTA's actual allocator.
No fixture contract or unknown callback result is linked into the original run.
Guard/memory/stack hooks are isolated scaffolding, not a new full-core proof.
Changed groups 43/294 also compile for ARM64 iOS; that is compilation only.

Earlier attempts remain preserved. Checker v1 used an incorrect copied parent path
and stopped before compilation. v2's state comparison passed but its invalid-path
count assertion expected 27 instead of 26: the original branch skips MOV RAX,RBX.
A separate exact-successor inventory reproduces the corrected count for four
invalid inputs and rejects four altered graphs. v3 passed its functional and
rejection assertions, then its teardown checked shared-page bytes after unmapping
the page. v4 moves all byte checks before any unmap. No game, runtime, instruction
emitter or behavior assertion is weakened to pass those fixture corrections.

## Original-entry replay and checklist

`Scripts/replay_jsnow_type_factory.py` launches a fresh original-entry build/run in
`gta-type-factory-startup-v1`. It uses the real retained allocator and backend,
compares all 33,103 prior handled API records, and preserves 18-billion global /
four-million follow-up units and 1,485/1,500-second native/process limits.
No checkpoint, skipped guest instructions, fixture gate or fake API response is
used. The run completes in 542.488743 seconds after a 173.352031-second link.
It adds 402 native-budget units and two API dispatches, comparing all 33,103
prior handled records. Final count: 14,504,292,254 units / 33,108 dispatches /
33,105 handled records. No interpreter, trace truncation or wall-limit stop occurs.

The two new records are one EnterCriticalSection / LeaveCriticalSection pair;
they pass the retained contract/import/state audit with five altered controls
rejected. The real retained allocator returns `0x3000003900`, and the original
initializer chain returns to its caller. The caller reads vtable `0x141a4a380`
from that object and stops before an unregistered indirect call at
`0x1407d30e8`, targeting `0x1407d575c`. That target is a seven-byte owner setter.
No fixture allocation contract is used in this run. Actual heap payload bytes
were not captured; the evidence includes registers, guarded original operations,
caller code, vtable bytes and the recorded real allocation path.

All 37 earlier shared checkpoints have matching registers, flags, vectors and
image probes. Four changed stack words across three samples match exact QPC
outputs at the same addresses in each run; eight altered controls reject. The
raw comparison and original observations remain intact. The post-stop reader
captures two bounded ranges and closes without changing CPU state or resuming
execution. The next setter's investigation and qualification are in
[the owner-link report](JSNOW-OWNER-LINK.md).

- [x] Inspect paired caller, selector, original code, metadata and helper closure.
- [x] Preserve unknown literals, floating restrictions and unqualified callees.
- [x] Prepare only the justified chain with guarded partial-coverage stops.
- [x] Qualify compound Intel behavior, independent outputs, rejected behavior,
  scope restrictions, dispatcher and partial ARM64 compilation.
- [x] Complete original replay and inspect actual allocations, new calls/state.
- [ ] Continue correctly understood original compatibility requirements.
- [ ] Complete original graphics/scene, private package and signed HALLOW delivery.
- [ ] Demonstrate actual iPhone gameplay and qualify graphics/FPS/workload/heat.

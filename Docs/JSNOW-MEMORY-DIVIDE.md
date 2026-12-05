# Original GTA allocation helper: checked memory division

11 November 2026. Rechecked Invention Plan pages 6 and 9 and the full-pipeline
checklist. This work addresses the first original Mac scene through baked code,
before any prepared GTA upload. It does not qualify an iPhone game or performance.

## Actual starting evidence

`gta-adjacent-constructors-startup-v1/receipt.json`, under
`Reports/local/jsnow-gta-intake-20261109/`, completes the original-entry replay
at 14,500,594,555 native-budget units, 238 dispatches and 235 handled backend
records. The constructor advances exactly 501 units with no new API, interpreter,
wall limit or truncated trace. Its elapsed native run is 665.304555 seconds on
this Mac's CPU; this is not a game FPS measurement.

`adjacent-constructors-investigation-v1.json` verifies the earlier 235 records,
all final general registers, defined flags, XMM preservation, saved returns and
unchanged earlier VM state. It compares all 2,120 bytes explicitly written by
the constructor: 32 records, two 32-entry pointer arrays and the object header.
It does not assume unwritten bytes are zero. The shared flag is directly read
as 5. Twelve altered-evidence cases reject. The constructor has not returned:
the next actual guard is its direct helper at **0x1412e3ce4**.

## What the next helper does

The captured original helper reads this table and tries to allocate a region.
It contains `DIV qword [RBX+0x1e8]` at **0x1412e3d3e**, which was unsupported.
The current object has a 256 MiB request and an 8 KiB divisor. On that observed
input, the expected quotient is 32,768 and the remainder is zero. Subsequent
original instructions form the metadata-allocation size; actual calls/results
must be established by replay, not inferred from this calculation.

The success branch also reads the original thread-local slot and increments a
thread-local counter. Its later direct callee remains outside current coverage.
No return, TLS value or allocation result is fabricated.

## Smallest implementation and qualification

Only `jsnow/Compiler/PrepareInstructions.py` changes in the engine. It adds
bare `48 F7 B3 disp32`: unsigned 128-by-64 division using a checked eight-byte
read at RBX plus the signed displacement. Quotient/remainder publication occurs
only after the complete read and zero/overflow checks. Read-only and ordinary
unaligned operands are admitted. Existing object/page checks reject inaccessible,
reserved, crossing and outside ranges. Unsupported forms remain explicit stops.

Guest divide-error delivery is still unimplemented. Zero divisors and quotient
overflow stop with `UNSUPPORTED` before changing CPU registers. Arithmetic flags
after Intel DIV are undefined; retaining their input values is JSNOW's explicit
deterministic policy, not Intel flag equivalence. The behavior is checked against
Intel's [DIV specification](https://www.intel.com/content/dam/www/public/us/en/documents/manuals/64-ia-32-architectures-software-developer-vol-2a-manual.pdf#page=387).

`memory-divide-before-v1/manifest.json` freezes the prior compiler against the
exact constructor capture and analysis. `memory-divide-v3/receipt.json` records:

- At both O1 and O3, 2,560 actual Intel memory-DIV vectors: 1,920 successful
  quotient/remainder results and 640 real divide faults, across five signed
  displacement forms. Complete JSNOW CPU state and divisor bytes are checked.
- Twelve real guest-memory/session cases at each optimization, under ASan/UBSan:
  read-only, unaligned, guard crossing, reserved and outside addresses, zero and
  overflow, with state preserved on rejection.
- Three freshly built Windows PE fixtures, prepared and executed by the actual
  core: valid result, zero-divisor stop and overflow stop. Each uses the reached
  memory-operand encoding, with resumption and source-integrity checks.
- Sixty-five unsupported encoding cases reject. Every previously decoded
  operation retains its exact earlier emitter output. All five forms compile
  into an ARM64 iOS object; no physical iPhone execution is claimed.

Two checker preflights initially assumed every manifest operation was decoded:
synthetic uncovered/truncated stops lack width and use two distinct boundary
fields. Their exact sources/failures are retained in
`memory-divide-checker-before-v2` and `memory-divide-checker-before-v3`.
No native run occurred in those attempts, and the engine was not changed to
accommodate them. The final checker treats these explicit stops by their schema.

## Preparation and next original replay

`gta-memory-divide-code-v2` adds 322 captured bytes, retaining the existing
65,536-byte/64-window capture policy: 60 windows, 65,536 bytes and 6,948 partial
instructions. The helper is 371 bytes long, so its entire success path does not
fit. The instruction-aligned prefix ends at **0x1412e3e26**; outside branches
stay explicit guards. Original roots/assets, all prior admitted operations and
2,825 qualified projected bodies remain intact. New bodies retain full state.
No execution/time ceiling or preparation bound is increased.

The first preparation attempt used an optional `control` field as mandatory on
an ordinary DIV operation. Its failed receipt remains in `gta-memory-divide-code-v1`
and its exact writer is frozen in `memory-divide-preparer-before-v2`. v2 corrects
that reporting assertion; it does not alter game bytes or instruction semantics.

`Scripts/replay_jsnow_memory_divide.py` restarts the original entry, without
checkpoint, skipped instructions, state injection or original patch. It keeps
the same CPU/environment and 18-billion-unit, 1,485-native-second and
1,500-process-second bounds. The post-stop observer is unchanged. The qualified
235-record VM anchor remains explicit. Historical component binaries are
rerun as reused evidence and do **not** claim to test the new dispatch.

The new original replay is pending. Before claiming progress, inspect its actual
calls, registers, object/TLS data and next guard against the prior result. No
initialization, original game frame, gameplay, iPhone GTA, 120 FPS, 10%-usage/power
or 5–6-hour thermal milestone follows from the component qualification above.

## Completed original memory-DIV replay

`gta-memory-divide-startup-v1/receipt.json` completes in 728.268721 seconds on
this Mac's CPU. Its +108 units exactly match the inferred 54-instruction helper
prefix plus two 27-instruction allocation-wrapper paths. All 235 earlier records
compare; four new real calls bring the handled count to 239 (242 dispatches).
No interpreter, wall bound, trace truncation, original patch or checkpoint.

`memory-divide-investigation-v1.json` checks the actual metadata request
0x69000 and data request 0x10001000, their returned guest pointers
0x301da20000 and 0x301da90000, writable bodies and NOACCESS final pages. Both
pointers appear in the proper original table slots. The full 16 KiB object
compares to its prior capture with just those two pointer stores changed;
unwritten bytes are compared to observed prior bytes, not presumed zero.
All final general registers, defined flags, XMM and saved stack words agree.
Twelve altered-evidence controls reject. The thread-local index is observed
as zero in RBP, but thread-local counter bytes are not independently sampled.
This is bounded path/state consistency, not a Windows whole-program oracle.

The actual next guard is **0x1412e3e26**, precisely the preparation boundary.
The memory-DIV instruction has actually run; complete helper return, complete
initialization and gameplay have not.

## Full captured helper and fewer serial capture stops

`code-window-capacity-candidate-v1/receipt.json` evaluates the minimal policy
change on a frozen candidate before changing the active compiler. Default
65,536 and explicit 65,584 reject the real 65,585-byte capture set; explicit
65,585 admits it. Eleven boundary/type/overlap/provenance controls retain their
rejections. The existing 64-window and 4,096-byte/window bounds remain, with an
absolute configurable ceiling of their product (262,144). No guest instruction,
wall-time or process-deadline bound changes. A manifest records the chosen limit.
The applied `PreparePE.py` is byte-identical to that qualified candidate;
the earlier file is frozen in `code-window-capacity-before-v1`.

`gta-allocation-helper-code-v2` reuses the sealed candidate output only after
matching source/candidate/input/artifact hashes, then reinstates all 2,825
qualified projected bodies. The 371-byte captured helper is fully covered:
60 windows/65,585 bytes/6,957 partial instructions. All earlier operation
semantics remain; digest-only changes reflect the longer same-source window.
Only two uncovered edges gain original bytes. Original assets/roots remain.
The first writer attempted an integer lookup in a JSON string-keyed map; its
failed v1 receipt and exact source snapshot remain. No original execution was
performed from that failed preparation.

`gta-allocation-helper-startup-v1` replays from the original entry with the same
execution limits and no state injection. Its observer preserves the first
12 post-stop requests and adds 64 known unsupported-code addresses, each read
through ordinary image/memory bounds. CPU/result/session invariance is required.
These reads grant no execution permission, patch no code and do not establish
that any of the extra routines has run. Capturing these frontiers together is
intended to reduce repeated long original-entry passes. The actual next direct
callee is 0x1412dde88; correct runtime behavior still needs its live original
bytes and dataflow. The completed replay and next two-routine preparation are
recorded in [the allocation metadata continuation](JSNOW-ALLOCATION-METADATA.md).

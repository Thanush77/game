# JSNOW Mathematical Resolution Unit: first bounded implementation

1 December 2026. Implementation follows the creator's new "Universal Intelligent
Software Processor" brief. Attachment SHA-256:
`e520ff693c67ac0a0582bc4299335dc8c4997d3e6d06d5162c4e3f39e58b4866`.
The current targets include real unrestricted AAA gameplay, maximum reference
quality, the earlier 120-FPS goal, CPU below 10% with an explicit denominator,
independently measured GPU/accelerators/power, and **six sustained hours**.
The earlier PDF's five-hour tests remain history, not final acceptance.

This work implements one exact mathematical profile. It is not a universal
processor, complete GTA runtime, trained AI, game frame or phone result.
The selected architecture remains one-time Mac preparation, Telegram persistence
and physical native execution inside HALLOW, without a live remote game host.

## What was built

- `Scripts/extract_jsnow_mru_workload.mjs`: read-only recovery of two exact
  integer instructions in an embedded shader of the existing supplied GTA5.exe.
  It checks bytes, decoder/inventory, operand/register/constant bindings and
  retains their hashes. Original inputs remain unchanged.
- `jsnow/MRU/resolution.py`: deterministic representation search and rejection,
  a local mathematical solver adapter, reusable knowledge identity, source-
  specific application identity and native code emission. This is original
  search/orchestration code using Z3, not a claim that we invented the solver
  or constant-division optimization.
- `jsnow/MRU/MRU32.h` / `.c`: a bounded native data-plan interface. It independently
  checks a sufficient arithmetic validity condition, expected operation constants,
  ABI, sizes and aliasing before output mutation. Unknown/invalid plans return
  errors. The caller must retain the original execution path and source binding.
- `Scripts/check_jsnow_mru.py` and `MRU32Checks.cpp`: original-region extraction,
  proof controls, native reference comparisons, assembly inspection, interleaved
  timing, conservative path selection and separate ARM64 compilation.

The app/runtime registry, uploaded game and signed HALLOW build are unchanged.
The runtime interface is implemented for this profile; it does not load arbitrary
remote code or authenticate a title. Temporary arrays, input movement, native
math and validation remain physical work and must count in future phone cost.

## Actual selected workload

Supplied executable SHA-256:
`e5db0e8a1f8f6d743c09fcf95973197b9b49645dfd95b4ed15d8c7a7ba9de3f7`.
Embedded shader SHA-256:
`921c011e545d5c1ba45dd4edac8e39463041be97fea3eaeeee6cb1089e8137a5`.
The 60-byte region begins at shader token 74 (`udiv`, quotient unused,
remainder in r0.x), followed by token 82 (`ishl` by one):

```text
result_u32 = (input_u32 % 3u) << 1u
```

This is actual original arithmetic, with **controlled inputs for this experiment**.
No live original game's call frequency, representative scene or whole-shader
cost is available. Accepting all uint32 inputs for this pure arithmetic region
does not authorize later original table accesses outside their valid range.
Unchanged supplied bytes are not publisher-authenticated provenance.

## Search, verification and knowledge reuse

The first representation tried multiplication by 1,431,655,766 followed by a
32-bit shift. The solver finds an incorrect quotient for input 2,147,483,648.
It is rejected. The next coefficient, 2,863,311,531 with a 33-bit shift, passes
the all-uint32 quotient obligation:

```text
q = floor((input_u32 * 2863311531) / 2^33)
q = floor(input_u32 / 3)
result_u32 = (input_u32 - 3*q) << 1, modulo 2^32
```

The multiplication is an exact unsigned 32×32-to-64 product. The solver checks
whether any bounded input violates the quotient inequalities; UNSAT rejects the
existence of such a counterexample under this model. Timeouts/unknown are never
accepted. The native descriptor checker separately validates coefficient,
range and a sufficient excess bound; it does not trust a remote "proved" flag.

Native assembly then motivates a second equivalent shape using the high product
word, masking and a shift. A separate 32-bit bit-vector obligation verifies it
for every input/high-word pair. This is not a floating-point proof. The same
knowledge identity is reusable for identical arithmetic in another source;
each game's application binding remains distinct and must be verified.

The theorem ID is stable across equivalent bindings. Solver-generated temporary
names are kept in proof artifacts, not in semantic knowledge identity. The
initial v1 failure exposed that distinction and remains preserved.

References: [Z3 integer/bit-vector modelling](https://microsoft.github.io/z3guide/docs/theories/Bitvectors/),
[Microsoft udiv semantics](https://learn.microsoft.com/en-us/windows/win32/direct3dhlsl/udiv--sm4---asm-).
Z3 is a local MIT-licensed third-party dependency. The pinned 4.13.0.0 Mac wheel
was retrieved through verified TLS and checked against PyPI SHA-256:
`4a4731fded91b32e1861e1c7c96e500da743bb9431246cac51f7c3ffc0f21b5d`.
No paid model API or external inference is involved. The search, solver and
native compiler consume the Mac's hardware during preparation.

## Measured result and decision

Final evidence: `Reports/local/jsnow-mru-20261201/original-region-v5/receipt.json`.
Seven trials rotate the order of all modes. Each timing covers 16,777,216 values
in 4,096-element batches, with input/output in Mac memory. Checksums and outputs
are consumed. Guarded mode includes descriptor validation on every batch.

| Path | Median ns/value on this Intel Mac | Decision |
|---|---:|---|
| Existing compiler with constant divisor | 0.5751 | Retain |
| Generic checked MRU batch | 1.0646 | Slower; do not substitute |
| Generated known-constant MRU | 0.6140 | No clear improvement |
| High-product-word equivalent | 0.8247 | Slower; do not substitute |
| Variable-divisor reference context | 3.8455 | Context only; not the real constant-input baseline |

These are throughput measurements of a tiny expression, not instruction latency,
GTA frame time, phone CPU, GPU speed or energy. They are not extrapolated to FPS.
The policy requires at least 10% lower paired time in every trial before selecting
a candidate on this Mac. None qualifies; `selectedMacPath=compiler-constant`.
No phone path is enabled even if a Mac candidate wins a future experiment.

Assembly explains why a simple scalar rewrite is insufficient: the ordinary
compiler already uses constant multiplication and vectorization for division
by three. The generic MRU adds validation/variable-parameter work. The first
specialization removes most generic overhead, but representation shape affects
vector instructions. Mathematical equivalence and fewer source-level operations
do not establish lower native cost.

O1 ASan/UBSan and O3 compare each implemented kernel against native `%3` with
262,144 boundary/pseudorandom inputs, also checking in-place operation. Fifteen
invalid native controls reject before output mutation; unsupported workload
profiles are rejected. This is component validation, not real-game execution.
Final build/run diagnostic logs are empty with warnings-as-errors. Native Mac
assembly is retained. All three C kernels compile for ARM64 iOS18; they have not
been linked into HALLOW or run on the phone.

Earlier attempts are preserved: v1 theorem-identity assertion, v2 missing Mac
SDK sysroot, v3 generic-path measurements, and v4 first-specialization comparison.
v3's matching source snapshot is retained separately; v4/v5 contain source copies.
No extra startup replay or game input modification occurred.

Reproduce (existing pinned solver environment; fresh output):

```sh
python3 Scripts/check_jsnow_mru.py \
  --solver-python Reports/local/jsnow-mru-tools-20261201/python \
  --output Reports/local/jsnow-mru-20261201/original-region-NEXT
```

## Acceptance and remaining work

| Requested capability | Current evidence |
|---|---|
| MRU source and native execution interface | Implemented for one closed integer profile |
| Expression recognition / equivalent representation search | Bound original region; coefficient search and a second verified shape |
| Mathematical verification / incorrect-transform rejection | Solver obligations plus independent conservative runtime checks |
| Retained reusable knowledge / path selection | Local identified records and Mac measured selection; no app admission |
| Broad computational intelligence / arbitrary instructions / cross-operation game reuse | Not implemented by this component |
| CEMS integration | Existing tiny arithmetic candidate preserved; this integer profile does not pass through its float-only adapter |
| Hello / Telegram integration of MRU knowledge | Not deployed or uploaded; local data artifacts only |
| Original AAA gameplay / free roaming / graphics/audio fidelity | Not established; original initialization still stops at BinkStartAsyncThread |
| Phone execution / 120 FPS / CPU below 10% / separate GPU/NE/power | Unmeasured for this component; iPhone unavailable in current device check |
| Six-hour sustained heat/battery qualification | Unachieved |

The next work-removal mechanism must target more than a scalar expression the
compiler already optimizes. Apply the [original shader dependency map and
research plan](JSNOW-RESEARCH-EXPERIMENT-PLAN.md) to a costly expression or region,
preserving exact inputs, outputs and invalidation. Do not equate a constant-buffer
label with immutable game state. Work already folded by Metal is not a new gain.

Actual shader invocation frequency, complete runtime values and scene cost are
still missing. The first original scene requires real dependency initialization,
file access and graphics compatibility, not a fabricated MRU result. Keep those
delivery requirements advancing; this experiment does not make a game playable
or resolve the universal performance target.

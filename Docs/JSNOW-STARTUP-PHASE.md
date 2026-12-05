# Original GTA post-scan startup investigation

The subsequent [exact code-version work](JSNOW-CODE-VERSIONS.md) now completes
this rewrite, reaches the actual changed-code target and executes 19 rewritten
instructions through exact byte guards. The earlier investigation below explains
the work that led there; its previously unobserved return/target is now observed.

5 November 2026. This continues the native JSNOW compatibility investigation.
It preserves the original executable, all conditions, guest memory permissions
and stale-instruction checks. The selected product remains native JSNOW with
Telegram storage and the existing install/connect/upload/preparation/Play/save
flow. There is no new host, phone installation or gameplay claim here.

## What the saved state means

Think of startup as reading a long workbook. The earlier scan added up its
numbers and passed the game's original comparison. The next part now rewrites
selected entries, eight bytes at a time. It does 64 rounds of arithmetic before
each eight-byte write. Changing page numbers alone would not prove this; the
recorded counters, pointers and three arithmetic values agree independently.

The v16 final instruction, `0x1431ff6a5`, compares round 30 against limit 64.
Original function `0x1431d985b` has 70 statically prepared instruction boundaries,
including a 37-instruction round body, explicit 64-round limit, two final DWORD
stores and a real RET. It uses a four-DWORD table at `0x14369d801` and an eight-byte
state at `0x143bd5830`. Those are data operands here, even though static discovery
also attempted to decode some data addresses. Do not implement those bytes as
new instructions merely because they occur in an unsupported-stop list.

Its caller `0x14387fa1a` restarts the original compressed range list. It reads
eight selected bytes, calls the arithmetic function, XORs the eight-byte buffer
with its result, and calls scatter-writer `0x143b24adf`. The writer handles
cross-range copies and termination; the outer caller tests the sentinel. This
is observed startup data processing, not a claim about DRM or its purpose.
No decoded game package or altered executable is produced by these tools.

The saved outer frame matches descriptor 22, start RVA `0x1b0c`, length 255 and
cursor RVA `0x3774038`. Its reader has consumed 86 bytes of this range and the
writer 78 bytes. Prior descriptors total 2,754 bytes: **2,840 selected bytes read,
2,832 written**. That places it in block 355, after 354 complete blocks, at round
30 of 64. Original
return site `0x140d8fe79`, frame limits and both pointers agree.

A separate unsigned 32-bit arithmetic model, starting with the original image's
constants and state, predicts exactly the recorded values:

| Frame field | Actual saved value = separate model |
|---|---|
| First DWORD | `0xc5201ba2` |
| Second DWORD | `0xc279263c` |
| Round accumulator | `0x8a8043ae` |

This is a conditional consistency check. The original constants before this
phase and every intervening image write were not individually captured in v16.
It does not independently establish Windows loading or every executed operation.

## Independent checks of the actual functions

`startup-phase-fixtures-v1/receipt.json` qualifies 20 owned-input cases and 377
original function calls. It compares three things: separately written arithmetic
or scatter expectations; original x86 instructions in local Unicorn 2.1.4; and
actual generated native units with the unchanged core under ASan/UBSan.

Arithmetic includes zero/all-one/high-bit/overflow/patterned inputs, consecutive
calls, 355 stateful calls, and rejected key/state/stack accesses. Writer cases
include an ordinary write, exact range, crossing two/many ranges, partial final
word, zero-byte request, bad source, read-only destination and a deliberate
request after exhaustion. Seven access failures are expected and preserved.
Results match output memory, all 16 final registers, defined arithmetic flags,
finalPC and completed original instruction counts. Attempting the faulting x86
instruction is recorded separately from completing it; it is not counted as
successful native execution.

Fixture key/state and range data are deliberately controlled test inputs. They
are not supplied to the actual game run. Original executed instruction bytes
remain unchanged. Private session initialization is confined to the test C file;
there is no production state setter, fallback interpreter or permission bypass.
Cached native units have exact source/manifest/object hash identities and are
linked to freshly compiled tests/core. This is not a new signed iOS build.

## Actual first-write observation

`gta-startup-first-rewrite-v1/receipt.json` observes the actual original first
scatter-writer return at `0x143761ced` after **1,416,551,981 native instructions**,
0 interpreted instructions and the same 25 API calls. It starts from original
entry using the sealed v16 host, rather than a reconstructed checkpoint or new
build. All first eight recorded states match v16, excluding the deliberately
different read-only watch. Runtime/compiler sources and the sealed binary match.

The actual first eight bytes at `0x140001000` change from `74c6393c1a68cea6` to
`ba10000000e9d602`, exactly matching the separate calculation. The following
24 watched bytes remain unchanged. The original writer returned normally; the
new bytes have **not** been executed. This verifies a real original image write,
not just arithmetic fixtures or changing program counters. It does not complete
the rewriting phase or advance beyond the later existing v16 boundary.

Bounds remain 1.6 billion instructions, 600 seconds outer / 585 internal, with
no post-target allowance. The run took 417.47 seconds in this diagnostic setup;
this is startup observation time, not game-frame latency or gameplay performance.

## Ranked remaining requirements

1. **Complete and observe the real rewriting phase.** The same 37,271,153-byte
   range stream implies 4,658,895 eight-byte blocks. Its 37-instruction round body
   alone requires **11,032,263,360 original instructions**, excluding readers,
   writers, calls and other work. That is a derived count, not timed execution
   or FPS. The existing 1.6 billion profile cannot finish it. Do not repeatedly
   increase a small allowance and call it progress. Next profile the understood
   generated arithmetic/memory/dispatch path; improve generic execution while
   preserving real operations, resumable state, quotas, access checks and guards.
   Any later full observation needs an explicit work-bound/time justification.
2. **Support actually changed executable bytes through a valid preparation/code
   delivery path.** Selected ranges cover six existing static instruction starts,
   beginning at `0x1417f7ea8`; several are currently unsupported or decoded data.
   Static analysis of the original return path now identifies a specific later
   target: `0x14382abbb`, currently bytes `49af`, inside the rewrite ranges.
   The register/vector restore path before it lies outside those ranges and
   has no conditional branches or extra calls. This is conditional on normal
   processing return and successful stack/vector restores, neither fully run.
   `startup-reentry-analysis-v1/analysis.json` retains the exact path and LLVM
   disassembly. It does not prove the target's future bytes or actual execution.
   The existing guard correctly rejects a changed original instruction. Do not
   disable it, run stale translations or guess the new instructions. Capture
   the actual write/execution boundary first. A later separately prepared,
   version-bound translation must match the actual bytes and retain permissions;
   iOS signing/delivery remains a separate requirement.
3. **Verify complete initial Windows state and the first real divergence.**
   Current independent CPU checks share JSNOW initialization or controlled
   fixtures. No exact-hash native Windows loader/API oracle has been obtained.
   The unaligned original SizeOfImage is preserved. Do not patch the header or
   assume either rejection or acceptance by Windows.
4. **Implement imports/modules/instructions only when actually reached.**
   v16 still has 25 API calls and no newly reached missing service. No additional
   speculative API or opcode is justified by this investigation.
5. **Initialize graphics and qualify real gameplay.** These are later separate
   milestones. No part of the arithmetic or writer evidence is a GTA frame,
   completed initialization, iPhone run, 120 FPS result or sustained-heat result.

No runtime correctness mismatch was found in these qualified functions. Thus no
production arithmetic/API behavior was changed. The new result is a much more
specific explanation and independent qualification of the current phase, rather
than more execution being presented as completed gameplay.

## Reproduce

Run from ROOT (`/Users/syedkhaja/game`) with a fresh output folder each time.
The native checker enforces the sole build lane. The last command takes several
minutes; it retains progress and final state at its existing wall limit.

```sh
python3 Scripts/analyze_jsnow_startup_phase.py \
  --observation Reports/local/jsnow-m6-20261105/gta-startup-v16-scan-continuation \
  --output Reports/local/jsnow-m6-20261105/startup-phase-analysis-NEXT

.venv/bin/python Scripts/check_jsnow_startup_phase.py \
  --observation Reports/local/jsnow-m6-20261105/gta-startup-v16-scan-continuation \
  --cached-objects Reports/local/jsnow-m6-20261105/gta-startup-v15-scan-boundary \
  --object-evidence Reports/local/jsnow-m6-20261105/startup-target-overhead-v1/receipt.json \
  --output Reports/local/jsnow-m6-20261105/startup-phase-fixtures-NEXT

python3 Scripts/analyze_jsnow_startup_reentry.py \
  --observation Reports/local/jsnow-m6-20261105/gta-startup-v16-scan-continuation \
  --output Reports/local/jsnow-m6-20261105/startup-reentry-analysis-NEXT

python3 Scripts/observe_jsnow_startup_phase.py \
  --observation Reports/local/jsnow-m6-20261105/gta-startup-v16-scan-continuation \
  --analysis Reports/local/jsnow-m6-20261105/startup-phase-analysis-v1/analysis.json \
  --fixtures Reports/local/jsnow-m6-20261105/startup-phase-fixtures-v1/receipt.json \
  --output Reports/local/jsnow-m6-20261105/gta-startup-first-rewrite-NEXT
```

Earlier documentation is retained in `startup-phase-documentation-before-v1`.
Earlier receipts, failed attempts and original input/assets remain intact.

# Original GTA startup: independent CPU and range-stream evidence

5 November 2026. The latest actual v16 observation completes the original scan,
passes its unchanged comparison and reaches the next processing phase. That
phase is now independently investigated in [the post-scan report](JSNOW-STARTUP-PHASE.md).
It rewrites selected image bytes in eight-byte blocks with 64 arithmetic rounds;
the saved frame identifies block 355 / round 30. A separate observation verifies
the first actual eight-byte image rewrite and normal original writer return.
Full startup remains incomplete.
The earlier v14 independent CPU/stream evidence follows, with the subsequent
completed-scan evidence retained later in this document.

Think of a reader adding numbers from a long book. We now know which pages it
reads, how far it has read, and that its running total is right at this checkpoint.
That explains this startup prefix; it does not mean the game has opened.

All evidence names below live under `ROOT/Reports/local/jsnow-m6-20261105/`.

## What was established

An independent x86 emulator, the existing local Unicorn 2.1.4 installation,
executed original instructions from the same prepared image and initial profile.
It replayed the **exact recorded** 25 API outcomes, after checking call sites,
argument registers, pre-call RAX, LastError and readable output buffers. Unknown
calls or mismatches stop explicitly. Image/stack/thread protections are applied;
changed instruction bytes stop rather than executing silently.

`startup-cpu-reference-v1/receipt.json` and `startup-cpu-reference-v2-loop/receipt.json`:

- 64,000,000 actual emulated x86 instructions, with API gateways excluded from
  the original instruction count; no larger budget or extra host.
- Same final PC and all 41 recorded JSNOW register/memory samples; all 41 flags
  values also match. 169 readable windows checked, including API pre-call buffers.
- No emulator execution error. A deliberately wrong first expected-register value
  is rejected at the first checkpoint. This changes test expectations only.
- The second observation adds read-only loop counters and the actual accumulator.
  It does not alter the emulated program or API replies.

This is an **independent CPU implementation conditioned on shared initialization
and replayed API outcomes**. It is not an independent Windows loader/API oracle,
a comparison of every intermediate instruction/state, a product interpreter
fallback, or iPhone execution. Unicorn is a Mac diagnostic dependency only.

## The data structure and loop

The original routine at `0x143333967` decodes a range list at image RVA
`0x3774000`. Independent LLVM disassembly of its 81 statically reachable
instructions supports this read-only model:

```text
read variable-length gap: sum (byte & 127) << shift, using x86 32-bit arithmetic
nextStart = previousStart + previousLength + gap, modulo 2^32
if nextStart == 0xffffffff: end of list
read variable-length length
```

Seven-bit groups continue while the high bit is set. The analyzer accepts the
bounded five-byte profile actually present here; it does not claim that the
original routine rejects every longer encoding. The real table contains ordered,
nonempty ranges and a terminating wrapped `0xffffffff` start.

| Decoded fact | Value |
|---|---|
| Number of ranges | 125,150 |
| Encoded list bytes | 299,285 |
| List end RVA | `0x37bd115` |
| Total selected image bytes | 37,271,153 |
| Complete four-byte words | 9,317,788 |
| Remaining tail | 1 byte |

The original reader at `0x143a8cc9b` copies up to four bytes across range
boundaries. Its caller at `0x143880020` requests four bytes. After each return,
`0x1433b9d31` adds the output word to the 32-bit accumulator at `0x143bc39b2`
and tests the range-state sentinel before repeating. Original instructions at
`0x143491abc`/`0x143491ac1` initialize the accumulator to zero.

Selected ranges exclude the accumulator itself, all import-cell loader writes
and the TLS-index write. Their original prepared bytes can therefore supply an
independent prefix calculation for this observed scan. This statement does not
establish every later game write, the game's larger purpose or complete startup.
No checksum is injected and no check, branch or original loop is skipped.

## Exact checkpoint agreement

The compressed list independently identifies the exact descriptor in the final
stack frame. The current read request is in progress; the prior one is complete.

| Fact | Observed / independently decoded |
|---|---|
| Descriptor index, counting from zero | 5,476 |
| Range start / length | `0x19d474` / 1,607 bytes |
| Consumed in that range | 1,486 bytes |
| Descriptor-list cursor | `0x143777616` |
| Selected bytes consumed over all ranges so far | 1,678,744 |
| Completed output words | 419,686 |
| Original parser entries in independent CPU run | 5,477 |
| Four-byte requests started in independent CPU run | 419,687 |
| Last output word | `0x16930538` |
| Independent offline prefix sum | `0x4c961f18` |
| Independent CPU's stored accumulator | `0x4c961f18` |
| JSNOW's directly watched stored accumulator | `0x4c961f18` |

v14 adds an optional generic read-only image watch (`--watch-rva 0x3bc39b2`).
It replaces the eighth generic image probe, leaving the original seven probes
and stack window intact. It changes neither the runtime nor compiler sources.
All old sampled registers, flags, memory windows, counters and API outcomes match
v13; only the requested additional probe differs. Invalid/overflow/out-of-range
watch arguments are rejected before execution. Observer tests cover readable
watches, ignored outside-image addresses, read-only behavior and existing limits.

## Why the same boundary does not mean a frozen loop

The original caller executes 21 instructions per completed four-byte request,
**before counting the range-reader, copy helper and descriptor parser**. The
unchanged list contains 9,317,788 complete words. Thus completing those requests
requires at least **195,673,548 caller instructions alone**, already above the
current 64-million total-instruction observation ceiling.

This is a derived lower bound for this unchanged scan, not an FPS estimate,
measured full-startup count or a promise about the eventual result. The observed
prefix consumes about 4.5% of the selected bytes. The whole pass, final partial
word, sentinel return and following startup behavior have not been executed here.

`startup-stream-analysis-v2/analysis.json` records exact inputs, table/disassembly
hashes, prefix agreement and this bound. `original-parser-and-caller.asm` retains
independent disassembly at actual instruction boundaries. Its seven parser checks
include truncated/overlong input rejection in the analysis profile. The initial
analysis omitted the caller's post-return jump from its assertion; failed v1 is
preserved, corrected v2 includes it. Production execution was not changed.

## Isolated original-reader qualification

`startup-reader-reference-v2` executes the original reader and helper instructions
with controlled data in separate fixture-owned pages. The original image remains
byte-identical and read/execute-only. It uses no game API responses or patched
instructions. `startup-reader-native-v1` freshly compiles the actual prepared
native units and unchanged core under ASan/UBSan, then supplies the same fixture
inputs through an explicit test backend. Test-only session-state setup stays in
the test translation unit; no production state setter was added.

Ten cases / 16 requests establish within-range copying, crossing two or many
ranges, exact exhaustion, final one-/three-byte zero filling, zero-length requests,
unmapped input and read-only output. Output bytes, descriptor pair, consumed
counter, list cursor and return/failure behavior agree. Six deliberate rejected
requests stay ACCESS failures in JSNOW. These include asking for another read
**after** the sentinel, which the observed original caller avoids by testing it.
Actual native instructions resume with a one-instruction quota in this check.
This is original-function correctness evidence, not full-game execution.

A complete read-only offline sum of the original selected bytes, including the
qualified final zero padding, is `0x04f78656`. The original comparison value at
`0x14352739b` is also `0x04f78656`. It was not injected into the guest. The actual
whole scan is a separate observation; offline agreement does not substitute for it.
`startup-stream-analysis-v3-full/analysis.json` retains the full derivation.

## Engineering decision and remaining work

No CPU translation mismatch was found in these sampled states and the checked
prefix sum. There is no newly reached missing API or unsupported instruction to
fix. Do not add speculative services or manipulate the summation result.

The next justified engineering work is to qualify the reader's final partial-word
and sentinel behavior independently, then improve the known native instruction
execution path while preserving original operations, accounting, page/code guards
and cancellation. Any later observation-ceiling change must cite the measured
work/derived bound and retain a process deadline; it must target an actual exit
or compatibility boundary, not a larger count. **Neither limit was raised here.**
Native Windows admission and initial-state equivalence for the unaligned original
SizeOfImage remain unverified. The new conditional CPU evidence narrows the local
uncertainty; it does not remove that separate reference requirement.

| Milestone | Current evidence |
|---|---|
| Startup execution | Prefix, range structure and checkpoint total verified as scoped; incomplete |
| Complete game initialization | Not demonstrated |
| Graphics initialization | Not demonstrated for GTA |
| Interactive gameplay | Not demonstrated for GTA |
| Stable extended gameplay | Not demonstrated for GTA |
| iPhone deployment | No current GTA deployment |
| FPS/battery/thermals | Not qualified for GTA |

Original file/assets/certificate, HALLOW upload/preparation flow and saved state
are preserved. No phone, account, Telegram, paid resource or external machine was
used. Mac diagnostic compilation and separate ARM64 archive compilation do not
constitute a signed app, a GTA game frame or deployment.

Reproduce sequentially on the sole build lane, using fresh output directories:

```sh
python3 Scripts/build_jsnow_owned_startup.py \
  --input Reports/local/gta-readiness/GTA5.exe \
  --output Reports/local/jsnow-m6-20261105/gta-startup-NEXT \
  --instruction-ceiling 64000000 --watch-rva 0x3bc39b2
.venv/bin/python Scripts/check_jsnow_startup_reference.py \
  --observation Reports/local/jsnow-m6-20261105/gta-startup-NEXT \
  --output Reports/local/jsnow-m6-20261105/startup-cpu-reference-NEXT
python3 Scripts/analyze_jsnow_startup_stream.py \
  --observation Reports/local/jsnow-m6-20261105/gta-startup-NEXT \
  --cpu-reference Reports/local/jsnow-m6-20261105/startup-cpu-reference-NEXT \
  --output Reports/local/jsnow-m6-20261105/startup-stream-analysis-NEXT
```

## Actual whole scan completed — v16

The original scan now reaches its comparison instruction after **1,416,548,711
native translated instructions**. The live guest accumulator is `0x04f78656`,
matching both the original comparison value and the independently calculated
full-data sum. The original comparison then executes unchanged. A further
1,000,000 original instructions reach a different processing phase, ending at
`0x1431ff6a5` with **1,417,548,711 total native / 0 interpreted instructions**.
API count remains 25. This is real forward startup progress beyond v11–v14;
it is not complete startup, graphics or gameplay.

Evidence: `gta-startup-v16-scan-continuation/receipt.json` and
`completed-scan-analysis-v2/analysis.json`. Original runtime/compiler source
identities, initial eight recorded states and all prior API outcomes agree with
v14. Original bytes, guest permissions and stale-code checks remain intact.
Separate ARM64 iOS archive compilation succeeds; there is no signed GTA app.

### Why this observation uses different bounds

The earlier 64-million/45-second default could not finish the decoded work.
The explicit longer profile requires exact-input stream evidence and the actual
native reader proof. v15 tried a 1.6-billion instruction ceiling and 420-second
process deadline, but timed out; its failure and empty final output are retained.
It is not counted as a completed scan or successful proof.

A bounded timing check using v15's actual instrumented executable reproduces
all 41 v14 states and API outcomes in 14.56 seconds for 64 million instructions
(`startup-target-overhead-v1`). v16 adds retained progress records and an internal
time limit that emits final state before the outer process deadline. Successful
preflight checks verify an exact stop before the first instruction, exactly 1,000
original instructions after resume, and final-state retention at a forced wall
limit. `startup-observer-v4-continuation` retains forwarding/read-only checks.

The explicit v16 limits are **1.6 billion instructions**, **600 seconds outer /
585 seconds internal**, and at most **one million instructions after the scan
comparison boundary**. Source-verified prepared Mac objects are reused only when
all identities match the measured build; diagnostic code is freshly linked and
iOS sources freshly compile. Normal observation defaults remain 64 million /
45 seconds. Neither the clock bound nor the total instruction ceiling was hit in
v16: the configured post-scan allowance ended first.

The boundary wrapper stops before an instruction and resumes through the same
runtime. It does not supply a checksum, patch a condition, skip instructions,
relax permissions, generate executable native code or modify any original file.
The startup phase is no longer inferred only from increased counts: its decoded
work, exact end marker, actual matching total, original comparison and subsequent
different state are recorded together.

### New observed boundary

At `0x1431ff6a5`, the next instruction is `CMP EAX,EDX`. EAX is 30 and EDX is 64;
the frame counter/limit also contain 30/64. The following unsigned-below branch
would continue the original shift/XOR/add loop. Its larger processing purpose,
complete output and exit are not yet independently established.

The frame holds data pointers `0x14369d801` and `0x143bd5830`; both addresses also
appear in the partial preparation's seven static unsupported stops. The original
instructions currently use those addresses as **data**, not instruction targets.
This does not prove they can never become code, but it is direct evidence against
adding guessed opcode support merely because those raw bytes were decoded.
No unsupported-instruction, missing-import, ACCESS or CODE_CHANGED execution stop
occurred in this observed continuation. Do not invent a next API requirement.

Next investigate this new phase's actual inputs, writes, round/outer-loop exit and
any changed-code boundary. Preserve the original program's own checks and use
independent original-function fixtures where behavior is understood. Native
Windows initial-state equivalence, full game/graphics initialization, iOS-safe
new-code preparation, actual gameplay and sustained performance remain open.
Do not bypass an unknown path or represent this arithmetic phase as a game frame.

Reproduce the explicit longer observation with the existing sealed local work,
reader, timing and object-cache artifacts (fresh destination required):

```sh
python3 Scripts/build_jsnow_owned_startup.py \
  --input Reports/local/gta-readiness/GTA5.exe \
  --output Reports/local/jsnow-m6-20261105/gta-startup-LONG-NEXT \
  --instruction-ceiling 1600000000 --watch-rva 0x3bc39b2 \
  --scan-work-evidence Reports/local/jsnow-m6-20261105/startup-stream-analysis-v3-full/analysis.json \
  --reader-proof Reports/local/jsnow-m6-20261105/startup-reader-native-v1/receipt.json \
  --timing-evidence Reports/local/jsnow-m6-20261105/startup-target-overhead-v1/receipt.json \
  --reuse-native-objects Reports/local/jsnow-m6-20261105/gta-startup-v15-scan-boundary
python3 Scripts/analyze_jsnow_completed_scan.py \
  --baseline Reports/local/jsnow-m6-20261105/gta-startup-v14-loop-watch \
  --observation Reports/local/jsnow-m6-20261105/gta-startup-LONG-NEXT \
  --output Reports/local/jsnow-m6-20261105/completed-scan-analysis-NEXT
```

`owned-startup-stream-evidence-v1.json` seals the successful observations,
reader/reference proofs, failed v15 identity, timing, progress and final reports.

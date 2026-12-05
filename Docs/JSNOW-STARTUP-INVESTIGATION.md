# GTA startup investigation — 5 November 2026

GTA is working through numbers in memory, like a clerk updating a list of boxes.
We checked what the clerk reads and asks Windows. One Windows answer was too
short by half a page. That answer is fixed. The clerk still reaches the same
place when our observation time runs out; this is not a finished game startup.

## Follow-up

The [range-stream report](JSNOW-STARTUP-STREAM.md) supersedes the earlier uncertainty
about this local loop: independent CPU execution matches the recorded prefix,
the original range list is decoded and reader tail/sentinel cases are qualified.
The evidence-bound v16 observation completes the actual scan with the correct total,
executes the original comparison and advances1million instructions into a new
processing phase. Full startup, native Windows loading and gameplay remain
unverified. v15's timeout remains failed evidence; v16's expanded limits and
scope are recorded explicitly in that follow-up. The v11–v13
investigation below is retained as its original baseline.

## Evidence and scope

Baseline: `gta-startup-v11`. Observation-only repeat: `gta-startup-v12-investigation`.
Corrected runtime: `gta-startup-v13-page-tail`. All paths below are under
`ROOT/Reports/local/jsnow-m6-20261105/`.

The v11 receipt, archived runtime/compiler sources, generated instructions,
manifest, original bytes and compiled artifacts were checked. Its 41 snapshots
contain registers, not memory or individual API arguments/results. Those missing
facts cannot be recovered from v11 alone. v12 adds bounded read-only observation
and reproduces v11's counts, final address and all 41 sampled register states.
Its runtime/compiler sources are identical to v11.

The observer records at most 128 calls, their four argument registers, RAX,
LastError readability/value and relevant output buffers. Snapshots copy a bounded
384-byte stack window and up to eight 32-byte image probes through existing guest
read checks. These are representative samples, not a complete instruction or
memory-write trace. v12 and v13 each record all 25 calls without truncation.
No host pointers, new memory permissions or fabricated backend answers are used.

The original GTA SHA-256 remains
`e5db0e8a1f8f6d743c09fcf95973197b9b49645dfd95b4ed15d8c7a7ba9de3f7`.
No executable header, original instruction, asset or certificate was patched.
`owned-startup-investigation-evidence-v1.json` seals the proof receipts, baseline
archives/binaries, original identity, analysis artifacts and report identities.
These executions use this Intel Mac's CPU; the ARM64 archive is a separate
compilation check. No Windows process, iPhone or live Telegram operation ran.

## 1. What happens at the final address?

At `0x143509914`, bytes `8b12` mean `MOV EDX,[RDX]`. This is the **next** instruction
at the budget stop. It would read 32 bits from guest address `0x7000fe04`, yielding
`0x5ce` (1,486), zero-extend RDX and leave flags unchanged. It is not a waiting
instruction or a missing import.

Final state in v12 and v13:

| Item | Observed value | Meaning established by nearby original instructions |
|---|---|---|
| RAX | `0x7000fdec` | Pointer to a local pair of 32-bit quantities |
| RDX / RSI | `0x7000fe04` | Pointer to the current count, 1,486 |
| RSP / RBP | `0x7000fd00` / `0x7000fd20` | Current stack and frame |
| Flags | `0x297` | Retained guest flags before the resumed MOV |
| DWORD `[RAX+4]` | `0x647` (1,607) | Other operand for the following subtraction |
| DWORD `[RBP+0x38]` | `0x7d` (125) | Previously recorded remainder |
| DWORD `[RBP+0x3c]` | 4 | Current step used by the later comparison |
| QWORD `[RBP+0x20]` | `0x14019da3e` | Current image cursor |
| DWORD `[RAX]` | `0x19d474` | Segment offset used with the current count |

The following NEG/ADD would calculate `1607 - 1486 = 121` (`0x79`). The nearby
CMP/JAE compares step 4 with 121: unsigned `4 >= 121` is false, so that branch
would continue processing. Offset plus count predicts the next cursor at
`0x14019da42`, four bytes forward. This establishes a local calculation, not the
application-level meaning or eventual exit of the complete loop.

Same-frame snapshots show the image cursor moving monotonically from
`0x1400196d9` at 3,999,744 instructions to `0x14019da3e` at 64,000,000. That is
memory-level movement, beyond merely a changing program counter. The final cursor
probe and image-header probe match the original prepared bytes at those sampled
addresses. This does not prove that all image memory is unchanged or correct.

The partial static successor graph contains a 109-instruction strongly connected
region around the final address, with branches out and calls to other routines.
One reached helper copies bytes with an increment-and-compare loop. This is
consistent with image-data processing, not a demonstrated wait or wholly frozen
loop. It does not identify the format, prove correct global progress or establish
Windows-equivalent behavior. No Sleep, file, network or wait API occurs in this
observed prefix.

## 2. Which Windows calls ran?

Exactly 25: one `GetSystemInfo`, twelve `VirtualQuery`, twelve `VirtualProtect`.
All were handled. Query returns 48 bytes, protection returns TRUE/1 and its old
protection, and recorded LastError remains 0. Success here does not imply that
Windows would clear LastError; JSNOW leaves the existing zero unchanged.

Call 1: `GetSystemInfo(0x7000fda0)`. Recorded argument registers are
`[0x7000fda0, 0x7000fda0, 0, 0]`; only RCX is an API argument. The output describes
the serialized x64 guest: architecture 9, 4 KiB pages, one processor, active mask 1
and 64 KiB allocation granularity. The API returns **void**; unchanged RAX
`0x7fff0000105f` is not a success value or a pointer returned by GetSystemInfo.

For each pair below, the query's three arguments are `(address, 0x7000fd10, 0x30)`;
R9 is not a VirtualQuery argument. The protection's four arguments are
`(address, requested bytes, 0x40, 0x7000fd34)`. The last column is both the queried
protection and the protection returned through the old-protection pointer.

| Query / protect calls | Address | Protect request bytes | Query region bytes in v13 | Prior protection |
|---|---|---|---|---|
| 2 / 3 | `0x140000000` | `0xfff` | `0x1000` | `0x2` |
| 4 / 5 | `0x140001000` | `0x19ace00` | `0x19ae000` | `0x20` |
| 6 / 7 | `0x1419ae000` | `0xc00` | `0x1000` | `0x20` |
| 8 / 9 | `0x1419af000` | `0x60` | `0x1000` | `0x4` |
| 10 / 11 | `0x1419b0000` | `0x36bc00` | `0x36c000` | `0x2` |
| 12 / 13 | `0x141d1c000` | `0x12710e8` | `0x1272000` | `0x4` |
| 14 / 15 | `0x142f8e000` | `0x106800` | `0x107000` | `0x2` |
| 16 / 17 | `0x143095000` | `0xa00` | `0x1000` | `0x4` |
| 18 / 19 | `0x143096000` | `0x200` | `0xad000` | `0x2` |
| 20 / 21 | `0x143097000` | `0x2de00` | `0xac000` | `0x2` |
| 22 / 23 | `0x1430c5000` | `0x7de00` | `0x7e000` | `0x2` |
| 24 / 25 | `0x143143000` | `0xb52800` | `0xb53000` | `0x20` |

Adjacent equal-protection pages can merge into one query region. Every observed
protection request asks for `0x40`/RWX on a header or section range. These are
requests from the original program, not a bypass inserted by JSNOW. Actual guest
permissions and instruction-byte checks remain enforced after these requests.

Complete raw arguments, before/after buffers, return registers and decoded fields:
`startup-investigation-v2/api-calls.json` and `api-calls.csv`. Do not replace those
receipts with the shortened human-readable table.

## 3. Ranked compatibility requirements

1. **Page reservation/query accounting — confirmed reached defect; now fixed.**
   GTA queries the final image section. Windows queries describe page runs;
   JSNOW shortened the last run by `0x800` bytes even though it allocated a
   permission entry for that whole page. The minimum correction reserves
   zero-filled backing through `0x3c96000` and uses that rounded extent for page
   queries/protection spans. Original logical size `0x3c95800`, exact section
   bounds and stale-code guards remain. Padding is not extra accessible game
   data. Independent partial-page fixtures verify full-page query/protection,
   rejected out-of-arena spans and rejected access/execution beyond logical
   bounds. This correction did not advance the observed startup boundary.

2. **Loader admission/initial state for this exact input — evidence blocker.**
   The file declares SizeOfImage `0x3c95800`, which is not a multiple of its
   SectionAlignment `0x1000`. The PE specification requires that alignment;
   JSNOW currently admits the file under its experimental profile. Wine rounds
   mapping extents, but that does not prove native Windows accepts this exact
   executable or constructs identical initial memory. Preserve its header.
   Needed next: native Windows admission and initial mapped-image/region results
   for the exact original hash, or a bounded independently validated loader
   contract. Do not silently repair or reject the file based only on speculation.
   Any implementation change needs independent valid/invalid PE and mapping tests.

3. **Complete processing-loop semantics and exit — unresolved startup boundary.**
   GTA reads, calculates and advances through segments. The checked local
   MOV/NEG/ADD/CMP/JAE behavior agrees with Intel hardware. The full data format,
   initial state, memory transformations and exit condition are not established
   by samples. Before changing this path, obtain an independent reference for
   that loop and its initial memory. Minimum useful evidence: exact-hash Windows
   register/memory observations at the corresponding entry, iteration and exit
   points, including the same API outputs. Compare the first divergence, then
   independently test that specific operation. Do not patch state, skip the
   loop or increase the instruction ceiling to manufacture progress.

4. **Future code/modules/Win32/graphics coverage — downstream, not reached stops.**
   Preparation discovers only 1,176 instructions and seven static unsupported
   encodings. None has a path from the final PC in the recorded successor graph;
   returns/indirect targets/changed code make that graph incomplete. Their order
   of execution cannot be predicted from this evidence. Unknown imports/targets,
   unsupported instructions and changed code stay explicit stops. DLL/ordinal
   loading, environment, exceptions and graphics remain incomplete; no exact
   next missing import can responsibly be named. Implement the first actually
   reached, understood requirement with positive and rejection fixtures. Newly
   discovered executable code also needs an iOS-safe preparation/delivery path.

Expected behavior sources:
[VirtualQuery](https://learn.microsoft.com/en-us/windows/win32/api/memoryapi/nf-memoryapi-virtualquery),
[VirtualProtect](https://learn.microsoft.com/en-us/windows/win32/api/memoryapi/nf-memoryapi-virtualprotect),
[PE format](https://learn.microsoft.com/en-us/windows/win32/debug/pe-format).
Independent loader implementation inspected locally:
`ThirdParty/downloads/madeira/wine/server/mapping.c` around line 956 and
`dlls/ntdll/unix/virtual.c` around line 3930. These sources do not validate a GTA run.

## 4. Implementation, independent checks and comparison

Production change: `jsnow/Windows/PreparedPE.c` rounds the reserved image backing
and arena extent to guest pages. No compiler opcode, import response policy,
original file, instruction ceiling or process deadline changed. Diagnostic code
is confined to `Tests/PreparedStartupObserver.*`, the startup harness and tools.

| Evidence | Result |
|---|---|
| `memory-protection-v5/receipt.json` | Partial final-page query/protection correct; out-of-arena and logical-bound violations rejected. Existing atomicity/session/loader-write checks retained. Unchanged generated Windows fixture exits; changed-code stops CODE_CHANGED; NX stops ACCESS. |
| `startup-arithmetic-v2/receipt.json` | Actual compiler emission for five observed instructions agrees with Intel hardware over 148 edge/snapshot vectors. Three invalid reads rejected. Flags, zero extension, preserved registers and branch direction checked under ASan/UBSan. This is not a full-loop or Windows oracle. |
| `startup-observer-v1/receipt.json` | Exact backend result/memory forwarding, unavailable buffers, truncation without losing dispatches and read-only snapshots checked under ASan/UBSan. |
| `win32-query-v5/receipt.json` | Real generated service fixture exits; invalid system-info/query output, read-only query output and unknown regions remain explicit failures. Router/CRT coverage retained. |
| `gta-startup-v13-page-tail/receipt.json` | Same bounded original startup; generated slice/runtime compile separately for ARM64 iOS. |

The first arithmetic harness attempt had pointer-expression and instruction-IP
setup errors. Its failing logs/generated C remain in `startup-arithmetic-v1`.
The test harness was corrected; production arithmetic was not changed.

| Comparison | v11 | v12 observation | v13 page fix |
|---|---|---|---|
| Native / interpreted instructions | 64,000,000 / 0 | 64,000,000 / 0 | 64,000,000 / 0 |
| API calls | 25 | 25 | 25 |
| Final resume PC | `0x143509914` | same | same |
| Stop reason | Budget | Budget | Budget |
| Prepared / static unsupported | 1,176 / 7 | same | same |
| Recorded register snapshots | 41 | All 41 match v11 | All 41 match v11 |
| Recorded memory snapshots | Not available | Bounded new windows | All 41 match v12 |
| API call 24 region size | Not recorded individually | `0xb52800` | `0xb53000` |
| Startup complete | No | No | No |

Limits remain 64 million guest instructions and a 45-second startup-process
deadline. No missing-service, unsupported-op, ACCESS or CODE_CHANGED execution
stop occurs in the new GTA run; seven static unsupported stops remain in the
partial prepared program. No sanitizer execution error was reported.

`startup-investigation-v2/observation-comparison.json` compares every recorded
result field in v12/v13: the sole difference is call 24's output region size.
Other API inputs/results and all sampled register/memory states are identical.
This is **a genuine API correctness improvement and better evidence, with no
observed forward startup advance**. It is not merely a larger execution count;
the count was deliberately unchanged. It is also not a completed game.

## 5. Milestones and next evidence

| Milestone | Direct evidence/status |
|---|---|
| Startup execution | Original instruction prefix observed; startup incomplete |
| Complete game initialization | Not demonstrated |
| Graphics initialization | Not demonstrated for GTA |
| Actual interactive gameplay | Not demonstrated for GTA |
| Stable extended gameplay | Not demonstrated for GTA |
| iPhone deployment | No current GTA deployment; older small-game evidence is separate |
| Performance/FPS/battery/thermals | Not qualified for GTA |

Stop behavior-changing work at the unresolved loader/whole-loop evidence gap.
No understood next missing API/instruction has been reached. Obtain the reference
observations specified above, locate the first mismatch, then implement its
smallest correct fix. Retain the original title, explicit failure reporting,
page/code guards, current limits and product flow. The pending global loop must
not be renamed a game frame, a performance result or a completed milestone.

Reproduction uses the sole build lane and **fresh** output directories:

```sh
python3 Scripts/build_jsnow_owned_startup.py \
  --input Reports/local/gta-readiness/GTA5.exe \
  --output Reports/local/jsnow-m6-20261105/gta-startup-NEXT \
  --instruction-ceiling 64000000
python3 Scripts/analyze_jsnow_owned_startup.py \
  --baseline Reports/local/jsnow-m6-20261105/gta-startup-v11 \
  --observed Reports/local/jsnow-m6-20261105/gta-startup-NEXT \
  --output Reports/local/jsnow-m6-20261105/startup-investigation-NEXT
```

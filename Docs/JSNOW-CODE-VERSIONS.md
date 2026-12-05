# Original GTA rewrite completion and exact code versions

## 8 November continuation

After the actual lock setup returns TRUE, the original caller reaches another
changed function at0x141816960. The stale-code guard correctly rejects old
expected byte34 versus captured live48. `gta-spin-startup-v1` records the actual
32bytes; this is a newly observed code version, not a missing XOR implementation
that can safely execute old decoded bytes. Original files/assets remain intact.

`Reports/local/jsnow-m6-20261108/gta-captured-thunk-version-v2/receipt.json`
prepares exactly that read-only capture as another decoding window. All42prior
window records and every outside operation remain identical; original embedded
PE/image assets match. The existing live-byte/permission checks remain, including
an explicit stop at a new incomplete instruction edge. This adds no JIT, guest
patch, restored state or code-delivery entitlement to an installed iPhone.

`captured-thunk-target-v1.json` separately checks the26-byte thunk's RIP-relative
addresses, XOR cookie and the guarded startup store for its earlier resolved
FlsAlloc pointer. Its fallback import is TlsAlloc. The selected nonzero pointer
predicts FlsAlloc; static consistency does not prove that body ran. Do not force
the fallback to avoid cleanup. The first analyzer incorrectly assumed the XOR
immediately followed the lookup; the preserved preflight rejects that assumption.
The corrected analysis checks the intervening LEA/MOV and exact original store.

A fresh original-entry replay completed in `gta-captured-thunk-startup-v1` with
the same18b/1500s/1485s/100k limits and unchanged runtime sources. Only changed
generated units were rebuilt; the new units also passed the independent20function/
377-call cases and original checkpoint comparisons. The actual thunk executes
three further instructions, reaching FlsAlloc at0x141816970 with callback
0x141808674. The service rejects that non-null callback explicitly; no callback
body runs. The run records14,500,575,913native-budget units and77API calls.
`captured-thunk-transition-v1.json` checks the76-call prefix with captured
clock/cookie conditioning, defined flags, unchanged remaining registers and
stack, return token and the native binding. The empty import-only missingFunction
field does not hide the actual named native API trace. It is a diagnostic
limitation, not evidence that no service was called. Bounded registration is
qualified separately in [the FLS report](JSNOW-FLS-REGISTRATION.md).
See [the active startup report](JSNOW-OWNED-STARTUP.md) and
[actual lock progress](JSNOW-CRITICAL-SPIN.md). No GTA frame or gameplay yet.

## Earlier code-version evidence

Current follow-up (6 November local): the expanded original startup passes the
entry-home fault and reaches GetProcessHeap after29handled APIs. This document
retains the earlier19-instruction stage and its original evidence. For current
sources, qualifications, validation correction and reproduction, read
[JSNOW-CODE-COVERAGE.md](JSNOW-CODE-COVERAGE.md). Earlier reproduction commands below
require their archived source revision; current runtime has qualified ABI fixes.

5 November 2026. Native JSNOW plus Telegram storage remains the selected product
direction. Install/connect/upload/preparation/Play/save stays the target flow.
This work is CPU startup compatibility on the Mac. It does not qualify GTA
initialization, graphics, gameplay, an iPhone run, FPS or extended thermals.

## What changed in our understanding

The game first checks its image, then rewrites selected instructions in memory.
JSNOW had translations of the old bytes. Correctly, its safety check refused to
run those old translations after the game changed the instructions.

Think of translating a recipe. If the original chef changes a step, using the
old translation would cook the wrong thing. We now bind each new translation to
the exact changed step and check that it matches before using it. We still run
the game's complete preparation; we do not replace its work with the calculation
used to check our results.

## Actual complete rewrite and return

`gta-startup-optimized-v1/receipt.json` reaches `0x14382abbb` after
**14,500,559,494 native translated instructions**, 0 interpreted instructions and
the same 25 Windows API calls. The rewrite routine returns, the original
register/vector restoration path completes, and its original jump reaches this
address. An attempted single-instruction continuation stops with **CODE_CHANGED**
before running the stale translation. This is an actual new startup boundary,
not another instruction-budget stop or a completed game launch.

The actual captured first 32 bytes are:

```text
415257415051415652415741534154534151564155488da42400ffffff660f11
```

They contain a register-saving prologue. Original file bytes at this location
start `49af`; the file remains unchanged. The captured bytes match an independent
range/arithmetic model exactly. That model qualifies six controlled vectors
against the earlier independent x86/native function cases, confirms the key and
state are excluded from rewrite ranges, and calculates only a 64-byte diagnostic
window. It exports no rewritten game image. Its additional 32 bytes are model
candidates, initially not actual capture or execution evidence.

The native full run executes the original checksum/comparison, original arithmetic,
original range reader/writer and original branches. No accumulator, image contents
or machine state are injected. No DRM, anti-cheat, iOS or guest permission check
is patched or bypassed.

## Why this observation became practical

The Mac build now uses `-O3 -flto=thin`. The production runtime/compiler sources
were unchanged during that first complete-rewrite observation. This release
diagnostic omits ASan/UBSan; the earlier sanitized proofs remain intact.

Before the longer run, the optimized build checks all 41 recorded native baseline
states and all API results, the complete first actual write observation, 20
original-function cases / 377 calls / 7 expected access rejections, and the five
core permission/stale-code/session cases. Its exact stop/resume check also holds.

The updated copied harness also checks a 4,294,967,296-instruction allowance with
a stop before the first instruction. It reaches that stop with zero instructions,
proving the remaining allowance was not truncated to a zero 32-bit quota.

| Observation | Earlier sanitized diagnostic | Optimized Mac diagnostic |
|---|---:|---:|
| Same first actual rewrite | 417.47 seconds | 59.83 seconds |
| Complete rewrite through old-byte guard | Not reached | 675.80 seconds |

These are observed diagnostic times, not a controlled benchmark, iPhone results,
frame latency, game FPS or an isolated measurement of ThinLTO's effect.

A copied diagnostic harness has two explicit changes: an 18-billion instruction
cap for the work-bound re-entry profile and a 64-bit remaining-quota calculation.
The latter avoids truncating allowances above 2^32. Normal harness/product sources
and their existing default limits stay unchanged. The run uses a 900-second outer
deadline / 885 internal seconds. That profile is justified by the decoded
11,032,263,360-instruction round-body lower bound and measured optimized timing;
it is not a promise that all startup fits this limit.

The independent block-based x86 diagnostic additionally matches the actual scan
comparison, first-write and later v16 snapshots, including exact counts, registers,
flags and available memory. It replays known API outcomes and shares initialization;
it is not an independent Windows loader/API oracle. Its first 80-second attempt
times out and is retained. The successful prefix took 146.24 seconds. The
[upstream Unicorn FAQ](https://github.com/unicorn-engine/unicorn/blob/master/docs/FAQ.md)
explains why reducing instruction-by-instruction instrumentation helps diagnosis.

## Runtime and compiler implementation

- Legacy guard ABI1 retains its original-byte checks, dirty-page handling and
  permissions unchanged. The new exact-version helper compares live bytes with
  an immutable compiler-emitted byte array. It checks even initially clean pages;
  the old image must not accidentally pass a translation of new code.
- Executable-page checks, logical image bounds, instruction-length bounds and
  explicit CODE_CHANGED/ACCESS stops remain in force. Expected bytes are trusted
  compiled host constants, never values read from mutable guest memory. No new
  guest-callable API, arbitrary host pointer or runtime native-code generator is
  exposed.
- Guard ABI2 identifies preparations using exact code versions. Unguarded and
  unknown ABI values remain rejected. A missing old translation is not treated
  as successful execution.
- Preparation accepts a bounded execution-only view: at most 64 nonoverlapping
  windows, 4 KiB each, 64 KiB total, inside original executable sections. It seals
  window bytes and provenance identifiers in the manifest. Provenance identifies
  evidence; it is not authorization to change permissions or skip checks.
- The original executable and initial loaded image remain byte-identical.
  Candidate bytes affect decoding and code expectations only. The game must
  perform its own writes before the new translation can pass the guard.
- A short final prefix becomes a guarded explicit unsupported stop. Decoder-only
  padding can reveal a required length; padding is never loaded, accepted as
  guest bytes or translated into an executable instruction.
- This first implementation binds one code version per prepared address. It does
  not yet support arbitrarily many versions at the same address or new code
  delivery on an already installed iPhone. Signing/delivery and upload integration
  remain separate product requirements.

## Verification of changed-code support

`code-versions-v1/receipt.json` runs owned source-built Windows executables with
actual VirtualProtect imports and a function that rewrites its immediate from
7 to 9 before calling itself. The correctly prepared new version executes and
returns its real result. It also works after restoring read/execute protection.

Rejected cases preserve actual failure: wrong live bytes, unchanged old bytes on
a clean page, non-executable pages, a wrong translation, the legacy translation
after a write, and an incomplete instruction window. Eight cases total, under
ASan/UBSan. Four malformed/overlapping windows are rejected. The original initial
image is reconstructed from generated source and compared byte for byte for every
case. Existing legacy permission and stale-code tests still hold.

The first GTA code-version preparation has 1,195 instruction/stop nodes, including
20 version-bound nodes in its 64-byte window. It preserves the original binary
assets exactly. It ends with an explicit incomplete-window stop at `0x14382abf9`.
The first 32 bytes are actual capture; the next 32 are explicitly marked model
candidates. Every prepared instruction must match live bytes before it can run,
so an incorrect candidate cannot silently execute.

`gta-startup-code-version-v1/receipt.json` now executes that version after running
original startup from entry through its complete image rewrite. It reaches the old boundary at the same
14,500,559,494-instruction count, then executes **19 original rewritten
instructions** through their exact live-byte guards. Final count
**14,500,559,513 native / 0 interpreted**, still 25 API calls. The new boundary is
`0x14382abf9`, status **UNSUPPORTED**, explicitly the incomplete window prefix
`660f`, not a newly diagnosed unsupported x86 opcode.

The original initial image, checksum/comparison, rewrite and control flow remain
intact. No snapshot was restored or model result supplied to the guest. Previously
uncaptured candidate bytes must match the immutable guards before their prepared
instructions execute; the final prefix is also checked before the explicit stop.
This is genuine progress past the old CODE_CHANGED boundary, not gameplay.

`code-version-reference-v1/receipt.json` independently executes the exact bounded
prologue in Unicorn from its recorded entry registers. The 19-instruction count,
all 16 final general registers, flags, final PC and 64 captured PUSH bytes match actual
native output. Vector inputs were not captured: vector-dependent stack data is
excluded from the comparison rather than assumed to be zero or reported verified.
This is an isolated CPU check, not a complete independent game/Windows run.

The changed generated unit and runtime core compile for ARM64 iOS into a partial
archive. Compilation is not a signed app, deployment or iPhone execution. Native
replay with the new feature took 816.50 seconds in this diagnostic setup; the same
baseline and first-write observations match before executing the new prologue.
The time includes the full original preparation and is not game-frame timing.

## Remaining work and milestone boundaries

This does not yet make newly uploaded games automatically playable. Code
delivery/signing, title qualification and the existing Play gating still need
product integration; this experiment adds no new customer setup steps.

1. Extend the code window at `0x14382abf9`. Its complete next instruction is
   outside the current prepared window. Keep the explicit stop; a truncated
   `660f` prefix is insufficient to diagnose an instruction implementation bug.
   Obtain a larger bounded view and retain live byte/permission checks for every
   prepared instruction. Preserve single-version limits until multiple versions
   at one address are actually required.
2. Continue byte-checked discovery at the next actual requirement. Obtain
   actual memory/code state for any new version and handle only understood
   instructions, imports and module behavior. Preserve original checks and data.
3. Resolve code delivery/signing for an installed app and integrate only a title
   whose native adapter genuinely qualifies. Uploaded bytes alone do not prove
   a game can execute; keep Play gating truthful.
4. Complete initialization, graphics and interactive gameplay, then extended play,
   iPhone deployment and separate FPS/battery/thermal qualification.

| Milestone | Direct evidence in this work |
|---|---|
| Startup execution | Complete original rewrite/return and 19 rewritten instructions; further startup open |
| Complete game initialization | None |
| Graphics initialization | None |
| Actual GTA gameplay | None |
| Stable extended gameplay | None |
| iPhone deployment of this GTA build | None |
| FPS, battery and long-session heat | None |

Receipts live under `ROOT/Reports/local/jsnow-m6-20261105/`.
Earlier documentation is retained in `startup-reentry-documentation-before-v1`.
Original game/account/upload/save data remain intact. There is no new host,
payment, helper-app requirement or live Telegram operation in this work.

## Receipt comparison

| Run | Native instructions | Resume address | Actual boundary |
|---|---:|---|---|
| v16 | 1,417,548,711 | `0x1431ff6a5` | Budget in block 355 of rewrite |
| Optimized original version | 14,500,559,494 | `0x14382abbb` | Rewrite finished; stale translation rejected |
| Exact code version | 14,500,559,513 | `0x14382abf9` | 19 new instructions; incomplete window stopped explicitly |

All three have 25 observed API calls and zero interpreted instructions. Different
limits, diagnostic modes and compiler flags are recorded in their receipts;
these counts are not a frame-rate comparison. The earlier failed preparation
`gta-reentry-code-version-v1` is retained: a truncated decoder request terminated
the stream. v2 uses length probing and an explicit boundary stop; no game bytes
or unknown instruction behavior were invented to recover it.

## Reproduce the current qualified path

From ROOT, use fresh output folders. The native runner checks the sole build lane,
qualifies its baseline/guards before the long run, and retains bounded output.
The final command can take roughly a quarter hour in this diagnostic setup.

```sh
python3 Scripts/check_jsnow_code_versions.py \
  --decoder Reports/local/jsnow-m6-20261105/gta-startup-v16-scan-continuation/decode-pe \
  --output Reports/local/jsnow-m6-20261105/code-versions-NEXT

python3 Scripts/prepare_jsnow_reentry_code.py \
  --input Reports/local/gta-readiness/GTA5.exe \
  --native Reports/local/jsnow-m6-20261105/gta-startup-optimized-v1/receipt.json \
  --model Reports/local/jsnow-m6-20261105/startup-reentry-model-v1/receipt.json \
  --decoder Reports/local/jsnow-m6-20261105/gta-startup-v16-scan-continuation/decode-pe \
  --output Reports/local/jsnow-m6-20261105/gta-reentry-code-version-NEXT

python3 Scripts/check_jsnow_owned_startup_optimized.py \
  --observation Reports/local/jsnow-m6-20261105/gta-startup-v16-scan-continuation \
  --baseline Reports/local/jsnow-m6-20261105/gta-startup-v14-loop-watch/receipt.json \
  --first-write Reports/local/jsnow-m6-20261105/gta-startup-first-rewrite-v1/receipt.json \
  --fixtures Reports/local/jsnow-m6-20261105/startup-phase-fixtures-v1/receipt.json \
  --phase-evidence Reports/local/jsnow-m6-20261105/startup-phase-analysis-v1/analysis.json \
  --prepared-version Reports/local/jsnow-m6-20261105/gta-reentry-code-version-NEXT/receipt.json \
  --code-version-checks Reports/local/jsnow-m6-20261105/code-versions-NEXT/receipt.json \
  --output Reports/local/jsnow-m6-20261105/gta-startup-code-version-NEXT

.venv/bin/python Tests/PreparedCodeVersionReference.py \
  --native Reports/local/jsnow-m6-20261105/gta-startup-code-version-NEXT/receipt.json \
  --prepared Reports/local/jsnow-m6-20261105/gta-reentry-code-version-NEXT/prepared \
  --output Reports/local/jsnow-m6-20261105/code-version-reference-NEXT
```

Expected last statuses: actual native code version executes to its explicit
boundary; independent x86 matches the bounded prologue. These remain startup
results. A later larger code window needs its own evidence and fresh preparation.

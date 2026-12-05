# GTA startup: the reached memory-fill routine

10 November 2026. This is native startup preparation on the Mac. It has not
produced a GTA frame, a complete baked package or an iPhone GTA result.

## What GTA actually requested

The original `GetCPInfo(1252, 0x7000fea0)` succeeds in
`gta-cpinfo-startup-v1/receipt.json`. Its 18 defined output bytes are visible in
the final stack. Seven completed instructions later, GTA calls `0x1417fa3d0`
with RCX `0x72002018`, EDX 0 and R8 257. The destination is inside the preceding
552-byte allocation at `0x72002000`. Its old instruction byte is stale, and the
live-byte guard stops before the new routine executes.

The actual 32-byte capture begins:

```text
4c8bd94983f808726b0fb6d20fba2528c2770101730e57488bf98bc2498bc8f3
```

The first instructions copy the destination, compare the count with 8, branch
only for a smaller count, and take the fill byte. With the captured count 257,
that small-count branch is untaken. The next instruction, at `0x1417fa3dc`, is
`BT dword [0x142f7660c], 1`, a processor-feature test. Its bytes are inside the
actual capture, rather than an unobserved candidate. This straight-line path
justifies qualifying that missing instruction before another full replay; it
does not claim that the full game has already executed it.

`memory-fill-entry-analysis-v1.json` independently explains the seven completed
instructions using their 31 bytes inside the preceding actual capture. All 16
final registers and unchanged XMM vectors match; the 384-byte shared stack is
accounted for by the 18 metadata bytes, the new return token and the separately
proved eight-byte clock/cookie residual. Defined XOR flags match. The requested
range fits the actual recorded 552-byte allocation. Eight changed register,
metadata, return, flag, allocation, instruction, count and cookie controls reject.
This analysis executes no game code and claims no complete Windows-state oracle.

## Small compiler addition

`PrepareInstructions.py` now emits immediate memory BT for 16-, 32- and 64-bit
operands with ordinary 64-bit addressing. It reads through the existing checked
memory accessor, updates CF and preserves all other JSNOW CPU fields. It does
not request write access. High immediate bits are masked to the operand size;
they do not advance through memory. Memory mutation forms, register-index bit
strings, LOCK, REP, segment overrides and 32-bit addressing remain explicit
unsupported forms.

The behavior follows Intel's
[instruction reference, BT](https://cdrdv2-public.intel.com/812383/253666-sdm-vol-2a.pdf)
and is checked against this Mac's Intel processor. Only CF and the specified
unchanged ZF are compared to Intel; undefined flags are not treated as an oracle.
Preserving those other flags is JSNOW's explicit implementation choice.

`memory-bt-v4/receipt.json` records:

- 240 actual Intel vectors, including high immediates, unchanged operands and ZF.
- At each ASan/UBSan O1 and O3, 720 hardware-matched base/index/negative-offset
  cases, 240 read-only RIP-relative reads and five invalid full-width reads.
- 120 supported encodings and 214 rejected prefix/mutation/index variants.
- Four source-built Windows PE cases through the actual runtime: both carry
  values succeed; NULL and short reads stop with ACCESS at the dispatch boundary.
  The existing PE harness also checks slicing, session isolation and bad inputs.
- Five existing permission/stale-code/session guard cases and compilation of the
  same emitted bodies for ARM64 iOS. Compilation is not deployment or gameplay.

`memory-bt-v1` and `v2` retain an incorrect test-harness final-status expectation:
the harness caught read failures itself, then exited normally. The compiler was
not changed to fit that assertion. `v3` fixes the status expectation and retains
an unused-variable warning in the new invalid-input fixture. `v4` qualifies the
corrected fixture without suppressing warnings.

## Guarded preparation and replay

`gta-memory-fill-model-v1` produces a bounded 1,024-byte candidate using the
previously qualified independent range-arithmetic model. The first 32 bytes
match the actual capture; the remaining 992 bytes are guarded candidates, not a
live capture. Original executable and asset bytes remain unchanged.

The first preparation, `gta-memory-fill-code-v1`, explicitly stops on the missing
BT. After qualification, `gta-memory-fill-code-v2` contains 3,994 partial nodes.
Its new window retains an unsupported MOVNTI at `0x1417fa4a0`; a static edge is
not proof of execution. No unsupported instruction is silently skipped.

The versioned preparer validates the exact old compiler source and the new
qualification. All prior instruction semantics outside this window must remain
unchanged. Only 2,825 byte-identical functions inherit the existing CPU-state
projection proof; newly discovered functions keep full state copies. That old
projection qualification is reused, not rerun or expanded by assertion.

`gta-memory-fill-startup-v1/receipt.json` completes in 1,332.207 seconds, with
14,500,577,821 native-budget units and 121 API dispatches. The original helper
returns; the next actual stop is `0x1418107ba` in its caller. RSP is back to
`0x7000fe80`, R11 retains `0x72002018` and the actual next 32 bytes are captured.
The unsupported static MOVNTI edge was not the stopping point. No new backend
API was invoked. This does not independently sample every destination byte of
the fill; it establishes a guarded continuation beyond the original helper.

`memory-fill-transition-v1.json` compares all 118 earlier backend records and
34 representative states and rejects five altered-evidence controls. The
87-unit advance is not an FPS or isolated performance measurement. The run uses
the unchanged 18-billion instruction ceiling, 1,485-second native wall and
1,500-second process deadline. It restores no checkpoint, skips no instruction
and retains execute/live-byte guards. The next work extends the reached caller
and its direct callee using the same bounded, byte-guarded preparation.

Evidence root: `Reports/local/jsnow-gta-intake-20261109/`.

The PDF's first-scene gate remains closed: do not upload the prepared package
until the actual first scene passes on the Mac. Game initialization, graphics,
interactive gameplay, private package publication, iPhone delivery and the
120 FPS / graphics / power / five-hour heat targets remain separate milestones.

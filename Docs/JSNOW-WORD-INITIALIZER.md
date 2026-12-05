# Reached GTA word initializer — 16 November 2026

This follows the invention PDF pages 6/9: native baked JSNOW, first original
interactive Mac scene, then private Telegram delivery and iPhone qualification.
It is startup compatibility work, without a GTA frame or performance result.
Evidence below is under `Reports/local/jsnow-gta-intake-20261109/`.

## Investigation

`word-initializer-investigation-v1.json` binds the complete stopped settings-tail
receipt, original executable, mapped image, frozen runtime and paired current
code/data reads. The stop is `JN_PREPARED_CODE_CHANGED` (10) at `0x141636304`.
Its old one-byte placeholder expected `e5`; the current first byte is `83`.
The guard rejected that difference before the unsupported-operation stop.

The complete current routine is 15 bytes and five instructions. It zeroes a
DWORD at RCX, ORs its high word with sign-extended -4, sets EAX to -1, writes
AX into the low word, and returns. The expected four output bytes are
`ff ff fc ff`; EAX's write clears RAX's upper 32 bits. The final OR determines
the defined arithmetic flags; AF is undefined and is excluded from Intel flag
equality. This agrees with Intel's primary
[OR specification](https://cdrdv2-public.intel.com/825757/253667-sdm-vol-2b.pdf).

The actual RSP is `0x7000ff08`, whose captured return address is `0x14195939c`.
The already guarded direct call at `0x141959397` targets this routine. Other
words elsewhere in the saved stack are not substituted for the actual return
slot or treated as a verified complete stack unwind. RCX is `0x1423a1184`;
four matched current bytes there already equal `ff ff fc ff`. That is input
state, not proof that this invocation already ran. Its full allocation extent
and original symbolic purpose are not established.

The mapped original image is independently reconstructed from the unchanged
original executable and compares byte for byte to the prepared image. Neither
the original file nor that image is patched. All recorded runtime source hashes
match. Import-cell and TLS-index loader writes do not overlap the routine.
This establishes a bounded current code version from the stopped session and
its reached caller. It does not identify the exact guest instruction or time
that produced the changed bytes, or prove whole-program Windows equivalence.

## Small implementation

`gta-word-initializer-code-v1/receipt.json` admits only those 15 paired current
bytes as a provenance-bound execution window. Every instruction has immutable
expected bytes and still checks live memory and execute permission. Running
against the original stale bytes is rejected. No original byte is overwritten
to match the new preparation, and there is no dynamic code generation on iOS.

Existing DWORD/WORD instruction emitters suffice; no CPU semantics, Windows
API, runtime, execution root or safety limit changes. Only old group 56 changes;
four operations enter new group 283. Earlier group membership and helper bodies
remain unchanged: 124,667 operations, 284 groups, 449 windows and 1,512,634
captured code bytes. These counts are not a game-completion percentage.

## Independent qualification

`word-initializer-qualified-v1/receipt.json` records sanitized O1 and O3 checks,
each with 8,193 complete Intel return comparisons and 21 rejection cases.
Varied arithmetic flags, input words, unaligned object positions and registers
cover all GPRs/XMMs, defined flags, MXCSR, the whole owned object including gaps
and the stack. One case uses the captured register/vector/word observations,
relocating the object's and stack's addresses into owned fixture memory.
The actual stopped MXCSR was not captured; fixtures use explicit masked modes.

Rejections cover stale original bytes, later changed instructions, missing
execute/read/write access, short/null/overflow object ranges, invalid stack
reads/returns and instruction budgets 0 through 4. All 124,682 routing probes
pass per optimization, and the affected groups compile for ARM64 iOS.
The guard/reader fixture uses owned scaffolding; this is not additional
real-core lifecycle qualification, phone execution or original GTA gameplay.
The Python driver emitted a whitespace-related SyntaxWarning (`+1and`); it
parsed and ran, and the sealed source is retained unchanged. Clang checks
retain `-Wall -Wextra -Werror` and ASan/UBSan.

## Original-entry comparison

`gta-word-initializer-startup-v1/receipt.json` completed its fresh original-entry
run in 900.623073 seconds after a 277.857260-second host build. It executed
14,504,082,960 native-budget units with 31,687 API dispatches and 31,684 handled
trace records: 159,416 units and 417 dispatches beyond the preceding stop. All
31,267 earlier handled records compare. No interpreter, trace truncation,
checkpoint restoration or observation-wall stop occurred. Limits remain
18 billion total units, four million post-anchor units, 1,485 native seconds
and 1,500 process seconds.

The new actual boundary is a changed-code guard at `0x14180e830`, an internal
formatter-like routine reached with an empty format string and a string-backed
FILE-like object. Symbolic routine names are inferred. Paired read-only stopped
observations capture its code, inputs and cookie without resuming the guest.
See [the empty-format investigation](JSNOW-EMPTY-FORMAT.md).

`word-initializer-api-tail-qualified-v1.json` audits the actual 417 new handled
records: 62 enter/leave lock pairs, 116 encode/decode pointer pairs, 58 heap-size
queries, two lock initializations and one performance-counter query. Import
slots and retained contracts compare; five corrupted controls reject. This is
not an independent complete Windows oracle. Three core-handled dispatches are
outside this backend trace, so no complete argument/result audit is claimed
for every dispatch.

`word-initializer-checkpoint-comparison-v1.json` retains 37 equal common scalar
observations and four available equal vector views. Three raw stack views
have differences, which remain visible; no broad stack equivalence is claimed.
The routine was passed in original startup, but no title initialization or
game frame was produced.

Investigate the actual next boundary before extending coverage. Preserve correct dependencies, errors, game bytes, memory permissions
and stale-code rejection; do not supply successful game/API answers.
Complete initialization, graphics, an original interactive scene, stable
gameplay, a complete playable private package, Telegram/iPhone delivery and the
requested quality/FPS/workload/battery/five-hour thermal outcome remain open.

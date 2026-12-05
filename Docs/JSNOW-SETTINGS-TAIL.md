# Original GTA settings tail — 16 November 2026

The work continues the PDF pages 6/9 path: native baked JSNOW, first original
interactive Mac scene, then private playable delivery and iPhone qualification.
This is startup compatibility work. It has not produced a GTA frame.

Evidence below is under `Reports/local/jsnow-gta-intake-20261109/`.
`gta-numeric-fields-startup-v1/receipt.json` completed a fresh original-entry run
after a 288.627641-second link and 920.827668-second run. It reaches
14,503,897,137 native-budget units, 30,880 API dispatches and 30,877 handled
records: 379 additional units and no new dispatches. All 30,877 earlier handled
records compare. The unchanged limits were not reached. Common checkpoint
registers/flags and the four available vector views compare; raw stack
differences remain recorded. Two matched read-only pages charge 16,384 bytes;
the closure records unchanged public guest state and no resumption.

The qualified packed conversion/shift routine is now behind the actual stop.
The new stop, `JN_PREPARED_UNSUPPORTED` at `0x140505fff`, is an artificial
preparation boundary: the stored window ends after a single REX byte `44`.
The paired current capture contains the complete seven-byte original instruction
`44 89 b9 6c 02 00 00`. It stores R15D in the current RCX object's field at +0x26c.
This is a missing captured extent, rather than a new instruction semantics task.

The 652-byte remaining tail contains 95 instructions and ends at RET. It uses
existing register/immediate stores, vector moves/shuffles and three stack
restores. Its one 16-byte literal and a contained four-byte load are captured.
The actual full object allocation is not captured. The fixture permits an owned
1,136-byte object extent and compares a whole 4 KiB buffer including untouched
gaps; this bound is not an observed original allocation size. The greatest
written byte end in the tail is +1,124. The investigation's historical field
`objectExtentMinimum: 1136` is a conservative fixture bound, not the exact minimum
or proof of the game's allocation size; the scope clarification receipt records
that distinction without changing sealed evidence.

`gta-settings-tail-code-v1` extends the existing eight-byte window at RVA 0x505ff8
to 659 matching captured bytes. Every previous byte remains identical; there is
no overlap with another admitted window and no new execution root or emitter.
Only the old split-instruction stop changes semantically. There are 94 added
operations, one appended group and only one changed prior group (38):
124,663 operations, 283 groups, 448 windows and 1,512,619 captured code bytes.
The game, runtime, byte guards and execution limits remain unchanged.

`settings-tail-qualified-v3/receipt.json` records O1/O3 ASan/UBSan results:
2,305 complete Intel comparisons, seven checked rejection cases and all 124,678
dispatch probes per optimization. General/vector registers, all integer flags,
MXCSR, the whole owned object/gaps and stack compare. The first stack restore
is instruction 68; a denied stack read stops there before later restores or RET.
Affected groups compile for ARM64 iOS; this is not phone execution. The fixture
uses owned guard scaffolding; it does not add real-core lifecycle qualification.

Two failed fixture attempts remain sealed. v1 made only the first code page
executable in the owned Intel image, although the first instruction crosses
into the next page; the corrected fixture gives both code pages execute access.
v2 expected the denied stack read at a later restore; its trace proves the first
restore is instruction 68. Both fixes change the fixture, not JSNOW runtime
semantics or the original game.

`gta-settings-tail-startup-v1/receipt.json` now records a completed fresh run
from the original entry. The link took 256.806597 seconds and the run took
757.938094 seconds. It reaches 14,503,923,544 native-budget units, 31,270 API
dispatches and 31,267 handled trace records: 26,407 more units and 390 more
dispatches than the numeric-field run. All 30,877 prior handled records compare.
The existing 18-billion-unit, four-million post-anchor, 1,485-second native and
1,500-second process limits remain unchanged; none caused this stop. There are
no interpreted instructions, trace truncation or normal game exit.

`settings-tail-api-tail-qualified-v1.json` audits all 390 new handled calls:
66 each Enter/LeaveCriticalSection, 102 each Decode/EncodePointer, 51 HeapSize,
one QueryPerformanceCounter and two timeGetTime. Their import targets and
retained argument/result contracts pass; five altered-control cases reject.
This verifies the recorded contracts, not an independently known complete GTA
call sequence. `settings-tail-checkpoint-comparison-v1.json` records 37 common
checkpoints with matching IP/counts/general registers/flags. Vector views exist
at four common checkpoints and compare there. Three raw stack views differ;
the evidence retains those differences rather than treating them as equal.
Two matched read-only pages charge 16,384 bytes; the final closure records
unchanged public guest state and no resumption after diagnostic reads.

## Next actual boundary

**Later work:** the bounded current version and actual caller are now bound and
the routine independently qualified. The new original-entry comparison is
`gta-word-initializer-startup-v1`; see [the current report](JSNOW-WORD-INITIALIZER.md).
The detailed stopped settings-tail evidence below remains unchanged.

The new explicit stop is `JN_PREPARED_CODE_CHANGED` (10), with resume/target
`0x141636304`. It is not the earlier instruction-window seam or an executed
unsupported instruction. Generated group 56 checks its byte guard before the
unsupported stop, and the current first byte `83` differs from the prepared
placeholder's `e5`. The guard correctly rejects those changed bytes.
The current paired capture contains this complete 15-byte, five-instruction
routine:

```text
83 21 00          and dword ptr [rcx], 0
66 83 49 02 fc    or  word ptr [rcx+2], -4
83 c8 ff          or  eax, -1
66 89 01          mov word ptr [rcx], ax
c3                ret
```

The decoded operation is OR for the second instruction (group selector 1),
not AND. In an admitted readable/writable four-byte object these operations
produce `ff ff fc ff`, return EAX = 0xffffffff with its upper half cleared,
and leave the defined flags from the EAX OR. This describes expected instruction
semantics, not an executed qualification of the newly prepared routine.
Current RCX is `0x1423a1184`; the matched read-only page already contains
`ff ff fc ff` at that address. That observation alone does not prove this
particular invocation executed. The preparation's placeholder still requires
a captured code window; it is not a qualified translation of these current
bytes. This stopped capture does not establish when or why the guest bytes
changed. Preserve the distinction between original-file bytes and current guest
bytes, and retain exact live-byte and permission checks.

The next investigation must verify the provenance and admissibility of this
current code, rather than disabling or ignoring the stale-byte stop. If that
is established, the smallest implementation would admit only the matched
current 15 bytes with their provenance, establish that existing emitters handle
these DWORD/WORD operations, and compare the complete routine against Intel
execution before another original-entry run. Include varied input words,
registers/flags, object bounds, stack return, stale bytes, denied permissions
and exhausted-budget rejection. No new Windows service is evidenced by this
routine. Its caller and later dependencies still need investigation; a RET is
not proof of completed game initialization.

## Why startup keeps repeating

Startup is the game's preparation before a visible interactive scene. These
runs repeat the already covered prefix from the original entry, then stop at
the next unsupported requirement. Fresh runs validate that a fix connects to
the actual path without skipping the prefix. Their growing instruction counts
are not completion percentages, graphics results or gameplay. The latest run
shows a correctly compared earlier prefix and a new reached boundary; it does
not establish that all remaining startup work is small or understood.

Remaining milestones: complete initialization; original graphics and first
interactive scene; stable gameplay; complete private playable package and
Telegram delivery; GTA inside HALLOW on iPhone; requested graphics, 120 FPS,
<=10% device work, battery and five-hour thermal qualification. None of these
is established by the startup or owned Intel comparisons.

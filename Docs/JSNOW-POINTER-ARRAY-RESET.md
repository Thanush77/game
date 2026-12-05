# Original GTA pointer-array reset continuation

19 November 2026. This is a dependency of the PDF pages 6/9 original first-scene
bake, not GTA gameplay. The original executable and game assets remain unchanged.

## What the saved state shows

GTA reached `0x140746c34` inside a static-initialization constructor path. The
retained caller installs a vtable, allocates `0x3e800` bytes and constructs 640
records before making this call unconditionally. The captured nonnull allocation,
loop-end register and object fields match the completed success loop. This
supports initialization containing a local reset; it does not identify the exact
game subsystem or prove all earlier startup instructions match Windows.

In simple terms: GTA has filled a box with 640 records. It now clears a separate
list before continuing to build the game. We need to preserve exactly how it does
that, rather than pretending the next step already finished.

The paired current routine is 108 bytes / 28 instructions. Its table pointer,
count and flag are all zero. If unchanged when loaded, the routine skips its
loop, calls the original null-argument helper and resets those globals. Both
original entry thunks and the full 54-byte helper were captured. The helper's
nonnull indirect call remains a separate behavior boundary; no allocator result
has been invented. The actual caller returns to `0x14073b24a`.

The available forensic source is `gta-object16-startup-v1`, whose API recorder
filled up. Its full integration result remains INCOMPLETE. The scoped
`pointer-array-reset-investigation-v1.json` binds the paired bytes, original
function metadata, caller/stack evidence, frozen emitters and seven rejected
altered-data controls. It decodes saved bytes only and executes no new game code.
Its single-copy caller-object data and unpaired current initializer-table slot
are explicitly distinguished from paired code/global observations.

## Completion checklist for this boundary

- [x] Bind the actual saved function, callers, globals, helper and constructor
  state without repairing the truncated trace or assigning a subsystem name.
- [x] Confirm existing emitters cover the 28 instructions, including exact
  `CMP DI,DX`; no new instruction semantics or API response is proposed.
- [x] Complete the same original-entry replay with the qualified larger recorder
  and compare all 32,506 earlier handled records.
- [x] Audit the complete new API tail, including arguments, actual allocation/
  lock/pointer state, LastError and guarded import targets. Keep the v1 missing
  tail unknown.
- [x] Prepare the captured routine only after those gates pass; compare fresh
  paired code/global/helper observations and preserve existing roots, emitters,
  supported functions, byte guards, memory permissions and execution limits.
- [x] Independently compare original Intel instructions and prepared code,
  including intermediate word-comparison flags, the actual null-helper path,
  rejected byte/permission/memory/stack/budget cases, routing and ARM64 compilation.
- [x] Run a fresh original-entry continuation and establish its next actual
  requirement. Changing addresses or counters alone is not a Windows oracle.

## Completed preparation and original-entry comparison

`prepare_jsnow_pointer_array_reset.py` completed after the v2 capture
and separate full API-tail audit. Its successful fresh output is
`gta-pointer-array-reset-code-v2`, not the older, unrelated `gta-array-reset-code-v1`.
The first pointer-array preparation failed with ENOSPC and remains INCOMPLETE;
its failed generated monolithic C file was retired under a SHA-bound notice.
The exact same producer completed after space recovery: 125,019 operations,
460 code windows and 1,513,640 captured bytes. Only old group 42 changes;
27 new operations occupy new group 291.
A draft filename collision was caught and the older producer restored byte-for-byte
from its retained `preparer-source.py`; SHA-256 remains
`164c6b12421fd35301f845ed7a532d087148f21cf02de7045581804e2fdda59a`.

The native qualifier passes at sanitized O1/O3: 8,193 original null-path Intel
returns, 65,536 isolated word-CMP Intel cases, 17 explicit nonnull handoffs and
122 rejected controls per build. Routing checks cover 125,034 cases / 292 groups;
changed groups compile for ARM64. These use owned stack/guard scaffolding and
do not freshly qualify the whole core or the unknown nonnull allocator/TLS path.
`gta-pointer-array-reset-startup-v1` completes after 842.140179 seconds of native
observation, with 14,504,281,489 native-budget units and 32,922 API dispatches.
All 32,919 earlier handled API records compare under their retained contracts;
there are no new API records, interpreter instructions, trace truncation or
wall-limit stop. The continuation adds 26 units and returns through the original
caller before reaching CODE_CHANGED at `0x140777bd4`.

The new routine is paired at 176 bytes / 38 instructions. It clears owner fields
and calls existing fill code for 16,000 static bytes and 256,000 bytes addressed
by owner + `0xb8`, alongside other original helpers. Its exact subsystem and
unknown helper behavior remain under investigation. Ten bounded read-only
requests close with the guest result and snapshot unchanged; no guest resumes
after that stop. No phone installation or original GTA game frame exists.

## Remaining product gates

This routine does not complete game initialization, graphics initialization,
interactive GTA, extended play, signed iPhone delivery or private playable-package
publication. The runtime still needs the original archive-backed resource path,
actual graphics/material bindings and a legitimate code-delivery path before a
phone game run. Keep simulation, rendered and presented frame rates distinct;
120 FPS, at most 10% whole-app phone workload and five-hour thermal stability
remain unmeasured. The requested two-hour gameplay deadline was missed.

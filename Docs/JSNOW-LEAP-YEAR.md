# Original GTA: reached calendar leaf

**19 November, 10:25 UTC — calendar integration completed; next object initializer reached.**

The completed `gta-leap-year-startup-v2` compares all 31,921 earlier handled
records and advances by 18,971 native-budget units and 585 API dispatches.
Final count: 14,504,110,152 units, 32,509 dispatches and 32,506 handled records.
No interpreter, trace truncation or wall-limit stop occurs. The native run takes
1,131.807925 seconds under concurrent host load; this is not gameplay FPS.
The next actual stop is CODE_CHANGED at `0x140813d5c`.

The initial generic API audit correctly remains INCOMPLETE because its closed
model omitted HeapReAlloc. The separate `leap-year-api-tail-qualified-v2.json`
checks all 585 new records, rejects sixteen altered controls and admits unused
register/tick variation. Its one resize grows a known live block from 8 KiB to
12 KiB; arguments, lifetime, alignment, subsequent sizes and LastError compare.
No resize payload was captured: this audit does not qualify copied contents,
failure behavior or zero-extension in the actual game call.

`object16-investigation-v1.json` binds 26 paired captured bytes, seven decoded
instructions, the actual zero-filled 16-byte object, stack return and retained
guarded caller. The code writes a pointer, zero and eight into that object and
returns it. No new instruction semantics or API shim is needed. Preparation and
qualification are underway; the new initializer is not yet verified in startup.
No GTA frame, complete initialization, playable delivery, phone GTA or requested
performance/thermal result exists. See [the current report](JSNOW-LEAP-YEAR.md).


**19 November, 10:02 UTC — retry linked; original-entry execution active.**

`gta-leap-year-startup-v2` completes its host link in 400.668323 seconds and
starts original-entry guest execution. The prior attempt timed out at 900 seconds
before guest execution. Host conditions and build reuse changed, so this is not a
controlled speed comparison or an FPS result. Three units were built and 289
verified units reused. The link sample shows LLVM code generation, with a sampled
peak physical footprint of about 203 MB. The calendar integration result and
comparison of all 31,921 previous handled records remain pending. Original scene,
playable package, phone GTA and the requested performance/thermal outcomes are
still unverified. The current report continues below.


**19 November, 09:53 UTC — corrected cache qualified; fresh calendar attempt launched.**

`immediate-parent-cache-qualified-v5` checks all 291 retained object owners and
requires only Entry/group40/new group289 to rebuild; 289 current units reuse
matching objects. It catches a real source-revert error in the older distant-
baseline policy and rejects 21 altered ancestry/options/header/ownership/input
controls. Historical O3 ThinLTO/non-LTO modes and assembly assets are checked;
historical compiler/SDK binary identities remain unknown. Large operation metadata
is deferred until result comparison; this has no measured speed result yet.

`gta-leap-year-startup-v2` is the fresh attempt under the same execution and build
limits, comparing all 31,921 prior handled records. Its result is pending; v1's
900-second link timeout remains recorded as INCOMPLETE with no guest execution.
No game frame, complete initialization, playable package or phone performance/
thermal result is verified. Transparent compression now preserves the hashes of
38 generated text files while reclaiming 3,615,096,832 physical bytes in total.
The scene gates are listed below.


**19 November, 09:39 UTC — calendar replay build timed out; no guest result.**

`gta-leap-year-startup-v1` hit the unchanged 900-second host-link deadline.
It remains INCOMPLETE with its sources, objects, logs and failure receipt retained;
no original-entry guest execution occurred in this attempt. The previous completed
lookup run remains the actual startup boundary. A versioned immediate-parent cache
fix is being qualified before retry: it corrects distant-baseline object selection
and defers the large comparison manifest until after execution. Review found an assembly-unit omission; cache checks then rejected a historical
compile-option mismatch and older receipt-schema differences. Those failed checks
are retained, not reported as passes. Phone/gameplay/FPS/heat
milestones remain unverified. No iPhone connection is needed for this build work.


19 November 2026. Native JSNOW preparation under the Invention Plan, pages 6/9.
The original first scene, playable package and all phone targets remain unverified.

## Completed lookup continuation

`Reports/local/jsnow-gta-intake-20261109/gta-hash-lookup-startup-v1/receipt.json`
completed with 14,504,091,181 native-budget units, no interpreted instructions,
31,924 API dispatches and 31,921 handled records. All 31,873 earlier handled
records compare. It advances by 2,000 budget units and 48 dispatches, passing the
new division and table-lookup continuation with the retained actual backend.

The 48 new handled records comprise 10 enters/11 leaves, 10 DecodePointer,
10 EncodePointer, 5 HeapSize and 2 timeGetTime calls. The separate
`hash-lookup-api-tail-qualified-v1.json` checks their retained known contracts
and import bindings and rejects five altered controls. The lookup's whole heap
algorithm is not independently oracled against Windows. No trace truncation,
interpreter or wall-limit stop occurs. Linking takes 233.462567 seconds; native
execution takes 874.669910 seconds under that run's actual host conditions.
These are startup timings, not gameplay FPS or controlled performance comparisons.

The next actual stop is CODE_CHANGED (10) at `0x14062ed04`, not a missing import.
The old prepared operation is an explicit current-code-required stop. Its paired
current capture contains 93 bytes/32 instructions; no original file is patched.

## What this function does

In simple language: GTA has reached a little function that checks whether a year
is a leap year. It supplied 2000, whose result in AL should be 1. That is calendar
initialization, not graphics or a playable game world.

The exact captured code checks divisibility by 4, 100 and 400 using signed DWORD
arithmetic and multiply/shift division. For the captured code, its low-byte
predicate is:

```c
year % 4 == 0 && (year % 100 != 0 || year % 400 == 0)
```

The divisibility interpretation is inferred from the complete code, then checked
against both Intel and that arithmetic expression. Negative signed-DWORD inputs,
including INT32_MIN, are covered by boundary samples and independent reasoning;
this does not expand the supported date ranges of the separate Windows API layer.
Only AL is a boolean result. Full RAX can retain other multiplication bits, and
must not be normalized to 0/1. The actual stack return token is `0x1405fcb78`.
The retained guarded caller targets this leaf; its caller bytes were not copied
anew by the latest post-stop reader.

## Smallest implementation and qualification

`gta-leap-year-code-v1` adds only the 93 paired captured bytes with existing
instruction emitters. There are no new API shims or instruction semantics.
The previous unsupported/current-code stop is replaced by original translated
instructions; 31 subsequent operations are discovered. Earlier roots, image,
assets, real backend, previous native block functions, permissions and stale-code
guards remain. The result contains 124,986 operations, 458 windows and 1,513,506
captured bytes. Prior group 40 and appended group 289 provide the new coverage.

`leap-year-qualified-v1` passes at sanitized O1/O3:

- 69,651 complete original-leaf Intel comparisons per optimization, including
  all 16-bit values, century boundaries, signed extrema and 4,096 generated DWORDs.
  Full general/vector registers, all six defined arithmetic flags, fixture MXCSR
  and unchanged stack bytes are compared. The actual game MXCSR was not captured.
- 69,651 independent divisibility-predicate comparisons per optimization, checking
  AL without overwriting the rest of RAX.
- Six rejected code-permission/stale-code/budget/stack/control/entry cases per
  optimization, using owned scaffolding rather than a new whole-core proof.
- 125,001 dispatch probes over 290 groups per optimization; exact counts remain in
  the raw qualification receipt.
- Compilation of both affected groups for ARM64 iOS, which is not deployment.

The read-only review identified two test-harness issues before qualification:
AF is defined because every return follows a CMP, so the comparison now includes
it; and a bounded caller loop now follows the generated cross-group return2
handoff. Original generated sections are not rewritten to hide these handoffs.
Neither issue changes production runtime semantics. The fixture's return/input
scaffolding stays out of the game run; the original leaf itself is executed there.

`gta-leap-year-startup-v1` timed out while linking and has no guest result.
The completed v2 uses the qualified versioned cache driver, compares all 31,921
earlier handled records and reaches the object initializer at `0x140813d5c`.
It adds 18,971 budget units and 585 API dispatches under unchanged limits and
real backend. No instructions are skipped or checkpoints restored. This passes
the reached calendar startup boundary, without a GTA frame or game initialization.

## Evidence preservation and delivery gates

The earlier hash-lookup metadata-label correction is versioned in
`Scripts/prepare_jsnow_hash_lookup_v2.py`. Its original producer is retained
byte-identically for existing receipt verification. The earlier source-hash
preflight refusal is recorded in the sealed metadata erratum; no source checking
is disabled. Historical preparation receipts remain unchanged.

Low disk space was addressed with transparent APFS compression of 20 generated
text files. Every file's logical contents were SHA-256 checked before and after,
and physical-block changes are recorded in `generated-text-compaction-20261119.jsonl`.
Available space increased from 94,543,872 to 1,656,528,896 bytes during that operation.
Original game/account data and raw execution observations were not removed.

The requested two-hour gameplay deadline was missed. No GTA scene, complete
initialization, playable Telegram upload, phone GTA, 120 FPS, ≤10% usage or five-hour
thermal result is established. The next required game evidence remains an original
controllable scene through the prepared code, followed by private delivery,
physical HALLOW play and separate sustained-performance/thermal qualification.

## Concrete scene gates after startup

The read-only integration audit keeps these requirements separate from the
calendar leaf. They are substantial implementation work, not passed milestones:

1. Connect the original archives to the executing game's file reads. The current
   `OwnedStartupConsumer.c` installs only the Win32 route. Its frozen
   `PreparedWin32.c` initializes an empty file catalog and null provider. Generic
   catalog/provider APIs exist, but this startup host does not load GTA archives.
2. Complete initialization and observe the real graphics calls. The separate
   `jsnow/Graphics/PreparedD3D11.mm` draw path currently accepts only 3/6 nonindexed
   vertices, strides 16/20 and no vertex resources. The independently qualified
   original indexed-input adapter is not connected to a game renderer. Reached
   original draw requirements must guide implementation; fixtures do not suffice.
3. Supply the actual scene's live state and bindings. The existing material
   recipes preserve forty live constant fields and 2,168 unresolved resource
   occurrences. Camera, world state, textures, samplers and selected passes cannot
   be replaced with guessed values. See [the material evidence](JSNOW-GTA-MATERIAL-INPUTS.md).
4. Connect precompiled shader libraries and original package delivery. The fixture
   shader path compiles on a cache miss; phone release must consume baked inputs.
   The production prepared-title registry currently admits LibreQuake only.
5. Verify the original interactive Mac scene, then private Telegram delivery,
   signed HALLOW/iPhone gameplay, stable sessions, and finally separate visual,
   FPS, workload, battery and five-hour thermal qualification.

This audit did not execute graphics, alter runtime sources, contact Telegram or
operate the phone. A successful startup leaf alone cannot close these scene gates.

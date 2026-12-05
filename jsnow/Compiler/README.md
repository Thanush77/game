# jsnow build-time CPU block compiler

29 October: [connected native regions](REGIONS.md) now extend this compiler with
guarded multi-block execution and checked read views. Local improvements and
their limits are recorded separately; the installed app is unchanged. The
historical single-block compiler description below retains its original scope.

This is an experimental CPU component, not a finished GTA port or a measured
performance improvement. It transfers a useful part of Winlator/Box64's design:
compile instruction blocks to native code and keep intermediate values local.
Here compilation happens before app signing, rather than in a runtime JIT.

`DecodeBlocks.c` independently re-decodes saved instruction bytes using the
pinned Blink decoder; it does not trust saved operand metadata or execute code.
`CompileBlocks.py` emits C functions for a bounded 32/64-bit integer subset,
including arithmetic/carry, shifts, moves, address calculations, relative
branches and partial exits. Clang produces ordinary ARM64 iOS objects. This
does not implement every x86 instruction or recover every game function.

The native functions retain the existing checked state ABI, borrowed memory
views and exact completed-prefix publication. Their lookup requires matching
current source bytes. Hook, instruction-budget, mapping and deadline checks
remain in the adapter. A longer matched native block takes precedence over a
shorter added prefix. Unsupported code still uses the existing CPU engine.
The extension is gated by `PC_JSNOW_SIGNED_BLOCKS`, not enabled in the installed
HALLOW app. Captured stack/register samples are excluded from generated C.

`Scripts/build_jsnow_signed_blocks.py --profile <saved cpu-profile.json>
--output <fresh Reports/local directory>` builds the decoder, generated native
objects, default/extended adapters and CPU archive. It runs compiler tools only:
no guest program, semantic test, benchmark, app installation or phone launch.
The result records source identities and explicitly leaves runtime/FPS claims
unqualified. Selection now re-decodes every recorded block, including entries
the old profiler marked ineligible for its smaller replay subset. Unsupported
instructions still fail compilation. `--legacy-replayable-only` on
`CompileBlocks.py` retains the old selection for comparisons. Rejection reasons
are retained in the manifest instead of silently discarding these candidates.

The generated registry also carries register-access and write masks derived
from emitted C. The optional adapter transfers those GPRs instead of all 16
in each direction, preserving unchanged values on partial exits and flags for
move-only blocks. Original registry entries retain conservative full transfer.
This reduces the planned state-transfer work; it is not a measured speedup.
Rebuild the registry and adapter together: older generated registries do not
export the effects table. Existing compiled app bundles are unaffected.

Winlator's launcher enables dynamic recompilation, and the pinned Box64 ARM64
emitter uses block analysis, deferred flags and native register operations.
This component does not embed Android, port Box64's runtime compiler to iOS,
request executable memory or download executable native code from Telegram.
Supporting arbitrary uploaded programs at native speed is not provided by this
bounded registry. Existing Windows, graphics, file and input integration remains
necessary, and the recorded GTA startup access violation remains unresolved.

No semantic validation or performance measurement has been run for this new
compiler at the user's request. Small native fragments can cost more in state
transfer than they save in dispatch. Whole-game performance, safe promotion and
any 60 FPS claim therefore require evidence beyond a successful compilation.
The signed pre-existing app and all game/account data are preserved.

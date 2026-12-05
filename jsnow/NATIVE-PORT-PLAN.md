# jsnow native compilation direction

User steering, 21 October 2026: stop small performance experiments and evaluate
a substantial engine built into HALLOW, with no helper app or user JIT setup.
Target: sustained real gameplay above 90 FPS. This document is a proposed
development direction, not an implemented port or performance qualification.

## The proposed change

Compile supported game and runtime code to ARM64 **before HALLOW is signed and
distributed**. Embed those native modules, a Windows compatibility layer, the
Metal renderer and input/audio services in HALLOW. Uploaded originals and saves
remain in Telegram; HALLOW still needs a bounded local asset working set.

The user's flow stays install/open HALLOW → connect Telegram once → upload →
Play. Development-time compilation can use our build machines; users do not
need a build machine, USB preparation or a separate runtime app.

This is a static binary recompilation proposal, not a source port of GTA or
an Android VM. It must preserve original program behavior, including errors,
ownership checks and exceptions. The existing null-address startup failure
needs a causal runtime fix; native compilation cannot be assumed to remove it.

## Compiler and runtime boundary

1. **Pin supported inputs.** Index each PE's exact file hash, AMD64 architecture,
   executable sections, relocations, imports, exports and known entry points.
   A different uploaded version must not reuse mismatched native code.
2. **Recover control flow conservatively.** Identify real functions/blocks and
   indirect targets. Separate data from instructions. Packed, modified or
   undiscovered code retains a checked execution fallback; do not claim full
   native coverage merely because a PE header parses.
3. **Lift instruction semantics into LLVM IR.** Evaluate Remill as the semantics
   library rather than manually implementing thousands of x86 forms again.
   Remill handles instruction lifting; it does not supply our Windows runtime,
   iOS graphics integration, complete control flow or GTA compatibility.
4. **Implement a checked native ABI.** Map guest registers, flags, TLS, exception
   state and virtual addresses explicitly. Guest addresses remain checked guest
   addresses; blindly treating a Windows pointer as an iOS pointer is not a
   valid optimization. Memory, atomics, callbacks and faults preserve their
   original ordering and partial-progress behavior.
5. **Compile and link native modules.** LLVM optimizes larger regions, keeping
   values in ARM64 registers and removing redundant internal flag work. Emit
   ordinary Mach-O objects for the existing iOS build. Their entry registry
   binds exact input identities and source-byte guards to signed functions.
   Native modules arrive through normal signed HALLOW releases, not executable
   downloads from Telegram.
6. **Move known-source services to native code.** Reuse the existing native
   Metal providers and compile eligible Windows/graphics services with explicit
   guest ABI wrappers. A Windows ARM64EC DLL is not automatically an iOS library.
   Resolve GPU lifetimes, shaders, input, audio and guest thread ownership.
7. **Integrate supported profiles at Play.** Select a matching embedded native
   module, prepare required assets and start the runtime internally. Unknown
   games/versions can retain the checked fallback but cannot inherit a native
   performance claim. Supporting new uploaded code natively may require a new
   signed HALLOW release; this is not automatic arbitrary-game acceleration.

Suggested new implementation boundaries: `jsnow/Compiler/` for host-only input
analysis/lifting; `jsnow/NativeABI/` for checked state/memory/call adapters;
`jsnow/NativeModules/` for compiled registries; and the existing HALLOW native
session for product integration. These directories are proposed, not created
as a finished compiler by this plan.

## What must be established before claiming success

The build must produce real ARM64 functions for supported original game code,
run them through Windows startup and native rendering, and reach controllable
gameplay. Then measure actual game frames and simulation progress in a fixed
scene, including frame-time tails, memory and thermal behavior over a sustained
session. 90 FPS requires a frame budget below 11.11 ms. Intro callback rates,
copy benchmarks and generated frames do not establish this target.

This approach can remove interpreter dispatch from covered code. It has no
measured GTA speedup today and no demonstrated advantage of 10× over a JIT.
Making the app larger is not itself an acceleration mechanism. App Store
compatibility and rights to distribute translated code require assessment for
the actual package; ordinary code signing alone does not establish approval.

## Verified starting state and research evidence

HALLOW v9 displays the GTA intro at about 26.6 presentation callbacks/sec and
still exits on the recorded null-address CLFLUSH fault. No gameplay or 90 FPS
qualification exists. The latest optional linked-IR host prototype is not
enabled in HALLOW; its longer mixed workload measured 1.096× combined speedup,
below the existing host selection gate. Preserve it as research, not the port.

Remill documents AMD64-to-LLVM instruction lifting and LLVM 15+ dependencies:
https://github.com/lifting-bits/remill

McSema demonstrates PE lifting/control-flow infrastructure, but its repository
has been archived since 2022; it is a reference, not a maintained drop-in iOS
game runtime: https://github.com/lifting-bits/mcsema

N64Recomp demonstrates build-time binary-to-C compilation with function metadata
and a separate runtime. Its supported architecture and workload differ from
GTA's x86-64 Windows environment: https://github.com/N64Recomp/N64Recomp

No full lifter toolchain was installed or rebuilt during this investigation.
The existing local iOS LLVM libraries do not by themselves supply a usable
host Remill compiler. No new phone test, game modification or protection bypass
is part of this direction change.

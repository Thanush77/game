# Winlator techniques in HALLOW

Source review, 21 October 2026. Winlator is open source; no game or protection
binary was modified. The user requires one HALLOW app, with no helper app,
manual JIT preparation, VPN, Mac or USB needed by players.

## What the source establishes

Reviewed Winlator application commit
`a030f552f452158a2db64fdb32b490fa19c0b48d`, linked by the upstream Winlator
repository, and the existing pinned Box64 source
`ae3412c1bf9179b341996e18b656f11fd145f01e`.

- Winlator's `GuestProgramLauncherComponent.java` explicitly sets
  `BOX64_DYNAREC=1` and launches the Box64 executable. This is dynamic native
  compilation, not an Android interpreter-only performance result.
- That launcher sets `BOX64_DYNACACHE=0`. Do not claim this inspected version
  achieves its speed by loading a persistent native-code cache.
- `Box64PresetManager.java` changes block size, flags, floating-point shortcuts,
  memory ordering and related **dynamic recompiler** options. Copying these
  environment variables into HALLOW's Blink interpreter does not implement them.
- Box64's ARM64 call path recognizes native wrappers, maintains architectural
  state around calls and invokes compatible host library functions directly.
  Its README separately identifies native libraries and dynamic recompilation
  as performance techniques. Neither source guarantees every game at 60 FPS.
- Its ARM64 instruction emitter generates host instructions while the program
  runs. Apple's normal signed-app execution model does not become an Android
  execution environment by embedding Winlator or renaming that compiler.

## Applied in HALLOW's native runtime source

Extended the existing exact-image native Wine service bridge in
`Tests/JitFreeNativeMemoryProbe.c/.h`: `RtlCompareMemory` and
`RtlCompareMemoryUlong` join the existing memcpy/memmove/memset forwarding.
The new implementations execute as compiled host C, not interpreted x86.

The bridge pins the unchanged mapped NTDLL identity and each complete leaf
body, checks guest memory permissions and Win64 return state, and retains the
original interpreter on unsupported input, modified code or inaccessible
ranges. It returns the exact matching-prefix length, handles the Ulong API's
32-bit pattern and ignored trailing bytes, and preserves nonvolatile state.
Helpers retain separate child-process ownership and cleanup. Startup reporting
records the new call/byte counters per process so future measurements can
establish whether actual games use these services.

This is an application of native library forwarding, not a full Box64 port.
It adds no runtime compiler, executable-memory request, helper app, network
dependency or new user permission. HALLOW's existing native Metal renderer and
Telegram-backed working cache remain in place. No Android VM is introduced.

The already-running host validation completed before the user instructed us
to stop starting tests: 40,911 checks, including 200 comparisons with unchanged
original Wine execution, passed; the service file also compiled for ARM64 iOS.
ASan/UBSan cover the harness/bridge/adapter, not the prebuilt upstream CPU
archive. These are ABI/correctness checks, not a game performance result.
No subsequent tests or phone runs were started. Reproduction, exact source
seals and receipt:
`Reports/local/jsnow-20261021/winlator-native-services-v1/verification/result.json`.

The installed HALLOW v9 has not been replaced by this work. This source change
does not resolve the recorded null-address CLFLUSH fault, establish gameplay,
or establish an FPS or thermal improvement.

## Larger transfer, still pending

For supported versions, the substantial no-user-JIT direction is build-time
compilation into signed native modules, as specified in `NATIVE-PORT-PLAN.md`.
It can transfer block compilation, native register allocation and direct
linking into development-time compilation. The full compiler, conservative
control-flow recovery, Windows ABI and exception integration are not supplied
by this native-service change. Unknown uploaded code cannot be assumed to have
a matching embedded native implementation.

Replacing DXMT with Android Mesa/DXVK binaries is not a drop-in iOS graphics
port. Host graphics APIs, ABI, shader/resource lifetimes and drivers differ.
Keep the existing Metal path while moving eligible source-known services to
native implementations. Storage in Telegram does not replace CPU/GPU execution.

REA was cloned at `6d356b84344659085f2b912857b5e27fe0160c9b` for developer
analysis. It orchestrates analysis/decompilation providers; it is not a game
execution engine. No REA setup, global installation or iPhone runtime inclusion
was performed. Its presence is not an acceleration result.

## Primary sources

- https://github.com/brunodev85/winlator
- https://github.com/brunodev85/winlator-app/blob/a030f552f452158a2db64fdb32b490fa19c0b48d/app/src/main/java/com/winlator/xenvironment/components/GuestProgramLauncherComponent.java
- https://github.com/brunodev85/winlator-app/blob/a030f552f452158a2db64fdb32b490fa19c0b48d/app/src/main/java/com/winlator/box64/Box64PresetManager.java
- https://github.com/ptitSeb/box64/blob/ae3412c1bf9179b341996e18b656f11fd145f01e/src/dynarec/arm64/dynarec_arm64_00.c
- https://github.com/ptitSeb/box64
- https://support.apple.com/guide/security/app-code-signing-process-sec7c917bf14/web
- https://github.com/morluto/rea

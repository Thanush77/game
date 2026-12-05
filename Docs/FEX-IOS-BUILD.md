# FEX iOS component build — September 27, 2026

**Latest September 29 result: FEX also passed after debugger detach.**
The app initialized, translated and executed both blocks with no debugger
attached, then released its RW alias and RX arena. The Mac still prepared
the arena at startup. [Result and reproduction](RUNTIME-ALTERNATIVES.md).

**September 29: FEX translated and executed two original x86-64 arithmetic
blocks on the physical iPhone 17 Pro Max, returning RAX 42 and 43.** The
test used public LLDB-prepared executable memory. FEX is linked only into
the separate RuntimeDeviceProbe, not the main PCGameRuntime app.
[Actual result](../Reports/probe-iphone-fex.json),
[assessment and limits](../Reports/probe-iphone-fex-assessment.json).

September 28 follow-up: `Scripts/build_fex_probe.py` verifies the seven
archive hashes against the build record and links them with an original,
bounded arithmetic host. `Scripts/generate_project.py --interpreter-probe
--fex-probe` includes it in RuntimeDeviceProbe only. The signed probe built
and installed; the corrected host passed physical execution September 29. See
[the probe artifact record](../Reports/fex-probe-build.json).

The new host accepts only a debugger-prepared 32 MiB RX arena, creates its
RW alias through public SDK APIs, sets FEX's existing DualMap offset and
allocator hooks, and translates two original `mov/add/hlt` x86-64 blocks.
It verifies actual RAX 42 and 43. Guest source and stack are data mappings;
the source is read-only before FEX runs. No game files, Windows calls,
guest syscalls, file/network handlers or graphics are implemented. An
unexpected syscall aborts instead of being reported as success.

Launch with `--run-fex-probe`, attach the development debugger, wait for an
actual stopped state, then call the LLDB helper's `prepare_compiled` with
`prime=True, pool_bytes=32*1024*1024`. Resume and retrieve
`Documents/last-fex-probe.json`; only fresh `fexGuestReturned` values and a
completed PASS constitute CPU execution evidence. Preparation/build results
cannot substitute for that. Release the debugger's RX arena after completion.

This is progress beyond the earlier source-only audit. It does not provide
Windows DLL/process integration, Direct3D/audio translation, standalone
startup permission or GTA compatibility. The later [Wine component investigation](WINE-ARM64EC-BUILD.md)
records the separate repair and tests for the missing Wine loader helper.

## Reproduce

With the pinned Madeira checkout and existing project CMake environment:

```sh
git -C ThirdParty/downloads/madeira submodule update --init --depth 1 FEX
git -C ThirdParty/downloads/madeira/FEX submodule update --init --depth 1 \
  External/fmt External/xxhash External/range-v3 External/unordered_dense
python3 Scripts/test_fex_atomic_ref.py
python3 Scripts/build_fex_ios.py
python3 Scripts/check_fex_ios_link.py
```

The build script verifies the FEX/dependency commits, applies the recorded
patch to a clean source checkout, and rejects unrecorded tracked changes.
It compiles only native CPU components, using two jobs with Xcode 16.1 and
the iOS 18.1 SDK, targeting iOS 17 or later. It does not sign/install apps,
run game code, access a phone or activate executable memory.

The strict link check compiles a small context-construction entry point into
a temporary iOS dynamic library. The entry point is **not called**. Missing
symbols cause failure; no unresolved-symbol suppression is used. The result
tests the link dependencies reachable through that API, not initialization,
instruction execution, every possible entry point or all runtime imports.

## Actual results

| Check | Result | Evidence |
|---|---|---|
| Original atomic adapter tests | PASS on Intel Mac | [Test record](../Reports/fex-atomic-adapter.json) |
| Same test source compiled for iPhone | ARM64 object, no unresolved atomic-library calls | Same record; not executed on iPhone |
| FEXCore, FEXCore_Base, allocator hooks, fmt, cephes, xxHash, SoftFloat | All seven archives compiled; ARM64 and SHA-256 recorded | [Build record](../Reports/fex-ios-build.json) |
| FEX public context API and Apple cache bridge | Strict iOS link passed | [Link record](../Reports/fex-ios-link.json) |
| FEX initialization / guest execution | PASS — bounded physical arithmetic test | Two x86-64 mov/add/hlt blocks returned actual RAX 42 and 43 with debugger preparation; no Windows API or game execution |
| FEX sustained performance | NOT TESTED | Arithmetic results are correctness evidence, not a gameplay benchmark |
| GTA V execution | NOT READY | Windows, graphics, audio and launcher work remain |

## Failures repaired

All source edits are in
[`fex-ios-build-fixes.patch`](../ThirdParty/patches/fex-ios-build-fixes.patch).
The upstream versions and licenses remain recorded in the dependency ledger.

1. **Missing `std::atomic_ref` in this Xcode's libc++.** Five native FEXCore
   files use `PCGameCompat::AtomicRef`, an original, limited integral adapter
   based on compiler atomic builtins. It preserves the operations and memory
   orders used by these files. Tests cover 8–128-bit operations, CAS failure
   updating `expected`, successful CAS, threaded increments and publication.
   No game instruction semantics were replaced with constants or success stubs.
2. **ARM64EC-only capture buffers referenced by native code.** Diagnostic
   readers in `Core.cpp` now have the same `FEX_IOS_HOST` guard as their
   declarations and definitions.
3. **Windows-only region query in native ARM64 diagnostics.** `Arm64.cpp`
   uses `VirtualQuery` only under `_WIN32`; native diagnostics still report
   the fault address/alignment and state that the Windows query is unavailable.
4. **rpmalloc-only guard in the system-allocator branch.** Removed that
   guard from the branch that calls Apple's `malloc_size`.
5. **rpmalloc snapshot dependency with rpmalloc disabled.** The ARM64EC
   diagnostic declaration/reader is guarded by `FEX_IOS_HOST`, avoiding an
   unresolved reference in the native library.
6. **Missing compiler cache-invalidation ABI symbol at link time.** The
   original `FEXAppleCache.cpp` host bridge invokes public
   `sys_icache_invalidate`, declared by the installed Apple SDK. This follows
   the Darwin API contract used by
   [LLVM's compiler runtime](https://github.com/llvm/llvm-project/blob/main/compiler-rt/lib/builtins/clear_cache.c).
   It does not grant execution permission, allocate JIT pages or replace the
   separate device cache-coherency test.

Upstream compiler warnings about volatile diagnostic counters and unused
diagnostic code remain. Compilation is not a complete correctness audit of
the experimental fork. The adapter's alignment/lifetime preconditions and
the target's memory ordering still require integration/device validation.

## Next required evidence

The separate `RuntimeDeviceProbe` is built for testing ordinary launch versus
Xcode-debugger launch on the intended iPhone. The later
[physical preflight](../Reports/iphone17-preflight.json) identified the phone
and the development-signed probe is now installed after account/certificate and
Apple developer-image setup. Actual mmap/mprotect execution failed both without
a debugger (CODESIGNING Invalid Page) and with normal LLDB attachment (EXC_BAD_ACCESS).
See the [device results](DEVICE-PROBE.md). A subsequent public debugger
allocation/RW-alias test passed, and the corrected FEX host then executed
the original arithmetic blocks on the phone. Its initial decoder fault was
fixed by supplying long-mode CS/GDT state, flags and a guarded call/return
prediction stack. The successful run released the alias and debugger arena.
Wine and Direct3D still need their own execution tests before GTA can run.

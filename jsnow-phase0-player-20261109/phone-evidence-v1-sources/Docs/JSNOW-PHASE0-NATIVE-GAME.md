# A complete 3D game through the offline JSNOW baker

9 November 2026 (IST). **LibreQuake's original start and combat levels now run
on the Mac through gameplay code baked into native C.** Movement, turning,
audio and local save/restore were exercised. Eight captured framebuffers,
player states, audio counters and the entire save file match the original
interpreter baseline exactly. The same preparation compiles and links for
ARM64 iOS. It has not been installed or played on the phone.

The subsequent [native HALLOW player](JSNOW-PHASE0-PLAYER.md) now implements
the display/audio/input/session bridge and compiles for iOS. Actual Mac GPU
readback preserves the complete captured game frame. Device installation is
waiting for the existing Xcode account/profile renewal; no phone result is added
to this earlier preparation milestone.

This follows Phase 0 of the invention PDF: establish a complete small 3D title
before attempting the larger games. Read all ten pages at intake and revisited
pages 1, 3, 6 and 9 before this checkpoint. PDF SHA-256 remains
`0598dd66f781f1b92eedcb5be2dc94d857c2420173752d5bd69559d53658946e`.
The creator allows improvements beyond its suggested implementation. The
selected path remains one-time Mac preparation, private Telegram storage and
subsequent execution inside HALLOW on the physical iPhone. The Mac is not a
live game host, and Telegram is not the game processor.

## What the baker actually does

Think of the original game logic as instructions written in another language.
The Mac writes an equivalent native instruction sequence ahead of time. During
play the engine follows those prepared instructions, with the player's current
position, controls and world state. It does not select a prerecorded movie.

The selected game is [LibreQuake v0.09-beta, full content](https://github.com/lavenderdotpet/LibreQuake/releases/tag/v0.09-beta),
with the Quake-compatible engine pinned to
[libretro/tyrquake revision 67db338](https://github.com/libretro/tyrquake/tree/67db338ff4d27fdbcead61d4e54938d758ae62cb).
Its callback interface is embedded directly; no RetroArch or helper application
is required. This is a source-specific adapter for this game's QuakeC bytecode,
not a universal Windows/x86/DirectX translator.

- Build the real engine's 146 C source units for Mac and ARM64 iOS.
- Read the unchanged `progs.dat` from the original game PAK. It contains
  22,216 statements, 2,152 functions and 3,536 global words.
- Specialize the pinned interpreter's original operation bodies into 174
  native statement blocks, with constant instruction operands. Preserve its
  call/local stacks, mutable state, native builtins and explicit error guards.
- Compile the blocks offline. Normal gameplay dispatches native statement
  addresses, rather than decoding gameplay opcodes at runtime. The retained
  original instruction data can still be read for error diagnostics.
- Before each program load, check the entire original bytecode's SHA-256.
  Changed, truncated, extended and null programs are rejected. No phone JIT,
  runtime native-code generation or patched original game file is involved.

The renderer is currently the engine's **CPU software rasterizer at 320×200**,
producing genuine game frames. This establishes behavior before changing the
graphics path. It is not a maximum-quality or low-phone-load result.

## Improvements over a blind implementation of the PDF

1. **Check behavior before claiming a successful conversion.** Run exactly the
   same original scenario under the interpreter and prepared native code, then
   compare pixels, state and saves. A compiled binary alone is insufficient.
2. **Rebuild only changed stages.** Compatibility changes recompile four engine
   units; the gameplay bake recompiles two. Existing engine objects are reused
   only after source/archive hashes match. Both targets use identical generated
   gameplay sources but separate platform binaries.
3. **Bind native code to its exact game.** Program identity is checked in the
   actual native loader. A stale preparation cannot silently run changed rules.
4. **Use a complete free title.** Full game content, original code and license
   notices are retained. This permits studying real levels and game state
   without distributing a proprietary game or constructing a substitute scene.

## Compatibility fixes discovered by real levels

| Actual boundary | Implemented behavior |
|---|---|
| Full 16,384-byte lighting table, without optional trailer | Derive the fullbright palette suffix from all 64 lookup rows. The original table is unchanged; no nonexistent byte or lookup row is read as metadata. |
| Sky/water surfaces larger than ordinary lightmap extents | Follow the renderer's actual texture-name routing. Ordinary surfaces retain the 256-extent bound; a `TEX_SPECIAL` flag alone grants no exemption. |
| Item brush model with an empty visibility lump and offset zero | Represent absent visibility as NULL, using the renderer's existing all-visible behavior. Real visibility offsets remain bounded. |
| Level names with spaces corrupt the classic save comment token | Write token-safe comments and read one bounded whole comment line, including older spaced comments. Missing/overlong lines are explicitly rejected. |

The host also stops at a guarded C boundary if the engine logs an ERROR. It
poisons that title instance rather than continuing invalid state. Available
memory comes from actual platform APIs, not a fabricated capacity response.
Host calls are serialized; only one title instance may be initialized per process.

## Direct evidence

All evidence is under `Reports/local/jsnow-phase0-20261109/` unless a build
directory is named below. Original PAKs remain checksum-identical.

| Evidence | Observed result and limit |
|---|---|
| `native-comparison-v1/receipt.json` | Actual start map and `lq_e0m1`; movement, turning, fire input, audio, save, further movement, restore. All eight captured framebuffers match exactly, as do the compared state/audio counters and complete save bytes. Observed scenario only, not every path or level. |
| `native-comparison-v1/native/gameplay-baseline.json` | 188,538 actual native gameplay statements; three original-program identity checks. Eight distinct captured buffers. These are real engine outputs. |
| `compatibility-checks-v1/receipt.json` | 37 helper controls under ASan/UBSan: actual colormap, optional metadata, malformed lengths, ordinary/special surface bounds and empty/invalid visibility cases. This is not a full-engine sanitizer run. |
| `bake-checks-v1/receipt.json` | 32 input/rejection controls: bytecode ABI/sections/opcodes/branches, PAK paths/bounds/duplicates, and identical Mac/iOS generated sources. |
| Native run's `programBindingControls` | Exact original accepted; changed, truncated, extended and null programs rejected by the compiled loader helper. |
| `save-checks-v2/receipt.json` | Actual native engine restores a legacy spaced-comment save. Overlong and unterminated comments leave the current game active and add explicit rejection messages to its real console. |
| `ThirdParty/build/jsnow-phase0-native-ios-v1/receipt.json` | The full prepared engine/gameplay archive compiles for ARM64 iOS 18.0. Compilation evidence only. |
| `ThirdParty/build/jsnow-phase0-host-ios-v1/receipt.json` | Original host plus prepared engine statically archive and fully link against iOS system libraries, with expected public symbols. No signed app or phone execution. |

Actual captures: [start level](../Reports/local/jsnow-phase0-20261109/native-comparison-v1/native/start-map.png),
[combat level after turning](../Reports/local/jsnow-phase0-20261109/native-comparison-v1/native/turned.png),
[restored game](../Reports/local/jsnow-phase0-20261109/native-comparison-v1/native/restored.png).

`virtualStepRate: 120` is the requested simulation-step configuration. The Mac
scenario is deliberately unpaced and has no physical display presentation
measurement. Its 709 step calls and 710 video callbacks must **not** be reported
as 120 displayed FPS, a phone benchmark or a controlled native speedup.

The first comparison used different save-directory names. The real game prints
those names on screen, so its final three captures correctly differed. The
final paired experiment uses the exact same path string and separately preserves
each run's saves. No pixels were masked, cropped or altered to obtain equality.

Earlier failures are retained, including original colormap/surface/visibility/
save boundaries and draft build diagnostics. The first extra save-check harness
looked for diagnostics in stderr. Upstream deliberately makes `Sys_Printf` a
no-op; v2 instead reads and retains the actual bounded on-screen console.
Runtime behavior was not changed to satisfy that harness.

## Source and storage provenance

Pinned installer provenance holds 450 extracted-file hashes in
`ThirdParty/downloads/jsnow-phase0-tyrquake/provenance.json`.

| Original | Bytes | SHA-256 |
|---|---:|---|
| `pak0.pak` | 94,730,968 | `08018cb7fc66908881dbae75fbf691125d3f3524fcfddc5c579e8e8877d46382` |
| `pak1.pak` | 100,635,264 | `0123a39fe034a93cc69ff033f1f707a49d1f64c91833368d38d9a0c70892fe54` |
| Embedded `progs.dat` | 331,814 | `edf885511f739ed0c7948762de4864fe9a429fe0f812dbd0082d5dcd5b4ab78b` |

The complete game ZIP matches GitHub's published release-asset SHA-256
`623e463b35811216244f9ba15e0c45abc1765288650b5e3d36a899b35e4bcf3d`.
The pinned engine archive is
`57d42b71613c092303cf8be817ef3d84c867e3c7ec9d61f06bd890c26d4c15c2`.
All extracted originals and game files are retained unmodified. Overlay files
live only in separate build outputs. See [third-party notices](../ThirdParty/NOTICES.md).

The local proof reads the complete two PAKs from this Mac and writes isolated
local test saves. It has not uploaded this title or preparation to Telegram,
run through live TDLib intake, restored a cloud save, or measured phone storage.
The small-title source adapter is not yet a recipe in the watched PNG/DDS/DXBC
worker. No result automatically enables the main HALLOW library's Play button.

## Reproduce without overwriting evidence

Use a fresh output directory for every stage and one build lane. Paths below
name the current verified archives; change only the final output for a replay.

```sh
python3 Scripts/install_jsnow_phase0_title.py \
  --output ThirdParty/downloads/jsnow-phase0-tyrquake

python3 Scripts/compare_jsnow_phase0_native.py \
  --baseline ThirdParty/build/jsnow-phase0-core-mac-v10 \
  --native ThirdParty/build/jsnow-phase0-native-mac-v1 \
  --content ThirdParty/downloads/jsnow-phase0-tyrquake/librequake-full-v0.09-beta/full/id1 \
  --output Reports/local/jsnow-phase0-20261109/native-comparison-NEXT

python3 Scripts/build_jsnow_phase0_host_ios.py \
  --core-build ThirdParty/build/jsnow-phase0-native-ios-v1 \
  --output ThirdParty/build/jsnow-phase0-host-ios-NEXT
```

Core creation uses `build_jsnow_phase0_core.py`, then
`prepare_jsnow_phase0_core.py`, then `bake_jsnow_phase0_native.py`. Exact original
arguments, compiler/SDK paths and source hashes are in their receipts. The two
final native archive directories end in `native-mac-v1` and `native-ios-v1`.

## Next gates

1. Embed this exact native title runtime in the existing HALLOW test lane:
   real display presentation, touch/controller input, audio and session lifecycle.
   The view/audio/input implementation now compiles; signed device installation
   and interaction verification remain open. Preserve main HALLOW account data.
2. Package and retrieve the original free title through authenticated Telegram,
   with content/ABI checks and the existing readiness gates. Link generated native
   gameplay into a legitimate signed build; a bare downloaded ARM64 file is not
   an established iOS code-delivery route. Qualify saves through the same account.
3. Measure distinct presented frames and real state/input rates on the physical
   iPhone. Then profile the renderer and select justified graphics changes.
   Record CPU/GPU, pacing and quality before claiming a saving.
4. Complete phone Phase 0, then add the PDF's optimizations one at a time.
   Larger-title compatibility and the five-hour proof stay separate.

**Phase 0 is open.** No GTA/Wukong gameplay, 120 displayed FPS, maximum-settings
equivalence, 10% chip power/load or five-hour thermal/battery qualification was
established here. The genuine advance is a complete title's actual gameplay
program prepared offline and observed executing with matching behavior, plus
native iOS compilation/linkage. Aggregate bindings are in
`Reports/local/jsnow-phase0-20261109/native-game-evidence-v1.json`.

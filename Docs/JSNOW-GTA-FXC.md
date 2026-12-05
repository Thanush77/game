# Original GTA graphics programs entering the baker

10 November 2026 (IST). PDF stage 4 now uses the creator's actual Telegram
common.rpf, alongside stage 5 original texture conversion. This is original
graphics-code preparation; it supplies no GTA scene or finished renderer.

In simple terms, the archive contains little programs that tell a graphics chip
what to draw. JSNOW can now find their names and exact bytes in six original
effect files. The earlier vertex/default/normal candidates and the48-program
grass/sky batch compile into iPhone Metal candidates. Original game draw calls
and their live resources remain
unconnected; no GTA image has been produced.

**All 68 paired-stage interfaces accepted by the Mac driver — latest 10 November:**
`material-draw-pipelines-v1` loads the original grass/sky Metal candidates and
creates all 68 paired pipelines on Intel UHD 617. Descriptors retain original
stage signatures and use declared 32-bit typed targets, abstract packed vertex
attributes, no blending and no multisampling; vertex-ID-only stages need no
invented vertex input. This checks stage interface compatibility for those
descriptors. It issues no original draw and does not establish the game's
actual blend/depth/target state, mesh layout, constants, textures, pixels or
visual equivalence. The driver lane is released; no phone or FPS claim follows.

**All48grass/sky programs compile — latest 10 November:**
material-draw-resource-candidates-v1 records94successful libraries and two
explicit failures for the same original ps_perlin_main on iOS/Mac. Its SM4
immediate-constant table has a different token-length encoding; the wrapper
rejected it as malformed before calling DXMT. That failure remains preserved.

The separate ShaderImmediateResourceBake.cpp candidate admits only one bounded
class3immediate-constant buffer containing1–4,096float4values, using the second
token's length and retaining original data bits. Other custom-data classes,
extended opcodes and later shader models remain explicit stops. No original
shader or converter semantics were patched. The pinned DXMT implementation
already handles this table. The new wrapper is separate from both older
candidates and the MOV-only production recipe, which remain unchanged.

immediate-resource-compiler-v1 again reproduces both old compilers byte-exactly
before reusing their objects. material-draw-resource-candidates-v2 then compiles
all48programs for iOS and Mac (96outputs), checks resource/register reflection
against independent RDEF and preserves all94earlier successful libraries
byte-exactly.105malformed-input/changed-reflection controls qualify this batch.

immediate-constants-v1 supplies36independent compiler checks across both targets:
one-vector, second-vector and maximum-size tables compile; invalid lengths,
unsupported classes, missing/duplicate declarations and over-limit inputs reject
without output. Two owned Mac GPU draws load finite literal vectors from these
tables and match all four center pixel bits plus clear corners. Those two tiny
owned shader oracles do not execute original GTA shaders or produce a GTA image.
Actual original shader visual equivalence and dynamic bindings remain pending.
The structure and limits were checked against Microsoft's
[immediate-constant documentation](https://learn.microsoft.com/en-us/windows/win32/direct3dhlsl/dcl-immediateconstantbuffer)
and the sealed primary DirectX-Headers blob recorded in the proof.

**Original mesh-driven shader families — later 10 November:**161actual static
meshes/materials identify default, grass and sky_system. The default pair is
already compiled as described below. `material-draw-inputs-v2` adds48distinct
original grass/sky programs referenced by68paired passes, preserving technique,
pass, program and raw state identities. The vertex-only grass dummy pass stays
explicitly outside this paired-stage candidate. No runtime technique selection
is inferred. The v1 single `draw`-name assumption fails on sky_system;
its raw failed receipt/source copies remain. The actual sky file has separate
sky/reflection/moon/sun/noise techniques, not a generic `draw` entry.

`material-draw-layout-v2` checks these48RDEF/effect layouts and413used constant
associations. Three original shaders legitimately contain no constant buffers.
The older nonempty-buffer check stops on them; its failed v1 receipt remains.
The separate v2 inspector qualifies an independent empty-RDEF fixture and100
controls, keeping original parser/source definitions unchanged. Constant-free
does not mean missing data were fabricated. This layout qualification supplies
the compilation above. The declared descriptor interfaces now pass the Mac
driver check; original runtime pipeline state and live draw inputs remain
unqualified.

**Original normal draw stages compile — later 10 November:** the separate
`ShaderResourceBake.cpp` candidate delegates SM4 VS/PS conversion to the pinned
DXMT compiler and retains complete resource-register reflection. It does not
enable or weaken the restricted production recipe. `resource-shader-compiler-v2`
first relinks both old wrappers byte-exactly to their sealed binaries, preserving
their output basenames, then builds the new wrappers from the verified objects.
The v1 different-basename attempt differed only in the linker-generated UUID;
it stays failed/preserved, not accepted by ignoring changed executable bytes.

`original-draw-resource-candidates-v1` compiles all four unchanged original draw
programs for iOS18/Metal3.1 and macOS/Metal3.1 (eight outputs). All reflected
constant/sampler/texture registers and masks agree with the independent RDEF
reader.17 malformed-input/changed-binding controls reject. The explicit output
variant uses an unclamped float target; actual game render-target, blend, depth,
multisample and sampler states still require binding/qualification.

`original-draw-pipelines-v2` loads the Mac libraries on the Intel UHD617 driver
and successfully creates both paired original VS/PS pipelines with their
original vertex signatures. The checked descriptor uses RGBA32Float,80-byte
packed vertex input, no blending or multisampling. This validates those stage
interfaces for this candidate descriptor; it issues no draw and proves no
original material values, geometry, scene or visual equivalence. The v1 build's
deprecated reflection API errors remain; v2 uses the supported binding APIs
without disabling compiler warnings. No iPhone or performance result follows.

**Original draw layout preparation:** `original-draw-inputs-v1` binds the exact
unchanged VS/PS pairs for the default/normal effects' `draw` techniques. The new
bounded SM4 RDEF/signature reader and `original-draw-layout-v2` qualify their
buffer sizes/registers, numeric variable spans/types and input/output signatures.
83 used constant associations match the independent effect records, including
34 offsets above255. For these checked variables the two FXC bytes historically
named Offset/Variant form the little-endian16-bit offset. For example,16+3*256
agrees with RDEF's784 for gDirectionalAmbientColour. This agreement is checked
per variable; no universal meaning is imposed on other FXC variants.

The first v1 check incorrectly assumed the low byte alone was the full offset;
its failed receipt and inspector remain preserved. v2 checks an independent
layout fixture,17 controls and every truncated fixture length. Unsupported
resource/type/signature profiles stop. Actual textures, sampler states and
dynamic constant values are not supplied by this layout reader. The separate
resource-aware compiler and Mac pipeline checks described above now complete.
The qualified restricted production recipe and HALLOW Play readiness are unchanged.

**Later 10 November:** `rage_fxc_effect.py` additionally reads the formerly
opaque wrapper records in these four actual effects: constant-buffer/variable
groups and 180 named techniques / 199 passes. Each nonzero stage index resolves
to its exact original slot/name/byte-range/hash. Variables retain raw default
bits (including float NaNs), encoded offset/variant and parameter fields; pass
state codes remain raw. This does not interpret their layout or render-state
meaning, assign Metal bindings or create a pipeline.

`fxc-effects-v1` checks an independent six-stage/buffer/variable/pass fixture,
all 784 truncated lengths and nine named boundary/encoding/association controls,
then structurally consumes all four actual wrappers. Source and original hashes
are bound to the previous live intake. The raw CodeWalker format reference is
not executed or incorporated; the new reader is independent original code.
The same private educational NG/data-provenance restrictions remain.

`original-effect-program-binding-v1.json` associates the two compiled programs
with four effect/slot bindings and their actual techniques. Five altered
associations reject. **That earlier restricted-recipe audit has no pass with
every stage compiled.** For
example, default.fxc's original `draw` pass needs `VS_Transform` (4,740 bytes)
and `PS_Textured_Eight` (20,796 bytes), neither admitted by the current restricted
compiler wrapper. Their first recorded declines are opcode104 and opcode90;
those are feature requirements, not proof that merely admitting the opcode
would implement the full shader/resource semantics. These exact original
programs now compile in the separate candidate path described above; original
live resources, render states and draw calls remain the next graphics targets.

## Structural intake

`jsnow/Bakery/rage_fxc.py` independently reads the bounded rgxe prefix: preset
parameters, six shader groups, named slots, variable/buffer references, contained
DXBC ranges and models. It checks lengths, strings, chunk bounds/overlaps and
stage/model agreement. Explicit hull/geometry prefix variants are supported;
unknown variants stop. `fxc-reference-v1` retains the hashed primary reference,
which is not executed or bundled.

The prefix reader keeps the constant/variable/technique trailer separate and
hashed. The later effect-record reader above consumes its bounded structure,
retaining unknown layout/state semantics explicitly. Neither is a complete FXC
semantic loader, DXBC checksum validator, material binder or renderer.

| Actual effect | Contained programs | Opaque trailer bytes |
|---|---:|---:|
| clearcs.fxc | 0 | 20 |
| water.fxc | 22 | 3,956 |
| default.fxc | 63 | 10,102 |
| normal.fxc | 59 | 10,702 |

These 144 programs are identified by sequential wrapper fields, not signature
search alone. Eighteen named controls and every truncated length of the
independent six-stage fixture check the current reader. Invalid strings,
stage/size/model disagreements and malformed chunks reject. That is structural
evidence, not Windows or GPU execution.

## Original programs compiled for iPhone

`fxc-feature-analysis-v1.json` identifies what the existing restricted compiler
can attempt. Four original slot bindings contain two distinct eligible vertex
programs, shared by default.fxc and normal.fxc. The sealed existing offline
compiler successfully translates both exact original programs:

| Original program | DXBC bytes | iOS Metal library bytes |
|---|---:|---:|
| VS_northVertexInputBump_PNTri | 920 | 3,362 |
| VS_CascadeShadows_draw_PNTri | 660 | 3,196 |

Both are shader model 4.0. `original-shader-candidates-v1/receipt.json` binds
archive/effect/program hashes, four slot/name/resource-reference associations,
the qualified compiler binary, reflection and each output hash. Both outputs
pass existing iOS 18 / Metal 3.1 library and reflection checks. Original bytecode
stays unchanged in private preparation files; no unsupported program is replaced.

These are vertex-stage candidates. A PNTri vertex program is not a complete
tessellation pipeline. Other stages, layouts, constants, resources, render state,
techniques and original draw calls still need correct bindings. Most sampled
programs need features beyond the current MOV/RET/declaration profile. No final
pixels, full shader coverage, phone execution, 120 FPS, power or thermal result
is established.

## Provenance

This private shader experiment explicitly uses the previously verified encrypted
educational NG reference and owned executable in memory. It does not change the
separate base-texture path's no-NG scope. Plaintext keys/tables are never saved,
logged or bundled. The two selected decoded shader programs are saved privately
as bake inputs. External research-data commercial terms remain unqualified;
nothing is published or put into HALLOW. The PDF's original first-scene smoke
gate still applies before prepared publication.

Evidence under `Reports/local/jsnow-bakery-20261110/`:

- `base-fxc-research-v1.json`: first in-memory observations; signature matches
  are only candidates, superseded by structural intake.
- `fxc-prefix-v1/receipt.json`: exact names/slots/ranges, source/input hashes,
  independent fixtures and rejected cases.
- `fxc-feature-analysis-v1.json`: current feature-gate classification, which
  is not independent shader translation or GPU proof.
- `original-shader-candidates-v1/receipt.json`: actual successful compilation
  of the two distinct programs, all four bindings and derived output hashes.
- `fxc-effects-v1/receipt.json`: actual original constant/variable/technique
  records and exact pass-to-program slot associations; raw semantics retained.
- `original-effect-program-binding-v1.json`: binds compiled outputs to actual
  original pass indices; reports missing complete-stage coverage explicitly.

Format credit: [dexyfex's primary FXC reader](https://github.com/dexyfex/CodeWalker/blob/master/CodeWalker.Core/GameFiles/FileTypes/FxcFile.cs).
Existing offline compiler dependencies retain their repository licence notices.
No cloud service, paid resource, helper app or game patch is introduced.

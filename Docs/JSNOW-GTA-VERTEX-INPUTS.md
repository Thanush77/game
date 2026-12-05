# Original GTA mesh inputs for the first scene

11 November 2026. This is preparation for the Invention Plan's first original
scene through baked code on the Mac. PDF pages 6 and 9 and the full-pipeline
checklist were rechecked. No game frame or phone performance is claimed.

`rpf_vertex_binding.py` now connects actual original interleaved mesh buffers
to the matching original shader input semantics/registers. The previous shader
interface proof used an abstract 16-byte spacing; that cannot describe the
actual 28/36/40-byte mesh strides. The new recipe preserves the actual offsets,
formats, original buffer hashes and little-endian 16-bit index bounds.

`vertex-input-bindings-v3/receipt.json`, under
`Reports/local/jsnow-bakery-20261110`, records 987 mesh/pass recipes covering all
161 extracted static meshes and 15 owned positive/rejection checks. It combines
the separately qualified default, grass and sky shader input/layout receipts.
Material provenance resolves the exact `original-static-meshes-v3` receipt
by its bound hash; a version-directory guess is not accepted. This is the
extracted static subset, not all GTA geometry, animation or scene coverage.

The existing default shader declares a TANGENT input with an empty read mask.
The actual far-LOD mesh has no tangent component. v1 covers the grass/sky set;
v2 additionally finds this mismatch in 64 default-family bindings. v3 records
that declared-but-unread tangent as absent, with explicit confirmation required
from the compiled Metal function's inactive attributes. No tangent values are
invented. An absent consumed attribute remains an unsupported recipe.

The original compact colour format, declaration order and semantic indices
were checked against the pinned primary
[CodeWalker vertex-layout reference](https://github.com/dexyfex/CodeWalker/blob/485d56bec00262ed7fa472261cce7bbc6202b96e/CodeWalker/Rendering/VertexTypes.cs).
The local reference verifies Git blob `19321365248f7837f6475486ac6c44a990f0d46d`;
no reference code was executed or incorporated. Local Python's certificate
chain failed on the first fetch; system curl verified TLS on the retry.
Metal interpretation follows Apple's
[vertex formats](https://developer.apple.com/documentation/metal/mtlvertexformat)
and [attribute format rules](https://developer.apple.com/documentation/metal/mtlvertexattributedescriptor/format).
The recipe retains component-expansion requirements rather than claiming their
pixel values are already verified. Apple's
[stage input reflection](https://developer.apple.com/documentation/metal/mtlfunction/stageinputattributes)
provides the check for genuinely inactive absent inputs.

`ShaderOriginalVertexPipelineProof.mm` and
`Scripts/check_jsnow_vertex_pipelines.py` perform a separate Mac driver check
using the actual original compiled vertex/pixel stages with these real layouts.
Identical pipeline layouts share a check; all source mesh/pass identities remain
bound in its input map. Two negative controls remove a consumed position and
set an impossible stride. The completed `vertex-input-pipelines-v1/receipt.json`
records **40 of 40 distinct original-stage layouts accepted by Metal**, covering
all 987 mesh/pass recipes. Both negative controls reject. All three original
strides (28, 36 and 40 bytes) are accepted, and the default-family missing tangent
is confirmed inactive by compiled-function reflection. The source, original
compiled libraries, recipe map, commands and outputs are hash-bound. No shader
or indexed draw was executed in this check.

Pipeline-state acceptance alone does not execute vertex fetch or a shader,
qualify normalized/expanded component readback, bind resource values, or draw a
scene. Original runtime transforms, instance data, textures/samplers, render
state, indexed-draw integration and actual gameplay remain separate gates.
The recipe deliberately keeps `completeDrawReady` and `metalConversionQualified`
false. No camera/lighting values or substitute world are supplied to display
something and call it GTA.

## Completed conversion check

`VertexFetchReadback.mm` and `Scripts/check_jsnow_vertex_fetch.py` perform a
separate vertex-only attribute readback. The input is the original mesh bytes
and actual offsets/strides from these recipes. An owned diagnostic shader copies
each fetched attribute into a shared buffer; it does not execute the original
GTA shader, use guessed scene constants, rasterize fragments or produce a game
frame. Repeated mesh/pass layouts share one fetch case. A separate CPU decoder
checks finite source floats, normalized colour bytes and expanded components.
The tolerance is at most one float32 rounding unit, with exact zero/one defaults.
Corrupt expectations must reject.

Apple documents the
[component expansion and conversion rules](https://developer.apple.com/documentation/metal/mtlvertexattributedescriptor/format)
and the
[vertex-only pipeline](https://developer.apple.com/documentation/metal/mtlrenderpipelinedescriptor/israsterizationenabled).
The latter requires a void-returning vertex function with rasterization disabled.
`vertex-fetch-readback-v1/receipt.json` now records actual Mac Metal readback:
405 distinct original buffer/layout cases cover all 987 source mesh/pass recipes.
All 484,996 numeric components compare under that rule. Twelve diagnostic
pipeline layouts are used; the largest absolute normalization error is
2.9685450542160652e-08. Two deliberately wrong component expectations reject.
The source, original recipe/mesh receipts, input map, commands, raw GPU output
buffers and comparison results are hash-bound. The probe executes a vertex-only
draw and writes buffer data; it produces no pixels or original GTA shader result.

This qualifies the sampled Mac attribute-fetch conversion, not ARM64 iOS, all
GTA geometry, original indexed draws, resource values, animation or draw state.
The original-stage pipeline proof and diagnostic-fetch proof stay separate:
neither alone establishes an original GTA frame. An indexed original draw with
actual original resources and render state remains a later gate.

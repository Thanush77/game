# Original GTA material values across the three extracted shader families

11 November 2026. This continues the Invention Plan's original first-scene
preparation on the Mac; pages 6 and 9 and the current pipeline checklist were
rechecked. It does not qualify a game frame, runtime technique selection or
phone performance.

`Scripts/prepare_jsnow_all_material_bindings.py` combines the previously verified
original material records with both qualified shader cohorts: default, grass
and sky. It restores the exact serialized parameter bits and verifies that
serialization returns the original record. Material parsing and the production
`rpf_material_binding.py` module are unchanged. The earlier eight owned binding
checks are reused only with matching source hashes, rather than rerunning them
as if they tested new behavior.

The new `all-material-pass-bindings-v1/receipt.json` under
`Reports/local/jsnow-bakery-20261110` records:

- 1,974 material/stage/pass plans across the three qualified families, with no
  rejected binding or missing family in this extracted subset.
- 9,534 original scalar/vector constant spans with exact source bits, shader
  slots and offsets. Retained vector padding stays separate.
- All 128 earlier default-only plans compare exactly.
- Forty unique live-state constant fields remain explicit requirements. The
  report binds every source material, shader-input and layout receipt by hash.

This expands static preparation beyond the earlier default-only join. It does
not assemble an incomplete constant buffer, infer unknown sampler state, resolve
texture assets, fill missing fields with zero, or decide which technique the
original running game would select. Original FXC pass identities and raw state
remain preserved. No asset or original executable is modified.

The next original draw still needs its actual camera/world transforms, lighting,
interaction/instance values, resources and render state from the game. The
separate [vertex-input work](JSNOW-GTA-VERTEX-INPUTS.md) qualifies the extracted
buffer layouts and Mac diagnostic fetch; the material plans provide known
original values for the later bridge. Neither is a substitute for the original
runtime producing its scene.

Reproduce in a fresh private output directory:

```sh
python3 Scripts/prepare_jsnow_all_material_bindings.py \
  --output Reports/local/jsnow-bakery-20261110/all-material-pass-bindings-NEXT
```

## Original constant-table recipes — later 11 November

`Scripts/check_jsnow_original_constant_tables.py` adds a CPU-only join from the
preserved material plans and original RDEF buffers to both targets' existing
compiled reflection. This prepares the GraphicsBridge dependency on PDF page 6
toward the first original Mac scene required by page 9. The current pipeline
checklist and those pages were rechecked; this is still preparation.

The original default vertex shader has `common_locals` at Direct3D slot 13,
but its compiled constant-pointer table is Metal buffer 29, pointer word 4
(byte 32). Binding it directly at Metal slot 13 would not follow that shader's
recorded interface. The new recipes retain each exact table index/word/byte
offset, original constant-buffer size, scalar/vector bits and padding, and the
RDEF types of required live values. They preserve unresolved resources too.

`original-constant-tables-v2/receipt.json` and `recipes.json` under
`Reports/local/jsnow-bakery-20261110` record:

- All 1,974 original material/stage/pass plans joined to both Mac and iOS
  reflection: 3,948 target recipes across 50 distinct original programs.
- 4,842 constant-buffer pointer entries per target, 9,534 original material
  spans per target, and all forty distinct live-state fields still required.
- Two owned positive cases and 49 altered-input rejections, including actual
  original evidence with changed table/slot/offset/flags, missing fields,
  pointer aliasing, incorrect material bits/padding and changed identities.
- Source, original receipts/libraries, pinned primary converter ABI files,
  exact altered inputs and all output artifacts bound by hashes. The dedicated
  constant table's dense slot order is checked against that converter; this
  does not qualify the separate texture/sampler argument-table ABI.

The first attempt, `original-constant-tables-v1`, remains `INCOMPLETE` with its
source and altered inputs retained. Its control changed parameter zero, which
is an unconsumed null diffuse reference in the actual default vertex plan.
Changing that reference does not change a consumed constant. The corrected
control selects the original parameter by the consumed span's exact name hash;
the recipe and original/native evidence were not changed to admit a failure.

No production module, compiler or original asset is edited. The recipes do not
allocate GPU addresses, assemble constant buffers, supply unknown bytes or live
values, resolve textures/samplers, select runtime techniques or issue a draw.
`completeDrawReady` stays false. Original runtime buffers and draw/resource/state
integration remain necessary before a GTA frame; phone or performance targets
are not qualified.

Reproduce only into a fresh private output directory:

```sh
python3 -B Scripts/check_jsnow_original_constant_tables.py \
  --output Reports/local/jsnow-bakery-20261110/original-constant-tables-NEXT
```

## Exact original cross-file dependencies — later 11 November

`Scripts/collect_jsnow_graphics_dependencies.py` now collects the established
edges between all 1,974 plans, 161 source material records in three YDDs,
three original FXC archive entries, 50 consumed DXBC programs and 100 compiled
target libraries. Original stored archive ranges, hashes and material/parameter/
name offsets remain bound. It is a preparation collector for these preserved
inputs, not an arbitrary-upload adapter or a completed draw.

`graphics-dependencies-v2/{receipt.json,dependencies.json,gaps.json}` under
`Reports/local/jsnow-gta-intake-20261109` records four owned positive cases and
34 altered-input rejections. The collector retains all 7,076 live-constant
occurrences across forty distinct fields and all 2,168 unbound resource
occurrences. It supplies no default camera, light, texture or sampler binding.

The scoped texture search covers 402 pixel-supported YTD records and 153
additional metadata-only descriptors in the two recovered base archives.
Their eight DDS entries are encrypted, and one YTD still has its exact
DEFLATE stop. All 161 sampled ShaderGroups have null embedded texture
dictionaries. Four non-null material names (171 consumed texture occurrences)
have no match in this recovered subset; this does not establish absence from
the full game. Original null texture references (785 occurrences), live texture
requirements (128), serialized/shared sampler state (956) and live samplers
(128) remain separate requirements. No placeholder texture is substituted.

The initial `graphics-dependencies-v1` is retained as `INCOMPLETE`: its negative
control selected a grass pixel plan with no consumed constant span. The v2
control selects a consumed span and changes its source bit; the collector and
original data were unchanged. No native build, GPU command, game frame, phone
run or performance/thermal result occurred in this task. The next draw still
requires the original running game's live scene state and resource bindings.

```sh
python3 -B Scripts/check_jsnow_graphics_dependencies.py \
  --output Reports/local/jsnow-gta-intake-20261109/graphics-dependencies-NEXT
```

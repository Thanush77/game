# Selected CEMS compiler: offline static-kernel candidate

1 December 2026. PDF pages 1–2, 6 and 8–9 and the current GTA checklist were
reread. This implements a bounded part of the
[CEMS proposal](JSNOW-INVENTION-CANDIDATES.md): generate supported shader code
during Mac preparation, without a runtime compiler/loader in the phone kernel.
This is an experimental CPU arithmetic reference/candidate path. The existing
DirectX-to-Metal baker remains the native graphics route.

## Implementation

- `ThirdParty/cems-shadergen/`: five byte-identical generator/type/SIMD files
  pinned to `f3785ae366bc0bf8c19d21824a8ae30789013c9c`, with SHA-256/Git-blob
  identity. No CEMS app, Vulkan ICD, X11, original parser or interpreter is
  imported. NOTICE.md records provenance and redistribution limits.
- `jsnow/Bakery/cems_shader_baker.py`: checks a closed SPIR-V 1.0 fragment
  profile before constructing the generator's typed module. Extraction excludes
  shell compilation, dynamic loading and cache code. Out-of-profile resource
  layout requests throw; no guessed layout or successful placeholder is used.
- `Scripts/prepare_jsnow_cems_shader.py`: writes identified source, a checked
  C ABI, an optional ARM64 iOS static archive and a receipt in a fresh directory.
- `Scripts/check_jsnow_cems_offline_shader.py`: independent scalar arithmetic,
  inactive-lane preservation, aliasing, rejected calls and malformed inputs.

The profile admits one float32 vec4 input/output and straight-line
copy/negate/add/subtract/multiply with constant vec4 values. Layout is four
components × eight lanes. The wrapper checks null/count/mask arguments before
mutation and snapshots input to support overlapping buffers. Textures,
resources, branches, loops, specialization, barriers, other stages/types and
unknown opcodes are rejected. This is not a general SPIR-V validator.

## Verified evidence

Root: `Reports/local/jsnow-cems-20261201/offline-shader-v3/`.

- AVX2+FMA O1 with ASan/UBSan, AVX2+FMA O3 and forced scalar O3 match an
  independent scalar calculation for the owned expression: 524,288 component
  comparisons per run, all lane masks, five rejected calls and alias handling.
  These counts cover tested finite dyadic inputs, not every floating-point
  case, arbitrary shaders or performance.
- 101 malformed/unsupported controls are rejected before generation.
- ARM64 iOS 18 compilation and static archiving pass; the owned kernel archive
  is 2,416 bytes. No ARM64 execution or signed app delivery is claimed.
- Final build/run diagnostic logs are empty with `-Wall -Wextra -Werror`.
  v1's missing resource-layout dependency is retained as a failed attempt;
  the adapter now rejects that path explicitly. v2 passes with helper warnings;
  v3 annotates intentionally unused generated helpers without disabling warnings.
- Current sources, upstream pins and artifacts are rehashed into evidence.json.
  Tests were not repeated merely for this final seal.

Proof receipt SHA-256:
`3f248c0c5a161ce43ac1781f551f5c25b44dbefe3bb6bb2a612166fe7e83a170`.
Aggregate evidence SHA-256:
`244403fe13453281c4102915554b2cbbf01801bc56f154e2bd73792b00601a8a`.

Reproduce in the sole build lane, using a fresh output:

```sh
python3 Scripts/check_jsnow_cems_offline_shader.py \
  --output Reports/local/jsnow-cems-20261201/offline-shader-NEXT
```

Prepare an input matching the explicit profile:

```sh
python3 Scripts/prepare_jsnow_cems_shader.py \
  --input path/to/supported.spv --output path/to/fresh-candidate --compile-ios
```

## Remaining boundary

The iOS object has no undefined compiler/loader symbols. All generation and
compilation happened on this Mac. This establishes a way to reuse selected
CEMS compiler work without its Linux live-compilation path; it establishes no
power advantage over Metal, GTA shader support, game frame or FPS result.

Real game use still needs actual shader/resource coverage, graphics integration
and a legitimate signed-code delivery route. No default worker/player registry,
original game, account data or phone build changed. Original GTA startup still
stops at BinkStartAsyncThread. All five delivery areas and final phone targets
remain open. This static candidate is not a signed app or a playable package.

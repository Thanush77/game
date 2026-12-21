# Continuous movement collision queries

12 December 2026. Component implementation, not playable GTA or a phone result.

A line test asks whether a thin line hits a wall. A moving character or vehicle
also has width. This change supplies a continuous sphere query: given a start,
end and radius, find the first nominal geometric contact along the entire path.
It does not move a game entity, decide its response, or implement GTA driving.

## Implemented

- `World::sweepSphere` in `Experiments/ProvingGround/sim/collision_world.cpp`,
  using the existing immutable authored-collision payload and BVH.
- Nominal triangles, spheres, capsules, skew/mirrored boxes and finite cylinders.
  Triangles include faces, edges and vertices. Boxes have rounded swept edges
  and corners; an expanded AABB alone is not accepted as a physical hit.
- Sphere/capsule roots use a closest-line-point discriminant and stable roots
  to avoid a demonstrated long-path false-hit risk. This does not depend on
  ARM64 having wider `long double` arithmetic.
- Finite cylinder contact uses its convex squared-distance function: locate
  the path minimum and then the first radius crossing. Each search is bounded
  to 96 iterations or adjacent representable time values. This is numerical
  geometry, not a bit-exact RAGE algorithm or physical solver.
- The BVH prunes travel beyond the nearest known contact. Full-scan verification
  retains the complete candidate interval, providing a check on that pruning.
- `jsc_world_sphere_sweep` exposes the result through the existing 72-byte C hit
  structure. The bridge copies inputs before clearing output, including valid
  overlapping caller storage; failures clear output and retain explicit errors.

Coordinates remain source metres, Z up. Radius profile is `[1e-6, 1e12]` metres;
smaller radii explicitly reject rather than permit underflow-scale queries.
Stationary overlap is supported. Initial touch/overlap has fraction zero; it
provides no penetration depth. Normals point from the nominal solid toward the
sphere. Inside a solid, the deterministic fallback normal is not a recovery
direction. Margins and RAGE masks/layer selection are not inferred or applied.

## Verification

Final evidence: `Reports/local/hallow-sphere-sweep-20261212/qualification-v3/receipt.json`.
SHA-256: `4cbc459086bb62257111cc47ec0d3b81f5e7658fac7677dbb8c584c254657940`.

- O1 ASan/UBSan and O3 optimized analytic programs each pass 15,873 assertions,
  including 2,560 deterministic paths checked against an independent convex
  distance-minimization/first-crossing oracle. These are geometry assertions,
  not game or frame counts.
- Literal cases cover face/edge/vertex/cap/rim contact, rounded-box misses,
  tangent/endpoint/stationary/initial overlap, degenerate triangles/capsules,
  rotated/skew shapes, long travel, nearest-hit/tie identity and rejected input.
- Existing segment checks: 231 assertions. Existing Python collision reader:
  11 cases. C ABI: 30 assertions, including rejection and alias handling.
- All 3,072 retained authored-data paths match indexed/full-scan/C results.
  The layers stay separate; no RAGE layer-selection behavior is claimed.

| Retained resource | Shapes | Queries | Hits | Final narrow-phase tests |
|---|---:|---:|---:|---:|
| dt1_00_0.ybn | 15,563 | 1,024 | 753 | 30,119 |
| hi@dt1_00_0.ybn | 13,340 | 1,024 | 588 | 46,899 |
| ma@dt1_00_0.ybn | 1,719 | 1,024 | 609 | 6,988 |

Nearest-hit BVH pruning reduces narrow-phase tests from 127,425 in v2 to 84,006
in v3 on those same input paths: 34.1% fewer. These are query-work counts, not a
34.1% whole-app speedup or a phone CPU/GPU measurement. Iterative work inside a
cylinder query is not separately represented by the primitive-test counter.

Swift executes literal contact and rejection through the actual C bridge on
the Mac. C/C++ and the C layout fixture compile for ARM64 iOS; the Swift caller
imports/typechecks separately. No complete app link, install or phone execution
was performed. Final source, retained-input and artifact hashes were rechecked.

Earlier evidence remains retained: the initial missing-symbol failure, one
fixture initializer-type correction, cylinder unsupported rejection, and a
small-radius rejection test failing before the numeric profile was added.
v1 explicitly rejected 11 cylinder-reaching paths; v2/v3 implement those queries
and agree with the full scan. No obstacle was silently discarded to pass.

Reproduce, only on the free build lane, into a fresh directory:

```sh
python3 Scripts/check_jsnow_sphere_sweep.py \
  --output Reports/local/hallow-sphere-sweep-20261212/qualification-NEXT
```

## Remaining gameplay boundary

This closes the continuous nominal sphere-query subtask of the prepared-world
collision dependency. It supplies neither a whole-character capsule controller
nor a vehicle rigid-body/contact solver. Original behavior, filters, contact
margins, suspension/friction/damage, actors/animations, world coverage and saves
still require their correctly specified implementation and integration.

The selected route remains prepared graphics plus live behavior inside HALLOW,
with Telegram content/saves. Original EXE recovery remains parked. No generic
controller, test world or scenery inspection is relabelled GTA.

The first substantive missing dependency is still the actual GTA behavior
implementation/reference contract described in
`JSNOW-PREPARED-GTA-BEHAVIOR-20261212.md`. Its semantics cannot be established
from the inspected tuning/tree values alone. Consequently this work does not
enable GTA Play, complete B0/B1, or qualify 120 FPS, <=10% phone workload or a
five-hour thermal session. No source game file, protection or account was changed.

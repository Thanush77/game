# Original GTA collision preparation and runtime queries

11 December 2026. This implements the collision dependency of the prepared-world
provider in JSNOW-GTA-EXECUTION-PLAN-20261210.md. The creator has authorized
continuing implementation without another design/permission round. Codex works
in the existing dirty project branch; no checkout, commit, cleanup or push.

**Goal:** use the original block's authored collision solids for bounded native
ground/visibility/impact queries. This is a required input to characters,
vehicles and combat, not an implementation of those complete GTA systems.

**Architecture:** decode the three already cached, plain YBN43 resources from
the source-bound dt1_00 archive. Preserve primitives and their provenance rather
than using visible triangles as physical geometry. Build a deterministic flat
BVH once on the Mac. A portable C++ consumer validates and queries that payload
without rebuilding the tree or scanning the whole block per query.

**Stack:** existing Python RPF/Resource reader; original C++17 native consumer;
standard-library tests and a sanitizer harness. No new service or dependency.

## Design decisions

- Use original collision data. Visible-mesh collision would miss invisible
  barriers and use decorative surfaces; the generic test-world rules would
  supply different gameplay. Re-running the original EXE is a separate lane.
- Admit Composite, Geometry and GeometryBVH records, with triangle, sphere,
  capsule, box and cylinder polygons. Unknown types, invalid references,
  unsupported transforms and malformed data stop explicitly.
- Follow the pinned CodeWalker layout; independently implement reading and
  analytic segment intersections. Retain material bits, margins, child flags
  and raw polygon bytes. Queries initially inspect nominal solids, unfiltered;
  RAGE collision masks, contact margins and physical response are not inferred.
- Keep source coordinates in metres, Z up. No visual inches/Y-up conversion
  occurs in the collision reader. Future integration must convert once at its
  boundary and provide original population/vehicle/actor behavior separately.
- The BVH changes search cost, not game behavior or the number of game ticks.
  It does not establish the <=10% phone or five-hour thermal targets. Current
  ~48% GPU scene cost requires separate measured rendering work.

## Files and checks

- [x] `Tests/test_jsnow_collision.py`: source-built YBN layout fixtures with
  literal expected coordinates, flags/materials and rejected pointer/count/
  version/type/cycle/transform/primitive cases. Observe failure first.
- [x] `jsnow/Bakery/rpf_collision.py`: `collision_shapes(Resource)` returns
  source-bound decoded nodes/polygons; `prepare_collision(...)` packs stable
  nominal primitives and a deterministic BVH. No partial-success collision.
- [x] `Experiments/ProvingGround/sim/collision_world.h/.cpp`: immutable native
  load and segment query API. Return hit fraction, normal and original polygon
  identity; expose actual tested primitive counts. No clock, network or GPU.
- [x] `Tests/JSNOWCollisionTests.cpp`: analytic literal hit/miss/inside/tangent/
  endpoint/parallel cases, nearest-hit selection, malformed payload rejection,
  and BVH versus a full scan over the same primitives. Observe failure first.
- [x] `Scripts/prepare_hallow_gta_collision.py`: re-read existing verified
  Telegram ranges, select exactly one plain archive, decode named YBN inputs,
  output private binary/metadata and a source/code/output receipt. Never enable
  GTA Play or modify originals. Keep independent collision layers separate.
- [x] Execute the actual three-resource preparation; query original collision
  geometry with the native consumer. Retain every failure and compare indexed
  queries against full scans. Check native ARM64 iOS compilation separately.
- [x] Update the preparation checklist and Codex coordination section with
  actual results, missing gameplay behavior and unchanged performance gates.

## 12 December continuation

The original three plain resources now produce 30,622 nominal solids in
2,797,872 binary bytes. All 3,072 source-bound query samples match the native
full scan exactly, including original polygon identity and normals. This
qualifies the index/consumer boundary, not the game's physical response.
The separate source collision layers have not been assigned RAGE selection
semantics and must not be blindly merged into a qualified GTA world.

Added `collision_world_c.h/.cpp` so Swift can own and query the validated
immutable world. Eighteen C ABI checks cover actual byte ownership, literal
geometry, rejected/null/nonfinite inputs and bounded error output. The Swift
consumer runs the same 3,072 queries on the Mac. ARM64 iOS C/C++ compilation,
the static archive and Swift import/typecheck pass separately. There is no
new app integration, phone gameplay, character/vehicle solver or FPS/heat
qualification. Evidence: `Reports/local/hallow-gta-collision-20261212/`.

The next boundary is a correctly sourced GTA behavior provider and actor
integration, as detailed in `JSNOW-PREPARED-GTA-BEHAVIOR-20261212.md`.

## Review focus

1. Primitive polygons must never disappear behind a triangle-only success.
2. Composite transforms, source units and local geometry centres must compose.
3. Original material/flag records must survive; no guessed collision filtering.
4. Corrupt BVH topology/bounds must reject before runtime access.
5. Accelerated queries must match full scans, including starts inside solids.

The existing project has many historical tests requiring deleted artifacts.
Run focused relevant regression suites; a full-repository green claim is not
part of this change. One build at a time and no phone operation until needed.

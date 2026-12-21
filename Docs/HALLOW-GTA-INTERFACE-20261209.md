# New stored-view HALLOW and the existing GTA upload

9 December 2026. Continuation requested by the creator after reading
`Scripts/HALLOW-GAME-INTERFACE.md`. The new stored-view engine is the selected
integration point. Earlier negative neural trials and Windows startup traces
are retained as history; neither is the runtime used by this interface.

## Current continuation: shared texture inheritance resolved from original data

The iPhone remained reachable over Wi-Fi. Through the installed HALLOW and
existing Telegram account, bounded reads recovered three shared directory
windows (196,608 bytes), the original shared manifest/parent metadata payloads
(21,258 bytes), and five linked texture-file payloads (18,142,521 bytes). Source
range hashes match on the phone and Mac. These are requested/recovered payload
sizes, not measured network-transfer totals. No whole shared archive was fetched.

The original `gtxd.ymt` supplies 2,983 parent links; its manifest adds 367 HD
bindings to the eight local bindings. The bounded RBF0 reader supports the
reached structure/byte-string profile, with length/descriptor/tree/name bounds,
conflicting-parent rejection and cycle checks. Other RBF record types stop.
Actual links establish `dt1_00_grnd` → `downtownrd` → `globalroads`,
`dt1_00_glue` → `downtownrd`, and `dt1_00_cablemesh` → `globalcable`.
The exporter reads these original relationships and follows ordered base/parent
and HD dictionary chains; it still does not search unrelated textures by name.
This covers the recovered base-game metadata, not all possible DLC/update rules.

Current artifacts: `downtown-static-block-v8/` and `downtown-import-v3/`.

| Measure | Earlier v3 | Intermediate v7 | Current v8 |
|---|---:|---:|---:|
| Diffuse-bound material records |36|59|90|
| Unresolved material records |68|45|14|
| Original placed mesh nodes |113|113|113|
| Original triangles |125,858|125,858|125,858|

The 90 bindings comprise 44 manifest-bound HD selections, 26 base-dictionary
selections, ten original embedded pointers and ten parent-dictionary selections.
51 distinct diffuse images decode and 38 are selected. The actual generic
importer accepts all 104 material groups, including 90 textured groups. Its
two-point inspection route remains a diagnostic fixture. No baked GTA cells,
Play package, interactive title state or original shader-equivalence proof follows.

The remaining 14 material records are now identified against shader-definition
names in the unchanged, hash-verified `common.rpf` directory: four
`terrain_cb_w_4lyr_pxm`, three `terrain_cb_w_4lyr_pxm_spm`, five `cable`, and two
`normal_spec` references to `im_freeway_barrier001` with no archetype dictionary.
The cable materials must not be treated as missing diffuse images: their actual
shader logic is required. Likewise, assigning one texture cannot reproduce a
four-layer terrain shader. Existing diffuse bindings also leave normal/specular,
render-state and lighting equivalence unproven. Five local HD dictionaries and
484 selected placement entities remain outside the recovered subset.

51 focused regressions and final artifact/source-hash checks pass. The aggregate
is `session-result-v5.json`; current detailed receipts are
`downtown-static-block-v8/receipt.json`, `downtown-import-v3/receipt.json`, and
`continuation-checks-v3/{receipt,artifact-checks,material-boundary}.json`.
Original game/account/save data are preserved; no app rebuild was needed. Device
use was exclusively source intake. No GTA phone frame, interactive gameplay,
120-FPS/<=10% workload or extended low-heat result is claimed. Next implement
only understood original shader/material behavior, then missing world objects
and actual title rules/actors/collision/audio/saves. The following stages are history.

## Earlier continuation: original bindings and the real scene importer

The original game records now identify which texture dictionaries the selected
buildings use. This replaces the earlier broad search, which could confuse
same-named images from different files. All 39 local drawables have original
base-archetype records. The exporter re-reads the verified source YTYP data and
compares the actual records; editing a derived receipt cannot silently change
the chosen asset or dictionary. Across 33 metadata resources, 3,239 unique base
archetypes are cataloged and 196 specialized archetypes remain explicitly
unsupported. Those totals do not mean the entire city or its behavior is ready.

Texture references now resolve through actual embedded object pointers or the
archetype's exact dictionary. The original block manifest supplies 8 HD bindings.
`rpf_manifest.py` reads the bounded PSO section map, schema, array and fixed-name
profile; the pointer uses independently big-endian 32-bit words, not a swapped
64-bit integer. Original asset-type storage bytes are retained without claiming
game behavior from them. Source format references and blob IDs are recorded in
`dependency-format-references-v1/references.json`. The lookup order is checked
against the primary [renderer](https://github.com/dexyfex/CodeWalker/blob/master/CodeWalker/Rendering/Renderer.cs#L3716)
and [manifest data structures](https://github.com/dexyfex/CodeWalker/blob/master/CodeWalker.Core/GameFiles/MetaTypes/PsoTypes.cs#L16315).
These are implementation references, not independent validation of GTA visual parity.

Current source-bound output: `downtown-static-block-v7/`.

| Measure | Earlier v3 | Current v7 |
|---|---:|---:|
| Original drawable resources |39|39|
| Placed mesh nodes |113|113|
| Triangles |125,858|125,858|
| Materials with a diagnostic diffuse binding |36|59|
| Unresolved material records |68|45|

Of the 59 current bindings, 23 use original HD manifest links, 26 use their base
YTD and 10 use actual embedded texture pointers. The 45 unresolved records are
33 shared/parent/resident dictionary lookups plus 12 requiring the original
multi-layer shader logic. 37 unique diffuse images decode, but only 28 distinct
images are selected by these scoped bindings; decoding an image does not prove
that every building should use it. HD dictionaries absent from the recovered
block remain missing; unrelated same-named images are not promoted as substitutes.
Original lighting, normal/specular maps, palette effects and blend/render states
are still outside this diagnostic diffuse export.

The real `scene_bake.import_area` now imports the 113-node/125,858-triangle subset
into 104 material groups, 59 textured. Its import-only dependency failure was
caused by eager `trimesh`/`mitsuba` imports in `scene_load.py`; moving those
imports to the functions that need them keeps rendering behavior while allowing
the geometry/material importer to run without a path tracer installed.
`downtown-import-v2/` uses an explicitly diagnostic two-point inspection route
to exercise the unchanged importer. It is not navigability, collision, free
camera coverage, GTA title behavior, baked cells or an enabled Play package.

Validation includes 45 focused regressions and actual output checks: original
and output hashes match; every mesh/material binding is source-scoped; all 113
nodes and 59 image references remain valid; the importer preserves 125,858
triangles. Owned fixtures independently check transforms, UV/alpha, PSO pointer
word order, bounds/schema rejection and edited catalog/hash rejection. The
first YMF exporter attempt (v5) rejected incorrectly transcribed decimal schema
IDs. Its incomplete receipt is retained; corrected IDs also have an independent
case-sensitive spelling/hash check. v6 retained an ambiguous byte-sized type
field; v7 preserves its complete original storage bytes instead. This is why
the current version is v7, rather than the earlier successful intermediate.

Receipts under `Reports/local/hallow-gta-interface-20261209/`:

- `downtown-archetypes-v1/receipt.json`: original YTYP catalogs/bindings.
- `downtown-static-block-v7/receipt.json`: current original static export.
- `downtown-import-v2/receipt.json`: actual generic importer result.
- `continuation-checks-v2/`: regressions and final artifact checks.
- `session-result-v4.json`: aggregate receipt hashes and remaining boundaries.

No phone operation or multi-core build was needed for this continuation.
Original game, account and saves remain unchanged. Next resolve the actual
shared/parent texture dictionaries and original multi-layer shaders, then the
484 unmatched selected placement entities and live player/vehicle, collision,
actors, audio and persistent title rules. The stored-view runtime does not
provide those GTA behaviors just by accepting its geometry. GTA gameplay,
maximum-settings equivalence, 120 FPS, <=10% phone workload and sustained low heat
remain unqualified. The following earlier sections are history.

## Live continuation after the creator reconnects the iPhone

### Later continuation: original Downtown block recovered and placed

The creator says start, then requests Wi-Fi device access. CoreDevice confirms
the existing pairing uses `localNetwork`; the Mac reports AC power. The new
range-reader Release build is signed and installed under the same app identity,
retaining the Telegram account. It reads bounded logical ranges across upload
parts, checks the exact account/message/document size and TDLib's contiguous
downloaded prefix, and hashes the recovered bytes. Aggregate download counters
or sparse-file size cannot substitute for that prefix check. Requests are
limited to 8 MiB per range / 32 MiB per run. These are source reads, not gameplay.

Fresh live source receipts recover 23 archive headers, four Downtown nested
directory windows, selected model/map resources, the 1,292,288-byte Downtown
metadata archive and the 11,954,688-byte `dt1_00.rpf` block. Overlapping recovered
ranges must agree byte for byte. The two complete nested archives are still
bounded ranges of the original Telegram `x64i.rpf`; the whole title was not
downloaded. Requested/recovered byte counts are not measured network throughput.

Three Downtown directories initially stop at their NG directory format. Reusing
the previously qualified `rpf_ng` research loader with the exact unchanged
owned executable and verified format-reference fingerprints reads them. No
new cipher, game patch or protection-code bypass was added. Format material
stays in memory; only its existing non-secret provenance is reported, and it is
not bundled into HALLOW. The metadata directory contains 190 YMAP and 33 YTYP
files. Commercial distribution of this private research input is not established.

`rpf_map.py` decodes the bounded YMAP2 Meta/CMapData/CEntityDef profile against
the recorded schema keys/sizes. Three original maps contain 523 placement
records; 39 match exact drawable basenames in the recovered block. Positions,
rotations, scales, LOD/parent metadata and original resource hashes are retained.
The first diagnostic incorrectly required parent indices to fit the current
map. The primary reader shows cross-map parents; v2 preserves the original
indices without inventing links. The optional encrypted-strings block is not
read or interpreted; its presence does not encrypt numeric placement records.

The existing static drawable reader now admits standalone YDR165 roots while
retaining YDD behavior. All 39 original block drawables export: 113 meshes,
125,858 triangles and 113 placed mesh nodes. Embedded texture-dictionary
support and explicit name selection preserve supported BC1/2/3 blocks; 37
diffuse images decode with Pillow 11.1.0. Unknown/unused texture formats are
cataloged without pretending to decode them. Resource-local material addresses
are namespaced by source file to prevent cross-file address collisions.

The current artifact is `downtown-static-block-v3/placed-static-subset.gltf`.
It has **no route, baked cells or Play package**. Its diffuse material mapping
is diagnostic: 68 material records still lack an unambiguous diffuse image or
need their original multi-layer shader behavior. There are 484 unmatched
placement entities in the three-map selection; this is not the complete block
population, city, or original GTA simulation. No maximum-settings equivalence,
GTA gameplay, 120-FPS GTA run, <=10% phone workload or sustained heat result
is claimed. Real iPhone CPU/GPU processing and temporary source caches remain.

Validation: 42 Swift range/manifest/read success and rejection checks; 25 Python
regressions for range provenance/gaps, YDR/YDD buffers, texture selection,
placement layouts, quaternion/axis transforms and glTF conversion. Independent
inspection of the generated artifact checks all 113 mesh/material source
bindings, 113 placed nodes and 36 image references. The v1 exporter failed on
an incorrect material member name; it is preserved as incomplete. v3 is the
current source-bound output. The earlier map and export attempts are retained.

Current receipts under `Reports/local/hallow-gta-interface-20261209/`:

- `range-intake-build-v1/receipt.json`: signed and installed update.
- `world-headers-live-v1/`, `downtown-index-live-v1/`,
  `downtown-resources-live-v1/`, `downtown-placements-live-v1/`,
  `downtown-metadata-live-v1/`, `downtown-block-live-v1/`: actual source reads.
- `downtown-index-plan-v3/inventory.json`: verified directory/format discovery.
- `downtown-placements-decoded-v2/receipt.json`: original map records.
- `downtown-static-block-v3/receipt.json`: placed diagnostic glTF, source/output hashes.
- `continuation-checks-v1/receipt.json`: final regressions and artifact binding checks.

Next: resolve the actual YTYP asset/dictionary dependencies and original material
semantics, then qualify a complete area against reference images before baking.
Live player/vehicle behavior, collision, actors/audio and persistent title state
are separate requirements. Generic ow_sim behavior or a route through these
meshes cannot establish real GTA gameplay.

The following earlier live-intake narrative is retained as history.

The corrected Release update is now signed, installed and running on the same
app identity. The existing Telegram session signed in without a new login.
`live-intake-v2/receipt.json` verifies all 199 files / 202 message parts and
recovers common.rpf (27,703,808 bytes) plus x64a.rpf (44,112,896 bytes).
Both device hashes and the USB copies match the earlier original source hashes;
TDLib reported neither selected file already completely cached before its read.
The account, original files and saves are retained. No game was executed.

The first live attempt exposed a real permissions error: developer copy-to
created a readable input directory which the app could not use for new output.
The fix keeps request/manifest inputs under Documents/GTAIntake and creates
all results under the separate app-owned Documents/GTAIntakeOutput. The second
build/install/live read passes that device regression. The first attempt's
console and interrupted polling receipt are retained under live-intake-v1.

`live-geometry-binding-v1/receipt.json` binds the newly recovered x64a.rpf to the
existing static glTF export by exact archive and output hashes; another geometry
conversion was not needed. A source-directory inventory finds no .ymap or .ytyp
placement files in these two archives. The exported drawable-local meshes cannot
establish the original city/street placement without additional world inputs.
The playable GTA area and title behavior remain unimplemented. These source
recovery files and TDLib downloads also consume real temporary phone storage;
this intake is not a final phone-storage qualification.

## What was checked directly

The iPhone was initially connected. Its installed `local.drive.uitests.xctrunner`
app is JSNOW Cells, whose `-hallow2` screen supplies the new Telegram flow.
Its copied index contains 476 stored-view files: brutal 243, openworld 182,
sponza-area 14, sponza 37. It contains no GTA stored-view package. This index
copy is local app metadata, not a new live check of Telegram availability.

The copied Sponza-area device result has 6,399 displayed frames over 53.4032 s,
119.9702 presentations/s, one late interval, 4.7369 ms mean GPU time,
0.56804 GPU busy share, 0.03914 CPU share across all cores, and thermal state
0 at both endpoints. These are scene-run results, not GTA or five-hour evidence.
In particular the measured GPU busy share is above the requested 10% target.

The archived original GTA manifest contains 199 files and 202 message parts.
The new app previously only addressed its own named stored-view packages.

## Implemented bridge

`Sources/GTAIntake.swift` validates the existing GTA manifest, account, message
identities, complete contiguous parts, document sizes and two source archives.
`Telegram.swift` now has a `-gta-intake` mode that uses the app's own TDLib
session. It resolves all manifest parts, downloads only common.rpf and x64a.rpf,
and checks their SHA-256 hashes against the earlier own-account source recovery.
It sends no Telegram messages, deletes no remote files, and preserves login,
game and save data. It keeps title readiness false. Download cache hits are
reported; cached data is not claimed to be a fresh network transfer.

The independent Swift contract executable passed 25 success/rejection checks.
A Release ARM64 app build succeeded, and the update was signed using its
existing bundle identity/profile. The current profile expires
2026-12-10 06:07:06 UTC. The first destination-ID build attempt failed; the
generic iOS build succeeded. Existing importer/deprecation warnings are kept
in the log. Signature verification passed. Installation then failed because
the iPhone had disconnected; no new live GTA read or app installation is claimed.

The cached signed update is recorded by `intake-v1/signed-build.json`. Once
installed and the phone is unlocked, the reproducible intake command is:

```sh
python3 Scripts/run_hallow_stored_gta_intake.py \
  --output Reports/local/hallow-gta-interface-20261209/live-intake-NEXT
```

This developer command uses the existing private manifest, verifies the signed-in
account, and retrieves the two checked archives for Mac preparation. It is not
a shipping user step. `Experiments/JSNOWCells/assemble_sources.py` updates the
combined Swift source without deleting the Data folder. Do not invoke
`prepare_app.sh` merely to assemble sources: that historical helper resets Data.

## Actual GTA assets connected to glTF

`Scripts/export_jsnow_gta_static_gltf.py` reuses the supported original RPF/YDD
readers. From the hash-bound x64a.rpf it exported 64 LOD-0 static meshes,
18,543 vertices and 22,374 triangles from models/farlods.ydd into geometry.gltf
and geometry.bin. It converts the drawable-local axes, preserves triangle
indices and buffer identities, and records original colour bytes as a custom
attribute whose final shader interpretation remains unresolved. Source zero
normals are reported and omitted from the standard NORMAL accessor so a consumer
can derive face normals; they are not passed off as valid original shading.
Four independent geometry/rejection regressions passed, including that case.
The actual export initially rejected zero normals; this informed that explicit
geometry-only output policy. No original archive was modified.

The output deliberately has no area.gltf or route.json: the original scene's
instance placements, materials/textures and title rules have not been supplied.
It is a concrete asset conversion into the new interface's format, not a
playable GTA neighbourhood or game frame. Source-unit scaling is an explicit
argument and still requires scene-level verification.

```sh
python3 Scripts/export_jsnow_gta_static_gltf.py \
  --archive Reports/local/jsnow-bakery-20261110/base-archives-live-v1/Source/x64a.rpf \
  --expected-sha256 1738c8481fb46c31439ca112e937953de69bbd135c1a50baea04b1d1a5f3dd31 \
  --source-units-per-metre 1 --resource models/farlods.ydd --lod 0 \
  --output Reports/local/hallow-gta-interface-20261209/static-assets-NEXT
```

## Remaining delivery order

1. Reconnect/unlock the phone, install the signed same-identity update, and
   complete the authenticated live intake; retain the new receipt.
2. Read a bounded original GTA area's actual placements and resolve its
   materials/texture references. Only then create AREA/area.gltf and a valid route.
   The currently decoded distant meshes alone do not describe a street or city.
3. Run that area through import/lattice/cells/package/check/stream, retaining
   image comparisons and explicit supported coverage. A route-rendering run
   remains distinct from freely controlled GTA gameplay.
4. Supply actual title behavior: player state, vehicles, interactions, missions,
   input, audio and persistent saves, or clearly specify a separately accepted
   approximation. The generic ow_sim and its test population do not implement GTA.
5. Deliver the qualified package through Telegram and observe interactive
   gameplay in HALLOW. Then qualify quality, true frame production/pacing,
   CPU/GPU workload and a complete five-hour thermal session for that title.

Receipts and copied phone results:
`Reports/local/hallow-gta-interface-20261209/`. The app/storage/scene renderer
are reusable progress. A GTA asset importer and gameplay provider remain
substantial work; this report does not classify them as a finished game.

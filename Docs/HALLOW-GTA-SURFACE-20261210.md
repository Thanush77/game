# GTA static area on the surface-light path

## Telegram source recovery and scenery dependencies — 10 December

The creator clarified that the target is GTA 5 itself with the original game
rules and state, not a lookalike simulation. The original state provider remains
unconnected; the scenery work below does not close that requirement.

Two Telegram range reads initially failed because the local cache path reported
by TDLib could not be opened. A same-identity signed HALLOW update first retried
a moved path; the same failure remained. The second update adds a guarded cache
recovery: it checks the file's ID, size, absent local path, download capability
and complete remote copy before asking TDLib to reset its local cache record.
It then redownloads the requested range, rechecks its contiguous availability,
and hashes the bytes. TDLib documents [deleteFile as removing a local cache
file](https://core.telegram.org/tdlib/docs/classtd_1_1td__api_1_1delete_file.html)
and [downloadFile as downloading from the cloud](https://core.telegram.org/tdlib/docs/classtd_1_1td__api_1_1download_file.html).
46 local success/rejection checks pass. The updated app was installed over the
same bundle ID; it recovered two requested ranges totalling 104,326 bytes, and
host and device hashes matched. A separate 210,147-byte texture range was also
recovered and hash checked. No Telegram messages were sent or source game files
modified. Receipts: `missing-scenery-live-v1/` and `-v2/` preserve the failed
attempts, `missing-scenery-live-v3/` and `scenery-texture-live-v1/` the successful
reads, under `Reports/local/hallow-gta-surface-20261210/`.
The device receipt records successful bytes, not which recovery branch ran;
it does not independently prove that `deleteFile` was called.

Three original, unencrypted drawable dictionaries now have standalone
source-bound placement exports: eight source placements, 16 mesh nodes and
6,144 triangles, with `scenery-dictionary-v1/` through `-v3/` receipts. They
are inspection artifacts with unresolved original materials and LOD hierarchy;
they have not been merged into the street, uploaded as a playable package, or
shown as GTA gameplay. Original missions, physics, characters, vehicles, saves,
visual equivalence, 120 FPS, phone workload and sustained heat are not proven.
The two original texture dictionaries contain five and seven catalogued images.
Fresh v4–v6 inspection exports bind their original archetype dictionaries and
admit diffuse images for all16 mesh groups, without claiming original shader
equivalence. The generic importer accepts all6,144 triangles and all16 textured
groups; `scenery-dictionary-import-summary-v1.json` seals the result. Correct
LOD hierarchy and a playable GTA state provider remain open, so these exports
have not been merged into the displayed street or shipped as a game.

## 20-metre inspection route — 10 December continuation

The earlier 484 unmatched placements represent 56 distinct archetype hashes.
The existing downtown metadata identifies only eight of those placements;
their original records reference three drawable dictionaries whose entries are
identified in the existing inventory. The other 476 placements have no base
archetype in that catalog. This accounting does not resolve or recover them.

`Scripts/plan_hallow_surface_walk.py` samples the original imported mesh for
floors, steps and a few body-height obstruction rays. Four candidate directions
stop after 4, 5, 7 and 20 metres. The longest is used to make a fresh 261-pose
inspection route and refresh the seven probe sets. The geometry is incomplete;
the discrete samples do not prove swept collision, correct original GTA
navigation or an unobstructed whole path. No original source data were changed.

`walk-diagnostic-v1/work/gta-walk-diagnostic-v1.stream` has 111 of 111 regions
matching their hashes and occupies 45,712,107 bytes including its files. The
existing sanitizer-built shared-world smoke program loads its eight road points
and the same 125,858-triangle mesh; the isolated and generic-population checks
pass. This is not GTA's simulation. A two-view, four-sample diagnostic against
our own path tracer scores 10.30/255, above the 6.0 gate. The two chosen views
are very close together; this is not a visual assessment of the full route or
the original PC game. Its package has not been uploaded or run on a phone.

The candidate planner has four passing synthetic geometry tests, including a
wall and missing floor. Its source and output are linked in
`Reports/local/hallow-gta-surface-20261210/walk-candidates-v1/receipt.json`
and `walk-diagnostic-v1/receipt.json`. Full GTA gameplay, its game-specific
actors, vehicles, missions and persistent world, visual parity, 120 FPS,
phone workload and five-hour thermal results remain unverified.

10 December 2026. This work connects the earlier GTA source-bound static
import to the newer surface-light engine. It is a diagnostic area, not a
representation of GTA's complete world or gameplay.

The previous import was rechecked against its receipt before copying it into a
fresh preparation directory. The imported subset contains 125,858 triangles
in 104 material groups; 90 have recovered diffuse bindings and 14 remain
unresolved. The seven surface tiles cover those same triangles. An offline
Mac bake used 35 cm atlas texels and 16 rays. The resulting split-light
package contains 111 hash-verified streamed regions and seven tiles; all
files together occupy 45,667,978 bytes. Its eight road samples come from the
existing one-metre diagnostic camera route and are not GTA navigation.

Artifact and receipts:
`Reports/local/hallow-gta-surface-20261210/downtown-diagnostic-v1/`.
The newly packaged scene includes the shared test-world's generic actors and
rules. It does not provide original GTA missions, physics, cars, characters,
controls, saves, complete geometry or original material/shader behavior.
It has not been installed, displayed or timed on the iPhone. An initial
two-view, 4-spp diagnostic comparison against the same scene's path tracer
gave mean absolute error 8.41/255, above the 6.0 target. That reduced-sample
check is not final qualification, and it showed that the inspection camera
was only about 0.29 m above the source road. A second diagnostic derives an
eye position 64 inches above that road from the original triangles, refreshes
all seven lighting-probe sets and re-packages the scene. All 111 regions match
their hashes. Its two-view, 4-spp check gives 10.66/255 against the same 6.0
target, so visual quality remains open; the two samples cover only the one-metre
diagnostic route. This comparison is against our own path tracer, not GTA's PC
output. The geometry remains incomplete. No GTA FPS, chip-usage or sustained
thermal result is claimed here.

The packaging fix preserves the previous 40-pose road stride for long routes.
For shorter moving routes it supplies eight interpolated samples, which the
shared simulator requires. Empty, non-finite or stationary routes fail
explicitly. `Tests/test_scene_route_sampling.py` checks both cases.

The shared C++ simulator successfully initialized the actual static-area mesh
and performed 60 idle steps followed by one explicit player action in an
isolated population, with ASan/UBSan. A separate run initialized the full
generic test population. The first test incorrectly assumed the aggregate
attack counter excluded NPC attacks; that failed attempt is retained. Neither
run represents GTA rules or phone gameplay. The floor-aligned package also
initializes and completes the same isolated and full-population checks; its
evidence is `Reports/local/hallow-gta-surface-20261210/shared-world-v3/`.

The merged surface free-play path now selects explicit player controls instead
of automatically firing the shared test-world player's attacks. Its manual
mode uses surface collision and free-play camera positioning; touch Jump is
connected. A generic iOS Release build succeeded; it was not installed or
tested on the device. The recorded benchmark path remains automatic for comparison.
This control work does not provide a GTA state engine.

Next requirements for GTA gameplay remain: source-bound coverage for the
missing area objects and material semantics; a workable area and collision
route; GTA-specific or clearly approximate live rules, actors, vehicles and
state persistence; package delivery and on-device qualification. The 120 FPS,
chip workload and five-hour thermal goals require a measured interactive run.

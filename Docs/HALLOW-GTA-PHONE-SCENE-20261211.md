# Original GTA scenery on the iPhone: inspection lane

11 December 2026. Supports the Invention Plan's original-scene / phone-renderer
dependency. The product target remains HALLOW, Telegram storage, prepared JSNOW
content, original GTA free roam, responsive controls and persistent progress.
120 FPS, low phone workload and five-hour thermal stability remain targets.

## What this lane does

`-inspect-surface` opens a private developer inbox rather than the game library.
It loads the existing seven-tile original-scene package, captures six fixed
320x180 views through the production iOS renderer, then permits touch movement
and looking. Its banner explicitly says that GTA rules are not running.
No generic OW people, combat, particles or carts are added. Action buttons are
hidden. This is scenery inspection, not an original-title gameplay milestone.

The inbox is `Documents/surface-inspection/input`. Runtime output belongs in
the separately app-created `Documents/surface-inspection-results`, including
its bounded region cache. The developer transfer does not qualify Telegram
delivery. The normal HALLOW login, game library and saves stay separate.
Inspection skips save restore/upload, rejects `-telegram`, `-ow`, `-pg`,
`-bench` and `-hallow2`, and provides Exit. No downloaded native code is used.

The first layout incorrectly placed writable output below the transferred
inbox. Real phone launches returned permission-denied while creating that
cache; no successful phone render was inferred. Changing the Mac payload's
permissions and copying again did not resolve it. The revised layout creates
output directly under the app's Documents directory. Runtime directory
creation now reports failure explicitly. Both attempts are retained.

## Additional correctness changes

Frame-summary reads now hold the collector lock even when a presentation
callback is writing. The old nonblocking lock attempt could read mutable
arrays without owning the lock. `Tests/test_hallow_run_stats.py` extracts the
actual production collector and exercises 8,000 concurrent samples with
ThreadSanitizer; both runs pass with no reported race. This does not measure
phone FPS. The snapshot first tries the lock, waits if necessary, and always
owns it while copying. `lockWasBusy` retains the actual initial try result.

Offscreen capture and timing now reject failed Metal command buffers before
using their pixels/times. The Mac surface harness additionally accepts a
camera far plane so the phone's 16,384-inch clipping distance can be compared
with a matching control instead of its previous 1,000,000-inch setting.

## Evidence and remaining boundary

Private evidence is under
`Reports/local/hallow-gta-phone-20261211/scene-v1/`. It retains signed builds,
device transfer/launch results, failed attempts, the source-bound Mac control
and the concurrency test. The transferred input is 113 files / 14,369,675
bytes; it excludes the diagnostic package's generic actor/OW files. Original
source game files are not modified.

The revised signed build loads the real partial scenery on the phone after
its cache is populated: seven tiles, 104 materials, 39 textures, no asset
errors and no missing-tile frames. A 129.90-second static-view sample reports
119.73 displayed FPS, 0.322% late intervals, 20.84 ms worst interval, 3.926 ms
mean GPU time /46.98% GPU busy share, CPU share 2.02% across all cores and
nominal system thermal state throughout. Drawing size is 2868x1320, with
MetalFX disabled and render scale 1. This is scenery, not a title workload;
busy time is not a percentage of peak chip capability or an energy measure.
This short sample does not meet the GPU target or establish five-hour heat.

Six actual iPhone RGB captures (1,036,800 bytes) are compared with the same
package/cameras and a matching 16,384-inch Mac clipping plane. Per-view mean
absolute channel differences are 0.278–0.323, with individual maximum channel
differences up to 217; the images are not byte-identical. Visual inspection
shows a partial roof/walkway, not a complete GTA city. Against the unchanged
internal path-traced reference and masks, phone mean MAE is 8.7457: the 6.0
gate still fails. Neither comparator is a full original-PC visual reference.

The first phone load with an empty region cache exposed another real bug:
`loadAll` treated an empty GPU-upload queue as failure even though region
downloads were still arriving. Its recorded failure has zero loaded assets;
111 verified regions arrive afterward. The next change retries asset loading
as regions arrive, retains the deadline and stops on rejected transfers. The
inspection screen waits off the main thread, leaving its loading UI active;
captures/renderer counters remain on the drawing thread. Its new run ID binds
status and capture metadata, stale captures are removed at launch, and timing
freezes on Exit. Game saves remain outside this inspection lane.

The Mac harness now inserts the production RegionStore as well as SurfaceWorld.
From an empty cache it fetches 111 regions and loads all assets in 0.661 s on
this Mac. Four frames are byte-identical to the warm control; the other two
differ in just three channel values by one level. An attempted strict equality
assertion therefore fails; the source of those tiny differences is not isolated.
Eviction and reload pass. Eight negative cases reject invalid images, wrong digests,
equal-sized corruption, missing regions, corrupted cold transfers, unsafe
region keys, malformed hashes and negative lengths. Original packages remain
unchanged. Cached regions now require their digest, not just an equal length.
The corrected signed Release build also passes the empty-cache phone run.
Its recorded run ID is `77A732B7-258F-4DFE-A33E-DE8E46F39E8C`: 111 freshly
fetched regions /13,244,461 bytes, all seven tiles /104 materials /39 textures,
zero rejected assets and zero missing-tile frames. At 30.94 seconds it reports
119.79 displayed FPS, 46.85% GPU busy share, CPU share 2.03% across all cores,
and nominal system thermal state. This uses local developer-transferred
prepared input, not a live Telegram play session. Manual touch/Exit feedback
has been requested; it is not yet confirmed in the evidence.

The later 123.93-second cold-run snapshot reports 119.795 FPS, 0.276% late
intervals, 29.17 ms worst interval, GPU 4.020 ms mean /5.704 ms p95 /48.15%
busy share, CPU share 2.00% and nominal thermal state. The camera is still at
its initial position. Cold and warm phone captures are byte-identical, and
capture/status run IDs match. These samples measure a static incomplete scene;
they do not demonstrate input responsiveness or the resource cost of gameplay.

Developer reproduction (same identity, no account reset): transfer the prepared
input tree from the evidence's `delivery/` into `Documents/surface-inspection`,
then launch the installed app with explicit arguments:

```
-inspect-surface -pack gta-scene-inspection-streamed -game gta-scene-inspection -only -no-metalfx -render-scale 1 -cold
```

The `-cold` option clears only this inspection game's region cache. Results are
`Documents/surface-inspection-results/{status.json,inspection.json,inspection.rgb}`.
Status and capture must have the same run ID, and status must show the active
inspection stage without failure. A saved capture by itself cannot qualify a
later failed run. Exit closes the inspection; opening HALLOW normally restores
its existing launch flow. This operator procedure is not the intended user flow.

The next actual gameplay dependency is an implemented, validated original GTA
free-roam provider. `Scripts/prepare_hallow_gta.py:workflow_result` explicitly
lists original movement/vehicles, collision/interactions, actors/animation/
NPCs/combat and persistent state as missing. Readable tuning tables and this
scenery do not implement those operations. Complete world dependencies and
original actors also remain required; generic simulations cannot close them.

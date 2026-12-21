# Original GTA scene: renderer loading and image qualification

11 December 2026. This work supports the original-scene and prepared-package
steps in the Invention Plan and JSNOW-GTA-PREPARATION.md. Telegram remains the
storage service; one-time Mac baking is allowed. This does not supply the
missing original GTA free-roam provider or establish phone gameplay.

## Concrete loading fault

The previous production SurfaceWorld failed to finish loading the existing
GTA diagnostic package on this Mac within 60 seconds. The package has seven
tiles, 104 material images and 111 hash-verified regions. A process sample
shows the main thread waiting in loadAll and many surface-loader workers
waiting inside synchronous MTKTextureLoader.newTexture calls. This is
consistent with worker-pool starvation; the sample does not establish an
identical fault on the iPhone.

SurfaceWorld now requests textures through MetalKit's asynchronous API and
releases each caller's dispatch worker. Completion records successful textures
or explicit failures under the existing lock. A grey display placeholder no
longer counts as a loaded material. loadAll returns false for missing/failed
required assets or a timeout. HALLOW stops with a surface-asset error before
advancing/saving further frames when a tile or material load has failed.

Apple documents the asynchronous completion semantics in
[newTexture(data:options:completionHandler:)](https://developer.apple.com/documentation/metalkit/mtktextureloader/newtexture%28data%3Aoptions%3Acompletionhandler%3A%29).
No private API, game-file patch or protection bypass is involved.

## Actual renderer check

Scripts/check_hallow_surface_metal.py inserts the production SurfaceWorld,
ViewCamera and inflation code verbatim into a Mac offscreen harness, recording
their SHA-256 values. Its local RegionStore verifies every region's length
and digest. This adapter does not exercise live Telegram or the iPhone cache.
The Intel-only binary16 adapter is test infrastructure; all 65,536 encodings
match NumPy's finite/infinite conversions or NaN classification. The production
ARM64 Float16 path is unchanged.

The final unsigned and signed iOS Release builds pass. Deep/strict code-signature
verification passes for the same existing bundle identity. Its provisioning
profile expires 17 December 2026 at 06:36 UTC. Existing iOS deprecation and Swift 6
sendability warnings remain; this is not a warning-free build. A source-bound
Mac smoke, compiler success and a signed app are separate from installation
and phone observation. No new app identity or account was created.

The corrected loader's metal-v3 run loads all seven tiles and 104 materials
in 2.52 seconds on this Mac, then renders six selected views. The view draws
contain 62,231–68,263 triangles. These are source-scene rendering observations,
not GTA simulation, FPS results or predicted phone launch times. All 104 image
files loading does not close the 14 unresolved original source bindings.

The final metal-v5 renderer shares immutable texture images by SHA-256 of their
actual bytes. Its 104 material records use 39 GPU texture objects, versus 104
in the controlled pre-sharing renderer. Material flags and draws remain
separate. All six final frames match that control byte-for-byte; a second run
also matches exactly. Evicting every tile releases all live material references;
returning reloads seven tiles /104 materials /39 texture objects. No additional
strong texture cache retains evicted images. These counts do not measure
whole-app memory savings, per-frame GPU use or phone heat.

The first strict sharing comparison failed on a few pixel channels. Repeating
the old renderer reproduced the same instability. Two overlapping tile bounds
have distance zero from the selected eye; their order previously depended on
asynchronous insertion and dictionary order. The renderer now breaks distance
ties by tile name. The controlled pre-sharing source differs only by that same
ordering correction and a diagnostic object-count getter; it is retained as
stable-oracle.swift. The failed comparison and before-fix controls remain in
the evidence directory. This stabilizes the selected draw order; it does not
implement original GTA LOD selection or remove the source coverage gaps.

The orchestration regression's copied CLI now runs under a temporary
coordination root. It still exercises real validation/resume behavior, but
cannot append test claim/release entries to the live build log. The final
22-test isolated run confirms that the live log stays unchanged. Earlier test
entries in that log are retained as history, not concurrent build ownership.

Three negative fixtures pass: invalid image bytes with a matching declared
digest produce one explicit material error; a changed digest and a missing
region reject before rendering. The original package remains byte-identical.
The deliberately mutated local fixtures are not distributable packages.

## Image boundary

The old software-formula check at six views / 64 reference samples measures
8.88/255 mean error. Actual Metal frames measure 8.86 against the same reference
and masks. Both miss the unchanged 6.0 gate. The software approximation omits
the production mipmap/anisotropic sampling and shadow derivatives; actual Metal
comparison avoids treating that approximation as a phone observation.

The comparison checks exact camera, dimensions, frame byte count and opacity.
Its five regression tests also reject changed cameras, traversal filenames,
truncated/extra bytes, transparent frames and results from another package.
The final preparation/comparison regression run passes 22 tests. The geometry-side diagnostic
finds no fully back-facing compared pixels in these views, so reversed visible
normals do not explain this observed mismatch. Sky, cutouts and mixed edge
pixels remain excluded by the existing mask; this is an internal diffuse-scene
comparison, not original-PC maximum-settings equivalence.

A focused 16-to-64-ray lighting bake on the two nearby tiles took 298.25 seconds
including repackaging. Source world files and all 104 material image hashes are
unchanged; only two region records change. Against the retained same-scene
reference, actual Metal mean error improves from 8.8573 to 8.7713, still above 6.0.
Both image gates remain false. This experiment does not justify a blanket
higher-sample rebake as the solution. The next image investigation should
localize the remaining atlas/material/filtering error; merely increasing rays
has not closed it. The medium/bright compared pixels are predominantly too dark;
the retained brightness-group diagnostic records that observation without
replacing original lighting with a fitted exposure correction.

## Reproduce

Run on the sole build lane, using a fresh output directory:

```sh
python3 Scripts/check_hallow_surface_metal.py \
  PACKAGE.stream CAMERAS.json OUTPUT
python3 Scripts/verify_hallow_surface_loader.py \
  OUTPUT/surface-metal PACKAGE.stream CAMERAS.json REJECTION_OUTPUT
```

CAMERAS.json is a list of objects with eye[3], yawDegrees, width, height and
vertical fov. For the existing deterministic six-view check use the retained
cameras.json in Reports/local/hallow-gta-visual-20261211/. With the bakery's
configured Python/LLVM environment:

```sh
python Experiments/ProvingGround/world/surface_bake.py phone-check \
  SCENE_FOLDER GAME --views 6 --spp 64 --metal-frames OUTPUT/frames
```

Evidence is under Reports/local/hallow-gta-visual-20261211/. Failed builds,
the original loading failure/sample and the failed image gates are retained.
The phone was unavailable at the start of this investigation. No device
installation, live Telegram write, GTA gameplay, 120 FPS, low chip usage or
five-hour thermal result follows from this Mac work.

Original free-roam behavior, actor/animation/collision/navigation coverage,
missing world/material dependencies, image qualification and end-to-end phone
delivery remain separate requirements. The shared OW simulator is a custom
test world, not an implementation of GTA's original rules.

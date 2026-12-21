# Shared-world checkpoints in HALLOW

10 December 2026. This implements session persistence for the shared custom
open-world runtime used by the prepared-world experiments. It does not recover
or implement GTA's original vehicle, pedestrian, physics or save algorithms.
The original GTA state provider and complete scenery remain required before
GTA can be delivered as playable. No FPS, chip-use or thermal qualification is
implied by the checks below.

The product requirement remains HALLOW → connect Telegram once → upload and
prepare → Play → continue later with progress intact. The Invention Plan's
one-time preparation and low-workload phone targets still apply. Telegram
stores packages and saves; this rules implementation executes on the phone.

## Change and persistence boundary

Previously a free-play save held the camera, elapsed time and scorch marks.
Reloading created a new population. The new optional OWS1 payload holds all
mutable native simulation fields: people, animals, carts, props, combat timers,
health, current effects, event history, danger lists, boss state, player state,
random generator and counters. It records the currently simulated population;
the existing runtime still respawns distant population according to its own
rules. Cosmetic particles are regenerated and are not checkpointed.

The format writes explicit little-endian fields, not C++ structures, pointers
or padding. A fingerprint of source configuration and collision geometry binds
the payload to its world. A revision binds its rules/state layout. Bump that
revision if rules or serialization semantics change. Geometry is not copied
into each save. Native payloads are limited to 2 MiB; save JSON to 4 MiB.
Nonfinite values, invalid lengths/references, bad checksums, other worlds and
unknown revisions are rejected. Restore decodes into a temporary state and
commits only after full validation. FNV checks detect accidental corruption;
they do not authenticate a sender. The JSON envelope also has a SHA-256 digest.

Native calls run on the existing serial rules queue. A pending batch completes
before capture or restore; further stepping waits for the callback. Restored
event history supplies simulation context without replaying old audio. Cached
lighting is recomputed. Profiling resets after restore, while gameplay counters
and ticks remain saved, so old play time is not used as a new timing sample.

The app's free-play path stores camera, time, scorch marks, vertical velocity
and the native payload together. Autosave and Exit share an in-flight capture.
Exit waits for the atomic local write; a rejected write keeps the session and
error visible for retry. A session closed during capture cannot write its
pending state. A background transition requests a local save under an iOS
background task; OS termination before it finishes still requires device
qualification. A restore failure blocks play instead of silently starting over.
Older camera-only saves remain readable and are described as camera-only.

A copy goes through the existing Telegram upload API when requested and ready.
Only a confirmed upload deletes that temporary copy. Failed copies stay local;
automatic retry and cloud conflict resolution are not implemented here. A newer
unreadable Telegram save reports an error rather than falling back silently.
Actual Telegram delivery of the new format has not been tested in this run.

## Verification and evidence

The native checks run under ASan/UBSan with floating-point contraction disabled.
They compare a file-restored, independently created world against uninterrupted
execution for 1,200 additional steps, including full serialized state, draw
records and events. Separate cases exercise active fire effects, truncation,
checksum/version/world/configuration mismatch, invalid fields, undersized
outputs and atomic rejection. The unchanged manual-input contract also runs.

Swift checks use real save encoding, validation and file writes with a controlled
Telegram transport. They cover old saves, exact native payload round trips,
malformed and oversized data, newer-save selection, retained failed-upload
copies and protection of damaged/newer local saves. Extracted production
save/Exit methods verify coalescing, write-failure handling and session closure.
A separate production OpenWorld wrapper uses the real C++ world to check queued
restore, frozen stepping, nested-transfer rejection and equal continuation.
These transport controls are fixtures, not live Telegram observations.

Reproduce on the sole build lane, using a fresh output directory:

```sh
python3 Tests/run_hallow_world_checkpoint_checks.py \
  --output Reports/local/hallow-world-checkpoint-NEW
```

The runner writes command logs and source hashes in result.json. App sources
are rebuilt from their canonical files with:

```sh
python3 Experiments/JSNOWCells/assemble_sources.py
```

Evidence lives in Reports/local/hallow-world-checkpoint-20261210/. Failed
attempts are retained: three throwing assertions initially prevented the Swift
fixture from compiling; an active boss fire effect was outside the first
snapshot enum bound; a write could overwrite corrupt local data; Exit dismissed
the world after a failed local write. Covering cases were added and those
behaviors were corrected. The first iOS build also caught explicit-self capture
errors in the restore callback; these were corrected, and ios-build-v2 passed
unsigned Release compilation. Its existing iOS deprecation and Swift 6 sendability
warnings remain recorded. The final focused run-v5 and the iOS receipt record their
actual outcomes separately. Compilation does not establish phone
persistence, live delivery, original GTA behavior or sustained performance.

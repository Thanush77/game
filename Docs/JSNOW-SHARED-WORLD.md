# JSNOW native shared-world coordinator

8 November 2026. The creator authorizes the small JSNOW computation on the
iPhone within the requested 10% CPU/GPU budget. This component implements state
coordination in native Swift; it is not an original-game runtime or renderer.

Sources:

- `jsnow/World/SharedWorld.swift`: typed state, dependency planning, atomic
  transitions, retry handling, effects and checkpoint export/restore.
- `jsnow/World/WorldCPUUsage.swift`: public process CPU accounting and a sampled
  admission policy with a default 10% limit.
- `jsnow/World/WorldInputWorker.swift`: bounded input retention, rolling CPU
  observations, background scheduling and acknowledged result delivery.
- `CloudGaming/gameStream/HallowWorldInputBridge.swift`: opt-in native adapter
  for HALLOW's actual controller and touch input.
- `jsnow/Tests/SharedWorldChecks.swift`: owned module fixtures and negative cases.
- `jsnow/Tests/WorldInputWorkerChecks.swift`: worker, accounting, delivery and
  actual input-type checks. Fixture rules are original, not GTA behavior.
- `jsnow/Tests/WorldReuseChecks.swift`: pure-work reuse versus direct execution,
  invalidation, effects, rollback, capacity, isolation and checkpoint binding.
- `Scripts/check_jsnow_pure_reuse.py`: sole-lane reproducible Mac correctness
  checks, legacy checkpoint comparison and actual ARM64 input-source compilation.

## Current work: reusable pure calculations

The creator now permits JSNOW's own game calculations on the iPhone within a
10%CPU/GPU target, and requests supported code/assets be understood and prepared
while an owned game uploads to Telegram. This supersedes the intervening zero-
hardware condition; it does not mean a separate90%source of processing exists.
All JSNOW calculations, lookups, transfer, rendering and presentation work must
be accounted for. Target utilization alone cannot guarantee five-hour comfort
or120FPS. The current uploader's bounded header inspection is not an automatic
title-rule extractor or preparation compiler.

`WorldModule.pure` adds opt-in functions of declared world fields and controls.
The function returns writes only, with no effect outbox and no input sequence
number in its view. An undeclared state/control read fails. Ordinary modules
retain the full input and always execute; timers, RNG progression, animation
events, sound triggers and other effects cannot be silently memoized. Time/RNG
that influence a pure calculation must be explicit inputs, invalidating reuse.

Every world owns its cache. The exact key comprises module identity and the
complete values of its declared state/control inputs, including absent controls
and exact byte contents. Module implementation/constants/version binding and
declared controls are included in the immutable plan/checkpoint identity.
The caller must supply a64hex binding identifying the actual kernel and fixed
dependencies. Hashes are not purity proofs or an automatic game analysis step.
Callbacks remain trusted native Swift: hidden mutable captures, clocks, I/O and
external asset changes violate the pure-kernel contract and are not sandboxed.
Only a verified adapter/compiler may opt an actual title calculation into reuse.

A hit reapplies the validated result to the current staged state; a changed
dependency evaluates the function again. Existing field/type, ordering, budget
and atomic-commit checks still apply. Failures remain explicit and invalid
results are not admitted. Pure prepared results and diagnostic counters may
survive an aborted update in RAM, but no world state, input sequence or effects
commit. They remain valid only for the same exact pure inputs on a later retry.

Defaults retain at most32entries and1MiB of counted key/result payload, with one
latest tuple per module and LRU eviction between modules. Oversize entries are
evaluated directly. Setting entry capacity to0 gives the reference direct path.
The payload count includes field names, type tags and scalar/data payloads;
allocator/dictionary/closure overhead and temporary copies are additional. This
is not a whole-process RAM cap. Cache entries live only in temporary RAM and
are excluded from saves; restore starts cold. No permanent game cache is added.

In upload preparation, the future title compiler should bind reusable work to
the original game hashes, preparation format, implementation/constants and engine
version. The current component can execute signed trusted kernels and consume
their data; it cannot derive arbitrary GTA physics/rendering from an upload,
execute downloaded Swift closures or qualify an unsupported title for Play.

Verification: all14new reuse checks,20existing coordinator checks and16worker/
actual-control checks pass under ASan and warnings-as-errors on this Mac. Compiler
and sanitizer error logs are empty. A controlled seven-transition comparison
invokes the cached kernel3times versus7directly, with identical full receipts,
state/checkpoint bytes and7fresh effects. These are kernel-call counts, not CPU
time, game speedup, phone load or FPS. Legacy ordinary-module checkpoint bytes
also match a build of the sealed earlier source. Updated coordinator/worker/
actual HALLOW controller and touch sources compile together for ARM64 iOS17.
No updated full app build, installation, phone run or live Telegram action ran.

Evidence: [pure-reuse-v1 receipt](../Reports/local/jsnow-world-20261108/pure-reuse-v1/receipt.json).
Reproduce into a fresh directory:

```sh
python3 Scripts/check_jsnow_pure_reuse.py \
  --output Reports/local/jsnow-world-20261108/pure-reuse-NEXT
```

Next title work remains a verified original-content/profile binding and supported
rule/material/shader/physics adapters for the upload/preparation pipeline. No
original GTA gameplay, automatic all-title preparation, measured10%device use,
120FPS/max-settings or five-hour thermal result is established by this component.

## What this solves

Character, vehicle, NPC and weather modules cannot independently overwrite a
shared world. Each module declares fields it reads/writes and its dependencies.
The coordinator validates that graph before execution. Unordered read/write or
write/write hazards, cycles, duplicate module identities and missing dependencies
are rejected. Independent modules receive the same immutable layer snapshot;
later layers read staged updates from their dependencies. Scheduling is currently
sequential and deterministic, not a claim of parallel speedup.

Modules return proposals, not direct state mutations. Only a complete successful
transition commits. A failed module, invalid write, limit violation or negative
budget check discards every staged update. No module can read/write an undeclared
field through the provided API. Trusted callback code is still required; this is
not a sandbox for uploaded executables or hostile code.

Inputs have monotonically increasing sequence numbers. A repeated identical
input within the bounded retry window returns the original commit identity but
no new effects; a changed retry or a gap is rejected. Only the last 64 receipts
are retained by default. This is in-memory state application and outbox creation,
not a guarantee of exactly-once delivery to an external consumer.

Checkpoints preserve integer, Boolean and opaque byte fields plus sequence,
schema/plan identity and caller-provided program binding. Restore requires the
exact canonical encoding, matching checksum and expected bindings. Unknown or
duplicate keys, changed content and incompatible bindings are rejected.
Checksums are integrity checks, not authentication or hardware/code attestation.
The caller must bind the actual implementation/version and authorize remote data.

Restored worlds retain their last sequence but not the retry history/outbox.
Older controls are rejected; subsequent controls can continue. The worker now
implements in-memory acknowledgment. Durable pending effects, recovery and save
integration remain unfinished. No Telegram account, upload or existing save is
touched.

## Native input integration

`HallowWorldInputBridge` consumes the existing `RuntimeCore.XInputState` and
raw key transitions. It preserves button masks, triggers and signed stick axes
without narrowing; keys are full held-key snapshots, with absence meaning up.
It does not infer a game's bindings or rules. Up to 24 held keys plus eight pad/
timestamp fields fit the 32-control limit. Unchanged snapshots are deduplicated
before adding a timestamp; actual press/release/axis changes remain distinct.

The actual `ControllerMonitor` and `TouchControllerOverlay` now expose an
opt-in route to this adapter, guarded by `JSNOW_SHARED_WORLD`. An attached route
receives pad/key/reset events before the legacy Wine delivery path. Unique route
tokens prevent an older bridge's detach from removing a replacement route.
The session owner must stop an old worker when replacing or ending its session;
installing a route alone does not manage another worker's lifetime.

Inputs enter a bounded inbox (64 by default, configurable from 1 to 256).
Admission validates controls before allocating a sequence. Budget refusal keeps
the same head for retry. Accepted inputs are not silently merged or discarded.
After commit, one receipt remains outstanding until the delivery callback returns
successfully and the worker acknowledges its exact sequence and state hash. The
next input cannot commit before that acknowledgment. Slow delivery therefore
backs up a bounded inbox instead of creating an unbounded result queue.

Overflow, invalid controls or module/delivery failure stops the bridge visibly
through its failure callback; there is no automatic Wine fallback. Pending inputs,
the unacknowledged receipt and, for a rejected valid packet, one rejected offer
remain available in memory for explicit recovery. They are not persisted across
a crash. A delivery callback's
external side effects are not transactional; recovery must handle their identity.

One serial worker queue runs module callbacks off the main thread. Receipt/failure
delivery uses the main queue in HALLOW. A stop barrier can notify the owner after
an already-running pump returns. A pump that crossed its final admission check
may commit before that barrier; stop does not undo a completed transition.
The worker must be the sole writer of its supplied world; another caller must
not independently step or restore that world behind its input sequence.

The build helper accepts `--jsnow-shared-world` to include these sources and the
actual controller/overlay. It does not construct a fixture world, register an
unsupported game backend or enable that title's Play button. Default builds keep
the feature excluded. No complete game session currently instantiates this bridge.

## Bounds and CPU accounting

Defaults: 256 fields, 32 modules, 32 controls, 64 KiB per opaque field, 1 MiB
encoded state, 64 effects/64 KiB effect payload per transition and 64 retry
receipts. These limit accepted representations, not total process RAM. Temporary
dictionary/serialization copies, hashing, checkpoints and input processing count
toward the eventual phone memory/CPU profile. Floating-point game arithmetic,
asset loading and automatic game-rule extraction are not implemented.

`WorldCPUSample.capture()` reads process user+system CPU time with `getrusage`
and pairs it with uptime and active logical CPU count. `WorldCPUUsage.evaluate`
computes:

```text
percent = 100 * delta(process CPU seconds)
              / (delta(uptime seconds) * logical CPU count)
```

This is a percentage of aggregate logical CPU time, not power or equivalent
performance across heterogeneous cores. It excludes GPU/media ASIC activity and
CPU in other processes on HALLOW's behalf. Those need separate measurements.
Missing/regressing samples, changed CPU count, nonfinite values or samples outside
the configured 1–2 second window are explicit failures, not inferred passes.

`SharedWorld.step` accepts an optional budget callback. It checks before each
module and before commit. Refusal aborts the update without consuming its input;
the caller can retry that same input later. The new worker supplies current
rolling-window measurements and retains deferred inputs. Without a callback the
receipt explicitly says `budgetChecked=false`.

An attached active session starts one CPU meter, sampling twice per second on
the same serial lane. Sampling alone does not advance the world or consume an
input. It keeps the 1–2 second window fresh during idle, avoiding a new one-second
warm-up on every later input. Initial warm-up, unavailable observations or resumed
stale observations still defer work. A separate input wake does not wait for the
meter's period. Stop cancels the timer; the owner must stop the worker on session
teardown/background rather than leave a detached session active. This adds a small
accounting workload whose actual phone cost remains to be measured.

The callback is an admission check, not preemption or a hard utilization cap.
A long-running module can spend its CPU budget before the next check. Rollback
does not recover spent CPU time. Production work must also establish bounded
module cost and account for the rest of HALLOW. Deferring work can reduce update
throughput, so the policy does not establish 120 FPS or the 10% phone target.

## Verification scope and next work

The owned fixtures move an integer coordinate, apply a dependent contact update,
change a Boolean weather flag and emit a small event. They contain original
test rules, not rules extracted from GTA, rendered frames or gameplay.

Mac checks cover ordering, atomic rollback, duplicate inputs, unknown accesses,
dependency failures, typed state, canonical checkpoint restore/rejection,
resource limits, bounded history, budget deferral and CPU accounting semantics.
AddressSanitizer and warnings-as-errors are enabled for the Mac fixture binary.
ARM64 iOS compilation is a separate build check; neither is a phone run.

Completed result: all 20 owned checks pass on the Mac under AddressSanitizer;
compiler logs and sanitizer stderr are empty. The same coordinator/accounting
sources compile with warnings-as-errors into an optimized Mach-O ARM64 object
for iOS17 using the installed iOS18.1 SDK. The object is not linked into HALLOW,
signed, installed or executed on the phone. No timing/FPS inference is made from
the fixture run or build duration.

Evidence directory:
`Reports/local/jsnow-world-20261108/shared-world-v1/`.
Read its receipt for the actual completed results and exact commands. It keeps
gameplay, phone10Percent, fps120 and fiveHourHeat qualification false.

The subsequent input-worker evidence is in
`Reports/local/jsnow-world-20261108/input-worker-v2/`; v1 preserves the earlier
idle warm-up behavior. All 20 shared-world regressions and 16 worker/input checks
pass on the Mac with AddressSanitizer and warnings-as-errors. Test CPU samples
are controlled fixtures, not utilization measurements. The actual world/bridge/
controller/overlay sources compile together into an optimized ARM64 iOS object;
the controller/overlay also compile with the feature disabled. The genuine
RuntimeCore input types are used, not substitute declarations.

The complete unified HALLOW app then built successfully unsigned with
`--jsnow-shared-world`; the new sources are included in the real app target.
The build verifies source/dependency integrity, original project/Info preservation
and existing database access-group preservation. It neither activates a world
backend nor enables unsupported titles. The unsigned app is not installed or
phone-tested. Exact build command, selected sources, binary hash and preservation
checks are in `input-worker-v2/unified-app/receipt.json`.

Next: a qualified real content/rule backend, rendering/audio and session/save
lifecycle are required before this adapter can launch a title. A phone deployment
and separate CPU/GPU/storage/extended-session profile remain necessary. No current
result establishes GTA gameplay, 120 FPS, the 10% target or five-hour heat behavior.
The remaining heavy-work mechanism is unresolved within the selected constraints.
No media-preview route is resumed and no new host/resource is selected.

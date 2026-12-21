# Shared stored-world engine: player input

9 December 2026. Continuation of the creator's Witcher-profile experiment,
using the bridge, stored views, actors, effects, sound and Telegram delivery.
This is a shared-engine dependency. It is not a GTA or Witcher title provider.

## What the earlier experiment established

The original Witcher-profile test runs an original test world's simulation
under prepared scenery, with streamed regions and moving actors. Its route
and the player's attacks are automated. The real Witcher reader has not yet
decoded an original Witcher area or supplied its gameplay rules. The detailed
history remains in HANDOFF-WITCHER3-20261207.md and the Dec7/8 neural ledgers.

The reusable renderer is the intended common infrastructure for many titles.
Each title still needs its actual world, actors, collision, input behavior and
persistent state. The current original GTA static import is recorded separately
in HALLOW-GTA-INTERFACE-20261209.md; it does not supply those dynamic behaviors.

## Current implementation

- `ow_step_input` supplies explicit melee, bolt, push and burn buttons plus
  camera pitch to the existing deterministic C++ world. Zero buttons means
  no player attacks. Its test-world actions do not claim GTA/Witcher semantics.
- Manual attacks use the player's view direction and world triangle collision.
  Cooldowns still apply, including the existing initial session cooldown.
- Unknown buttons, missing pointers and invalid pose/time/mode values return
  an error before advancing the world. Errors are local to the calling thread.
- The original `ow_step` path remains available for the recorded benchmark.
- The Swift wrapper sends immutable input snapshots to the serial rules queue.
  Rejected input is surfaced; it never falls back to automatic player attacks.
- The development option `-interactive-ow` with `-ow` selects free movement,
  camera aiming and four action buttons, without the recorded camera route.
  Button presses survive until a simulation batch accepts a snapshot.
- Exit/background clear held buttons. Background pauses the manual world's
  display/audio; returning resets simulation timing and resumes audio. This
  follows Apple's [audio-engine pause/start contract](https://developer.apple.com/documentation/avfaudio/avaudioengine/pause()).
  Device lifecycle behavior remains to be checked on the phone.

The Telegram launcher preserves the manual development option when constructing
its play arguments. Normal benchmark launches remain reproducible. No original
game, account/session, upload, save or launch-options data was edited.

## Independent checks

Evidence: `Reports/local/hallow-shared-input-20261209/`.

- `baseline-v2`: retained pre-change simulator and the public-API fixture produce
  hash `5d5bab1b82007799`, 12 swings, 7 bolts and boss health3170 after600 steps.
- `manual-v3`: the compiled app's combined simulator passes the public C API
  fixture under ASan/UBSan, with floating-point contraction disabled. Its legacy
  summary exactly matches that retained pre-change fixture. This is a bounded
  regression comparison, not a proof of complete equivalence for every world.
- Cases cover idle input, aimed hits, facing-away misses, held-button cooldowns,
  real output events, wall-blocked attacks, rejected inputs without stepping,
  and repeated deterministic input streams in independent sessions.
- Two failed fixture attempts are retained: baseline-v1 placed the boss beyond
  the existing melee range; manual-v1 pressed before the initial cooldown elapsed.
  The fixtures were corrected; runtime cooldown/range behavior was not weakened.
- The iOS build receipt is separate from native test evidence. Compilation is
  not installation, a device control check or a performance result.

Reproduce the native contract from the repository root:

```sh
clang++ -std=c++17 -O1 -g -ffp-contract=off \
  -fsanitize=address,undefined -fno-omit-frame-pointer \
  -IExperiments/ProvingGround/sim \
  Experiments/JSNOWCells/Sources/pg_sim.cpp Tests/OWManualInputTests.cpp \
  -o /tmp/hallow-ow-input
/tmp/hallow-ow-input
```

## Delivery milestones

1. Shared engine: direct player input over the stored world; verify actual
   movement, aiming, actions, sound and Exit on the iPhone.
2. GTA area: complete original scene/material/collision preparation and connect
   an explicit live title-state provider, including actors and vehicles.
3. HALLOW product: package and private Telegram delivery, Play readiness, and
   save/restore for that actual provider. Existing Quake saves are not OW saves.
4. Qualification: measure actual interactive gameplay toward120FPS, <=10%
   chip workload and five-hour thermal stability, plus visual quality. CPU and
   GPU utilization are separate metrics; neither alone proves an energy target.

Only the native input-contract portion is demonstrated here. GTA gameplay,
universal AAA compatibility and the final phone targets remain unverified.

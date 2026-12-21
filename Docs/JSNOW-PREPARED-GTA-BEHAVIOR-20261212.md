# Prepared GTA: actual behavior boundary, 12 December

Continuation: [continuous sphere queries](JSNOW-SPHERE-SWEEP-20261212.md) now
cover the five nominal collision primitive kinds through the C/Swift boundary.
This adds movement-volume geometry, not contact response or original gameplay.
The correctly specified GTA behavior provider described below is still missing.

The creator reconfirms the chosen architecture: God's Eye prepared visuals,
a lightweight JSNOW live-rules engine in HALLOW, private Telegram data/saves,
and no external rendering host. Native Windows-executable startup is a separate
experiment and is parked. The requested outcome remains original GTA free roam,
high graphics, 120 FPS, approximately <=10% phone workload and five-hour low heat.
None of those combined title-level gates is passed by this investigation.

## What actually runs today

`Experiments/JSNOWCells/Sources/OpenWorld.swift`, `OpenWorld.advance`, batches
fixed 60 Hz updates through `ow_step_input`/`ow_step`, then obtains draws/events.
The canonical `Experiments/ProvingGround/sim/ow_sim.cpp` contains original
project test rules for villagers, guards, bandits, monsters, animals and horse
carts. Its input supports melee, bolt, push and burn. It has no original GTA
vehicle throttle, steering, enter/exit, weapon or wanted-state implementation.

`App.swift`, `Game.freeWalk`, separately moves the camera using hardcoded
4.2/7 m/s speeds, 64-inch eye height, jump velocity 170 and gravity 386 against
rendered surface triangles. Those are test controls, not a source-bound GTA
player/animation controller. The other `PGWorld::stepCar` in `pg_sim.cpp` drives
test cars along lanes and reverses them; it is not an overlooked GTA provider.

This was independently reviewed without a build or phone session. No new
generic simulation was substituted or labelled GTA.

## Available inputs and missing meaning

The cached source pass `hallow-auto-preparation-20261210/run-v2/pass-0005`
contains decoded original structures, including base movement, player, vehicle
AI, wanted and firing definitions. The readers deliberately preserve values
and report `engineSemanticsImplemented=false`. They do not implement task
scheduling, locomotion, physical response, pedestrian decisions or weapons.

The active update definitions for several of these systems remain protected;
253 candidate namespace conflicts have unresolved mounted load order. Base
values cannot silently become the active game's behavior. Core vehicle and
weapon definitions are also recorded as protected. No protection was bypassed
or unsupported input treated as successfully decoded in this continuation.

The actor pipeline still uses sample models. Original GTA player/NPC rigs,
animation/root motion and controllable vehicle articulation have not been
connected. No controlled original free-roam input/state reference dataset was
found in the reviewed prepared-world evidence. A list of numeric parameters is
not enough to establish how the original engine updates those states.

`Scripts/prepare_hallow_gta.py`, `workflow_result`, therefore still correctly
reports `GTA_GAMEPLAY_PROVIDER_REQUIRED` / `MISSING_IMPLEMENTATION`; the cached
source result retains `gameRulesReady=false`. These flags stay unchanged.

## Concrete dependency completed

The paused collision work was resumed because authored collision geometry is
needed by the selected behavior provider. The tool reads only the already
verified plain directory and three unencrypted YBN43 resources in dt1_00.rpf.
It retains all 30,622 shapes and their source metadata. Prepared binary data is
2,797,872 bytes across three independent source layers.

The native index and new C interface agree exactly with full scans for 3,072
deterministically authored segments across those original solids. Literal
analytic geometry/rejection tests are independent of those data comparisons.
Swift executes the imported C interface on the Mac; ARM64 iOS source and Swift
import compile separately. The C world owns its decoded data, rejects malformed
inputs and contains C++ exceptions. A read-only review found no must-fix issues.

These are nominal geometric segment queries. RAGE layer selection, collision
masks, margins/contact response, a swept character controller and rigid-body
vehicles are not implemented by this component. No such success is implied by
the original-data match. No full GTA package was uploaded, new scene demo
installed or original GTA Play enabled in this continuation.

## Next implementation must have an actual behavior contract

1. Establish active source definitions and a permitted original behavior
   reference for player movement, vehicles, NPC decisions, combat and wanted
   state. Keep unknown/update-conflicting values explicit.
2. Implement and reference-check those operations as the title's live provider;
   preserve its original actor, animation and persistent world semantics.
3. Connect the provider to original actors, complete collision/world coverage
   and the prepared visual renderer; then verify actual controllable GTA.
4. Package/deliver through Telegram and qualify saves, quality and performance
   together. Five-hour thermal qualification requires the complete session.

Correct engine behavior cannot yet be established for step 1 from the retained
tuning/tree data alone. Inventing values or plugging in the test-world rules
would produce another game. That is the present substantive blocker, rather
than signing, an upload or a final Play-button connection.

Evidence: `Reports/local/hallow-gta-collision-20261212/`. The previous native
diagnostic's cache-folder repair and signed-app restoration are separate
development maintenance; they do not advance this prepared-world provider.

## Creator-requested parallel attempt, 12 December 17:03 IST

Three agents independently inspected the live behavior path, retained rule data,
and HALLOW launch/delivery path. These were disjoint read-only investigations;
no new app, original-title run, protection bypass or performance measurement.
The request was a 30-minute attempt, not evidence that gameplay can be delivered
within that deadline. The investigation ended at the same substantive missing
implementation; it did not produce a playable GTA package.

- `App.swift::setupOpenWorld` directly creates `OpenWorld`; its update calls
  `ow_step_input`/`ow_step`. OWR1/2 hold geometry/population configuration, not
  executable GTA rules. No overlooked GTA provider or runtime-selection switch
  exists in this inspected path. The alternative `jsnow/Phase0/TitleHost.c`
  depends on Quake runtime structures and is not a general GTA host.
- OWS1 persists custom OW state with a configuration fingerprint/rules revision.
  It does not execute GTA logic or restore GTA save semantics. Generic carts,
  spells, camera movement and test traffic are not original GTA gameplay.
- Selected pass-0005 has 1,733 candidates, **zero indexed YSC scripts**. Its
  1,117 encrypted candidates are XML/META/YMT, not 1,117 encrypted scripts.
  Decoded tuning/tree documents number 89 XML + 50 complete/14 partial PSO.
- Source coverage is incomplete: this pass did not traverse nested archives,
  97 other source archives are unselected, update2's directory is unavailable,
  and retained world inventories mark x64b.rpf as needing a source range.
  No standalone YSC was found in the three inspected preparation/intake trees.
  This does not establish that the complete Telegram game copy lacks scripts.
- `workflow_result` accurately reports `GTA_GAMEPLAY_PROVIDER_REQUIRED` and
  `MISSING_IMPLEMENTATION`; these are result fields, not a disabled working
  backend. The copied Telegram index previously had six test packages and no
  prepared GTA package, within the coverage limits of that copied index.

The public Cfx documentation also distinguishes scripts from engine operations:
[natives are functions supplied by the game](https://docs.fivem.net/docs/scripting-manual/introduction/about-native-functions/).
Finding script instructions or tuning values would therefore not supply the
missing called locomotion, vehicle physics, NPC/task, weapon and wanted-state
implementations. That is an engineering dependency, not a claim that a
particular full game archive contains no executable game code.

No correct original behavior operation was sufficiently established by this
attempt for a justified implementation. Do not add guessed rules, override
readiness or describe an import/tool-component test as GTA progress. Within the
selected prepared-world route, a source/reference-qualified behavior provider
is still required. Running the original game logic through the separately
parked compatible-runtime route is a different implementation strategy; it has
not been silently resumed or represented as already working.

# GTA in HALLOW: current delivery plan

10 December 2026. The target is the creator's actual single-player GTA 5,
inside HALLOW, with the game and prepared data in their Telegram account. The
requested phone outcome is high graphics at 120 FPS, approximately 10% or less
CPU/GPU use, and low heat through at least five hours. These are acceptance
targets, not measurements or a prediction that this implementation will meet
them. One-time preparation on the Mac is allowed; no paid host is authorized.

**Latest scope clarification, 10 December:** the creator excludes missions and
reports that the 47 GB package has none. Its exact contents have not been
independently established. Current acceptance is GTA free roam: original world,
player movement, driving, collisions, NPC interactions, relevant combat/wanted
behavior and persistent state inside HALLOW. Missions, story progression and
mission save variables are not blockers for that scope. The earlier full-title
requirements below are retained as history and must be read with this update.
The low-workload/120-FPS/long-session targets remain unqualified.

## Current position

- The Telegram account and a partial GTA street have been connected to the new
  HALLOW preparation path. The imported scene lacks many objects, original
  materials, animation and full-world coverage.
- The existing interactive stored-world rules are test rules. They do not run
  GTA's original player, vehicle, NPC, physics or save behavior.
- The original-title compatibility prototype has reached an external Bink call
  in a bounded Mac startup trace. Complete startup, original graphics and GTA
  gameplay on the phone have not been demonstrated.
- Phone results for other test scenes do not establish GTA performance or heat.

## Ordered work

1. **Prepared-world state provider:** follow the current HALLOW interface and
   the Witcher-profile architecture: prepared visuals plus a small live rules
   layer, streamed through Telegram. Identify the actual GTA behavior/data
   available to that layer and the engine-native behavior still required.
   Establish movement, collisions, animation, vehicles and persistent state
   with explicit source and behavior evidence. The existing generic rules do
   not establish GTA free-roam equivalence. Missions are outside current scope.
   Completing native GTA EXE startup is an alternative provider
   route, not a prerequisite for work on this prepared-world path.
2. **Prepared world:** complete the original area, material, collision,
   animation and object data needed by that state. Connect state to prepared
   visuals through the HALLOW bridge, with the original player actions and saves.
3. **Delivery:** package only verified content and fetch it through the existing
   Telegram account inside HALLOW; retain the player's session and saves. The
   Play action must identify the real title and report missing requirements.
4. **Phone acceptance:** start the actual game in HALLOW, verify interactive
   actions and save/restore, then measure FPS, CPU, GPU, storage, battery and
   thermal behavior. A five-hour claim requires a five-hour observation.

The uploader and renderer do not by themselves reconstruct proprietary game
logic. Whether preparation can reduce a particular game's workload enough for
the phone targets remains to be established by measurements. The app must
also use an iOS distribution-compatible execution path. Apple's
[developer program agreement](https://developer.apple.com/support/terms/apple-developer-program-license-agreement/)
sets conditions on downloaded code and interpreted code; a development build
is not proof of App Store eligibility.

## Immediate investigation

The automatic preparation entry point is now Scripts/prepare_hallow_gta.py.
It resolves supported source reads/decodes, reuses verified outputs and records
where a correct implementation or readable input is still required. The live
base/update pass adds 13 original XML weather/lighting definitions. It also
finds update replacements for base movement, player, firing and wanted tuning;
those update payloads are encrypted and are not silently replaced by old data.
Candidate namespace conflicts do not establish mounted load order. See
Scripts/HALLOW-GAME-INTERFACE.md section 9 for its command, scope and receipts.
It does not automatically invent the missing original free-roam operations,
close the nine issues, or make a generic simulation original GTA gameplay.

Trace the prepared-world state-provider boundary and actual available GTA
behavior data before changing either. Follow the current asset/material and
rules boundary recorded in JSNOW-GTA-PREPARATION.md. Native Bink/thread work
remains a separate compatibility experiment; it must not silently replace the
user's prepared-world direction. Preserve explicit failures and game/platform
protections. Keep Mac checks distinct from an iPhone GTA run.

## Witcher-profile evidence rechecked, 10 December

The creator explicitly points back to the Witcher approach. Its handoff calls
for reading original game data and implementing a deterministic phone rules
layer; it does not claim that the original Witcher 3 was already ported.
The progress ledger states that the importer had not processed a Witcher file.
Run 1 of the synthetic Witcher-profile world records 111.3 FPS and 38.7% GPU
busy. Run 2 records 119.8 FPS and 10.8% GPU busy, but most stored scenery was
missing; its final close-up with views present records 42% GPU busy. This
supports further work on the architecture, not a complete-game or <=20% GPU
qualification. Sources: jsnow-neural-ledger/witcher-profile-2026-12-07.md,
jsnow-neural-ledger/witcher-profile-run2-2026-12-08.md and
HANDOFF-WITCHER3-20261207.md. No new phone run occurred in this recheck.

## Proposed resolution of the nine current issues

The creator asks for solutions within the existing box: HALLOW, JSNOW and
Telegram, one-time Mac preparation allowed, no paid resources, and no external
game host during play. This section is the implementation blueprint, not a
claim that the missing implementations or performance targets are solved.
Use the prepared-world route chosen by the creator. Keep the original-title
equivalence requirement; an independently invented approximate game does not
close it. The latest workload discussion permits a <=20% GPU target; retain
the earlier <=10% aspiration separately and report which metric was measured.

### Package and runtime arrangement

The bakery produces private, hashed visual chunks, actor rigs/clips, collision/
navigation data, readable game definitions, a supported rules program and a
dependency/coverage manifest. Telegram retains the packages and saves. HALLOW
contains the compiled JSNOW interpreter/native services and streams package
data through its existing account. Do not rely on downloading new executable
ARM64 code. Live game simulation and rendering execute on the iPhone; moving
them into a JSNOW module does not remove their hardware cost. Keep the normal
install -> connect once -> upload/prepare -> Play -> resume workflow.

| # | Issue | Proposed implementation | Required evidence / current dependency |
|---|---|---|---|
| 1 | Actual GTA free-roam behavior | Add a title provider behind the existing input, draw and audio-event interfaces. Retrieve original free-roam parameters and implement each required movement, vehicle, collision, NPC and combat operation explicitly. Advance fixed simulation ticks; interpolate presentation to the display cadence. | Same controlled inputs must reproduce reference free-roam behavior. Tuning tables provide original parameters but do not implement engine operations. Missions are excluded from the current scope. |
| 2 | Protected/unavailable definitions | Use the hash-bound XML/PSO retriever for accessible definitions. Supply protected definitions only through a legitimate readable export/access path; preserve source versions, values and field identities. Build a required-input list for GTA free roam. | The x64a.rpf run now retrieves 50 PSO root trees without unsupported fields, 14 partial PSO trees and 75 XML definitions. Original tuning data is available for pedestrians, movement, firing, vehicles and wanted behavior. Other formats/protected inputs remain explicit; these parameters are not implementations of their engine behavior. No new pack is requested until a specific missing input is identified. |
| 3 | Original characters/vehicles/animation | Extend the source importers to emit rigs, joint weights, inverse bind matrices, clips, root motion and vehicle part transforms into the actor pipeline. Cache/stream model and clip variants; evaluate animation only for relevant live entities. | Reference poses, animation timing, interruption, foot contact and vehicle entry/exit must match the original behavior. Test-world people/carts are development fixtures. |
| 4 | Incomplete world | Build dependency closure from original placement/archetype, parent LOD, texture, collision and navigation references. Retrieve spatial chunks and their dependencies; preserve actual coordinates and transforms. Keep unresolved dependencies listed. | The selected area must contain its required entities and collision/navigation before play; a complete title additionally needs all reachable content and transitions. Current partial scenery is insufficient. |
| 5 | Visual mismatch | Keep God's Eye surface lighting for static diffuse work. Correct source material bindings, normals, cutouts and atlas filtering; add supported normal/specular/transparency effects and live changed lighting where needed. Bake multiple lighting conditions when required by game behavior. | Fix the existing scene error without loosening 6.0; then compare against original PC visuals over diverse views, motion and lighting. A two-view internal path-tracer comparison cannot establish max-setting equivalence. No guaranteed visual-quality/workload combination is claimed. |
| 6 | Persistent GTA free-roam state | Give each entity a stable ID; serialize inventory, vehicle ownership/condition/location, world modifications, clocks and RNG state. Write versioned, checksummed snapshots locally within the bounded working set and sync through existing Telegram save transport; publish only complete versions. | Save, exit, reload and continue with identical state; exercise interrupted upload, conflicting versions and incompatible package versions. Camera-only saves cannot qualify. Bit-compatible original GTA save-file support is a separate requirement. |
| 7 | Complete HALLOW delivery | Package the dependency manifest, qualified provider, visual/audio/actor chunks and state schema together. Preload essential spawn dependencies, stream nearby chunks with bounded caching and preserve same-account/session identity. Enable original-title Play only when the provider and package support it. | Cold-network launch in HALLOW, responsive actions, sound, scene transitions and restore. Missing essential content must produce an explicit load state, not qualify sky-only frames as gameplay. No universal instant-launch time is assumed. |
| 8 | 120 FPS / <=20% / sustained heat | Remove repeated bake/translation work, cull hidden objects, use spatial simulation activation, shared materials/instancing, LODs, compressed textures and asynchronous streaming. Profile actual frames; optimize the measured limiting pass rather than selecting a low reported busy percentage. | Joint gameplay, frame-time, image-quality, resource, energy and thermal evidence. GPU busy time varies with clock rate and is not peak capacity. The original simulation cadence must remain correct; interpolation does not turn 60 simulation updates into 120 original simulation updates. Complete five foreground hours before heat qualification. Meeting all targets is still an unverified research question. |
| 9 | Missing old development artifacts | Rebuild tools from pinned sources into fresh outputs with recorded hashes; let current tools accept explicitly selected decoder paths. Recover historical observations only from preserved sealed originals/verified backups. Keep unavailable historical checks marked unavailable and keep current source-built regressions independently reproducible. | Never fabricate deleted original traces or silently skip failed checks to claim a green suite. Current prepared-world work does not require rerunning every parked native-EXE startup trace. The broader 15 missing-file errors remain recorded. |

Implementation order is 2 -> 1 -> 3/4/5 -> 6/7 -> 8. Restore only the tools
actually needed from 9 alongside their dependent work. Each subsystem needs
its own evidence; a small supported scene is an integration milestone and
does not complete the full original GTA title. The source access prerequisite
and behavior implementation are the critical path. If their required source or
reference behavior is unavailable, keep that gap explicit; do not replace
original rules with guesses and call GTA delivered.

References supporting the architecture, not validating the completed project:

- [Cfx data files](https://docs.fivem.net/docs/game-references/data-files/)
  identify handling, vehicle and other parameter data separately from engine
  functionality.
- [Cfx native functions](https://docs.fivem.net/docs/scripting-manual/introduction/about-native-functions/)
  are provided by the running game. JSNOW needs actual compatible operations
  behind the imported calls; this dependency is an inference from that contract.
- [Apple live GPU profiling](https://developer.apple.com/videos/play/tech-talks/10001/)
  explains clock-dependent GPU activity and why busy percentage alone does not
  establish peak hardware usage.

# GTA-first worker acceptance path

User priority: begin with actual GTA V and work backward from gameplay. Target:
all game execution/rendering/encoding and working installation on an approved
Telegram-associated worker; Telegram stores the source game/runtime/save
packages, while HALLOW receives video/audio and sends controls. The iPhone is
never the Windows compatibility host. Target game presentations exceed60FPS;
measure actual game frames separately from encoded video frames.

## Exact current game

The user's current Telegram library has199files/202parts/48,861,697,255bytes.
Fresh physical iPhone library validation passed on appv15, with bounded4KiB
headers matching the Mac ZIP's `GTA5.exe` and `PlayGTAV.exe`. A full read of just
these two ZIP members verified CRC and SHA256. `GTA5.exe` is AMD64/PE32+, observed
version1.0.2845.0. This is the Legacy target, not Enhanced. Existing Telegram
account/game/save data is preserved.

The complete ZIP game-root directory contains838files;639entries absent from
Telegram are all under `bonus/`. All199non-bonus game files match exact ZIP
paths/sizes. No game-root runtime DLL was identified as missing from that
metadata comparison. This does not establish whole-game integrity/authenticity
or successful launch. Unrelated bonus installers/tools are not part of the
worker target and are never executed by these scripts.

`GTA-LEGACY-2845.target.json` lists the exact199prepared paths/sizes and two
whole-executable hashes. The worker launcher refuses a different target hash,
path escapes, duplicates, missing/wrong-size assets and mismatched EXE bytes.
No game files or Telegram account credentials are included in the test bundle.

## Start at the final step on the actual authorized worker

An operator must first supply an approved game-capable worker and permitted
runtime. The script does not allocate servers, fund wallets, register images,
install drivers or prove Cocoon identity. It runs on its current machine only.
The current Mac is a development machine; do not relabel it a Cocoon worker.

Worker-side Telegram preparation must first produce the complete working
installation at `GAME_ROOT`; never route the game installation through iPhone
storage. The existing service under `CloudGaming/server` prepares files on the
worker, but live authorized gateway/account linking and worker allocation remain
prerequisites. A Telegram document reference alone does not provide execution.

From a prepared worker folder, first inspect, then launch:

```text
python Scripts/run_hallow_gta_worker.py --target GTA-LEGACY-2845.target.json --target-sha256 4c96e823f13168a873c85cdead7d990766ac90b2fd29747c3aca19e6f8b706f8 --game-root GAME_ROOT --output gta-preflight
python Scripts/run_hallow_gta_worker.py --target GTA-LEGACY-2845.target.json --target-sha256 4c96e823f13168a873c85cdead7d990766ac90b2fd29747c3aca19e6f8b706f8 --game-root GAME_ROOT --output gta-launch --run --seconds 60
```

On Windows/x64 the preflight attempts a hardware Direct3D device and launches
the target's `PlayGTAV.exe` in the prepared game directory. On Linux/x86-64,
explicitly add `--wine /absolute/path/to/wine64` for an existing operator-approved
Wine environment. Linux graphics/launcher compatibility must be established by
the actual run; a Wine pathname is not a capability test. Native macOS execution
is not supported by this acceptance script.

The game uses its normal account/launcher flow. This script does not patch or
replace it, fabricate game authorization, change saves or install package bonus
tools. It records launcher errors/exit status. A process or window is never
reported as gameplay. The game can create its ordinary worker-side settings/
profile while running. The harness preserves it rather than forcing closure.

## Measure actual game presentations

On a native Windows worker with an existing official PresentMon console build,
append `--presentmon FULL_PATH_TO_PRESENTMON_EXE` to the launch command. The
harness records its binary hash, captures GTA5.exe with `--v1_metrics` and
parses frame intervals from one process/swapchain for at least30seconds. It
rejects an already-running GTA session before launch to avoid crediting an older
process. It reports average presentation FPS, p95 frame time and slow frames.
Other process names and additional swapchains cannot inflate the FPS result.

`above60FPS` applies only to those presentation intervals. Menus/loading can
also present frames; responsive gameplay and actual streaming must be separately
observed. On Linux this version does not supply a game-FPS capture path. A
launcher exit code, decoder frame count, remote GPU name or local control never
substitutes for gameplay evidence.

Official capture schema:
https://github.com/GameTechDev/PresentMon/blob/main/README-ConsoleApplication.md

## Immediate evidence and next repair

The actual current-host check returns `GTA_LAUNCH_PREREQUISITES_NOT_MET`:
the full prepared game is absent and the Mac has no desktop Windows/Wine game
runtime. GTA execution was **not attempted** after those checks failed. With
~1.2GiB free, extracting48.86GB here would fail; the ZIP is preserved.

The repair is to allocate the approved worker with adequate working storage,
restore the verified Telegram files directly there, and execute this exact GTA
target. Next diagnose real launcher/runtime/graphics errors on that worker,
measure actual gameplay above60FPS, then attach off-phone encoding and HALLOW
video/control. No worker has been allocated yet; operator request:
https://github.com/TelegramMessenger/cocoon/issues/79.

The current phone was used only for bounded storage validation, then returned
to its ordinary HALLOW library. No local GTA runtime or full game transfer was
started. Small compute experiments are retained as diagnostics but no longer
substitute for this GTA-first milestone.

## Validation performed

`python -m unittest discover -s CloudGaming/gta -p 'test_*.py' -v`

Seven controls check target paths/duplicates, same-size EXE corruption, root
escape, missing identity, exactly60FPS/short capture, unrelated processes and
swapchains, non-finite/invalid intervals and the distinction between faster
presentations and genuine gameplay. These are local parser/integrity tests.
Native Windows D3D/launch, Linux Wine, PresentMon ETW capture and GTA gameplay
remain unexecuted. No phone app/source update or provider deployment occurred.

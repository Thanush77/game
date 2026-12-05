# GTA-first worker acceptance path

**Current direction, 29 October 2026:** No paid resources, no further provider/
third-party-host searches. Owner asks to create HALLOW's own execution engine.
Preserve the customer flow, Telegram originals and the installed app/data.
Existing worker instructions are historical preparation; no real GTA120 or
phone-budget result exists. Continue first-party jsnow code; see
`Docs/HALLOW-PRODUCT-FLOW.md`. No account/quote/allocation action is pending.

**Historical direction, 29 October 2026:** HALLOW → connect Telegram once → upload
→ game icon → Play. The owner now delegates CPU/GPU execution location. Telegram
stores originals/engine/saves; HALLOW online worker executes/encodes; iPhone
handles media/audio/UI/network/controls. Targets remain actualAAA120/max settings,
at most10% phoneCPU/GPU and low four-hour heat. Serverless/Cocoon excluded;
installedHALLOW/accounts/games/saves protected. No game-capable worker is
configured and noAAA120 result exists. Paid-option quoting permission requested;
earlier no-paid-resources instruction stays active until explicitly changed.
Use actual launch/stream path next; no further synthetic sweeps in its place.

Both worker CLIs accept `--target-fps 30|60|90|120` (default 120). PresentMon
results now report target interval, average-target comparison and intervals
over budget, while keeping legacy `above60FPS` for old report consumers. An
average meeting 120 does not prove consistent pacing, genuine gameplay, distinct
frames shown, stream latency or phone thermals; `gameplayVerified` stays false.
Actual per-title gameplay and full stream qualification are still required.

The Windows launch path now waits for the prepared `GTA5.exe` before starting
its observation/capture interval. `--startup-timeout` is 1–900 seconds (default
180), separate from `--seconds`. A read-only process handle binds the executable
path and creation time; launcher exit does not end observation of the game.
PresentMon targets that PID and uses a unique trace-session name. A startup
timeout, failed capture or CSV without that game's presentations cannot return
a successful capture. Game and launcher processes are preserved. Linux/Wine
remains launch-only, with game liveness unknown rather than inferred from the
launcher. Local handoff/job controls: 34 PASS; native Windows API and actual
GTA execution remain untested. See
`Reports/local/hallow-gta-handoff-20261029/RESULTS.md` from the repository root.

Historical scope, 24 October 2026: Cocoon is retired; no paid resources. The
required execution environment is inside Telegram. These Windows/Linux worker
scripts remain prepared engineering components; they do not grant that
environment or supply a Windows/x64 virtual machine inside Serverless. The
Serverless CPU-capability experiment is separate, with beta access last observed
waitlisted. No GTA execution on Telegram has been demonstrated. Customer flow
remains HALLOW → connect Telegram once → upload → Play, with no BotFather,
tokens, waitlist or developer setup required from players.

User priority: begin with actual GTA V and work backward from gameplay. Target:
all game execution/rendering/encoding and working installation on an approved
execution environment inside Telegram; Telegram stores the source game/runtime/save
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
install drivers or prove Telegram execution. It runs on its current machine
only. The current Mac is a development machine; its computation does not prove
execution inside Telegram.

Worker-side Telegram preparation must first produce the complete working
installation at `GAME_ROOT`; never route the game installation through iPhone
storage. The existing service under `CloudGaming/server` prepares files on the
worker, but live authorized gateway/account linking and worker allocation remain
prerequisites. A Telegram document reference alone does not provide execution.

## One worker job: Telegram restore through GTA launch

`Scripts/run_hallow_telegram_gta.py` connects the preparation service to this
exact target. Run it **on the already allocated worker**, with the service
stopped, its existing configuration/database, a linked device token in
`HALLOW_DEVICE_TOKEN`, and the service's authorized bot session. This is an
internal operator procedure; the app product flow remains connect Telegram,
upload, Play. Never copy the phone's Telegram database or keys to a worker.

The installed phone app's Saved Messages alone do not populate this service's
database. Its live consent/link/forward integration remains unqualified. The
job checks that the linked bot already has every part; it does not manufacture
linkage, forward documents, send messages or create a bot/provider account.

From the full source checkout or the combined worker source bundle:

```text
python Scripts/run_hallow_telegram_gta.py --config /worker/hallow-cloud.toml --host existing-worker-id --target CloudGaming/gta/GTA-LEGACY-2845.target.json --target-sha256 4c96e823f13168a873c85cdead7d990766ac90b2fd29747c3aca19e6f8b706f8 --output gta-job-preflight
python Scripts/run_hallow_telegram_gta.py --config /worker/hallow-cloud.toml --host existing-worker-id --target CloudGaming/gta/GTA-LEGACY-2845.target.json --target-sha256 4c96e823f13168a873c85cdead7d990766ac90b2fd29747c3aca19e6f8b706f8 --output gta-job-run --run --seconds 60
```

On Linux add the existing `--wine` path; native Windows can add `--presentmon`.
Install the service's `requirements.txt` in the worker environment first; no
dependency install runs automatically. Default restore timeout is7200seconds;
`--restore-timeout` permits60..86400seconds. Never put actual tokens in command
arguments, committed files or test bundles.

Before connecting Telegram the job checks runtime, worker configuration,
existing device authorization, absence of active sessions/processes and an
exact199-file manifest match. Preflight opens no Telegram connection. `--run`
restores directly into the configured worker cache using bounded/resumable
part verification, then verifies both complete EXE hashes. A same-size EXE
change retracts readiness and blocks launch. The job preserves other caches
rather than evicting them, so sufficient worker disk space is required.

The bot disconnects before launch. HALLOW environment variables are removed
from the acceptance/game child environment; full credential/process isolation
is not established by that filtering. The shared worker lock prevents overlap
with this service or another job using the same data directory. Windows/Wine
process enumeration and locking need live-worker qualification.

Receipts record the real stage reached, including refused prerequisites and
whether any launch was attempted. No allocator or attestation is included;
`telegramWorkerIdentityVerified` stays false; the legacy schema field
`cocoonWorkerIdentityVerified` is retained as false for compatibility only.
Actual Telegram execution and verifiable runtime identity remain unqualified. A successful
fixture restore or launcher start never becomes a gameplay claim.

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

The execution requirement is an authorized runtime inside Telegram with adequate
working storage, capable of restoring the verified files and executing this
exact GTA target. Then diagnose real launcher/runtime/graphics errors, measure
actual gameplay above60FPS and attach off-phone encoding and HALLOW input/video.
No such game-capable Telegram runtime has been allocated. The prepared
Serverless test can qualify its exposed CPU/Wasm/API capabilities after access
is granted; it does not itself provide a GTA compatibility environment. Earlier
Cocoon requests are historical and are not active prerequisites.

The current phone was used only for bounded storage validation, then returned
to its ordinary HALLOW library. No local GTA runtime or full game transfer was
started. Small compute experiments are retained as diagnostics but no longer
substitute for this GTA-first milestone.

## Validation performed

`python -m unittest discover -s CloudGaming/gta -p 'test_*.py' -v`

Nine controls check target paths/duplicates, same-size EXE corruption, root
escape, missing identity, exactly60FPS/short capture, unrelated processes and
swapchains, non-finite/invalid intervals and the distinction between faster
presentations and genuine gameplay. These are local parser/integrity tests.
Native Windows D3D/launch, Linux Wine, PresentMon ETW capture and GTA gameplay
remain unexecuted. No phone app/source update or provider deployment occurred.

The preparation service's55tests include9job controls: exact real target
metadata, unlinked device, missing parts, runtime/session/process rejection,
read-only preflight, same-size EXE corruption and an actual cross-process lock.
A tiny local gateway fixture exercises real Store/Preparer/subprocess handoff;
the real acceptance child independently rejects the Mac without executing its
non-executable fixture bytes. This is orchestration evidence only. No live
Telegram restore, native PC runtime or actual GTA gameplay was exercised.

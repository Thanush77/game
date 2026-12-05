# HALLOW first GTA host

**Current direction — 29 October 2026:** The owner reaffirmed no paid resources
and rejected further provider/third-party-host searches in favor of HALLOW's
own execution engine. All provider account/quote/allocation instructions below
are historical and inactive. No charge or allocation occurred. Keep this source
as prior engineering work; current work is the existing first-party jsnow
compiler/runtime, with performance and phone-budget claims still unqualified.
See `Docs/HALLOW-PRODUCT-FLOW.md` before acting on older setup instructions.

**Historical direction — 29 October 2026:** The owner now delegates CPU/GPU
execution location after the online HALLOW-engine proposal. Use the existing
worker/launch/stream path for real GTA rather than further component sweeps.
Preserve install/connectTelegram once/upload/icon/Play, protected HALLOW and
account/game/save data. Serverless/Cocoon excluded. The earlier no-paid-resources
instruction is still active; paid quoting permission requested, no allocation
or charge approved/made. Obtain the actual regional offer and spending approval
before paid deployment. No game-capable worker is configured. The earlier source
archive/receipts remain historical snapshots, not a snapshot of current READMEs.

Selected architecture: Telegram stores original game,
engine and save packages; a HALLOW-operated host executes games and encodes
media; HALLOW on iPhone receives media/audio and sends controls. Customers only
install, connect Telegram once, upload, see an icon and Play. Operator setup
below is internal, not an additional customer application or PC requirement.

## First allocation candidate

Evaluate an AirGPU L40S machine in the nearest available location, initially
Mumbai if suitable for the actual connection, with at least 8 vCPUs, 32 GB RAM
and 250 GB SSD. The first title is the existing GTA V Legacy upload, observed
build 1.0.2845.0: 199 files/202 parts/48,861,697,255 declared bytes. Originals
stay in Telegram; the worker needs a working copy and space for Windows,
runtime dependencies and checkpoints. The iPhone does not receive game assets.

The provider advertises L40S **from USD1.20/hour**, storage USD3.50/month per
50 GB, excluding VAT. These are public starting rates, not a selected regional
quote. Obtain actual GPU/CPU/RAM/storage, Windows version, region, hourly rate,
stopped-storage charge and network terms from the authenticated dashboard.
The provider uses prepaid credit, initially USD10 or25 packs; persistent storage
is charged while stopped. No account, quote, credit purchase or allocation has
been completed by this package. Approve the exact amount/cap before charges.

This is a first GTA test candidate, not a universal game-compatibility claim.
Some titles reject virtual machines; those need their own supported host route.
GTA, drivers, input devices, display120 and media must be qualified on the actual
allocation. No GPU model name or provider advertising is a 120-FPS measurement.

Sources checked 29 October 2026:
[provider pricing and locations](https://airgpu.com/),
[billing](https://help.airgpu.com/guides/how-billing-works),
[known game issues](https://help.airgpu.com/games/).

## Deployment sequence

1. Confirm actual region latency, full Windows access, compatible graphics/
   NVENC driver, public stream connectivity, working controller support and
   actual120-Hz capture mode before the GTA run. Keep provider/player identities
   and passwords private. An existing provider Sunshine configuration requires
   review before any credential changes. Do not run the bootstrap over an
   existing HALLOW deployment or player account.
2. The fresh-host Windows bootstrap is
   `CloudGaming/host/windows/setup-host.ps1`. It installs software and creates
   an internal player/service, so execute it only on the approved owned host.
   Pass operator secrets from private environment variables, not chat or literal
   command history. Custom Sunshine certificate locations use
   `-SunshineCertificate <actual-public-certificate-path>`; the script derives
   and stores its SHA256 pin. The actual server certificate must match that pin.
   The full Windows installer, account APIs and provider setup are unqualified
   until a real host run; passing helper controls does not establish deployment.
3. Start the existing Telegram linking/handoff service on the worker, using
   verified TLS, its private bot authorization and the selected user's approved
   references. Do not export the phone's Telegram account database/keys. The
   worker restores directly from Telegram; no game payload passes through the
   iPhone. Existing catalog/handoff components still need a live worker test.
4. With the service stopped, no active sessions and the same worker lock/data
   directory, use `Scripts/run_hallow_telegram_gta.py` for the exact GTA target.
   It validates original layout and EXE identities, restores/rehashes worker
   bytes, then launches the normal game launcher. Use legitimate game/account
   authorization and preserve saves. Do not execute unrelated bonus installers.
5. The first acceptance is GTA Story Mode with real input and a recorded scene/
   benchmark. Measure original game presentations with PresentMon, capture/
   encoder delivery, phone decoding/presentation, audio, controls, network loss,
   Pause/Resume and Exit separately. Menus/loading and repeated/generated video
   frames do not qualify as real120 gameplay.
6. Measure active-session phone CPU and GPU separately, aiming below10% with
   explicit definitions. Whole-app getrusage is supporting evidence, not total
   device CPU/GPU measurement. Report interval peaks as well as averages; use
   Instruments Activity Monitor/Metal System Trace on the actual phone for
   qualification. Record thermal state, surface temperature, battery, brightness,
   network, charging and ambient conditions through a sustained session. GPU and
   temperature measurements that are unavailable remain unknown, not zero.

The existing receiver requires hardware H264 decoding, uses the system display
layer and bounded frames, and contains no PC-game renderer/simulation. Its
requested720p120 setting is not a measured120 result. Keep game graphics settings
and stream resolution/bitrate explicit and adjust server-side work using actual
performance evidence. The installed HALLOW remains protected; engineering phone
deployment uses the existing separate test identity.

## Existing commands

Run from the complete source/package root on the authorized Windows worker:

```text
python Scripts/run_hallow_telegram_gta.py --config C:/HallowCloud/hallow-cloud.toml --host gpu-1 --target CloudGaming/gta/GTA-LEGACY-2845.target.json --target-sha256 4c96e823f13168a873c85cdead7d990766ac90b2fd29747c3aca19e6f8b706f8 --output gta-first-preflight
```

The exact linked account/device token belongs in `HALLOW_DEVICE_TOKEN`, not
arguments or shared reports. Only after preflight and prepared account access,
use a new output directory with `--run --target-fps 120 --startup-timeout 180`
and an existing official `--presentmon` executable. The startup deadline waits
for the actual prepared GTA5 process; it is separate from the capture interval.
The job preserves game/launcher processes. Read each receipt's actual stage.

No game has launched and no gameplay120, below10% phone load or sustained heat
result has been established by this host-source package.

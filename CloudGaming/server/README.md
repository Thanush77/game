# HALLOW worker preparation service

**Current owner decision — 29 October 2026:** Owner reaffirmed no paid resources
and rejected further provider/third-party-host searches. Work on HALLOW's own
jsnow execution engine. This service remains prior prepared source; no provider
setup/quote/allocation is pending. Preserve Telegram originals, the complete
customer workflow, the installed app/data and the phone-load/AAA120 targets.
Native code optimizations do not qualify the whole-game target. Read
`Docs/HALLOW-PRODUCT-FLOW.md` for current scope.

**Historical owner decision — 29 October 2026:** CPU/GPU execution location is
delegated. Telegram stores originals/engine/saves; HALLOW online worker executes
games and encodes media; native iPhone handles media/control/UI/network. Targets:
actualAAA120/max settings, at most10% phoneCPU/GPU and low four-hour heat. Preserve
install/login/upload/icon/Play, installedHALLOW/account/game/save data. Serverless/
Cocoon excluded. No worker is configured. Earlier no-paid-resources instruction
remains; paid quoting permission requested before any allocation/charge. Reuse
existing launch/stream components for real gameplay; no new synthetic sweeps.

This service prepares Telegram-backed working copies on a game worker, manages
exclusive sessions through Sunshine, and backs up/restores game saves. Game
data and CPU/GPU work belong off the iPhone. There is currently **no configured
remote GTA worker**. User-confirmed resources are Telegram plus the development
Mac. The code and tests do not allocate compute or establish GTA compatibility.

Run the service tests from the repository root:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r CloudGaming/server/requirements.txt
PYTHONPATH=CloudGaming/server .venv/bin/python -m unittest discover -s CloudGaming/server/tests -t CloudGaming/server -v
```

The suite has 73 tests as of 2026-10-28. Telegram and Sunshine game-session
operations use explicit test doubles; file preparation, corruption repair, ZIP
validation, save rollback and HTTP API operations use actual local files and
sockets. Six Sunshine transport tests also use actual local TLS servers and
certificate-pin rejection. Apple certificate policy validation executes on
macOS and skips elsewhere. No test starts GTA, sends a live Telegram message
or rents a GPU host.

## Existing Saved Messages inventories

`Scripts/restore_hallow_saved_game.py` validates the native app's exact manifest
and defaults to an offline plan. It uses the existing preparer for explicit
restores, preserving file paths/part offsets and hashing disk bytes. It never
scans unrelated chat files or forwards/sends/deletes messages. A restore requires
an already authorized user session matching the manifest and an explicitly
selected new/owned workspace; it never prompts for login or adopts an existing
game installation. Source checks and resumable integrity have 12 new controls.
Version-1 inventories without upload-time hashes use first-download hash
anchoring, not publisher authentication. The release fetcher delegates here.

This is internal storage tooling, not a compute deployment or an extra customer
setup requirement. Current owner scope delegates execution location and
excludes Serverless/Cocoon. No actual GPU worker is connected. See
`Reports/local/hallow-saved-restore-20261028/RESULTS.md` for tested scope,
including the successful metadata-only live check of all202 GTA documents.

For the exact GTA Legacy target, `Scripts/run_hallow_telegram_gta.py` joins
linked-bot preparation directly to the worker launch test. See
[GTA worker instructions](../gta/README.md). It runs on an already allocated
worker, checks the runtime before downloading and never provisions a machine.
Both the service and standalone job hold `data_dir/worker.lock`; stop the
service before the acceptance job and use the same data directory. All
processes sharing a worker must use this same lock. Do not remove a live lock
file or start multiple data-directory instances against the same worker cache.
Saved active sessions and running GTA processes cause the job to refuse work.
The OS releases the advisory lock after a crash; saved active sessions still
require operator review. Windows locking and process checks await a real worker
run; local controls qualified the macOS locking path.

## Integrity and recovery

Cached game parts are rehashed before reuse, including same-size corruption.
The downloader writes through a bounded independent hash writer; the service
checks exact length, reported hash, manifest/prior source hash, flushed disk
bytes and source-message identity. Only verified parts receive reusable
receipts. Old manifests without hashes anchor integrity on the first successful
download. This is not publisher authentication.

ZIP extraction validates member paths/types/conflicts and available expanded
disk space, then CRC-checks all members in staging before replacing assets.
Full extraction receipts bind filenames, lengths and hashes to the verified
archive identity. Damaged extracted files are repaired from the cached archive.
Non-ZIP extraction is unqualified and refused. The worker metadata namespace
is reserved. Preparation remains unavailable until all checks complete.

Save restores verify bounded downloaded bytes and stage the entire ZIP before
changing live saves. Existing saves move into rollback storage; replacement
failures restore them, and an unsuccessful rollback retains recovery files for
the operator. Failed uploads keep a pending backup. These tests cover handled
failures; abrupt machine loss during commit, sandbox isolation and actual
multi-user GPU deployment remain unqualified.

The current implementation opens worker files in the service's filesystem.
Deploy it on the worker with its configured cache/profile paths accessible.
A remote Sunshine URL alone does not make a Windows SSD available to a service
running on this Mac. Multi-machine deployments need authenticated worker agents
or qualified mounted storage and process/session isolation.

## Integration contract

`GET /v1/capabilities` requires device authentication and returns configured
worker count, profiles and the `sunshine-gamestream` transport. Configuration
is distinct from physical title qualification. The existing original-Arena
pinned-TLS/H264 client does **not** implement this Sunshine transport. A compatible
client or a separately qualified capture/encode/input adapter is required
before enabling GTA Play.

The pinned core now builds/links for Mac and iOS, with local rejection/cleanup
controls. Pairing, media, audio, input and app integration remain open:
[GameStream component](../gameStream/README.md). A static-library build alone
does not make the installed phone app compatible.

Starting a game without any worker returns `503 / no_hosts` immediately.
Prepared files alone do not establish rendering, input or sustained performance.
The copied `hallow-cloud.example.toml` is an operator template with empty
credentials/documentation addresses, not a functioning provider configuration.

The service's own bot uses MTProto to retrieve forwarded parts and send saves.
The intended app integration forwards references server-side after clear user
consent; it must not transfer account database keys or pipe game payloads
through the phone. This bot workflow is not connected to the currently installed
iPhone app and has not been live-qualified. No new bot/provider was created.

Before deployment, require the qualified GPU worker/runtime, a compatible video
client, live bot access, full original-content verification, TLS, credential
isolation, save recovery and sustained performance testing. Keep actual tokens,
session databases, keys, game files and operator configuration out of version
control. Identity generation refuses overwriting existing credentials, creates
private keys with mode 0600 and includes the server-authentication extensions
validated by Apple's SSL policy.

## Actual engine preparation control

With the earlier original Mac engine and Telegram transfer receipt available:

```sh
PYTHONPATH=CloudGaming/server .venv/bin/python CloudGaming/server/lab/prepare_worker_fixture.py \
  --engine Reports/local/hallow-mission-20261023/engine-restored-v13.bin \
  --receipt Reports/hallow-mission-20261023/engine-telegram-transfer-v13.json \
  --output Reports/local/worker-fixture-fresh
```

This opt-in test verifies exact binary identity, cache reuse, one-part repair
and actual hardware video production on the Intel Mac. Its gateway reads local
files; it must not be reported as a new live Telegram transfer or Telegram GPU
execution. The 2026-10-24 run produced 90 frames with zero host failures.

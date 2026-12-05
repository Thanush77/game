#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Restore the linked user's exact GTA directly onto an existing worker, then launch.

Run on the allocated worker, using the same config/data directory as its service.
No server provisioning, account creation, message forwarding or phone transfer.
Without --run this only checks prerequisites; no Telegram connection is opened.
"""
from __future__ import annotations

import argparse
import asyncio
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import sys

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "CloudGaming" / "server"))

import run_hallow_gta_worker as acceptance
from hallow_cloud import config
from hallow_cloud.manifest import Manifest
from hallow_cloud.preparation import Preparer, missing_parts
from hallow_cloud.profiles import Profile
from hallow_cloud.store import Store
from hallow_cloud.telegram import TelethonGateway
from hallow_cloud.worker_lock import WorkerBusy, WorkerLock


class JobBlocked(Exception):
    def __init__(self, *codes):
        self.codes = list(codes)


def bind_manifest(target: dict, manifest: Manifest | None) -> Manifest:
    """Require this exact loose-file target; no edition substitution or archive overlay."""
    if manifest is None:
        raise JobBlocked("LINKED_GTA_TELEGRAM_MANIFEST_REQUIRED")
    if target.get("game") != "GTA5" or manifest.game != "GTA5":
        raise JobBlocked("EXACT_GTA_TARGET_REQUIRED")
    expected = {f["path"]: f["size"] for f in target["files"]}
    actual = {f.path: f.size for f in manifest.files}
    if actual != expected or any(f.extract for f in manifest.files):
        raise JobBlocked("TELEGRAM_MANIFEST_DIFFERS_FROM_EXACT_GTA_TARGET")
    return manifest


async def ignore_incoming(*unused):
    # Read-only preparation job. Linking/forwarding belongs to the existing bot/app flow.
    pass


async def execute_job(args, report, *, gateway_factory=TelethonGateway):
    if args.target.stat().st_size > 2 * 1024 * 1024:
        raise JobBlocked("TARGET_METADATA_BOUND_EXCEEDED")
    target_bytes = args.target.read_bytes()
    report["targetSHA256"] = hashlib.sha256(target_bytes).hexdigest()
    if report["targetSHA256"] != args.target_sha256:
        raise JobBlocked("EXACT_GTA_TARGET_HASH_MISMATCH")
    target = acceptance.validate_target(json.loads(target_bytes))
    cfg = config.load(args.config)
    host = next((h for h in cfg.hosts if h.id == args.host), None)
    report["runtime"] = acceptance.probe_runtime(args.wine)
    blockers = list(report["runtime"]["blockers"])
    if host is None:
        blockers.append("EXISTING_ALLOCATED_WORKER_CONFIG_REQUIRED")
    if cfg.telegram is None:
        blockers.append("AUTHORIZED_TELEGRAM_GATEWAY_REQUIRED")
    database = cfg.data_dir / "hallow.db"
    if not database.is_file():
        blockers.append("EXISTING_LINKED_SERVICE_DATABASE_REQUIRED")
    token = os.environ.get("HALLOW_DEVICE_TOKEN", "")
    if not token:
        blockers.append("EXISTING_DEVICE_TOKEN_REQUIRED_IN_ENVIRONMENT")
    if blockers:
        raise JobBlocked(*blockers)
    if not 1 <= cfg.prepare_parallel <= 8:
        raise JobBlocked("PREPARATION_PARALLELISM_OUT_OF_BOUNDS")

    with WorkerLock(cfg.data_dir):
        store = Store(database)
        try:
            user = store.user_for_token(token)
            if user is None:
                raise JobBlocked("DEVICE_NOT_LINKED_TO_THIS_SERVICE")
            # Never interfere with a saved active session, including after a crash.
            if any(s.get("state") not in {"ended", "failed"} for s in store.sessions()):
                raise JobBlocked("EXISTING_SESSION_REQUIRES_OPERATOR_REVIEW")
            if acceptance.active_game_pids():
                raise JobBlocked("EXISTING_GTA_PROCESS_MUST_BE_PRESERVED")
            manifest = bind_manifest(target, store.manifest(user, "GTA5"))
            missing = missing_parts(manifest, store.telegram_parts(user, "GTA5"))
            if missing:
                report["missingForwardedPartCount"] = len(missing)
                raise JobBlocked("GAME_PARTS_NOT_YET_AVAILABLE_TO_LINKED_BOT")
            report["telegramManifest"] = {
                "sha256": manifest.digest, "files": len(manifest.files),
                "parts": sum(len(f.parts) for f in manifest.files), "bytes": manifest.total,
            }
            if not args.run:
                report["status"] = "GTA_WORKER_JOB_PREFLIGHT_PASSED_LIVE_ACCESS_UNTESTED"
                return 0

            # All caches stay protected: this acceptance job never evicts other games.
            protected = {(g.host, g.user, g.game) for g in store.host_games()}
            profile = Profile("GTA5", "GTA V Legacy exact target", (target["launchExecutable"],),
                              required=tuple(f["path"] for f in target["files"]))
            tg = cfg.telegram
            gateway = gateway_factory(tg.api_id, tg.api_hash, tg.bot_token, tg.session,
                                      ignore_incoming, ignore_incoming)
            try:
                report["telegramConnectionAttempted"] = True
                await asyncio.wait_for(gateway.start(), timeout=60)
                preparer = Preparer(store, gateway, {"GTA5": profile}, cfg.prepare_parallel,
                                    protected=lambda: protected)
                report["preparationStarted"] = True
                root = await asyncio.wait_for(preparer.ensure(host, user, "GTA5"), args.restore_timeout)
            finally:
                await asyncio.wait_for(gateway.stop(), timeout=20)
            report["gameFiles"] = await asyncio.to_thread(acceptance.check_game, root, target)
            if not report["gameFiles"]["prepared"]:
                (root / ".hallow" / "prepared.json").unlink(missing_ok=True)
                store.set_host_game(host.id, user, "GTA5", manifest.digest, "failed",
                                    "exact GTA executable identity mismatch", manifest.total, manifest.total)
                raise JobBlocked("RESTORED_GAME_EXECUTABLE_IDENTITY_OR_LAYOUT_MISMATCH")
            report["workerPrepared"] = True
            command = [sys.executable, str(REPO / "Scripts" / "run_hallow_gta_worker.py"),
                       "--target", str(args.target.resolve()), "--target-sha256", args.target_sha256,
                       "--game-root", str(root.resolve()), "--output", str(args.output.resolve() / "launch"),
                       "--run", "--seconds", str(args.seconds), "--target-fps", str(args.target_fps),
                       "--startup-timeout", str(args.startup_timeout)]
            if args.wine:
                command.extend(["--wine", str(args.wine.resolve())])
            if args.presentmon:
                command.extend(["--presentmon", str(args.presentmon.resolve())])
            # Do not expose HALLOW account/service credentials to the game launcher.
            # This is environment filtering, not a qualified game sandbox.
            game_env = {k: v for k, v in os.environ.items() if not k.upper().startswith("HALLOW_")}
            with (args.output / "acceptance.log").open("wb") as log:
                process = await asyncio.create_subprocess_exec(*command, env=game_env, stdout=log,
                                                               stderr=asyncio.subprocess.STDOUT)
                code = await process.wait()
            report["acceptanceExitCode"] = code
            receipt = args.output / "launch" / "receipt.json"
            if not receipt.is_file() or receipt.stat().st_size > 1024 * 1024:
                raise JobBlocked("WORKER_ACCEPTANCE_RECEIPT_REQUIRED")
            launch = json.loads(receipt.read_text())
            report["gameLaunchAttempted"] = launch["gameLaunchAttempted"]
            report["gameProcessObserved"] = launch.get("gameProcessObserved", False)
            for field in ("gameProcess", "startupWaitSeconds", "presentationMetrics", "gameLeftRunning", "launcherLeftRunning"):
                if field in launch:
                    report[field] = launch[field]
            report["launchStatus"] = launch["status"]
            report["status"] = ("GTA_WORKER_JOB_LAUNCH_RECORDED_GAMEPLAY_UNVERIFIED" if code == 0
                                else "GTA_WORKER_ACCEPTANCE_DID_NOT_PASS")
            report["blockers"].extend(launch.get("blockers", []))
            # No parser or process launch alone can assert real responsive gameplay.
            return code
        finally:
            store.close()


def parser():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--config", type=Path, required=True)
    p.add_argument("--host", required=True, help="Existing worker ID; this job executes on the current machine")
    p.add_argument("--target", type=Path, required=True)
    p.add_argument("--target-sha256", required=True)
    p.add_argument("--output", type=Path, required=True, help="New private receipt directory")
    p.add_argument("--run", action="store_true", help="Restore directly onto this worker and attempt GTA launch")
    p.add_argument("--wine", type=Path)
    p.add_argument("--presentmon", type=Path)
    p.add_argument("--seconds", type=int, choices=range(30, 121), default=60)
    p.add_argument("--startup-timeout", type=int, choices=range(1, 901), default=180)
    p.add_argument("--target-fps", type=int, choices=[30, 60, 90, 120], default=120)
    p.add_argument("--restore-timeout", type=int, choices=range(60, 86401), default=7200)
    return p


def main():
    args = parser().parse_args()
    args.output = args.output.resolve()
    args.output.mkdir(parents=True, exist_ok=False, mode=0o700)
    report = {
        "schema": "hallow.telegram-gta-worker-job/1", "atUTC": datetime.now(timezone.utc).isoformat(),
        "sourceSHA256": acceptance.sha(Path(__file__)), "acceptanceSourceSHA256": acceptance.sha(
            REPO / "Scripts" / "run_hallow_gta_worker.py"),
        "hostPlatform": platform.system(), "hostArchitecture": platform.machine(),
        "status": "INCOMPLETE", "blockers": [], "telegramConnectionAttempted": False,
        "preparationStarted": False, "workerPrepared": False, "gameLaunchAttempted": False,
        "gameProcessObserved": False, "startupTimeoutSeconds": args.startup_timeout,
        "gtaGameplay": False, "telegramWorkerIdentityVerified": False,
        "cocoonWorkerIdentityVerified": False,
        "phoneGameExecution": False, "phoneGameInstallation": False, "resourceProvisioningAttempted": False,
    }
    code = 1
    try:
        code = asyncio.run(execute_job(args, report))
    except JobBlocked as error:
        report["status"] = "GTA_WORKER_JOB_PREREQUISITES_NOT_MET"
        report["blockers"].extend(error.codes)
        code = 2
    except WorkerBusy:
        report["status"] = "GTA_WORKER_JOB_PREREQUISITES_NOT_MET"
        report["blockers"].append("WORKER_ALREADY_OWNED_BY_SERVICE_OR_JOB")
        code = 2
    except Exception as error:
        # Library/Telegram exceptions may contain tokens or account identifiers.
        report["status"] = "FAILED"
        report["failureType"] = type(error).__name__
    finally:
        (args.output / "receipt.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"status": report["status"], "blockers": report["blockers"],
                      "gameLaunchAttempted": report["gameLaunchAttempted"],
                      "receipt": str(args.output / "receipt.json")}))
    return code


if __name__ == "__main__":
    sys.exit(main())

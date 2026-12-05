#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Publish/recover one exact existing inventory in the owner's Saved Messages.

Default is offline. --publish sends only the small catalog, validates source
metadata and recovers with a fresh in-memory client. Never logs in interactively,
changes the original session database, downloads games or contacts a bot.
"""
from __future__ import annotations
import argparse
import asyncio
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import sqlite3
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "CloudGaming/server"))
from hallow_cloud.catalog import CatalogCommit, MAX_INVENTORY
from hallow_cloud.catalog_telegram import OwnSavedCatalog


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def private_write(path, data):
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as file:
        file.write(data)


def configuration(path):
    values = {}
    for line in path.read_text().splitlines():
        match = re.fullmatch(r"\s*(?:export\s+)?(HALO_API_ID|HALO_API_HASH)\s*=\s*(.*?)\s*", line)
        if match:
            words = shlex.split(match[2], comments=True)
            if len(words) != 1:
                raise ValueError("invalid local application configuration")
            values[match[1]] = words[0]
    identifier = int(values["HALO_API_ID"])
    secret = values["HALO_API_HASH"]
    if not 0 < identifier < 1 << 31 or not re.fullmatch(r"[0-9a-fA-F]{32}", secret):
        raise ValueError("invalid local application configuration")
    return identifier, secret


async def execute(args, commit, report):
    from telethon import TelegramClient
    from telethon.crypto import AuthKey
    from telethon.sessions import MemorySession
    if not args.session or not args.api_config:
        raise ValueError("existing session and local API configuration required")
    session_path = args.session.resolve()
    if not session_path.is_file():
        raise ValueError("existing authorized session required")
    api_id, api_hash = configuration(args.api_config)
    with sqlite3.connect(session_path.as_uri() + "?mode=ro", uri=True) as database:
        row = database.execute("SELECT dc_id,server_address,port,auth_key FROM sessions").fetchone()
    if row is None or not row[3]:
        raise ValueError("existing authorized session required")

    def client(read_only=False):
        session = MemorySession()
        session.set_dc(row[0], row[1], row[2])
        session.auth_key = AuthKey(data=row[3])
        result = TelegramClient(session, api_id, api_hash, flood_sleep_threshold=0, request_retries=1)
        # Identity is fixed for this immutable in-memory authorization key. The
        # generic transport still checks identity at every boundary, but those
        # checks need not issue redundant users.getUsers RPCs. A new connection
        # independently verifies identity; login/logout are forbidden below.
        get_me = result.get_me
        identity = None
        async def fixed_identity():
            nonlocal identity
            if identity is None:
                identity = await get_me()
            return identity
        result.get_me = fixed_identity
        get_messages = result.get_messages
        last_metadata_rpc = 0.0
        metadata_lane = asyncio.Lock()
        async def paced_messages(*args, **kwargs):
            nonlocal last_metadata_rpc
            async with metadata_lane:
                now = asyncio.get_running_loop().time()
                if last_metadata_rpc:
                    await asyncio.sleep(max(0, 2-(now-last_metadata_rpc)))
                try:
                    return await get_messages(*args, **kwargs)
                finally:
                    last_metadata_rpc = asyncio.get_running_loop().time()
        result.get_messages = paced_messages
        # Forbid any accidental wider mutation/downloader path in this experiment.
        def forbidden(*args, **kwargs):
            raise AssertionError("operation outside catalog qualification")
        for name in ("send_message", "forward_messages", "delete_messages", "download_media", "start", "sign_in", "log_out"):
            setattr(result, name, forbidden)
        if read_only:
            result.send_file = forbidden
        return result

    if args.recover_only:
        binding = json.loads(args.published_binding.read_bytes())
        if binding.get("owner") != commit.owner or binding.get("digest") != commit.digest:
            raise ValueError("recovery binding disagrees with the source inventory")
        message = binding["mtprotoMessage"]
        report["recoverOnlyNoSendsAllowed"] = True
    else:
        first = client()
        try:
            await first.connect()
            report["telegramConnected"] = True
            if not await first.is_user_authorized():
                raise ValueError("session is not already authorized")
            api = OwnSavedCatalog(first, commit.owner)
            try:
                message, reused = await api.publish(commit)
            finally:
                report.update(catalogMessagesSent=api.sent, catalogBytesUploaded=api.uploaded_bytes,
                              publicationMetadataBytesRead=api.metadata_downloaded_bytes)
            report.update(publishedCatalogConfirmed=True, existingCommitReused=reused)
            binding = {"owner": commit.owner, "tdlibMessage": message*(1 << 20),
                       "mtprotoMessage": message, "caption": commit.caption, "digest": commit.digest}
            private_write(args.output / "private/published-binding.json", json.dumps(binding).encode())
        finally:
            await first.disconnect()

    # A new process/client state has no original manifest and no publisher cache.
    fresh = client(read_only=True)
    try:
        await fresh.connect()
        report["telegramConnected"] = True
        if not await fresh.is_user_authorized():
            raise ValueError("fresh client is not authorized")
        me = await fresh.get_me()
        api = OwnSavedCatalog(fresh, me.id)
        found = None
        deadline = asyncio.get_running_loop().time()+15
        while True:
            recovered = await api.recover()
            found = next((c for c in recovered.commits if c.digest == commit.digest), None)
            if found is not None or asyncio.get_running_loop().time() >= deadline:
                break
            await asyncio.sleep(1)
        if found is None or recovered.truncated or recovered.conflicts:
            raise ValueError("fresh discovery did not verify the published catalog")
        # Source metadata was just verified by recover(). Check the existing
        # commit lookup without re-fetching all game references or permitting a send.
        again = await api.find(found)
        if again != message or api.sent != 0:
            raise AssertionError("existing catalog lookup disagreed")
        private_write(args.output / "private/recovered-native-inventory.json", found.inventory_bytes)
        private_write(args.output / "private/recovered-commit.json", found.data)
        report.update(freshClientRecovery=True, discoveredCatalogs=len(recovered.commits),
            rejectedCatalogs=recovered.rejected, existingCommitLookupReused=True,
            recoveredDigest=found.digest, recoveryMetadataBytesRead=api.metadata_downloaded_bytes,
            allExactSourceBindingsMatched=True, status="PASS_LIVE_CATALOG_STORAGE_ONLY",
            catalogMessagesSentDuringRecovery=api.sent)
    finally:
        await fresh.disconnect()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True, help="new private evidence directory")
    operations = parser.add_mutually_exclusive_group()
    operations.add_argument("--publish", action="store_true", help="send the catalog only to this account's Saved Messages")
    operations.add_argument("--recover-only", action="store_true", help="recover an existing confirmed catalog; sends are forbidden")
    parser.add_argument("--published-binding", type=Path, help="private exact binding from an earlier confirmed publication")
    parser.add_argument("--backoff-receipt", type=Path, help="honor the server retry time recorded by a prior attempt")
    parser.add_argument("--session", type=Path, help="existing Telethon session database, opened read-only")
    parser.add_argument("--api-config", type=Path, help="local HALO_API_ID/HALO_API_HASH configuration; never printed")
    args = parser.parse_args()
    args.output = args.output.resolve()
    args.output.mkdir(mode=0o700, parents=True, exist_ok=False)
    (args.output / "private").mkdir(mode=0o700)
    live = args.publish or args.recover_only
    tracked = [args.manifest] + ([args.session, args.api_config] if live and args.session and args.api_config else [])
    if args.published_binding:
        tracked.append(args.published_binding)
    originals = {}
    report = {"status":"NOT_COMPLETED", "startedUTC":datetime.now(timezone.utc).isoformat(),
        "telegramConnected":False, "catalogMessagesSent":0, "gameBytesDownloaded":0,
        "gameBytesUploaded":0, "gameExecuted":False, "phoneUsed":False,
        "physicalFreshInstallQualified":False, "gameplayQualified":False,
        "sourceSHA256":{str(p.relative_to(ROOT)):sha(p) for p in [Path(__file__),
            ROOT/"CloudGaming/server/hallow_cloud/catalog.py",
            ROOT/"CloudGaming/server/hallow_cloud/catalog_telegram.py",
            ROOT/"CloudGaming/server/hallow_cloud/saved_upload.py"]}}
    try:
        originals = {p:sha(p) for p in tracked}
        if args.manifest.stat().st_size > MAX_INVENTORY:
            raise ValueError("inventory bound")
        native = args.manifest.read_bytes()
        owner = json.loads(native)["chat"]
        commit = CatalogCommit.create(native, owner)
        report.update(files=len(commit.saved.manifest.files), parts=len(commit.saved.parts),
            declaredGameBytes=commit.saved.manifest.total, catalogBytes=len(commit.data),
            catalogDigest=commit.digest, inventorySHA256=originals[args.manifest])
        if args.recover_only and not args.published_binding:
            raise ValueError("recover-only requires the earlier exact private binding")
        if args.backoff_receipt:
            backoff = json.loads(args.backoff_receipt.read_bytes())
            if backoff.get("catalogDigest") != commit.digest:
                raise ValueError("backoff receipt belongs to another catalog")
            if backoff.get("retryAfterUTC"):
                retry_at = datetime.fromisoformat(backoff["retryAfterUTC"])
                if retry_at.tzinfo is None:
                    raise ValueError("backoff receipt has no timezone")
                if datetime.now(timezone.utc) < retry_at:
                    report.update(status="WAITING_FOR_TELEGRAM_RETRY", retryAfterUTC=retry_at.isoformat())
                    raise ValueError("server-requested backoff has not elapsed")
        if live:
            report["metadataMinimumRequestIntervalSeconds"] = 2
            asyncio.run(asyncio.wait_for(execute(args, commit, report), timeout=120))
        else:
            report["status"] = "OFFLINE_CATALOG_PUBLICATION_PLAN"
    except Exception as error:
        report["errorType"] = type(error).__name__
        if type(getattr(error, "seconds", None)) is int and error.seconds >= 0:
            from datetime import timedelta
            report["retryAfterSeconds"] = error.seconds
            report["retryAfterUTC"] = (datetime.now(timezone.utc)+timedelta(seconds=error.seconds)).isoformat()
        request = getattr(error, "request", None)
        if request is not None:
            report["failedRequestType"] = type(request).__name__
    finally:
        report["originalInputsUnchanged"] = all(sha(p)==h for p,h in originals.items())
        report["sourcesUnchanged"] = all(sha(ROOT/p)==h for p,h in report["sourceSHA256"].items())
        if not report["originalInputsUnchanged"] or not report["sourcesUnchanged"]:
            report["status"] = "INPUT_CHANGED_NOT_QUALIFIED"
        report["completedUTC"] = datetime.now(timezone.utc).isoformat()
        (args.output / "receipt.json").write_text(json.dumps(report, indent=2)+"\n")
    print(json.dumps(report, indent=2))
    return 0 if report["status"] in {"OFFLINE_CATALOG_PUBLICATION_PLAN", "PASS_LIVE_CATALOG_STORAGE_ONLY"} else 2


if __name__ == "__main__":
    raise SystemExit(main())

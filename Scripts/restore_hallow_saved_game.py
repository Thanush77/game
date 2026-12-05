#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Plan or explicitly restore a HALLOW Telegram inventory. Never launches a game.

Default is offline metadata validation with no account connection or disk writes.
--execute requires an existing authorized user session and a new/owned workspace.
This engineering tool is not a customer setup step or a compute provisioning API.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
from pathlib import Path
import sys

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "CloudGaming/server"))
from hallow_cloud.saved_upload import MAX_METADATA_BYTES, SavedMessagesGateway, SavedUpload, restore


async def execute(args, upload):
    api_id, api_hash = os.environ.get("TG_API_ID"), os.environ.get("TG_API_HASH")
    if not api_id or not api_hash or not args.session or not args.session.is_file() or not args.out:
        raise ValueError("execution requires TG_API_ID/TG_API_HASH, an existing --session file and --out workspace")
    from telethon import TelegramClient
    client = TelegramClient(str(args.session), int(api_id), api_hash)
    try:
        await client.connect()                # never starts interactive login or a bot
        if not await client.is_user_authorized():
            raise ValueError("the supplied session is not already authorized")
        return await restore(upload, SavedMessagesGateway(client, upload), args.out,
                             reserve_bytes=args.reserve_mib * 1024 * 1024, parallel=args.parallel)
    finally:
        await client.disconnect()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True, help="HALLOW Saved Messages manifest, not a chat export")
    parser.add_argument("--out", type=Path, help="new/owned restore workspace; game files go below its cache directory")
    parser.add_argument("--execute", action="store_true", help="connect existing session and download to the selected workspace")
    parser.add_argument("--session", type=Path, help="existing authorized Telethon .session file; no login prompts")
    parser.add_argument("--require-content-hashes", action="store_true", help="refuse manifests without upload-time part hashes")
    parser.add_argument("--parallel", type=int, default=2, choices=range(1, 9))
    parser.add_argument("--reserve-mib", type=int, default=1024)
    args = parser.parse_args()
    try:
        if args.reserve_mib < 0 or args.manifest.stat().st_size > MAX_METADATA_BYTES:
            raise ValueError("invalid metadata size or disk reserve")
        upload = SavedUpload.read(args.manifest.read_bytes())
        if args.require_content_hashes and not upload.summary()["allPartsHaveUploadHashes"]:
            raise ValueError("this inventory lacks upload-time content hashes")
        result = (asyncio.run(execute(args, upload)) if args.execute else
                  {**upload.summary(), "status": "OFFLINE_RESTORE_PLAN", "telegramConnected": False,
                   "diskWrites": False, "gameBytesDownloaded": 0})
        print(json.dumps(result, indent=2))
        return 0
    except Exception as error:
        print(json.dumps({"status": "RESTORE_NOT_COMPLETED", "errorType": type(error).__name__,
                          "gameExecuted": False, "gameplayQualified": False}), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())

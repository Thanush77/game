#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Approve only this signed diagnostic's fresh QR login using the owner's session.

Offline validation by default. Tokens are read from a private device-exported
file and never printed or included in the receipt. Never accepts a pasted QR.
"""
from __future__ import annotations
import argparse
import asyncio
import base64
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import sqlite3
from urllib.parse import urlsplit, parse_qs

from publish_hallow_saved_catalog import configuration


def validate_state(state, build, nonce, api_id, now=None):
    now = now or datetime.now(timezone.utc)
    if (state.get("bundle") != "local.HaloCubeNode" or state.get("build") != build
            or state.get("nonce") != nonce or not re.fullmatch(r"[0-9a-f]{32}", nonce)
            or state.get("apiID") != api_id
            or state.get("state") != "authorizationStateWaitOtherDeviceConfirmation"):
        raise ValueError("device/build/run/account application binding mismatch")
    created = datetime.fromisoformat(state["createdUTC"].replace("Z", "+00:00"))
    if created.tzinfo is None or not -2 <= (now-created).total_seconds() <= 25:
        raise ValueError("QR state is stale or has an invalid clock")
    link = state.get("link")
    if not isinstance(link, str) or len(link) > 2048:
        raise ValueError("invalid diagnostic QR URI")
    url = urlsplit(link)
    query = parse_qs(url.query, strict_parsing=True)
    if (url.scheme != "tg" or url.netloc != "login" or url.path or url.fragment
            or set(query) != {"token"} or len(query["token"]) != 1):
        raise ValueError("invalid diagnostic QR URI")
    encoded = query["token"][0]
    if not re.fullmatch(r"[A-Za-z0-9_-]{20,344}={0,2}", encoded):
        raise ValueError("invalid diagnostic QR token")
    token = base64.b64decode(encoded+"="*(-len(encoded)%4), altchars=b"-_", validate=True)
    if not 16 <= len(token) <= 256 or base64.urlsafe_b64encode(token).decode().rstrip("=") != encoded.rstrip("="):
        raise ValueError("invalid diagnostic QR token")
    return token


async def approve(args, token, owner, api_id, api_hash, report):
    from telethon import TelegramClient, functions
    from telethon.crypto import AuthKey
    from telethon.sessions import MemorySession
    with sqlite3.connect(args.session.resolve().as_uri()+"?mode=ro", uri=True) as database:
        row = database.execute("SELECT dc_id,server_address,port,auth_key FROM sessions").fetchone()
    if row is None or not row[3]:
        raise ValueError("existing authorized session required")
    session = MemorySession()
    session.set_dc(row[0], row[1], row[2])
    session.auth_key = AuthKey(data=row[3])
    client = TelegramClient(session, api_id, api_hash, flood_sleep_threshold=0, request_retries=1)
    try:
        await client.connect()
        report["telegramConnected"] = True
        if not await client.is_user_authorized():
            raise ValueError("existing session is not authorized")
        me = await client.get_me()
        if me is None or me.id != owner or getattr(me, "bot", True):
            raise ValueError("session does not own the game inventory")
        # Recheck the short-lived state after connection before approving.
        expected_api_id=args.expected_api_id or api_id
        fresh = validate_state(json.loads(args.state.read_bytes()), args.build, args.nonce, expected_api_id)
        if fresh != token:
            raise ValueError("QR state changed before approval")
        authorization = await client(functions.auth.AcceptLoginTokenRequest(token=token))
        if authorization.api_id != expected_api_id or authorization.device_model != "HALLOW catalog test":
            await client(functions.account.ResetAuthorizationRequest(hash=authorization.hash))
            report["unexpectedNewAuthorizationRevoked"] = True
            raise ValueError("new authorization does not match the diagnostic")
        report.update(status="PASS_OWN_DIAGNOSTIC_QR_ACCEPTED", ownAccountMatched=True,
                      newAuthorizationMatchesApp=True)
    finally:
        await client.disconnect()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--state", type=Path, required=True)
    p.add_argument("--build", required=True)
    p.add_argument("--nonce", required=True)
    p.add_argument("--manifest", type=Path, required=True)
    p.add_argument("--api-config", type=Path, required=True)
    p.add_argument("--expected-api-id", type=int, help="application ID read from the signed phone candidate, if different from the approving client")
    p.add_argument("--session", type=Path)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--execute", action="store_true")
    args = p.parse_args()
    args.output.mkdir(parents=True, mode=0o700, exist_ok=False)
    sha = lambda path:hashlib.sha256(path.read_bytes()).hexdigest()
    originals = {f:sha(f) for f in [args.manifest,args.api_config]+([args.session] if args.session else [])}
    report = {"status":"NOT_COMPLETED", "startedUTC":datetime.now(timezone.utc).isoformat(),
        "telegramConnected":False,"tokensLogged":False,"sessionKeyExported":False,
        "phoneCodeOrPasswordRead":False,"gameExecuted":False,"gameplayQualified":False,
        "sourceSHA256":sha(Path(__file__)),"expectedBuild":args.build}
    try:
        api_id, api_hash = configuration(args.api_config)
        state = json.loads(args.state.read_bytes())
        token = validate_state(state, args.build, args.nonce, args.expected_api_id or api_id)
        owner = json.loads(args.manifest.read_bytes())["chat"]
        if type(owner) is not int or owner <= 0:
            raise ValueError("invalid inventory owner")
        if args.execute:
            if not args.session:
                raise ValueError("existing session required")
            asyncio.run(asyncio.wait_for(approve(args,token,owner,api_id,api_hash,report),timeout=20))
        else:
            report["status"] = "PASS_OFFLINE_QR_ORIGIN_VALIDATION"
    except Exception as error:
        report["errorType"] = type(error).__name__
        if type(getattr(error,"seconds",None)) is int:
            report["retryAfterSeconds"] = error.seconds
    finally:
        report["originalInputsUnchanged"] = all(sha(f)==h for f,h in originals.items())
        report["completedUTC"] = datetime.now(timezone.utc).isoformat()
        (args.output/"receipt.json").write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps(report,indent=2))
    return 0 if report["status"].startswith("PASS_") and report["originalInputsUnchanged"] else 2


if __name__ == "__main__":
    raise SystemExit(main())

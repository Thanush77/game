#!/usr/bin/env python3
"""Read-only owner-bound media access inspection; never a compute qualification.

Uses an existing authorization in memory. No login, sends, upload, create/join/
publish, credential rotation or message-content fetch. Redacted receipts contain
no account IDs, chat IDs, titles, access hashes, stream keys or game references.
"""
import argparse
import asyncio
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sqlite3
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'Scripts'))
from publish_hallow_saved_catalog import configuration


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


async def inspect(args, report):
    from telethon import TelegramClient, functions, types
    from telethon.crypto import AuthKey
    from telethon.sessions import MemorySession

    owner = json.loads(args.owner_inventory.read_text())['chat']
    if type(owner) is not int or owner <= 0:
        raise ValueError('Invalid owner binding')
    api_id, api_hash = configuration(args.api_config)
    with sqlite3.connect(args.session.resolve().as_uri() + '?mode=ro', uri=True) as db:
        row = db.execute('SELECT dc_id,server_address,port,auth_key FROM sessions').fetchone()
    if not row or not row[3]:
        report['status'] = 'NO_EXISTING_AUTHORIZATION_NO_LOGIN_ATTEMPTED'
        return
    session = MemorySession()
    session.set_dc(row[0], row[1], row[2])
    session.auth_key = AuthKey(data=row[3])
    client = TelegramClient(session, api_id, api_hash, receive_updates=False,
                            request_retries=0, connection_retries=0,
                            flood_sleep_threshold=0, timeout=15)

    def forbidden(*unused, **kwargs):
        raise ValueError('Operation outside read-only media inspection')

    for name in ('start', 'sign_in', 'log_out', 'send_message', 'send_file',
                 'upload_file', 'forward_messages', 'edit_message',
                 'delete_messages', 'iter_messages', 'get_messages'):
        setattr(client, name, forbidden)
    try:
        await client.connect()
        report['connectionEstablished'] = True
        if not await client.is_user_authorized():
            report['status'] = 'EXISTING_SESSION_NOT_AUTHORIZED_NO_LOGIN_ATTEMPTED'
            return
        me = await client.get_me()
        if me is None or me.id != owner or getattr(me, 'bot', True):
            report['status'] = 'OWNER_BINDING_MISMATCH_NO_FURTHER_ACCOUNT_READ'
            return
        report['ownerBindingMatched'] = True
        # Dialog envelopes may contain last-message objects; never inspect or
        # retain those objects. Only owner channel identity/rights are consumed.
        response = await client(functions.messages.GetDialogsRequest(
            offset_date=None, offset_id=0, offset_peer=types.InputPeerEmpty(),
            limit=100, hash=0))
        report['dialogWindowLimit'] = 100
        report['dialogWindowExhaustive'] = isinstance(response, types.messages.Dialogs)
        channels = [c for c in response.chats
                    if isinstance(c, types.Channel) and c.creator and not c.left]
        report['ownedChannelsInWindow'] = len(channels)
        report['ownedChannelsInspectedLimit'] = 4
        report['ownedChannels'] = []
        for channel in channels[:4]:
            full = await client(functions.channels.GetFullChannelRequest(
                types.InputChannel(channel.id, channel.access_hash)))
            info = full.full_chat
            row = {'ordinal': len(report['ownedChannels']) + 1,
                   'broadcast': bool(channel.broadcast),
                   'publicUsernamePresent': bool(channel.username or channel.usernames),
                   'participantsCount': info.participants_count,
                   'activeCallPresent': info.call is not None,
                   'conversionEligibility': 'NOT_ESTABLISHED_BY_METADATA',
                   'serverComputationObserved': False}
            report['ownedChannels'].append(row)
        report['status'] = 'READ_ONLY_ACCESS_INSPECTED_NO_EXECUTION_OR_PUBLICATION'
    finally:
        await client.disconnect()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--session', type=Path, required=True)
    parser.add_argument('--api-config', type=Path, required=True)
    parser.add_argument('--owner-inventory', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    out = args.output.resolve()
    out.relative_to(ROOT / 'Reports/local')
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    original = {p: sha(p) for p in (args.session, args.api_config, args.owner_inventory)}
    report = {'schema': 'jsnow.telegram-compute-access/1', 'status': 'INCOMPLETE',
              'startedUTC': datetime.now(timezone.utc).isoformat(),
              'sourceSHA256': sha(Path(__file__)),
              'connectionEstablished': False, 'ownerBindingMatched': False,
              'loginAttempted': False, 'messagesSent': 0, 'filesUploaded': 0,
              'callsCreatedOrJoined': 0, 'streamCredentialsRequested': False,
              'gamePayloadBytesRequested': 0, 'phoneUsed': False,
              'accountOrDestinationIdentifiersLogged': False,
              'telegramGameExecutorEstablished': False, 'gameplayQualified': False,
              'fps120Qualified': False, 'longSessionHeatQualified': False}
    try:
        asyncio.run(asyncio.wait_for(inspect(args, report), timeout=60))
    except BaseException as error:
        # RPC text/tracebacks can contain request or session details. Retain a
        # bounded class/category only; never retry or attempt a new login.
        report['status'] = 'ACCESS_INSPECTION_STOPPED_NO_EXECUTION_OR_PUBLICATION'
        report['stopClass'] = type(error).__name__
    finally:
        report['protectedInputsUnchanged'] = all(sha(p) == h for p, h in original.items())
        report['sourceUnchanged'] = sha(Path(__file__)) == report['sourceSHA256']
        report['finishedUTC'] = datetime.now(timezone.utc).isoformat()
        (out / 'receipt.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report))
    return 0 if report['protectedInputsUnchanged'] and report['sourceUnchanged'] else 1


if __name__ == '__main__':
    raise SystemExit(main())

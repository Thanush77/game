#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""One private, bounded RTMP state-continuation investigation.

Creates a NEW private owner-only test channel, never publishes to any existing
channel, and invites nobody. Sends only valid synthetic state-program media.
No original media decoder, camera, microphone, game, phone, bot or paid host.
Transport acceptance/chunks do NOT qualify server computation. The fresh call
is stopped and the empty test channel removed on completion or a caught error.
"""
import argparse
import asyncio
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
from pathlib import Path
import secrets
import sqlite3
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'Scripts'))
from publish_hallow_saved_catalog import configuration


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def now():
    return datetime.now(timezone.utc).isoformat()


def load(name, relative):
    spec = importlib.util.spec_from_file_location(name, ROOT / relative)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def record_stop(report, error):
    """Keep diagnostic categories, never RPC text/credentials. Never retry."""
    report['status'] = 'BOUNDED_PRIVATE_CONTINUATION_PROBE_STOPPED_NO_COMPUTE_CLAIM'
    report['stopClass'] = type(error).__name__
    if type(error).__name__ == 'FloodWaitError':
        report['status'] = 'TELEGRAM_RATE_LIMIT_STOPPED_NO_RETRY'
        seconds = getattr(error, 'seconds', None)
        if type(seconds) is int and seconds >= 0:
            report['serverRequestedWaitSeconds'] = seconds
        report['automaticRetryScheduled'] = False


def transport_status(report):
    return ('PLAYBACK_CHUNKS_RETURNED_EXECUTION_UNVERIFIED' if report['chunks'] else
            'PRIVATE_STREAM_ACCEPTED_NO_PLAYBACK_OUTPUT_OBSERVED')


async def execute(a, out, r):
    from telethon import TelegramClient, functions, types
    from telethon.crypto import AuthKey
    from telethon.sessions import MemorySession

    state = load('jsnow_live_state', 'jsnow/Runtime/TelegramMediaStateProgram.py')
    transport = load('jsnow_live_transport', 'jsnow/Runtime/TelegramRTMPTransport.py')
    literal = load('jsnow_literal_control', 'jsnow/Runtime/TelegramLiteralVideoControl.py').LiteralVideoControl() if a.literal_control else None
    r['stage'] = 'validate-local-synthetic-fixtures-before-any-network'
    audio_config, audio_packets = transport.adts_frames(a.audio_adts.read_bytes()) if a.audio_adts else (None, ())
    owner = json.loads(a.owner_inventory.read_text())['chat']
    if type(owner) is not int or owner <= 0:
        raise ValueError('Owner binding invalid')
    api_id, api_hash = configuration(a.api_config)
    with sqlite3.connect(a.session.resolve().as_uri() + '?mode=ro', uri=True) as db:
        row = db.execute('SELECT dc_id,server_address,port,auth_key FROM sessions').fetchone()
    if not row or not row[3]:
        raise ValueError('Existing authorization required; no login')
    session = MemorySession()
    session.set_dc(row[0], row[1], row[2])
    session.auth_key = AuthKey(data=row[3])
    client = TelegramClient(session, api_id, api_hash, receive_updates=False,
                            request_retries=0, connection_retries=0,
                            flood_sleep_threshold=0, timeout=15, raise_last_call_error=True)
    publisher = transport.TelegramRTMPPublisher()
    channel = call = media_sender = producer = audio_producer = None
    nonce = secrets.token_hex(6)
    r['privateTestNameSuffix'] = nonce

    def forbidden(*unused, **kwargs):
        raise ValueError('Outside private synthetic continuation scope')

    for name in ('start', 'sign_in', 'log_out', 'send_message', 'send_file',
                 'forward_messages', 'edit_message', 'delete_messages',
                 'iter_messages', 'get_messages', 'upload_file'):
        setattr(client, name, forbidden)

    async def media_request(request):
        return await client._call(media_sender, request) if media_sender else await client(request)

    async def observe():
        r['streamChannelQueries'] += 1
        available = await media_request(functions.phone.GetGroupCallStreamChannelsRequest(call))
        rows = [{'channel': v.channel, 'lastTimestampMs': v.last_timestamp_ms}
                for v in available.channels]
        r['streamObservations'].append({'receivedUTC': now(), 'channels': rows})
        if len(r['chunks']) >= 3:
            return
        for v in available.channels:
            if v.channel != 1 or v.last_timestamp_ms < 2000:
                continue
            timestamp = (v.last_timestamp_ms // 1000) * 1000 - 1000
            quality = 0 if len(r['chunks']) % 2 == 0 else 2
            if any(x['timeMs'] == timestamp and x['quality'] == quality for x in r['chunks']):
                continue
            loc = types.InputGroupCallStream(call=call, time_ms=timestamp, scale=0,
                                             video_channel=1, video_quality=quality)
            try:
                chunk = await media_request(functions.upload.GetFileRequest(
                    location=loc, offset=0, limit=262144, precise=True, cdn_supported=False))
            except Exception as error:
                r['chunkStops'].append({'class': type(error).__name__, 'timeMs': timestamp, 'quality': quality})
                # No retries for rate limits, entitlement errors or unknown failures.
                if type(error).__name__ not in ('TimeTooBigError', 'TimeTooSmallError'):
                    raise
                return
            if not isinstance(chunk, types.upload.File):
                raise ValueError('Unexpected stream file result')
            data = chunk.bytes
            if not data or len(data) > 262144:
                raise ValueError('Stream chunk bound')
            path = out / ('server-chunk-' + str(len(r['chunks'])) + '.bin')
            path.write_bytes(data)
            r['chunks'].append({'path': path.name, 'SHA256': sha(path), 'bytes': len(data),
                                'timeMs': timestamp, 'quality': quality,
                                'atReadLimit': len(data) == 262144, 'returnedUTC': now()})
            return

    try:
        r['stage'] = 'existing-owner-authorization'
        await client.connect()
        if not await client.is_user_authorized():
            raise ValueError('Existing session not authorized; no login')
        me = await client.get_me()
        if not me or me.id != owner or getattr(me, 'bot', True):
            raise ValueError('Owner binding mismatch')
        r['ownerBindingMatched'] = True

        r['stage'] = 'create-new-private-test-channel'
        created = await client(functions.channels.CreateChannelRequest(
            title='JSNOW private compute test ' + nonce,
            about='Owner-only temporary synthetic media experiment. No game or public broadcast.',
            broadcast=True, megagroup=False))
        candidates = [v for v in created.chats if isinstance(v, types.Channel)
                      and v.creator and v.broadcast and not v.username and not v.usernames]
        if len(candidates) != 1:
            raise ValueError('New private channel not identified')
        channel = types.InputChannel(candidates[0].id, candidates[0].access_hash)
        peer = types.InputPeerChannel(channel.channel_id, channel.access_hash)
        r['privateTestChannelsCreated'] = 1
        details = await client(functions.channels.GetFullChannelRequest(channel))
        if details.full_chat.participants_count != 1 or details.full_chat.call:
            raise ValueError('Private owner-only channel invariant failed')
        r['privateOwnerOnlyVerified'] = True

        r['stage'] = 'create-private-rtmp-call'
        response = await client(functions.phone.CreateGroupCallRequest(
            peer=peer, rtmp_stream=True, random_id=secrets.randbits(31),
            title='JSNOW synthetic reference continuity'))
        calls = [v.call for v in response.updates if isinstance(v, types.UpdateGroupCall)
                 and isinstance(v.call, types.GroupCall)]
        if len(calls) != 1 or not calls[0].rtmp_stream:
            raise ValueError('RTMP call not identified')
        full_call = calls[0]
        call = types.InputGroupCall(full_call.id, full_call.access_hash)
        r['privateCallsCreated'] = 1
        if full_call.stream_dc_id and full_call.stream_dc_id != client.session.dc_id:
            media_sender = await client._borrow_exported_sender(full_call.stream_dc_id)
            r['mediaDCConnectionUsed'] = True

        r['stage'] = 'obtain-own-private-publishing-endpoint'
        endpoint = await client(functions.phone.GetGroupCallStreamRtmpUrlRequest(peer, revoke=False))
        r['publishingCredentialsRequested'] = True
        r['stage'] = 'connect-telegram-rtmp-ingest'
        await publisher.connect(endpoint.url, endpoint.key)
        r['rtmpPublishingAccepted'] = publisher.publish_accepted
        program = state.TelegramMediaStateProgram([i % 2 for i in range(8)])
        await publisher.configure_video(literal.parameter_sets if literal else program.parameter_sets,
                                        framerate=literal.RATE if literal else 30,
                                        width=literal.WIDTH if literal else 128,
                                        height=literal.HEIGHT if literal else 48, audio_config=audio_config)
        initial_bits = [i % 2 for i in range(20)] if literal else None
        await publisher.video(literal.frame(initial_bits) if literal else program.bootstrap)

        async def publish_controls():
            start = time.monotonic()
            for tick in range(1, 241) if a.literal_control else range(90):
                if a.literal_control:
                    bits = [secrets.randbits(1) for _ in range(20)] if tick % 45 == 0 else None
                    case = {'tick': tick, 'chosenUTC': now(), 'literalImageBits': bits,
                            'lastObservedServerChunks': len(r['chunks']), 'transportControlOnly': True}
                    await publisher.video(literal.frame(bits), timestamp=tick * 1000 // literal.RATE)
                    await asyncio.sleep(max(0, start + tick / literal.RATE - time.monotonic()))
                    r['controls'].append(case)
                    continue
                set_bits = [secrets.randbits(1) for _ in range(8)] if tick % 20 == 0 else [0] * 8
                reset_bits = [secrets.randbits(1) for _ in range(8)] if tick % 20 == 0 else [0] * 8
                if tick % 20 == 0:
                    set_bits[0], reset_bits[0] = (1, 0) if tick % 40 == 0 else (0, 1)
                case = {'tick': tick, 'chosenUTC': now(), 'set': set_bits, 'reset': reset_bits,
                        'lastObservedServerChunks': len(r['chunks'])}
                units = program.next_tick(set_bits, reset_bits)
                case['firstSequence'] = units[0].sequence
                case['committedSequence'] = units[-1].sequence
                for unit in units:
                    await publisher.video(unit)
                    target = start + unit.sequence / 30
                    await asyncio.sleep(max(0, target - time.monotonic()))
                r['controls'].append(case)

        producer = asyncio.create_task(publish_controls())

        async def publish_silence():
            start = time.monotonic()
            for index in range(750):
                await publisher.audio(audio_packets[index % len(audio_packets)], index * 1024 * 1000 // 48000)
                await asyncio.sleep(max(0, start + (index + 1) * 1024 / 48000 - time.monotonic()))

        if audio_packets:
            audio_producer = asyncio.create_task(publish_silence())
        await asyncio.sleep(2)
        if producer.done():
            producer.result()
        r['stage'] = 'join-private-stream-listener-after-publishing'
        # RTMP mode returns stream:true; no local WebRTC engine/media sources run.
        # ICE-shaped metadata is not used to publish microphone/camera or render.
        source = secrets.randbelow(0x7ffffffe) + 1
        fingerprint = ':'.join(f'{v:02X}' for v in secrets.token_bytes(32))
        params = {'ssrc': source, 'ufrag': secrets.token_hex(4), 'pwd': secrets.token_hex(16),
                  'fingerprints': [{'hash': 'sha-256', 'fingerprint': fingerprint, 'setup': 'passive'}]}
        joined = await client(functions.phone.JoinGroupCallRequest(
            call=call, join_as=types.InputPeerSelf(), params=types.DataJSON(json.dumps(params)),
            muted=True, video_stopped=True))
        connections = [json.loads(v.params.data) for v in joined.updates
                       if isinstance(v, types.UpdateGroupCallConnection)]
        if not any(v.get('stream') is True for v in connections):
            raise ValueError('No stream-mode listener connection')
        r['privateListenerJoined'] = True

        r['stage'] = 'refresh-active-stream-media-location'
        refreshed = await client(functions.phone.GetGroupCallRequest(call, limit=1))
        new_dc = refreshed.call.stream_dc_id
        if new_dc and new_dc != client.session.dc_id and not media_sender:
            media_sender = await client._borrow_exported_sender(new_dc)
            r['mediaDCConnectionUsed'] = True
        r['streamMediaLocationRefreshed'] = True

        r['stage'] = 'observe-private-stream-output'
        for _ in range(8):
            await observe()
            if audio_producer and audio_producer.done():
                audio_producer.result()
            if producer.done():
                producer.result()
                break
            await asyncio.sleep(2)
        await producer
        if audio_producer:
            await audio_producer
        r['status'] = transport_status(r)
    finally:
        for task in (producer, audio_producer):
            if not task:
                continue
            task.cancel()
            try:
                await task
            except (asyncio.CancelledError, Exception):
                pass
        await publisher.close()
        r['videoMessagesSent'] = publisher.video_messages
        r['videoPayloadBytesSent'] = publisher.video_bytes
        r['audioMessagesSent'] = publisher.audio_messages
        r['audioPayloadBytesSent'] = publisher.audio_bytes
        r['rtmpStatusCodes'] = publisher.status_codes
        # Only resources created by this invocation may be discarded/deleted.
        async def cleanup():
            if call is not None:
                try:
                    await client(functions.phone.DiscardGroupCallRequest(call))
                    r['privateCallStopped'] = True
                except Exception as error:
                    r['cleanupStops'].append({'action': 'stop-new-call', 'class': type(error).__name__})
            if media_sender:
                try:
                    await client._return_exported_sender(media_sender)
                except Exception as error:
                    r['cleanupStops'].append({'action': 'release-media-connection', 'class': type(error).__name__})
            if channel is not None:
                try:
                    details = await client(functions.channels.GetFullChannelRequest(channel))
                    if details.full_chat.participants_count != 1:
                        raise ValueError('Refuse to delete a channel with another member')
                    await client(functions.channels.DeleteChannelRequest(channel))
                    r['privateTestChannelRemoved'] = True
                except Exception as error:
                    r['cleanupStops'].append({'action': 'remove-new-private-channel', 'class': type(error).__name__})
        try:
            await asyncio.wait_for(cleanup(), 25)
        finally:
            await client.disconnect()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('session', 'api-config', 'owner-inventory', 'output'):
        parser.add_argument('--' + name, type=Path, required=True)
    parser.add_argument('--literal-control', action='store_true', help='Ordinary repeated IDRs, not state computation')
    parser.add_argument('--audio-adts', type=Path, help='Optional synthetic silent AAC transport fixture')
    a = parser.parse_args()
    out = a.output.resolve()
    out.relative_to(ROOT / 'Reports/local')
    out.mkdir(parents=True, mode=0o700, exist_ok=False)
    protected = {v: sha(v) for v in (a.session, a.api_config, a.owner_inventory)}
    if a.audio_adts:
        a.audio_adts.resolve().relative_to(ROOT / 'Reports/local/jsnow-telegram-compute-20261107')
        protected[a.audio_adts] = sha(a.audio_adts)
    sources = ['Scripts/probe_jsnow_telegram_continuation.py',
               'jsnow/Runtime/TelegramRTMPTransport.py',
               'jsnow/Runtime/TelegramMediaStateProgram.py',
               'jsnow/Runtime/TelegramLiteralVideoControl.py',
               'Scripts/test_jsnow_rtmp_transport.py',
               'Scripts/test_jsnow_telegram_continuation_scope.py']
    r = {'status': 'INCOMPLETE', 'startedUTC': now(), 'sourceSHA256': {v: sha(ROOT / v) for v in sources},
         'mode': 'literal-transport-control' if a.literal_control else 'incremental-state-candidate',
         'syntheticSilentAudioProvided': a.audio_adts is not None,
         'ownerBindingMatched': False, 'privateTestChannelsCreated': 0,
         'privateOwnerOnlyVerified': False, 'privateCallsCreated': 0,
         'privateListenerJoined': False, 'privateCallStopped': False,
         'privateTestChannelRemoved': False, 'publishingCredentialsRequested': False,
         'mediaDCConnectionUsed': False, 'rtmpPublishingAccepted': False,
         'streamMediaLocationRefreshed': False,
         'streamChannelQueries': 0, 'streamObservations': [], 'chunks': [], 'chunkStops': [],
         'controls': [], 'cleanupStops': [], 'videoMessagesSent': 0, 'videoPayloadBytesSent': 0,
         'explicitMessagesSent': 0, 'serviceMessagesOnlyInNewPrivateChannel': True,
         'existingChannelsModified': False, 'publicUsernameAssigned': False, 'membersInvited': 0,
         'cameraOrMicrophoneUsed': False, 'phoneUsed': False, 'gamePayloadBytesRead': 0,
         'localVideoDecoderInvoked': False, 'senderEvaluatesNextState': False,
         'historyReplayedAfterBootstrap': False, 'paidResourceUsed': False,
         'streamKeyOrAccountIdentifiersLogged': False, 'residentStateQualified': False,
         'serverTranscodingQualified': False, 'gameExecutorEstablished': False,
         'gameplayQualified': False, 'fps120Qualified': False, 'longSessionHeatQualified': False}
    try:
        asyncio.run(asyncio.wait_for(execute(a, out, r), timeout=110))
    except BaseException as error:
        record_stop(r, error)
    finally:
        r['protectedInputsUnchanged'] = all(sha(v) == h for v, h in protected.items())
        r['sourcesUnchanged'] = all(sha(ROOT / v) == h for v, h in r['sourceSHA256'].items())
        r['finishedUTC'] = now()
        r['artifactsSHA256'] = {v.name: sha(v) for v in out.iterdir() if v.is_file()}
        (out / 'receipt.json').write_text(json.dumps(r, indent=2) + '\n')
    print(json.dumps({k: r[k] for k in ('status', 'stage', 'stopClass',
          'privateTestChannelsCreated', 'privateCallsCreated', 'rtmpPublishingAccepted',
          'videoMessagesSent', 'privateCallStopped', 'privateTestChannelRemoved',
          'protectedInputsUnchanged') if k in r}))
    if not r['protectedInputsUnchanged'] or not r['sourcesUnchanged']:
        return 1
    return 0 if r['status'] in ('PLAYBACK_CHUNKS_RETURNED_EXECUTION_UNVERIFIED',
                               'PRIVATE_STREAM_ACCEPTED_NO_PLAYBACK_OUTPUT_OBSERVED') else 2


if __name__ == '__main__':
    raise SystemExit(main())

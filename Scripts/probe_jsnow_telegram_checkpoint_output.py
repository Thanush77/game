#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Prepare/inspect one own-media coded-output experiment; offline by default.

No live work while the latest recorded service limit is still in its known
wait period. For an unknown wait, apply a conservative local24h quiet period,
which is NOT a claim that the server's limit has expired. Never auto-retry.
No channel, call, profile change, message, bot, alternate account or decoder.
"""
import argparse
import asyncio
from datetime import datetime, timedelta, timezone
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import sqlite3
import sys

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / 'Reports/local/jsnow-telegram-compute-20261107'
# This single-request experiment uses the previously reviewed controls and file.
# A different manifest needs explicit offline review before another live trial.
PREPARED_RECEIPT_SHA256 = 'fda930eaa7f623a54ad3fbb7e52956065a7de085c10bd63202e250af880c07e3'
sys.path.insert(0, str(ROOT / 'Scripts'))
from publish_hallow_saved_catalog import configuration
from probe_jsnow_telegram_preview import LimitedBytes


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rate_gate(now, records):
    """Pure local admission policy. No request/poll to ask if a limit expired."""
    if now.tzinfo is None:
        raise ValueError('UTC-aware clock required')
    waits = []
    for record in records:
        if record.get('stopClass') != 'FloodWaitError':
            continue
        stopped = datetime.fromisoformat(record['finishedUTC'])
        if stopped.tzinfo is None:
            raise ValueError('Recorded limit needs an explicit timezone')
        seconds = record.get('serverRequestedWaitSeconds')
        known = type(seconds) is int and seconds >= 0
        eligible = stopped + timedelta(seconds=seconds if known else 86400)
        waits.append((eligible, known))
    if not waits:
        return {'allowedNow': True, 'recordedLimitPresent': False,
                'serverLimitExpiryEstablished': False, 'automaticRetryScheduled': False}
    eligible, known = max(waits)
    return {'allowedNow': now >= eligible, 'recordedLimitPresent': True,
            'serverWaitDurationRecorded': known,
            'localUnknownWaitQuietHours': None if known else 24,
            'earliestLocalTrialUTC': eligible.isoformat(),
            'serverLimitExpiryEstablished': False, 'automaticRetryScheduled': False}


def current_gate():
    records = []
    for path in EVIDENCE.rglob('receipt.json'):
        record = json.loads(path.read_text())
        if record.get('stopClass') == 'FloodWaitError':
            records.append(record)
    return rate_gate(datetime.now(timezone.utc), records)


def fixture(prepared):
    prepared.resolve().relative_to(EVIDENCE)
    if sha(prepared / 'receipt.json') != PREPARED_RECEIPT_SHA256:
        raise ValueError('Frozen candidate manifest changed; review before live work')
    receipt = json.loads((prepared / 'receipt.json').read_text())
    if receipt['status'] != 'OFFLINE_CHECKPOINT_CANDIDATES_PREPARED_NOT_SUBMITTED':
        raise ValueError('Expected frozen offline candidate receipt')
    for rel, expected in receipt['sourceSHA256'].items():
        source = (ROOT / rel).resolve()
        source.relative_to(ROOT)
        if sha(source) != expected:
            raise ValueError('Candidate source changed; inspect before live work')
    case = receipt['cases'][1]  # exactly one fresh-input state candidate
    path = (prepared / case['path']).resolve()
    path.relative_to(prepared.resolve())
    if sha(path) != case['SHA256'] or not 0 < path.stat().st_size <= 65536:
        raise ValueError('Candidate changed or exceeded bounds')
    return path, case


def inspect_coded_preview(source_bytes, returned_bytes):
    """Pure offline inspection; returned bytes do not imply valid/reusable state."""
    module_path = ROOT / 'jsnow/Runtime/TelegramCodedCheckpointInspection.py'
    spec = importlib.util.spec_from_file_location('checkpoint_coded_bytes', module_path)
    inspector = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = inspector
    spec.loader.exec_module(inspector)
    try:
        source = inspector.inspect_mp4(source_bytes)
        returned = inspector.inspect_mp4(returned_bytes)
        return {'status': 'CODED_BYTE_MAP_INSPECTED_PIXEL_AND_REUSE_VERIFICATION_REQUIRED',
                'source': source.summary(), 'returned': returned.summary(),
                'comparison': inspector.compare_coded_video(source, returned),
                'pixelsDecoded': False, 'checkpointReuseQualified': False}
    except inspector.InspectionStop as error:
        return {'status': 'CODED_BYTE_FORMAT_INSPECTION_STOPPED_OUTPUT_RETAINED',
                'stopReason': str(error), 'pixelsDecoded': False,
                'checkpointReuseQualified': False}


async def execute(a, out, r, path, case):
    # Gate again before importing/instantiating an account client or reading keys.
    r['rateGate'] = current_gate()
    if not r['rateGate']['allowedNow']:
        r['status'] = 'LOCAL_QUIET_PERIOD_NO_ACCOUNT_ACCESS_OR_NETWORK'
        return
    # Freeze the exact bytes used by both upload and later comparison. Never
    # reread a potentially changed candidate after recording its identity.
    with path.open('rb') as candidate_stream:
        candidate_bytes = candidate_stream.read(65537)
    if (not 0 < len(candidate_bytes) <= 65536 or len(candidate_bytes) != case['bytes'] or
            hashlib.sha256(candidate_bytes).hexdigest() != case['SHA256']):
        raise ValueError('Candidate changed before upload; no account action')
    r['transmittedCandidateSHA256'] = hashlib.sha256(candidate_bytes).hexdigest()
    r['transmittedCandidateBytes'] = len(candidate_bytes)
    from telethon import TelegramClient, functions, types
    from telethon.crypto import AuthKey
    from telethon.sessions import MemorySession
    module_path = ROOT / 'jsnow/Runtime/TelegramMediaCheckpointCandidate.py'
    spec = importlib.util.spec_from_file_location('checkpoint_output_inventory', module_path)
    m = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = m
    spec.loader.exec_module(m)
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

    def forbidden(*unused, **kwargs):
        raise ValueError('Outside single unattached coded-preview inspection')

    for name in ('start', 'sign_in', 'log_out', 'send_message', 'send_file',
                 'forward_messages', 'edit_message', 'delete_messages',
                 'get_messages', 'iter_messages'):
        setattr(client, name, forbidden)
    try:
        await client.connect()
        r['networkUsed'] = True
        if not await client.is_user_authorized():
            raise ValueError('Existing authorization unavailable; no login')
        me = await client.get_me()
        if not me or me.id != owner or getattr(me, 'bot', True):
            raise ValueError('Owner mismatch')
        r['ownerBindingMatched'] = True
        r['candidateUploadStartedUTC'] = datetime.now(timezone.utc).isoformat()
        uploaded = await client.upload_file(io.BytesIO(candidate_bytes), part_size_kb=64,
                                            file_name='jsnow-checkpoint-output-candidate.mp4')
        r['candidateUploadCompletedUTC'] = datetime.now(timezone.utc).isoformat()
        r['unattachedUploadsCompleted'] = 1
        media = types.InputMediaUploadedDocument(file=uploaded, mime_type='video/mp4',
            attributes=[types.DocumentAttributeVideo(duration=case['nominalDurationSeconds'],
                w=128, h=48, supports_streaming=True, nosound=True,
                video_start_ts=case['requestedStaticPreviewTimeSeconds'], video_codec='h264'),
                types.DocumentAttributeFilename('jsnow-checkpoint-candidate.mp4')],
                nosound_video=True, force_file=False)
        assert media.thumb is None and media.video_cover is None
        r['ownMediaRequestStartedUTC'] = datetime.now(timezone.utc).isoformat()
        response = await client(functions.messages.UploadMediaRequest(peer=types.InputPeerSelf(), media=media))
        r['ownMediaResponseReceivedUTC'] = datetime.now(timezone.utc).isoformat()
        r['ownUploadMediaRequestsCompleted'] = 1
        document = getattr(response, 'document', None)
        if not isinstance(document, types.Document):
            r['status'] = 'NO_SERVER_DOCUMENT_NO_CHECKPOINT_CLAIM'
            return
        r['videoPreviewInventory'] = m.describe_video_previews(document)
        r['status'] = 'ONE_METADATA_SNAPSHOT_NO_CODED_PREVIEW_AVAILABLE'
        for item in document.video_thumbs or ():
            if (not isinstance(item, types.VideoSize) or item.type != 'v' or
                    not 0 < item.w <= 512 or not 0 < item.h <= 512 or not 0 < item.size <= 262144):
                continue
            location = types.InputDocumentFileLocation(id=document.id,
                access_hash=document.access_hash, file_reference=document.file_reference, thumb_size=item.type)
            buffer = LimitedBytes()
            r['codedPreviewDownloadStartedUTC'] = datetime.now(timezone.utc).isoformat()
            await client.download_file(location, file=buffer, file_size=item.size, part_size_kb=64)
            r['codedPreviewDownloadCompletedUTC'] = datetime.now(timezone.utc).isoformat()
            data = buffer.getvalue()
            if len(data) != item.size:
                raise ValueError('Coded preview size mismatch')
            target = out / 'server-video-preview.bin'
            target.write_bytes(data)
            r['codedPreviewDownloadsCompleted'] = 1
            r['serverCodedPreview'] = {'path': target.name, 'SHA256': sha(target), 'bytes': len(data),
                                      'width': item.w, 'height': item.h,
                                      'looksLikeMP4': len(data) > 8 and data[4:8] == b'ftyp'}
            r['codedPreviewInspection'] = inspect_coded_preview(candidate_bytes, data)
            r['status'] = 'SERVER_CODED_PREVIEW_RETRIEVED_REUSE_AND_COMPUTATION_UNVERIFIED'
            break  # never fetch more than one or poll for delayed generation
    finally:
        await client.disconnect()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prepared', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--run-live', action='store_true')
    for name in ('session', 'api-config', 'owner-inventory'):
        parser.add_argument('--' + name, type=Path)
    a = parser.parse_args()
    out = a.output.resolve()
    out.relative_to(ROOT / 'Reports/local')
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    path, case = fixture(a.prepared.resolve())
    prepared_receipt = a.prepared.resolve() / 'receipt.json'
    (out / 'prepared-candidate-receipt.json').write_bytes(prepared_receipt.read_bytes())
    sources = [Path(__file__), ROOT / 'jsnow/Runtime/TelegramMediaCheckpointCandidate.py',
               ROOT / 'Scripts/publish_hallow_saved_catalog.py', ROOT / 'Scripts/probe_jsnow_telegram_preview.py',
               ROOT / 'jsnow/Runtime/TelegramCodedCheckpointInspection.py']
    r = {'status': 'OFFLINE_OUTPUT_INSPECTION_PLAN_NO_NETWORK',
         'startedUTC': datetime.now(timezone.utc).isoformat(), 'rateGate': current_gate(),
         'sourceSHA256': {str(p.relative_to(ROOT)): sha(p) for p in sources},
         'preparedReceiptSHA256': sha(prepared_receipt),
         'preparedReceiptSnapshot': 'prepared-candidate-receipt.json',
         'selectedCase': case,
         'candidateSHA256': sha(path), 'candidateBytes': path.stat().st_size,
         'networkUsed': False, 'credentialsRead': False, 'ownerBindingMatched': False,
         'unattachedUploadsCompleted': 0, 'ownUploadMediaRequestsCompleted': 0,
         'codedPreviewDownloadsCompleted': 0,
         'messagesSent': 0, 'channelsCreated': 0, 'callsCreatedOrJoined': 0,
         'profileChanged': False, 'thumbnailOrCoverSupplied': False,
         'sourceVideoDecodedLocally': False, 'senderEvaluatesNextState': False,
         'automaticRetryScheduled': False, 'serverCheckpointQualified': False,
         'checkpointReuseQualified': False, 'gameExecutorEstablished': False,
         'gameplayQualified': False, 'fps120Qualified': False,
         'phoneUsed': False, 'gamePayloadBytesRead': 0, 'serverCodedPreview': None}
    protected = {}
    try:
        if a.run_live and not r['rateGate']['allowedNow']:
            r['status'] = 'LOCAL_QUIET_PERIOD_NO_ACCOUNT_ACCESS_OR_NETWORK'
        elif a.run_live:
            if any(p is None for p in (a.session, a.api_config, a.owner_inventory)):
                raise ValueError('Live mode requires existing account input paths')
            protected = {p: sha(p) for p in (a.session, a.api_config, a.owner_inventory)}
            r['credentialsRead'] = True
            asyncio.run(asyncio.wait_for(execute(a, out, r, path, case), timeout=60))
    except BaseException as error:
        r['status'] = 'CODED_OUTPUT_INSPECTION_STOPPED_NO_CHECKPOINT_CLAIM'
        r['stopClass'] = type(error).__name__
        if type(error).__name__ == 'FloodWaitError':
            seconds = getattr(error, 'seconds', None)
            if type(seconds) is int and seconds >= 0:
                r['serverRequestedWaitSeconds'] = seconds
    finally:
        r['protectedInputsUnchanged'] = all(sha(p) == h for p, h in protected.items())
        r['sourceUnchanged'] = all(sha(ROOT / p) == h for p, h in r['sourceSHA256'].items())
        r['finishedUTC'] = datetime.now(timezone.utc).isoformat()
        r['artifactsSHA256'] = {p.name: sha(p) for p in out.iterdir() if p.is_file()}
        (out / 'receipt.json').write_text(json.dumps(r, indent=2) + '\n')
    print(json.dumps({k: r[k] for k in ('status', 'rateGate', 'networkUsed', 'credentialsRead',
                                      'serverCheckpointQualified', 'checkpointReuseQualified')}))
    return 0 if r['protectedInputsUnchanged'] and r['sourceUnchanged'] else 1


if __name__ == '__main__':
    raise SystemExit(main())

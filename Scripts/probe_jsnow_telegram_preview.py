#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Two bounded, unattached own-account media uploads; no messages or game runs.

Reuse the sealed valid-video circuit without running a local video decoder.
Request its final-frame preview, supplying no thumbnail/cover/answers. Retain
only server-returned JPEG previews and redacted metadata. A returned preview
still requires independent classification before any remote-logic claim.
"""
import argparse
import asyncio
from datetime import datetime, timezone
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import secrets
import sqlite3
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'Scripts'))
from publish_hallow_saved_catalog import configuration


def digest(data):
    return hashlib.sha256(data).hexdigest()


def sha(path):
    return digest(path.read_bytes())


class LimitedBytes(io.BytesIO):
    def write(self, data):
        if self.tell() + len(data) > 262144:
            raise ValueError('Preview byte bound exceeded')
        return super().write(data)


def candidates(out, report):
    generator = ROOT / 'Scripts/probe_jsnow_media_logic.py'
    previous = ROOT / 'Reports/local/jsnow-telegram-compute-20261104/media-logic-v5/receipt.json'
    old = json.loads(previous.read_text())
    if sha(generator) != old['generatorSHA256']:
        raise ValueError('Sealed circuit generator changed')
    spec = importlib.util.spec_from_file_location('sealed_media_circuit', generator)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)  # definitions only; main/decoder never run
    sps, pps = module.parameters()
    program = [module.predicted_picture(1), module.predicted_picture(2)]
    fixed = digest(b''.join(n for picture in program for n in picture))
    if fixed != old['programSHA256']:
        raise ValueError('Input-independent prediction program changed')
    report['generatorSHA256'] = sha(generator)
    report['priorLocalConstructionReceiptSHA256'] = sha(previous)
    report['fixedPredictionProgramSHA256'] = fixed
    # Fresh inputs are chosen only after the prediction program is fixed.
    triples = [tuple((n >> s) & 1 for s in (2, 1, 0)) for n in range(8)]
    layouts = []
    rng = secrets.SystemRandom()
    for index in range(2):
        inputs = triples.copy()
        while inputs in layouts or inputs == triples:
            rng.shuffle(inputs)
        layouts.append(inputs)
        encoded = module.make_mp4(sps, pps, [module.input_picture(inputs), *program])
        encoded += module.box('free', secrets.token_bytes(16))
        if not 0 < len(encoded) <= 65536:
            raise ValueError('Synthetic input size exceeded')
        path = out / ('challenge-' + str(index) + '.mp4')
        path.write_bytes(encoded)
        report['cases'].append({'index': index, 'inputSHA256': digest(encoded),
            'inputBytes': len(encoded), 'literalInputTriples': inputs,
            'fixedPredictionProgramSHA256': fixed, 'requestedPreviewTimeSeconds': 2/30,
            'thumbnailOrCoverUploaded': False, 'serverPreviews': []})


async def execute(args, out, report):
    from telethon import TelegramClient, functions, types, utils
    from telethon.crypto import AuthKey
    from telethon.sessions import MemorySession
    owner = json.loads(args.owner_inventory.read_text())['chat']
    if type(owner) is not int or owner <= 0:
        raise ValueError('Invalid account binding')
    api_id, api_hash = configuration(args.api_config)
    with sqlite3.connect(args.session.resolve().as_uri()+'?mode=ro', uri=True) as db:
        row = db.execute('SELECT dc_id,server_address,port,auth_key FROM sessions').fetchone()
    if not row or not row[3]:
        raise ValueError('Existing authorization required; no login attempted')
    session = MemorySession()
    session.set_dc(row[0], row[1], row[2])
    session.auth_key = AuthKey(data=row[3])
    client = TelegramClient(session, api_id, api_hash, receive_updates=False,
                            request_retries=0, connection_retries=0,
                            flood_sleep_threshold=0, timeout=15)
    def forbidden(*unused, **kwargs):
        raise ValueError('Operation outside unattached own-media probe')
    for name in ('start', 'sign_in', 'log_out', 'send_message', 'send_file',
                 'forward_messages', 'edit_message', 'delete_messages',
                 'iter_messages', 'get_messages'):
        setattr(client, name, forbidden)
    try:
        await client.connect()
        if not await client.is_user_authorized():
            raise ValueError('Existing session not authorized; no login attempted')
        me = await client.get_me()
        if me is None or me.id != owner or getattr(me, 'bot', True):
            raise ValueError('Bound owner mismatch')
        report['ownerBindingMatched'] = True
        for case in report['cases']:
            data = (out / ('challenge-'+str(case['index'])+'.mp4')).read_bytes()
            if digest(data) != case['inputSHA256']:
                raise ValueError('Frozen challenge changed')
            uploaded = await client.upload_file(io.BytesIO(data), part_size_kb=64,
                file_name='jsnow-private-media-probe-'+str(case['index'])+'.mp4')
            report['unattachedUploadsCompleted'] += 1
            media = types.InputMediaUploadedDocument(file=uploaded, mime_type='video/mp4',
                attributes=[types.DocumentAttributeVideo(duration=0.1,w=128,h=128,
                    supports_streaming=True,nosound=True,video_start_ts=2/30,
                    video_codec='h264'),types.DocumentAttributeFilename('jsnow-probe.mp4')],
                nosound_video=True, force_file=False)
            assert media.thumb is None and media.video_cover is None
            response = await client(functions.messages.UploadMediaRequest(
                peer=types.InputPeerSelf(), media=media))
            report['ownUploadMediaRequestsCompleted'] += 1
            doc = getattr(response, 'document', None)
            if not isinstance(doc, types.Document):
                case['result'] = 'NO_DOCUMENT_RETURNED'
                continue
            if not doc.thumbs:
                await asyncio.sleep(2)
                refreshed = await client(functions.messages.GetDocumentByHashRequest(
                    sha256=bytes.fromhex(case['inputSHA256']), size=len(data), mime_type='video/mp4'))
                candidate = getattr(refreshed, 'document', None)
                if isinstance(candidate, types.Document):
                    doc = candidate
            case['returnedDocumentBytes'] = doc.size
            case['returnedVideoPreviewTimes'] = [a.video_start_ts for a in doc.attributes
                if isinstance(a, types.DocumentAttributeVideo)]
            case['alternativeDocumentsReturned'] = len(getattr(response, 'alt_documents', None) or [])
            for index, thumb in enumerate((doc.thumbs or [])[:4]):
                raw = None
                entry = {'kind': type(thumb).__name__}
                if isinstance(thumb, types.PhotoStrippedSize):
                    raw = utils.stripped_photo_to_jpg(thumb.bytes)
                    entry['jpegHeaderReconstructedFromServerStrippedBytes'] = True
                elif isinstance(thumb, types.PhotoCachedSize):
                    raw = thumb.bytes
                elif isinstance(thumb, (types.PhotoSize, types.PhotoSizeProgressive)):
                    size = thumb.size if isinstance(thumb, types.PhotoSize) else max(thumb.sizes, default=0)
                    if not (0 < size <= 262144 and 0 < thumb.w <= 512 and 0 < thumb.h <= 512):
                        entry['result'] = 'PREVIEW_OUTSIDE_BOUNDS'
                        case['serverPreviews'].append(entry)
                        continue
                    location = types.InputDocumentFileLocation(id=doc.id,access_hash=doc.access_hash,
                        file_reference=doc.file_reference,thumb_size=thumb.type)
                    buffer = LimitedBytes()
                    await client.download_file(location,file=buffer,file_size=size,part_size_kb=64)
                    raw = buffer.getvalue()
                if raw is not None:
                    if not 0 < len(raw) <= 262144 or not raw.startswith(b'\xff\xd8'):
                        entry['result'] = 'NOT_A_BOUNDED_JPEG'
                    else:
                        path = out / ('case-'+str(case['index'])+'-server-preview-'+str(index)+'.jpg')
                        path.write_bytes(raw)
                        entry.update(result='SERVER_PREVIEW_RETAINED_NOT_YET_CLASSIFIED',
                            path=path.name,bytes=len(raw),SHA256=digest(raw))
                case['serverPreviews'].append(entry)
            case['result'] = ('PREVIEWS_RETURNED_COMPUTATION_UNVERIFIED' if case['serverPreviews']
                              else 'NO_SERVER_PREVIEW_OR_CONVERSION_RETURNED')
        report['status'] = ('SERVER_PREVIEW_RECEIVED_COMPUTATION_UNVERIFIED'
            if any(c['serverPreviews'] for c in report['cases'])
            else 'NO_SERVER_PREVIEW_OR_CONVERSION_RETURNED')
    finally:
        await client.disconnect()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('session','api-config','owner-inventory','output'):
        parser.add_argument('--'+name,type=Path,required=True)
    args = parser.parse_args()
    out = args.output.resolve()
    out.relative_to(ROOT/'Reports/local')
    out.mkdir(mode=0o700,parents=True,exist_ok=False)
    protected = {p:sha(p) for p in (args.session,args.api_config,args.owner_inventory)}
    report = {'status':'INCOMPLETE','startedUTC':datetime.now(timezone.utc).isoformat(),
        'sourceSHA256':sha(Path(__file__)),'cases':[],'ownerBindingMatched':False,
        'unattachedUploadsCompleted':0,'ownUploadMediaRequestsCompleted':0,
        'messagesSent':0,'channelsCreated':0,'callsCreatedOrJoined':0,
        'profileOrSettingsChanged':False,'loginAttempted':False,'phoneUsed':False,
        'localVideoDecoderInvoked':False,'gamePayloadBytesRead':0,
        'accountOrDocumentIdentifiersLogged':False,'remoteLogicQualified':False,
        'reusableRemoteStateQualified':False,'telegramGameExecutorEstablished':False,
        'gameplayQualified':False,'fps120Qualified':False,'longSessionHeatQualified':False,
        'unattachedUploadLifetime':'Service-managed cache; no message created or deleted'}
    try:
        candidates(out,report)
        asyncio.run(asyncio.wait_for(execute(args,out,report),timeout=90))
    except BaseException as error:
        report['status']='BOUNDED_OWN_MEDIA_PROBE_STOPPED_NO_EXECUTION_CLAIM'
        report['stopClass']=type(error).__name__
    finally:
        report['protectedInputsUnchanged']=all(sha(p)==h for p,h in protected.items())
        report['sourceUnchanged']=sha(Path(__file__))==report['sourceSHA256']
        report['finishedUTC']=datetime.now(timezone.utc).isoformat()
        report['artifactsSHA256']={p.name:sha(p) for p in out.iterdir() if p.is_file()}
        (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report))
    return 0 if report['sourceUnchanged'] and report['protectedInputsUnchanged'] else 1


if __name__=='__main__':
    raise SystemExit(main())

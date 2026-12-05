#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Independently verify, and optionally remove, only the native phone test upload.

Uses an existing authorization in RAM; no login/key export/session-file writes.
Never sends or forwards a message. Cleanup is restricted to exact, owned tiny
HALLOW-Upload-Test parts and their verified catalog, excluding all GTA IDs.
"""
import argparse
import asyncio
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import sys
from publish_hallow_saved_catalog import configuration

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'CloudGaming/server'))
from hallow_cloud.catalog import CatalogCommit

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def require(value,message):
    if not value:raise ValueError(message)

async def verify(args,report):
    from telethon import TelegramClient
    from telethon.crypto import AuthKey
    from telethon.sessions import MemorySession
    binding=json.loads(args.binding.read_bytes());phone=json.loads(args.phone_report.read_bytes())
    require(binding['schema']=='hallow.own-upload-check-cleanup/1','Wrong binding schema')
    require(phone['status']=='PASS_DEVICE_NATIVE_UPLOAD_AND_RECOVERY' and phone['id']==binding['id'] and
            phone['catalogDigest']==binding['digest'] and phone['testFixtureOnly'] is True,'Phone report differs')
    require(re.fullmatch('[0-9a-f]{32}',binding['id']) and re.fullmatch('[0-9a-f]{32}',binding['upload']) and
            re.fullmatch('[0-9a-f]{64}',binding['digest']),'Malformed test binding')
    prefix='PC Games HALLOW-Upload-Test-'+binding['upload']+' '
    require(type(binding['owner']) is int and binding['owner']>0,'Invalid owner')
    parts=binding['parts'];catalogs=binding['catalogMessageIDs']
    require(len(parts)==2 and len(catalogs)==1 and
            sum(p['size'] for p in parts)==phone['uploadedBytes']<256,'Not the known tiny test')
    expected={'controls.txt':b'HALLOW native upload check\n','data/state.bin':bytes([0,1,2,3,4,5,6,7,8,9,255])}
    require({p['path'] for p in parts}==set(expected),'Unexpected test file')
    tdids=[p['message'] for p in parts]+catalogs
    require(len(set(tdids))==len(tdids) and all(type(i) is int and 0<i<(1<<51) and i%1_048_576==0 for i in tdids),'Invalid exact message IDs')
    original=json.loads(args.original_inventory.read_bytes())
    protected={p['message'] for f in original['files'] for p in f['parts']}
    require(not set(tdids)&protected,'Test binding overlaps original game')
    server_ids=[i//1_048_576 for i in tdids]
    api_id,api_hash=configuration(args.api_config)
    with sqlite3.connect(args.session.resolve().as_uri()+'?mode=ro',uri=True) as database:
        row=database.execute('SELECT dc_id,server_address,port,auth_key FROM sessions').fetchone()
    require(row is not None and row[3],'Existing authorization required')
    session=MemorySession();session.set_dc(row[0],row[1],row[2]);session.auth_key=AuthKey(data=row[3])
    client=TelegramClient(session,api_id,api_hash,flood_sleep_threshold=0,request_retries=1)
    try:
        await client.connect();require(await client.is_user_authorized(),'Existing authorization unavailable')
        me=await client.get_me();require(me and me.id==binding['owner'] and not me.bot,'Account mismatch')
        messages=await client.get_messages('me',ids=server_ids)
        require(len(messages)==len(server_ids),'Missing test messages')
        indexed={m.id:m for m in messages if m is not None}
        require(set(indexed)==set(server_ids),'Missing exact test message')
        def owned(message):
            require(message.chat_id==me.id and message.sender_id==me.id and message.out and
                    message.fwd_from is None and message.document is not None,'Not an owned original test document')
        downloaded=0
        for part in parts:
            message=indexed[part['message']//1_048_576];owned(message)
            require(part['caption'].startswith(prefix) and message.message==part['caption'] and
                    part['offset']==0 and 0<part['size']<=128 and message.document.size==part['size'],'Part binding differs')
            raw=await client.download_media(message,file=bytes)
            require(type(raw) is bytes and raw==expected[part['path']] and hashlib.sha256(raw).hexdigest()==part['sha256'],'Cloud test bytes differ')
            downloaded+=len(raw)
        message=indexed[catalogs[0]//1_048_576];owned(message)
        require(message.message==binding['catalogCaption'] and message.message=='HALLOW-CATALOG v1 '+binding['upload']+' '+binding['digest'] and
                0<message.document.size<=8192,'Catalog binding differs')
        raw=await client.download_media(message,file=bytes)
        require(type(raw) is bytes and hashlib.sha256(raw).hexdigest()==binding['digest'],'Catalog bytes differ')
        catalog=CatalogCommit.read(raw,me.id)
        require(catalog.upload_id==binding['upload'] and catalog.saved.manifest.game=='HALLOW-Upload-Test-'+binding['upload'],'Unexpected catalog game')
        downloaded+=len(raw)
        report.update(independentReadback=True,testMessagesVerified=len(server_ids),testPayloadBytesVerified=sum(len(v) for v in expected.values()),
            metadataAndTestBytesDownloaded=downloaded,originalGamePayloadBytesDownloaded=0,originalGameMessagesModified=0)
        if args.cleanup:
            # One narrow mutation, only after all exact account/caption/size/
            # byte/hash checks. A retained GTA catalog is checked separately.
            await client.delete_messages('me',server_ids,revoke=True)
            await asyncio.sleep(2)
            missing=await client.get_messages('me',ids=server_ids)
            require(all(m is None for m in missing),'Test cleanup incomplete')
            report.update(testMessagesRemoved=len(server_ids),testMessagesRemaining=0)
        else:report['testMessagesRemoved']=0
        report['status']='PASS_PHONE_UPLOAD_INDEPENDENT_READBACK'+('_AND_TEST_CLEANUP' if args.cleanup else '')
    finally:await client.disconnect()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ['binding','phone-report','session','api-config','original-inventory','output']:
        p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--cleanup',action='store_true');a=p.parse_args()
    a.output.mkdir(parents=True,exist_ok=False)
    before={str(f.resolve()):sha(f) for f in [a.binding,a.phone_report,a.session,a.api_config,a.original_inventory]}
    report={'status':'INCOMPLETE','startedUTC':datetime.now(timezone.utc).isoformat(),'cleanupRequested':a.cleanup,
        'inputSHA256':before,'gameExecuted':False,'sourceSHA256':sha(Path(__file__))}
    try:
        asyncio.run(verify(a,report))
        require(all(sha(Path(f))==digest for f,digest in before.items()),'Original local input changed')
    except Exception as error:
        report.update(status='INCOMPLETE',errorType=type(error).__name__)
        if hasattr(error,'seconds'):report['retryAfterSeconds']=error.seconds
    finally:
        report['completedUTC']=datetime.now(timezone.utc).isoformat()
        (a.output/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k!='inputSHA256'}))
    raise SystemExit(0 if report['status'].startswith('PASS_') else 1)

if __name__=='__main__':main()

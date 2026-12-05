#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Fresh-control state-program prefixes, evaluated only by Telegram previewing.

No state evaluator or local video decoder. Replay prior encoded operations plus
fresh literal controls in each immutable media upload. This is explicitly NOT
a continuously resident decoder across requests or a Windows/game executor.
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
import struct
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'Scripts'))
from publish_hallow_saved_catalog import configuration
from probe_jsnow_telegram_preview import LimitedBytes


def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def digest(b):return hashlib.sha256(b).hexdigest()
def now():return datetime.now(timezone.utc).isoformat()
def box(name,b):return struct.pack('>I4s',len(b)+8,name.encode())+b
def words(*v):return struct.pack('>'+'I'*len(v),*v)
def full(name,b,flags=0):return box(name,words(flags)+b)


def mp4(parameter_sets,units):
    sps,pps=parameter_sets
    samples=[u.avcc_sample() for u in units];n=len(samples)
    if not 1<=n<=16:raise ValueError('Bounded state prefix only')
    ftyp=box('ftyp',b'isom'+words(512)+b'isomiso2avc1mp41')
    mdat=box('mdat',b''.join(samples))
    matrix=words(0x10000,0,0,0,0x10000,0,0,0,0x40000000)
    mvhd=full('mvhd',words(0,0,30,n,0x10000)+struct.pack('>HH',0x100,0)+bytes(8)+matrix+bytes(24)+words(2))
    tkhd=full('tkhd',words(0,0,1,0,n)+bytes(16)+matrix+words(128<<16,48<<16),7)
    mdhd=full('mdhd',words(0,0,30,n)+struct.pack('>HH',0x55c4,0))
    hdlr=full('hdlr',words(0)+b'vide'+bytes(12)+b'JSNOW state probe\0')
    avcc=box('avcC',bytes([1])+sps[1:4]+bytes([255,225])+struct.pack('>H',len(sps))+sps+bytes([1])+struct.pack('>H',len(pps))+pps)
    avc1=box('avc1',bytes(6)+struct.pack('>H',1)+bytes(16)+struct.pack('>HH',128,48)+words(0x480000,0x480000,0)+struct.pack('>H',1)+bytes([5])+b'JSNOW'+bytes(26)+struct.pack('>HH',24,65535)+avcc)
    stbl=box('stbl',full('stsd',words(1)+avc1)+full('stts',words(1,n,1))+full('stsc',words(1,1,n,1))+
        full('stsz',words(0,n,*map(len,samples)))+full('stco',words(1,len(ftyp)+8))+full('stss',words(1,1)))
    dinf=box('dinf',full('dref',words(1)+full('url ',b'',1)))
    minf=box('minf',full('vmhd',bytes(8),1)+dinf+stbl)
    return ftyp+mdat+box('moov',mvhd+box('trak',tkhd+box('mdia',mdhd+hdlr+minf)))+box('free',secrets.token_bytes(16))


async def execute(a,out,r):
    from telethon import TelegramClient,functions,types
    from telethon.crypto import AuthKey
    from telethon.sessions import MemorySession
    source=ROOT/'jsnow/Runtime/TelegramMediaStateProgram.py'
    r['stateEmitterSHA256']=sha(source)
    spec=importlib.util.spec_from_file_location('state_media_program',source)
    module=importlib.util.module_from_spec(spec);sys.modules[spec.name]=module;spec.loader.exec_module(module)
    cls=module.TelegramMediaStateProgram
    templates=[(cls._nor(3*i+2,False),cls._nor(3*i+3,True)) for i in range(4)]
    r['frozenNORProgramSHA256']=digest(b''.join(n for pair in templates for u in pair for n in u.nals))
    initial=[i%2 for i in range(8)];r['literalInitialState']=initial
    program=cls(initial);units=[program.bootstrap]
    owner=json.loads(a.owner_inventory.read_text())['chat']
    if type(owner) is not int or owner<=0:raise ValueError('Owner binding invalid')
    api_id,api_hash=configuration(a.api_config)
    with sqlite3.connect(a.session.resolve().as_uri()+'?mode=ro',uri=True) as db:
        row=db.execute('SELECT dc_id,server_address,port,auth_key FROM sessions').fetchone()
    if not row or not row[3]:raise ValueError('Existing authorization required')
    session=MemorySession();session.set_dc(row[0],row[1],row[2]);session.auth_key=AuthKey(data=row[3])
    client=TelegramClient(session,api_id,api_hash,receive_updates=False,request_retries=0,
        connection_retries=0,flood_sleep_threshold=0,timeout=15)
    def forbidden(*unused,**kwargs):raise ValueError('Outside own unattached state-media scope')
    for name in ('start','sign_in','log_out','send_message','send_file','forward_messages',
                 'edit_message','delete_messages','get_messages','iter_messages'):
        setattr(client,name,forbidden)
    try:
        await client.connect()
        if not await client.is_user_authorized():raise ValueError('No authorized session; no login attempted')
        me=await client.get_me()
        if not me or me.id!=owner or getattr(me,'bot',True):raise ValueError('Owner mismatch')
        r['ownerBindingMatched']=True
        for tick in range(4):
            chosen=now()
            if tick in (0,3):sets=resets=[0]*8
            else:
                sets=[secrets.randbits(1) for _ in range(8)]
                resets=[secrets.randbits(1) for _ in range(8)]
                if tick==1:sets[0]=1;resets[0]=0;sets[1]=0;resets[1]=1
                else:sets[0]=resets[0]=1;sets[1]=resets[1]=0
            emitted=program.next_tick(sets,resets)
            assert emitted[1].nals==templates[tick][0].nals and emitted[2].nals==templates[tick][1].nals
            units.extend(emitted);data=mp4(program.parameter_sets,units)
            if len(data)>65536:raise ValueError('Prefix size bound exceeded')
            (out/('prefix-'+str(tick)+'.mp4')).write_bytes(data)
            case={'tick':tick,'controlsChosenUTC':chosen,'literalSet':sets,'literalReset':resets,
                'inputSHA256':digest(data),'inputBytes':len(data),'encodedPictures':len(units),
                'requestedPreviewTimeSeconds':(len(units)-1)/30,'thumbnailOrCoverUploaded':False,
                'replaysAllPriorEncodedOperations':True,'serverPreviews':[]}
            r['cases'].append(case)
            uploaded=await client.upload_file(io.BytesIO(data),part_size_kb=64,file_name='jsnow-state-prefix-'+str(tick)+'.mp4')
            r['unattachedUploadsCompleted']+=1
            media=types.InputMediaUploadedDocument(file=uploaded,mime_type='video/mp4',
                attributes=[types.DocumentAttributeVideo(duration=len(units)/30,w=128,h=48,
                    supports_streaming=True,nosound=True,video_start_ts=case['requestedPreviewTimeSeconds'],video_codec='h264'),
                    types.DocumentAttributeFilename('jsnow-state.mp4')],nosound_video=True,force_file=False)
            response=await client(functions.messages.UploadMediaRequest(peer=types.InputPeerSelf(),media=media))
            r['ownUploadMediaRequestsCompleted']+=1
            doc=getattr(response,'document',None)
            if not isinstance(doc,types.Document):raise ValueError('No server document')
            previews=[t for t in doc.thumbs or [] if isinstance(t,types.PhotoSize) and 0<t.size<=262144 and 0<t.w<=512 and 0<t.h<=512]
            for index,t in enumerate(previews[:2]):
                location=types.InputDocumentFileLocation(id=doc.id,access_hash=doc.access_hash,file_reference=doc.file_reference,thumb_size=t.type)
                buffer=LimitedBytes();await client.download_file(location,file=buffer,file_size=t.size,part_size_kb=64)
                raw=buffer.getvalue()
                if not raw.startswith(b'\xff\xd8'):raise ValueError('Returned preview is not JPEG')
                path=out/('tick-'+str(tick)+'-server-'+str(index)+'.jpg');path.write_bytes(raw)
                case['serverPreviews'].append({'path':path.name,'SHA256':digest(raw),'bytes':len(raw),'width':t.w,'height':t.h})
            case['serverReturnUTC']=now()
        assert sha(source)==r['stateEmitterSHA256']
        r['status']='SERVER_STATE_PREFIX_PREVIEWS_RECEIVED_UNVERIFIED_COMPUTATION'
    finally:await client.disconnect()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('session','api-config','owner-inventory','output'):p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();out=a.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(mode=0o700,parents=True,exist_ok=False)
    protected={v:sha(v) for v in (a.session,a.api_config,a.owner_inventory)}
    r={'status':'INCOMPLETE','startedUTC':now(),'sourceSHA256':sha(Path(__file__)),'cases':[],
        'ownerBindingMatched':False,'unattachedUploadsCompleted':0,'ownUploadMediaRequestsCompleted':0,
        'messagesSent':0,'channelsCreated':0,'callsCreatedOrJoined':0,'profileOrSettingsChanged':False,
        'phoneUsed':False,'localVideoDecoderInvoked':False,'senderEvaluatesNextState':False,
        'stateFromServerCopiedIntoNewInputs':False,'stateResidenceAcrossRequestsEstablished':False,
        'gamePayloadBytesRead':0,'accountOrDocumentIdentifiersLogged':False,'gameplayQualified':False,
        'fps120Qualified':False,'longSessionHeatQualified':False}
    try:asyncio.run(asyncio.wait_for(execute(a,out,r),timeout=90))
    except BaseException as e:r['status']='BOUNDED_STATE_MEDIA_PROBE_STOPPED_NO_COMPUTATION_CLAIM';r['stopClass']=type(e).__name__
    finally:
        r['protectedInputsUnchanged']=all(sha(v)==h for v,h in protected.items())
        r['sourceUnchanged']=sha(Path(__file__))==r['sourceSHA256'];r['finishedUTC']=now()
        r['artifactsSHA256']={v.name:sha(v) for v in out.iterdir() if v.is_file()}
        (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
    print(json.dumps(r));return 0 if r['protectedInputsUnchanged'] and r['sourceUnchanged'] else 1
if __name__=='__main__':raise SystemExit(main())

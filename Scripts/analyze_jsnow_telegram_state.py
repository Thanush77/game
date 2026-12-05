#!/usr/bin/env python3
"""Independent state-history oracle against server JPEGs; no H.264 decoding."""
import argparse
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import statistics
import struct
import subprocess

ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()


def jpeg_size(data):
    assert 0<len(data)<=262144 and data.startswith(b'\xff\xd8')
    at=2
    while at<len(data):
        assert data[at]==255
        while at<len(data) and data[at]==255:at+=1
        marker=data[at];at+=1
        if marker in (0xd8,0xd9,1) or 0xd0<=marker<=0xd7:continue
        assert at+2<=len(data)
        length=int.from_bytes(data[at:at+2],'big');assert length>=2 and at+length<=len(data)
        if marker in (0xc0,0xc1,0xc2):
            assert length>=8 and data[at+2]==8
            h,w=struct.unpack('>HH',data[at+3:at+7]);return w,h
        assert marker!=0xda
        at+=length
    raise ValueError('Missing JPEG dimensions')


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--receipt',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    original=json.loads(a.receipt.read_text());live_dir=a.receipt.parent
    assert original['status']=='SERVER_STATE_PREFIX_PREVIEWS_RECEIVED_UNVERIFIED_COMPUTATION'
    assert original['ownerBindingMatched'] and original['protectedInputsUnchanged'] and original['sourceUnchanged']
    assert not original['senderEvaluatesNextState'] and not original['stateFromServerCopiedIntoNewInputs']
    assert original['messagesSent']==original['channelsCreated']==original['callsCreatedOrJoined']==0
    assert not original['phoneUsed'] and not original['localVideoDecoderInvoked']
    assert original['unattachedUploadsCompleted']==original['ownUploadMediaRequestsCompleted']==4
    assert sha(ROOT/'Scripts/probe_jsnow_telegram_state.py')==original['sourceSHA256']
    assert sha(ROOT/'jsnow/Runtime/TelegramMediaStateProgram.py')==original['stateEmitterSHA256']
    for n,h in original['artifactsSHA256'].items():assert sha(live_dir/n)==h,n
    assert len(original['cases'])==4
    out=a.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    bands={'zero':[0,20],'one':[40,84]}
    proof={'status':'INCOMPLETE','startedUTC':datetime.now(timezone.utc).isoformat(),
        'sourceSHA256':sha(Path(__file__)),'liveReceiptSHA256':sha(a.receipt),
        'stateEmitterSHA256':original['stateEmitterSHA256'],
        'pixelDecoderSHA256':sha(Path('/usr/bin/sips')),'cases':[],'commands':[],
        'classificationBands':bands,'localVideoDecoderInvoked':False,
        'receiverExecutesOnlyJPEGDecodeAndIndependentVerification':True,
        'finiteSequentialRemoteStateQualified':False,'residentStateAcrossRequestsQualified':False,
        'sourceReplaysAllPreviousOperations':True,'generalCPUOrGPUQualified':False,
        'gameplayQualified':False,'fps120Qualified':False,'longSessionHeatQualified':False}
    # Literal independent transition table, indexed by previous state,SET,RESET.
    transition=(0,0,1,0,1,0,1,0)
    state=original['literalInitialState'];assert state==[0,1,0,1,0,1,0,1]
    previous_return=None
    try:
        for case in original['cases']:
            tick=case['tick'];sets=case['literalSet'];resets=case['literalReset']
            assert tick==len(proof['cases']) and len(sets)==len(resets)==8
            assert all(type(x) is int and x in (0,1) for x in sets+resets)
            chosen=datetime.fromisoformat(case['controlsChosenUTC']);returned=datetime.fromisoformat(case['serverReturnUTC'])
            assert returned>=chosen
            if previous_return is not None:assert chosen>=previous_return
            previous_return=returned
            assert case['replaysAllPriorEncodedOperations'] and not case['thumbnailOrCoverUploaded']
            assert case['encodedPictures']==1+3*(tick+1)
            assert case['requestedPreviewTimeSeconds']==(case['encodedPictures']-1)/30
            before=state.copy();state=[transition[4*s+2*u+v] for s,u,v in zip(state,sets,resets)]
            if tick in (0,3):assert sets==resets==[0]*8 and state==before
            if tick==2:assert sets[0]==resets[0]==1 and state[0]==0
            assert len(case['serverPreviews'])==1
            image=live_dir/case['serverPreviews'][0]['path'];assert sha(image)==case['serverPreviews'][0]['SHA256']
            assert jpeg_size(image.read_bytes())==(128,48)
            bmp=out/('tick-'+str(tick)+'.bmp')
            command=['/usr/bin/sips','-s','format','bmp',str(image),'--out',str(bmp)]
            proof['commands'].append(command);run=subprocess.run(command,capture_output=True,timeout=10)
            (out/('tick-'+str(tick)+'-jpeg.log')).write_bytes(run.stdout+run.stderr);assert run.returncode==0
            packed=bmp.read_bytes();assert len(packed)<=2_000_000 and packed[:2]==b'BM'
            offset=int.from_bytes(packed[10:14],'little');header=int.from_bytes(packed[14:18],'little')
            w,h=struct.unpack_from('<ii',packed,18);planes,bits,compression=struct.unpack_from('<HHI',packed,26)
            assert header>=40 and w==128 and abs(h)==48 and planes==1 and bits in (24,32) and compression==0
            stride=((w*bits+31)//32)*4;assert offset>=14+header and offset+stride*abs(h)<=len(packed)
            actual=[];samples=[]
            for row in range(3):
                for col in range(8):
                    values=[]
                    for py in range(16*row+4,16*row+12):
                        base=offset+(py if h<0 else 47-py)*stride
                        for px in range(16*col+4,16*col+12):
                            start=base+px*(bits//8);b,g,r=packed[start:start+3]
                            assert max(b,g,r)-min(b,g,r)<=3;values.append(g)
                    lo,hi=min(values),max(values)
                    observed=0 if 0<=lo<=hi<=20 else 1 if 40<=lo<=hi<=84 else None
                    actual.append(observed);samples.append({'row':row,'lane':col,'min':lo,'max':hi,
                        'median':statistics.median(values),'bit':observed,'expected':state[col]})
            checked={'tick':tick,'expectedState':state.copy(),'priorExpectedState':before,
                'all24BlocksAnd1536InteriorPixelsMatch':actual==state*3,
                'literalSet':sets,'literalReset':resets,'jpegSHA256':sha(image),'samples':samples}
            proof['cases'].append(checked);assert checked['all24BlocksAnd1536InteriorPixelsMatch']
        proof['finiteSequentialRemoteStateQualified']=True
        proof['status']='TELEGRAM_EVALUATED_FOUR_STATE_PREFIXES_BY_REPLAY_NOT_RESIDENT_GAME_SESSION'
    except BaseException as e:proof['status']='REMOTE_STATE_PREFIX_QUALIFICATION_NOT_ESTABLISHED';proof['failureClass']=type(e).__name__
    finally:
        proof['finishedUTC']=datetime.now(timezone.utc).isoformat()
        proof['artifactsSHA256']={p.name:sha(p) for p in out.iterdir() if p.is_file()}
        (out/'receipt.json').write_text(json.dumps(proof,indent=2)+'\n')
    print(json.dumps({k:proof[k] for k in ('status','finiteSequentialRemoteStateQualified','residentStateAcrossRequestsQualified')}))
    return 0 if proof['finiteSequentialRemoteStateQualified'] else 1
if __name__=='__main__':raise SystemExit(main())

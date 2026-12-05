#!/usr/bin/env python3
"""Classify only server-returned JPEGs; never decode uploaded video programs.

Independent finite truth table and full-block sampling; provenance checks bind
the live receipt, inputs, sealed generator/program and unchanged session/source
flags. This is a finite media-circuit result, not a CPU/GPU or game runtime.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import statistics
import struct
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def jpeg_dimensions(data):
    if not 0 < len(data) <= 262144 or not data.startswith(b'\xff\xd8'):
        raise ValueError('Only bounded JPEG bytes are allowed')
    i = 2
    while i < len(data):
        if data[i] != 255:
            raise ValueError('Malformed JPEG header')
        while i < len(data) and data[i] == 255:
            i += 1
        if i >= len(data):
            break
        marker = data[i]
        i += 1
        if marker in (0xd8, 0xd9, 0x01) or 0xd0 <= marker <= 0xd7:
            continue
        if i+2 > len(data):
            break
        size = int.from_bytes(data[i:i+2], 'big')
        if size < 2 or i+size > len(data):
            raise ValueError('JPEG extent invalid')
        if marker in (0xc0,0xc1,0xc2):
            if size < 8 or data[i+2] != 8:
                raise ValueError('Unsupported JPEG sample depth')
            h,w = struct.unpack('>HH',data[i+3:i+7])
            if not (128 <= w <= 512 and 128 <= h <= 512):
                raise ValueError('Need full-sized bounded preview')
            return w,h
        if marker == 0xda:
            break
        i += size
    raise ValueError('JPEG dimensions absent')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--receipt',type=Path,required=True)
    parser.add_argument('--jpeg-decoder',type=Path,default=Path('/usr/bin/sips'))
    parser.add_argument('--output',type=Path,required=True)
    args = parser.parse_args()
    receipt = args.receipt.resolve()
    live = json.loads(receipt.read_text())
    prior_path = ROOT/'Reports/local/jsnow-telegram-compute-20261104/media-logic-v5/receipt.json'
    prior = json.loads(prior_path.read_text())
    source = ROOT/'Scripts/probe_jsnow_telegram_preview.py'
    generator = ROOT/'Scripts/probe_jsnow_media_logic.py'
    assert live['status'] == 'SERVER_PREVIEW_RECEIVED_COMPUTATION_UNVERIFIED'
    assert live['ownerBindingMatched'] and live['protectedInputsUnchanged'] and live['sourceUnchanged']
    assert live['messagesSent'] == live['channelsCreated'] == live['callsCreatedOrJoined'] == 0
    assert not live['localVideoDecoderInvoked'] and not live['profileOrSettingsChanged']
    assert live['unattachedUploadsCompleted'] == live['ownUploadMediaRequestsCompleted'] == 2
    assert sha(source) == live['sourceSHA256']
    assert sha(generator) == live['generatorSHA256'] == prior['generatorSHA256']
    assert sha(prior_path) == live['priorLocalConstructionReceiptSHA256']
    assert live['fixedPredictionProgramSHA256'] == prior['programSHA256']
    for name,digest in live['artifactsSHA256'].items():
        assert sha(receipt.parent/name) == digest,name
    decoder = args.jpeg_decoder.resolve()
    assert decoder == Path('/usr/bin/sips').resolve()
    out = args.output.resolve()
    out.relative_to(ROOT/'Reports/local')
    out.mkdir(parents=True,exist_ok=False)
    # Declared before examining decoded pixels. Deliberately retain a wide
    # indeterminate region rather than tuning thresholds after seeing results.
    bands = {'zero':[0,20], 'one':[40,84]}
    # Independent literal truth table, indexed by original (A,B,C) bits.
    expected_y = (0,0,1,0,1,0,1,0)
    expected_t = (1,1,0,0,0,0,0,0)
    proof = {'status':'INCOMPLETE','startedUTC':datetime.now(timezone.utc).isoformat(),
        'sourceSHA256':sha(Path(__file__)),'liveReceiptSHA256':sha(receipt),
        'uploadSourceSHA256':sha(source),'generatorSHA256':sha(generator),
        'jpegDecoderSHA256':sha(decoder),'classificationBands':bands,
        'sampleArea':'central 8x8 pixels of all64 original blocks',
        'commands':[],'cases':[],'localVideoDecoderInvoked':False,
        'receiverExecutesOnlyJPEGDecodeAndIndependentVerification':True,
        'jpegDecoder':'Apple ImageIO via sips; JPEG-to-uncompressed-BMP only',
        'smallFiniteRemoteLogicQualified':False,'generalCPUOrGPUQualified':False,
        'reusableRemoteStateQualified':False,'gameplayQualified':False,
        'fps120Qualified':False,'longSessionHeatQualified':False,'phoneUsed':False}
    try:
        layouts = []
        for case in live['cases']:
            assert case['thumbnailOrCoverUploaded'] is False
            assert case['requestedPreviewTimeSeconds'] == 2/30
            assert case['fixedPredictionProgramSHA256'] == prior['programSHA256']
            inputs = case['literalInputTriples']
            assert len(inputs) == 8 and sorted(map(tuple,inputs)) == [
                tuple((n>>s)&1 for s in (2,1,0)) for n in range(8)]
            assert inputs not in layouts
            layouts.append(inputs)
            previews = [p for p in case['serverPreviews']
                        if p['kind']=='PhotoSize' and p['result']=='SERVER_PREVIEW_RETAINED_NOT_YET_CLASSIFIED']
            assert len(previews)==1
            image = receipt.parent/previews[0]['path']
            assert sha(image)==previews[0]['SHA256']
            width,height = jpeg_dimensions(image.read_bytes())
            # Apple ImageIO/sips reads only the validated server JPEG. It
            # never receives the source MP4/H.264 program. BMP is uncompressed
            # image inspection, not game/codec-program evaluation.
            bmp = out/('case-'+str(case['index'])+'.bmp')
            command = [str(decoder),'-s','format','bmp',str(image),'--out',str(bmp)]
            proof['commands'].append(command)
            run = subprocess.run(command,capture_output=True,timeout=10)
            (out/('case-'+str(case['index'])+'-jpeg.log')).write_bytes(run.stdout+run.stderr)
            assert run.returncode==0
            packed = bmp.read_bytes()
            assert len(packed)<=2_000_000 and packed[:2]==b'BM'
            offset = int.from_bytes(packed[10:14],'little')
            header = int.from_bytes(packed[14:18],'little')
            bw,bh = struct.unpack_from('<ii',packed,18)
            planes,bits,compression = struct.unpack_from('<HHI',packed,26)
            assert header>=40 and bw==width and abs(bh)==height and planes==1
            assert bits in (24,32) and compression==0 and width==height==128
            stride = ((width*bits+31)//32)*4
            assert offset>=14+header and offset+stride*height<=len(packed)
            raw = bytearray()
            for py in range(128):
                base = offset+(py if bh<0 else 127-py)*stride
                for px in range(128):
                    start = base+px*(bits//8)
                    blue,green,red = packed[start:start+3]
                    assert max(red,green,blue)-min(red,green,blue)<=3
                    raw.append(green)
            (out/('case-'+str(case['index'])+'.gray')).write_bytes(raw)
            actual,initial,t,y,block_samples = [],[],[],[],[]
            for row in range(8):
                for col,(a,b,c) in enumerate(inputs):
                    values = [raw[py*128+px]
                        for py in range(row*16+4,row*16+12)
                        for px in range(col*16+4,col*16+12)]
                    lo,hi = min(values),max(values)
                    bit = (0 if bands['zero'][0]<=lo<=hi<=bands['zero'][1] else
                           1 if bands['one'][0]<=lo<=hi<=bands['one'][1] else None)
                    index = 4*a+2*b+c
                    actual.append(bit);initial.append((a,b,c)[row%3])
                    t.append(expected_t[index]);y.append(expected_y[index])
                    block_samples.append({'row':row,'column':col,'min':lo,'max':hi,
                        'median':statistics.median(values),'bit':bit,'expected':expected_y[index]})
            result = {'index':case['index'],'jpegSHA256':sha(image),'jpegDimensions':[width,height],
                'blocksChecked':64,'all4096InteriorPixelsClassified':all(v is not None for v in actual),
                'matchesFinalCircuit':actual==y,'matchesLiteralInput':actual==initial,
                'matchesIntermediateOnly':actual==t,'samples':block_samples}
            proof['cases'].append(result)
            assert result['all4096InteriorPixelsClassified'] and result['matchesFinalCircuit']
            assert not result['matchesLiteralInput'] and not result['matchesIntermediateOnly']
        assert len(proof['cases'])==2
        assert sha(source)==live['sourceSHA256'] and sha(generator)==prior['generatorSHA256']
        proof['status']='TELEGRAM_SERVER_PREVIEW_EVALUATED_FIXED_TWO_STAGE_CIRCUIT_NOT_GAME_EXECUTOR'
        proof['smallFiniteRemoteLogicQualified']=True
    except BaseException as error:
        proof['status']='SERVER_PREVIEW_CIRCUIT_QUALIFICATION_NOT_ESTABLISHED'
        proof['failureClass']=type(error).__name__
    finally:
        proof['finishedUTC']=datetime.now(timezone.utc).isoformat()
        proof['artifactsSHA256']={p.name:sha(p) for p in out.iterdir() if p.is_file()}
        (out/'receipt.json').write_text(json.dumps(proof,indent=2)+'\n')
    print(json.dumps({k:proof[k] for k in ('status','smallFiniteRemoteLogicQualified','generalCPUOrGPUQualified','reusableRemoteStateQualified')}))
    return 0 if proof['smallFiniteRemoteLogicQualified'] else 1


if __name__=='__main__':
    raise SystemExit(main())

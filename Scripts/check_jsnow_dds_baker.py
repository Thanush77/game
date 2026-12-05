#!/usr/bin/env python3
"""Check owned DDS vectors, bounded native decoder and actual upload-to-ASTC work."""
import argparse
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import json
import random
from pathlib import Path
import struct
import subprocess
import sys
import time
import zlib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'jsnow/Bakery'))
from auto_baker import bake, identity, read_json, sha
from dds_texture import parse, UnsupportedDDS
from jsnow_dds_fixtures import dds, bc7_solid


def file_sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()


def decoded_png(data):
    if data[:8] != b'\x89PNG\r\n\x1a\n': raise ValueError('PNG magic')
    at = 8; compressed = b''
    while at < len(data):
        n = int.from_bytes(data[at:at+4], 'big'); kind = data[at+4:at+8]; body = data[at+8:at+8+n]
        if kind == b'IHDR':
            w, h, bits, color, compression, filtering, interlace = struct.unpack('>IIBBBBB', body)
            if bits != 8 or color not in (2, 6) or compression or filtering or interlace: raise ValueError('PNG layout')
        elif kind == b'IDAT': compressed += body
        at += n + 12
    bpp = 4 if color == 6 else 3; stride = w * bpp
    data = zlib.decompress(compressed)
    if len(data) != (stride+1)*h: raise ValueError('PNG size')
    rows = []; previous = bytearray(stride)
    for y in range(h):
        kind = data[y*(stride+1)]; row = bytearray(data[y*(stride+1)+1:(y+1)*(stride+1)])
        for x in range(stride):
            a = row[x-bpp] if x >= bpp else 0; b = previous[x]; c = previous[x-bpp] if x >= bpp else 0
            if kind == 1: predictor = a
            elif kind == 2: predictor = b
            elif kind == 3: predictor = (a+b)//2
            elif kind == 4:
                p = a+b-c; distances = (abs(p-a), abs(p-b), abs(p-c)); predictor = (a,b,c)[distances.index(min(distances))]
            elif kind == 0: predictor = 0
            else: raise ValueError('PNG filter')
            row[x] = (row[x]+predictor)&255
        rows.append(row); previous = row
    rgba = b''.join(bytes(row) if bpp == 4 else b''.join(bytes(row[x:x+3])+b'\xff' for x in range(0,stride,3)) for row in rows)
    return w,h,rgba


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('upload','tool','decoder-build','output'): p.add_argument('--'+name,type=Path,required=True)
    args=p.parse_args();out=args.output.resolve();out.mkdir(parents=True,exist_ok=False)
    decoder=(args.decoder_build/'bcdecode').resolve(); sanitized=(args.decoder_build/'bcdecode-asan').resolve()
    upstream=json.loads((args.upload/'receipt.json').read_text())
    if upstream['status']!='PASS_LOCAL_NATIVE_UPLOAD_ASAN': raise ValueError('upload proof incomplete')
    for name,digest in upstream['sourceSHA256'].items():
        if file_sha(ROOT/name)!=digest: raise ValueError('upload proof source changed: '+name)
    build=json.loads((args.decoder_build/'receipt.json').read_text())
    for name,digest in build['sourceSHA256'].items():
        if file_sha(ROOT/name)!=digest: raise ValueError('decoder build source changed')
    for name,digest in build['binarySHA256'].items():
        if file_sha(args.decoder_build/name)!=digest: raise ValueError('decoder binary changed')
    sources=[Path(__file__).resolve(),ROOT/'Scripts/jsnow_dds_fixtures.py',ROOT/'jsnow/Bakery/auto_baker.py',ROOT/'jsnow/Bakery/dds_texture.py',ROOT/'jsnow/Bakery/BCDecode.c']
    receipt={'status':'INCOMPLETE','startedUTC':datetime.now(timezone.utc).isoformat(),
        'sourceSHA256':{str(p.relative_to(ROOT)):file_sha(p) for p in sources},
        'pdfSHA256':file_sha(ROOT/'Experiments/JSNOW Engine — Invention Plan.pdf'),
        'uploadReceiptSHA256':file_sha(args.upload/'receipt.json'),
        'decoderReceiptSHA256':file_sha(args.decoder_build/'receipt.json'),'toolSHA256':file_sha(args.tool),
        'phoneUsed':False,'liveTelegram':False,'gameExecuted':False,'wholeGamePrepared':False,
        'fps120Qualified':False,'phone10PercentQualified':False,'fiveHourHeatQualified':False,'commands':[]}
    controls=[]
    def check(ok,label):
        if not ok: raise AssertionError(label)
        controls.append(label)
    def command(cmd,name,success=True):
        cmd=list(map(str,cmd));receipt['commands'].append(cmd)
        proc=subprocess.run(cmd,capture_output=True,timeout=30)
        (out/(name+'.stdout')).write_bytes(proc.stdout);(out/(name+'.stderr')).write_bytes(proc.stderr)
        check((proc.returncode==0)==success,name+' returns explicit '+('success' if success else 'rejection'))
        return proc
    def mutate(data,offset,value):
        copy=bytearray(data);struct.pack_into('<I',copy,offset,value);return bytes(copy)
    try:
        redblue=struct.pack('<HHI',0xf800,0x001f,0xe4e4e4e4)
        colors=[(255,0,0,255),(0,0,255,255),(170,0,85,255),(85,0,170,255)]
        c_rgba=bytes(v for _ in range(4) for color in colors for v in color)
        transparent=struct.pack('<HHI',0,0xffff,0xffffffff)
        alpha4=sum(i<<(4*i) for i in range(16)).to_bytes(8,'little')
        bc2=alpha4+struct.pack('<HHI',0,0xffff,0xffffffff)
        bc2_rgba=bytes(v for i in range(16) for v in (170,170,170,i*17))
        alpha7=bytes([255,0])+sum((i%8)<<(3*i) for i in range(16)).to_bytes(6,'little')
        bc3=alpha7+struct.pack('<HHI',0xf800,0,0)
        expected_alpha=[255,0,218,182,145,109,72,36]
        bc3_rgba=bytes(v for i in range(16) for v in (255,0,0,expected_alpha[i%8]))
        alpha5=bytes([0,255])+sum((i%8)<<(3*i) for i in range(16)).to_bytes(6,'little')
        bc3_low=alpha5+struct.pack('<HHI',0xf800,0,0)
        bc3_low_rgba=bytes(v for i in range(16) for v in (255,0,0,[0,255,51,102,153,204,0,255][i%8]))
        vectors=[('BC1',redblue,c_rgba),('BC1',transparent,b'\0'*64),('BC2',bc2,bc2_rgba),
                 ('BC3',bc3,bc3_rgba),('BC3',bc3_low,bc3_low_rgba),('BC7',bc7_solid(),bytes([255,1,1,255])*16)]
        for tool in (decoder,sanitized):
            tag='asan' if tool==sanitized else 'release'
            for i,(fmt,block,expected) in enumerate(vectors):
                path=out/f'vector-{i}.blocks';path.write_bytes(block);raw=out/f'{tag}-{i}.rgba'
                command([tool,fmt,4,4,path,raw],f'{tag}-vector-{i}')
                check(raw.read_bytes()==expected,f'{tag} {fmt} vector {i} exact independent RGBA/alpha expectation')
            # Edge blocks are clipped to logical dimensions rather than exposing padded texels.
            path=out/'edge.blocks';path.write_bytes(redblue*2);raw=out/f'{tag}-edge.rgba'
            command([tool,'BC1',5,3,path,raw],tag+'-edge')
            check(raw.read_bytes()==bytes(v for _ in range(3) for color in colors+[colors[0]] for v in color),tag+' nonmultiple block dimensions and row order')
            command([tool,'BC1',0,4,path,out/f'{tag}-bad-dim.rgba'],tag+'-dimension-rejection',False)
            command([tool,'BC1',4,4,path,out/f'{tag}-bad-size.rgba'],tag+'-byte-count-rejection',False)
            command([tool,'BC6H',4,4,path,out/f'{tag}-bad-mode.rgba'],tag+'-unsupported-rejection',False)
            reserved=out/'reserved.blocks';reserved.write_bytes(b'\0'*16)
            command([tool,'BC7',4,4,reserved,out/f'{tag}-reserved.rgba'],tag+'-reserved-BC7-zero')
            check((out/f'{tag}-reserved.rgba').read_bytes()==b'\0'*64,tag+' reserved BC7 mode follows documented all-zero RGBA behavior')
            command([tool,'BC1',4,4,out/'vector-0.blocks',out/f'{tag}-0.rgba'],tag+'-overwrite-rejection',False)
        # Exercise all eight BC7 modes under ASan/UBSan and compare optimized
        # and sanitizer outputs; exact independent known vectors remain above.
        rng=random.Random(5090);grid=bytearray()
        for i in range(64):
            mode=i%8;block=bytearray(rng.randbytes(16))
            block[0]=(block[0]&~((1<<(mode+1))-1))|(1<<mode);grid.extend(block)
        (out/'bc7-all-modes.blocks').write_bytes(grid)
        for tool,tag in ((decoder,'release'),(sanitized,'asan')):
            command([tool,'BC7',32,32,out/'bc7-all-modes.blocks',out/(tag+'-modes.rgba')],tag+'-all-BC7-modes')
        check((out/'release-modes.rgba').read_bytes()==(out/'asan-modes.rgba').read_bytes(),'all BC7 modes pass sanitizer checks and optimized/reference-build consistency')
        base=dds(4,4,[redblue])
        bad=[('short DDS',base[:127]),('bad header size',mutate(base,4,120)),('bad pixel-format size',mutate(base,76,28)),
            ('zero width',mutate(base,16,0)),('oversized height',mutate(base,12,4097)),
            ('excessive mips',mutate(base,28,33)),('truncated payload',base[:-1]),('trailing payload',base+b'X'),
            ('wrong compressed linear size',mutate(base,20,9)),('missing required flags',mutate(base,8,0)),
            ('mip flag without count',mutate(mutate(base,8,0xa1007),28,0))]
        unsupported=[('cube resource',mutate(base,112,0x200)),('volume resource',mutate(base,24,2)),
            ('unknown FourCC',mutate(base,84,int.from_bytes(b'DXT2','little'))),
            ('uncompressed layout',mutate(base,80,0x41)),
            ('typeless DXGI',dds(4,4,[redblue],dxgi=70)),('BC6 HDR',dds(4,4,[bc3],dxgi=95))]
        for label,data in bad:
            try:parse(data)
            except ValueError: controls.append(label+' rejected')
            else:raise AssertionError(label+' accepted')
        for label,data in unsupported:
            try:parse(data)
            except UnsupportedDDS:controls.append(label+' needs explicit unsupported recipe')
            else:raise AssertionError(label+' accepted')
        ext=dds(4,4,[bc7_solid()],dxgi=99,alpha=1)
        for label,data in [('DX10 array',mutate(ext,140,2)),('DX10 cube',mutate(ext,136,4)),('DX10 volume',mutate(ext,132,4))]:
            try:parse(data)
            except UnsupportedDDS:controls.append(label+' rejected')
            else:raise AssertionError(label+' accepted')
        for label,data in [('truncated DX10',ext[:147]),('reserved alpha flags',mutate(ext,144,8))]:
            try:parse(data)
            except ValueError:controls.append(label+' rejected')
            else:raise AssertionError(label+' accepted')
        check(parse(ext)['declaredColorSpace']=='srgb' and parse(ext)['alphaMode']=='straight','DX10 sRGB and alpha mode preserved')
        check(parse(mutate(base,80,5))['format']=='BC1','valid legacy FourCC alpha flag accepted')
        proof=args.upload/'bake-proof';index,index_bytes=read_json(proof/'index.json')
        work=next(read_json(p)[0] for p in (proof/'inbox').glob('*.json') if read_json(p)[0]['task']['format']=='dds-texture')
        cache=out/'cache'
        def bake_work(w=work,idx=index,raw=index_bytes,source=proof/'source',owner=42):
            return bake(w,idx,raw,source,cache,args.tool,owner,decoder)
        result=bake_work();marker=Path(result['artifact']);record=json.loads(marker.read_text())
        check(not result['reused'] and len(record['outputs'])==8 and record['dds']['mipCount']==4,
              'actual Swift acknowledged DDS input converts all four supplied mips into both ASTC profiles')
        quality=[]
        for o in record['outputs']:
            rgba=out/f"decoded-{o['level']}-{o['profile']}.png"
            mode='-dl' if o['profile']=='linear' else '-ds'
            command([args.tool,mode,marker.parent/o['path'],rgba],f"astc-decode-{o['level']}-{o['profile']}")
            w,h,pixels=decoded_png(rgba.read_bytes())
            check((w,h)==(max(1,8>>o['level']),max(1,8>>o['level'])),'ASTC mip dimensions match source level '+str(o['level'])+' '+o['profile'])
            expected=bytes(v for _ in range(h) for x in range(w) for v in colors[x%4])
            mae=sum(abs(a-b) for a,b in zip(pixels,expected))/len(expected)
            check(mae<20,'owned BC1 color/alpha structure survives lossy ASTC '+str(o['level'])+' '+o['profile'])
            quality.append({'level':o['level'],'profile':o['profile'],'meanAbsoluteByteError':mae})
        source=proof/'source';hidden=proof/'source-hidden'
        source.rename(hidden)
        try:check(bake_work()['reused'],'DDS outputs reuse without downloading original again')
        finally:hidden.rename(source)
        entry=marker.parent/record['outputs'][-1]['path'];old=entry.read_bytes();entry.write_bytes(old[:-1]+bytes([old[-1]^1]))
        check(not bake_work()['reused'],'corrupt tail mip is rebuilt from verified source')
        check(any(p.name.startswith(marker.parent.name+'.invalid-') for p in marker.parent.parent.iterdir()),'corrupt DDS cache retained for diagnosis')
        try:bake_work(owner=99)
        except ValueError:controls.append('foreign account rejected before decode')
        else:raise AssertionError('foreign owner accepted')
        bad=deepcopy(work);bad['parts']=[]
        try:bake_work(w=bad)
        except ValueError:controls.append('unacknowledged DDS rejected')
        else:raise AssertionError('unacknowledged work accepted')
        # Bind additional owned layouts through the same validated work protocol.
        def case_job(name,data):
            folder=out/('source-'+name);folder.mkdir();(folder/'texture.dds').write_bytes(data)
            file={'index':0,'path':'texture.dds','size':len(data),'sha256':sha(data),'parts':[{'offset':0,'size':len(data),'sha256':sha(data)}]}
            idx={'version':1,'owner':42,'upload':'a'*32,'game':'OwnedDDS','files':[file]}
            raw=json.dumps(idx,sort_keys=True,separators=(',',':')).encode()
            source_id=identity(['jsnow-bake-source-v1','texture.dds',str(len(data)),sha(data)])
            task={'file':0,'format':'dds-texture','operation':'prepare-texture',
                'cacheKey':identity(['jsnow-bake-v1','ios-arm64-metal-v1',source_id,'texture.dds',sha(data),'dds-texture','prepare-texture'])}
            job={'version':1,'owner':42,'upload':'a'*32,'indexSHA256':sha(raw),'sourceSHA256':source_id,'task':task,
                'path':'texture.dds','bytes':len(data),'sha256':sha(data),'parts':[dict(file['parts'][0],message=1048576)]}
            return bake_work(job,idx,raw,folder)
        for fmt,block,dxgi in [('BC2',bc2,74),('BC3',bc3,78),('BC7',bc7_solid(),99)]:
            r=case_job(fmt,dds(4,4,[block],dxgi=dxgi,alpha=2));a=json.loads(Path(r['artifact']).read_text())
            check(a['dds']['format']==fmt and a['dds']['alphaMode']=='premultiplied' and not r['canPlay'],fmt+' actual ASTC conversion retains declared alpha semantics without enabling Play')
        r=case_job('unsupported',dds(4,4,[bc3],dxgi=95))
        check(r['status']=='requires-format-or-game-recipe' and not r['canPlay'],'unsupported DDS is explicit, never treated as prepared')
        record=json.loads(marker.read_text());record['outputs'][0]['level']=False;marker.write_text(json.dumps(record))
        check(not bake_work()['reused'],'Boolean cannot impersonate a cached mip index')
        check(not result['canPlay'] and not record['wholeGamePrepared'],'asset preparation does not qualify a whole game')
        inbox=out/'watch-inbox';inbox.mkdir();(inbox/'invalid.json').write_text('{"version":0}')
        cmd=[sys.executable,str(ROOT/'jsnow/Bakery/auto_baker.py'),'--watch','--poll-seconds','0.1',
            '--inbox',str(inbox),'--index',str(proof/'index.json'),'--source',str(source),
            '--cache',str(cache),'--tool',str(args.tool.resolve()),'--dds-decoder',str(decoder),'--owner','42']
        receipt['commands'].append(cmd)
        with (out/'watch.stdout').open('w') as so,(out/'watch.stderr').open('w') as se:
            child=subprocess.Popen(cmd,stdout=so,stderr=se,cwd=ROOT)
            try:
                deadline=time.monotonic()+5
                while time.monotonic()<deadline and 'bake-job-rejected' not in (out/'watch.stdout').read_text():
                    if child.poll() is not None:raise ValueError('DDS watcher exited')
                    time.sleep(0.05)
                check('bake-job-rejected' in (out/'watch.stdout').read_text(),'CLI watcher reports a malformed job')
                pending=inbox/'next.pending';pending.write_text(json.dumps(work));pending.rename(inbox/'dds.json')
                deadline=time.monotonic()+5
                while time.monotonic()<deadline and 'texture-candidates-prepared' not in (out/'watch.stdout').read_text():
                    if child.poll() is not None:raise ValueError('DDS watcher exited')
                    time.sleep(0.05)
                observed=(out/'watch.stdout').read_text()
                check('texture-candidates-prepared' in observed and work['task']['cacheKey'] in observed,
                      'actual CLI decoder option handles a newly acknowledged DDS despite another rejected job')
            finally:child.terminate();child.wait(timeout=5)
        receipt['controls']=controls;receipt['ownedFixtureASTCQuality']=quality
        receipt['status']='DDS_BC1237_MIP_PREPARATION_AND_REUSE_VERIFIED_NOT_GAMEPLAY'
        for name,digest in receipt['sourceSHA256'].items():
            if file_sha(ROOT/name)!=digest:raise ValueError('source changed during checks')
    except BaseException as error:
        receipt['failure']=type(error).__name__+': '+str(error);raise
    finally:
        receipt['controls']=controls;receipt['finishedUTC']=datetime.now(timezone.utc).isoformat()
        receipt['artifactsSHA256']={str(p.relative_to(out)):file_sha(p) for p in out.rglob('*') if p.is_file() and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
    print(json.dumps({'status':receipt['status'],'controls':len(controls)}))


if __name__=='__main__':main()

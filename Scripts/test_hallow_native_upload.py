#!/usr/bin/env python3
"""Run the foreground uploader against local TDLib fixtures with Swift ASan."""
import argparse
from datetime import datetime,timezone
import json
import os
from pathlib import Path
import subprocess
import struct
import re
import zlib
import build_hallow_gamestream as core
import jsnow_dds_fixtures

ROOT=Path(__file__).resolve().parents[1]
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',required=True,type=Path)
    parser.add_argument('--bake-proof',action='store_true',help='Export owned PNG/DDS upload inputs for the real Mac bake worker')
    args=parser.parse_args()
    if any(Path(p.strip()).name in {'swiftc','swift-frontend','xcodebuild','clang','make','cmake','ld'} for p in core.output(['ps','-Ao','comm']).splitlines()):
        raise SystemExit('Build lane occupied')
    folder=args.output.resolve();folder.mkdir(parents=True,exist_ok=False)
    environment=os.environ.copy()
    if args.bake_proof:
        proof=folder/'bake-proof';proof.mkdir()
        def chunk(kind,data):return struct.pack('>I',len(data))+kind+data+struct.pack('>I',zlib.crc32(kind+data)&0xffffffff)
        pixels=b''.join(b'\0'+bytes(v for x in range(16)for v in (x*16,y*16,128,255))for y in range(16))
        png=b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',16,16,8,6,0,0,0))+chunk(b'IDAT',zlib.compress(pixels))+chunk(b'IEND',b'')
        (proof/'owned.png').write_bytes(png)
        (proof/'owned.dds').write_bytes(jsnow_dds_fixtures.upload_texture())
        shader_source=(ROOT/'Tests/Fixtures/JitFreeWinePresentProcess.c').read_text()
        for variable,name in [('vs_code','owned-vertex.dxbc'),('ps_colour_code','owned-pixel.dxbc')]:
            match=re.search(r'static const DWORD '+variable+r'\[\]\s*=\s*\{(.*?)\n\};',shader_source,re.S)
            if not match:raise ValueError('Existing shader fixture missing')
            words=[int(v,16) for v in re.findall(r'0x[0-9a-fA-F]+',match[1])]
            (proof/name).write_bytes(struct.pack('<'+'I'*len(words),*words))
        environment['HALLOW_BAKE_PROOF_ROOT']=str(proof)
    sources=[ROOT/'CloudGaming/gameStream'/n for n in ['HallowSavedCatalog.swift','HallowNativeUpload.swift','native_upload_probe.swift','HallowGamePreparation.swift']]+[Path(__file__).resolve(),ROOT/'Scripts/jsnow_dds_fixtures.py',ROOT/'Tests/Fixtures/JitFreeWinePresentProcess.c',ROOT/'PCGameRuntime/Fixtures/jit-free-wine-present/WINE-COPYING.LIB']
    receipt={'status':'INCOMPLETE','startedUTC':datetime.now(timezone.utc).isoformat(),
        'sourceSHA256':{str(p.relative_to(ROOT)):core.sha(p) for p in sources},'commands':[],
        'phoneUsed':False,'liveTelegram':False,'gameExecuted':False}
    lane=ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a') as f:f.write('\nHALLOW NATIVE UPLOAD '+receipt['startedUTC']+' sole Swift ASan jobs2 '+folder.name+'\n')
    def run(cmd,name,timeout=180):
        cmd=list(map(str,cmd));receipt['commands'].append(cmd);receipt['activeStage']=name
        with (folder/name).open('w') as out,(folder/(name+'.stderr')).open('w') as err:
            subprocess.run(cmd,cwd=ROOT,stdout=out,stderr=err,env=environment,timeout=timeout,check=True)
    try:
        run(['xcrun','swiftc','-Onone','-whole-module-optimization','-j','2','-num-threads','2',
            '-sanitize=address','-swift-version','5','-parse-as-library','-D','HALLOW_NATIVE_UPLOAD_TEST',
            *sources[:4],'-o',folder/'native-upload-probe'],'build.log')
        run([folder/'native-upload-probe'],'controls.json',60)
        receipt['controls']=json.loads((folder/'controls.json').read_text())
        if receipt['controls']['tests']<20:raise RuntimeError('Controls incomplete')
        if any(core.sha(ROOT/p)!=digest for p,digest in receipt['sourceSHA256'].items()):raise RuntimeError('Sources changed during controls')
        receipt['binarySHA256']=core.sha(folder/'native-upload-probe')
        receipt['status']='PASS_LOCAL_NATIVE_UPLOAD_ASAN'
    except Exception as error:
        receipt['failure']={'stage':receipt.get('activeStage'),'type':type(error).__name__,'returncode':getattr(error,'returncode',None)}
        raise
    finally:
        receipt['completedUTC']=datetime.now(timezone.utc).isoformat()
        (folder/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
        with lane.open('a') as f:f.write('HALLOW NATIVE UPLOAD DONE '+receipt['status']+' '+folder.name+' lane released\n')
    print(json.dumps({'status':receipt['status'],'tests':receipt['controls']['tests'],'receipt':str(folder/'receipt.json')}))

if __name__=='__main__':main()

#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Use the physical Mac GPU to check the player's shader on an actual game frame."""
import argparse
import hashlib
import json
from pathlib import Path
import plistlib
import subprocess
from datetime import datetime,timezone

ROOT=Path(__file__).resolve().parents[1]
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--frame',type=Path,required=True);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    if args.frame.stat().st_size!=128000:raise ValueError('Actual 320x200 RGB565 input required')
    active=subprocess.check_output(['ps','-Ao','comm'],text=True).splitlines()
    if any(Path(n.strip()).name in {'make','cmake','clang','clang++','swiftc','swift-frontend','xcodebuild','ld'} for n in active):raise ValueError('Build lane occupied')
    out=args.output.resolve();out.mkdir(parents=True,exist_ok=False)
    app=out/'GameDisplayCheck.app';mac=app/'Contents/MacOS';mac.mkdir(parents=True)
    (app/'Contents/Info.plist').write_bytes(plistlib.dumps({'CFBundleIdentifier':'local.HallowPhase0DisplayCheck',
        'CFBundleExecutable':'GameDisplayCheck','CFBundleName':'GameDisplayCheck','CFBundlePackageType':'APPL',
        'CFBundleVersion':'1','LSUIElement':True,'LSMinimumSystemVersion':'14.0'}))
    sources=[Path(__file__).resolve(),ROOT/'jsnow/Phase0/DisplayCheck.mm',ROOT/'jsnow/Phase0/Display.metal']
    receipt={'status':'INCOMPLETE','startedUTC':datetime.now(timezone.utc).isoformat(),
             'sourceSHA256':{str(p.relative_to(ROOT)):sha(p) for p in sources},'frameSHA256':sha(args.frame),
             'commands':[],'phoneUsed':False,'gameExecuted':False,'fps120Qualified':False}
    lane=ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a') as f:f.write('\nPHASE0 Mac game-pixel display sole build/GPU lane\n')
    def run(command,label,timeout=90):
        command=list(map(str,command));receipt['commands'].append(command)
        with (out/(label+'.stdout')).open('w') as so,(out/(label+'.stderr')).open('w') as se:
            subprocess.run(command,cwd=ROOT,stdout=so,stderr=se,timeout=timeout,check=True)
    try:
        run(['xcrun','--sdk','macosx','metal','-std=metal3.1','--target=air64-apple-macos14.0','-c',sources[2],'-o',out/'display.air'],'shader')
        run(['xcrun','--sdk','macosx','metallib',out/'display.air','-o',out/'display.metallib'],'library')
        run(['xcrun','--sdk','macosx','clang++','-std=c++17','-target','x86_64-apple-macos14.0','-O2','-fobjc-arc',
             '-Wall','-Wextra','-Werror',sources[1],'-framework','AppKit','-framework','Metal','-o',mac/'GameDisplayCheck'],'host')
        run(['open','-W','-n',app,'--args',args.frame.resolve(),out/'display.metallib',out/'gpu.json'],'actual-gpu',60)
        result=json.loads((out/'gpu.json').read_text())
        if result.get('passed') is not True or result.get('inputSHA256')!=receipt['frameSHA256']:raise ValueError('Actual game display differs')
        for name,digest in receipt['sourceSHA256'].items():
            if sha(ROOT/name)!=digest:raise ValueError('Source changed during display run')
        receipt.update(status='ACTUAL_MAC_GPU_GAME_FRAME_DISPLAY_SHADER_MATCHES_SOURCE_NOT_PHONE_OR_FPS',
                       result=result,binarySHA256=sha(mac/'GameDisplayCheck'),librarySHA256=sha(out/'display.metallib'))
    except BaseException as error:receipt['failure']=type(error).__name__+': '+str(error);raise
    finally:
        receipt['finishedUTC']=datetime.now(timezone.utc).isoformat();(out/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
        with lane.open('a') as f:f.write('PHASE0 Mac game-pixel display DONE '+receipt['status']+'; lane released\n')
    print(json.dumps({'status':receipt['status'],'result':result}))


if __name__=='__main__':main()

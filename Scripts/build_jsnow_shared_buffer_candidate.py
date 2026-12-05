#!/usr/bin/env python3
"""Build the real HALLOW update for shared-buffer reservation diagnostics.

One sequential unsigned app build. Does not request signing, install, start a
guest, contact Telegram or alter the original protected app copy. Reuses only
the isolated unsigned candidate DerivedData to avoid duplicating build caches.
"""
import argparse
from datetime import datetime,timezone
import hashlib,json,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    live=subprocess.check_output(['ps','-Ao','comm'],text=True).splitlines()
    if any(Path(v.strip()).name in {'clang','clang++','xcodebuild','swiftc','swift-frontend','make','cmake'}for v in live):
        raise RuntimeError('Build lane occupied')
    out=a.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    derived=ROOT/'Reports/local/jsnow-20261029/native-input-app-v1/derived'
    original=ROOT/'Reports/local/jsnow-20261021/hallow-native-build-v1/derived/Build/Products/Release-iphoneos/PCGameRuntime.app/PCGameRuntime'
    preserved='866dd30891b429a2e505a542f5ef8efee4315da313dde84c46e70257dfc0d99e'
    if sha(original)!=preserved:raise RuntimeError('Original local application differs')
    prior=json.loads((ROOT/'Reports/local/jsnow-20261029/native-input-app-v3/receipt.json').read_text())
    sources={Path(n)for n in prior['sourceSHA256']}
    sources|={ROOT/'RuntimeDeviceProbe/JitFreeGuestMemory.c',ROOT/'RuntimeDeviceProbe/JitFreeGuestMemory.h',Path(__file__)}
    sources|={ROOT/'RuntimeDeviceProbe/JitFreeMetalBridge.c',ROOT/'RuntimeDeviceProbe/JitFreeMetalBridge.h'}
    # Graphics and directory adapters are includes too. Freeze those exact
    # compiler inputs, not only includes whose name happens to end in Kernel.
    sources|=set((ROOT/'RuntimeDeviceProbe').glob('JitFree*.inc'))
    sources|=set((ROOT/'Tests').glob('Blink*.inc'))
    sources|={ROOT/'RuntimeDeviceProbe/JitFreeSession.h',ROOT/'RuntimeDeviceProbe/JitFreeProcessLifecycle.h'}
    sources|={ROOT/'RuntimeDeviceProbe/JitFreeFileSystem.c',ROOT/'RuntimeDeviceProbe/JitFreeFileSystem.h',
        ROOT/'RuntimeDeviceProbe/JitFreeDirectoryQuery.inc'}
    sources|={ROOT/'CloudGaming/gameStream/HallowStreamCPUUsage.swift'}
    command=['xcodebuild','-project',str(ROOT/'PCGameRuntime-jsnow.xcodeproj'),'-scheme','PCGameRuntime',
        '-configuration','Release','-sdk','iphoneos','-destination','generic/platform=iOS',
        '-derivedDataPath',str(derived),'-jobs','2','CODE_SIGNING_ALLOWED=NO','COMPILER_INDEX_STORE_ENABLE=NO',
        'OTHER_CFLAGS=$(inherited) -DPC_BLINK_ALIAS_FRAME_COPY=1 -UPC_JF_RESERVATION_LIMIT -DPC_JF_RESERVATION_LIMIT=16384','build']
    r={'status':'INCOMPLETE','startedUTC':datetime.now(timezone.utc).isoformat(),'installed':False,
        'phoneGameExecuted':False,'gameplayQualified':False,'sourceSHA256':{str(s):sha(s)for s in sorted(sources)},
        'command':command,'preservedMainExecutableSHA256Before':preserved,'reservationSlotLimitRequested':16384,
        'privateReservationBudgetBytes':3221225472,'metalHandleLimitRequested':16384,'sameOSMemoryHeatGuards':True}
    lane=ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a')as f:f.write('\nHALLOW SHARED BUFFER BUILD '+r['startedUTC']+' sole unsigned xcodebuild threads2 '+out.name+'\n')
    try:
        with(out/'build.log').open('w')as f:result=subprocess.run(command,cwd=ROOT,stdout=f,stderr=subprocess.STDOUT,timeout=1200)
        r['exitCode']=result.returncode
        if result.returncode:r['status']='BUILD_FAILED'
        r['changedInputs']=[n for n,h in r['sourceSHA256'].items()if sha(Path(n))!=h]
        r['preservedMainExecutableSHA256After']=sha(original)
        if r['changedInputs']or r['preservedMainExecutableSHA256After']!=preserved:raise RuntimeError('Build input changed')
        if not result.returncode:
            app=derived/'Build/Products/Release-iphoneos/PCGameRuntime.app';r['candidateExecutableSHA256']=sha(app/'PCGameRuntime')
            # Check actual adapter/memory compiler response flags, rather than
            # assuming an Xcode command-line definition replaced a project one.
            commands=[v for v in(out/'build.log').read_text().splitlines()if '-c 'in v and any(n in v for n in ['JitFreeGuestMemory.c','BlinkUnicornAdapter.c','JitFreeMetalBridge.c'])]
            import re,shlex
            responses=set()
            def expand(tokens):
                result=[]
                for token in tokens:
                    if token.startswith('@'):
                        response=Path(token[1:]);responses.add(response)
                        result.extend(expand(shlex.split(response.read_text())))
                    else:result.append(token)
                return result
            expanded=[expand(shlex.split(command))for command in commands]
            if not responses:raise RuntimeError('Missing actual compiler responses')
            for tokens in expanded:
                limit=None
                for token in tokens:
                    if token=='-UPC_JF_RESERVATION_LIMIT':limit=None
                    if token.startswith('-DPC_JF_RESERVATION_LIMIT='):limit=int(token.split('=')[1])
                if limit!=16384:raise RuntimeError('Reservation definition did not reach compiler')
                if '-DPC_JF_METAL_GAME_HANDLES=1'not in tokens:
                    raise RuntimeError('Game graphics ownership profile did not reach compiler')
            r['compilerResponseSHA256']={str(s):sha(s)for s in responses}
            r['status']='BUILT_UNSIGNED_NATIVE_INPUT_CANDIDATE'
    finally:
        r['completedUTC']=datetime.now(timezone.utc).isoformat();(out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
        with lane.open('a')as f:f.write('HALLOW SHARED BUFFER BUILD DONE '+r['status']+' lane released\n')
    print(json.dumps({k:r.get(k)for k in ['status','exitCode','candidateExecutableSHA256','changedInputs']}))
if __name__=='__main__':main()

#!/usr/bin/env python3
"""Check native key ownership and production USER polling, without phone changes."""
import argparse
from datetime import datetime,timezone
import hashlib,json,os,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    out=a.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    sources=[ROOT/'RuntimeDeviceProbe'/n for n in ['JitFreeMetalBridge.c','JitFreeGuestMemory.c',
        'JitFreeProcessEnvironment.c','JitFreeFileSystem.c','JitFreePEImage.c']]
    sources += [ROOT/'Tests/JSnowNativeKeyboardTests.c',ROOT/'jsnow/Runtime/NativeSessionControl.c']
    tracked=sources+[ROOT/'RuntimeDeviceProbe'/n for n in ['JitFreeWineBridge.h','JitFreeModuleBridge.c',
        'JitFreeWin32Kernel.inc']]+[ROOT/'jsnow/Runtime/NativeSessionControl.h',
        ROOT/'PCGameRuntime/App/HallowNativeGameSession.swift',ROOT/'Tests/JitFreeGtaStartupProbe.c',Path(__file__)]
    receipt={'status':'INCOMPLETE','startedUTC':datetime.now(timezone.utc).isoformat(),
        'sourceSHA256':{str(s):sha(s)for s in tracked},'commands':[],
        'phoneUsed':False,'gameExecuted':False,'queueRawInputXInputQualified':False}
    def run(command,name):
        receipt['commands'].append(list(map(str,command)))
        r=subprocess.run(command,cwd=ROOT,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,
            timeout=180,env=dict(os.environ,ASAN_OPTIONS='halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1'))
        (out/name).write_text(r.stdout);r.check_returncode();return r.stdout
    try:
        binary=out/'keyboard-contract'
        run(['xcrun','clang','-std=c11','-O1','-g','-Wall','-Wextra','-Werror',
            '-fsanitize=address,undefined','-fno-omit-frame-pointer','-I'+str(ROOT/'RuntimeDeviceProbe'),
            '-I'+str(ROOT/'ThirdParty/downloads/unicorn-tci-current/unicorn-engine-sys-tci/include'),
            *map(str,sources),str(ROOT/'ThirdParty/build/unicorn-tci-current-mac/libunicorn.a'),
            '-pthread','-o',str(binary)],'build.log')
        receipt['contract']=json.loads(run([str(binary)],'contract.json'))
        sdk=run(['xcrun','--sdk','iphoneos','--show-sdk-path'],'sdk.log').strip()
        common=['xcrun','clang','-target','arm64-apple-ios18.0','-isysroot',sdk,'-O2','-Wall','-Wextra','-Werror',
            '-I'+str(ROOT/'RuntimeDeviceProbe'),'-I'+str(ROOT/'ThirdParty/downloads/unicorn-tci-current/unicorn-engine-sys-tci/include')]
        for name,source in [('control',ROOT/'jsnow/Runtime/NativeSessionControl.c'),
            ('bridge',ROOT/'RuntimeDeviceProbe/JitFreeModuleBridge.c'),('probe',ROOT/'Tests/JitFreeGtaStartupProbe.c')]:
            flags=['-DPC_JSNOW_NATIVE_MAIN=1','-DPC_JF_METAL_TEST_PROVIDER=pc_jf_metal_host_provider']if name=='probe'else[]
            run(common+flags+['-c',str(source),'-o',str(out/(name+'-ios.o'))],name+'-ios.log')
        receipt['changedInputs']=[str(s)for s in tracked if sha(s)!=receipt['sourceSHA256'][str(s)]]
        if receipt['changedInputs']:raise RuntimeError('Source changed during checks')
        receipt['status']='PASS_NATIVE_ASYNC_KEYBOARD_COMPONENT_ONLY'
    finally:
        receipt['completedUTC']=datetime.now(timezone.utc).isoformat();(out/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
    print(json.dumps({'status':receipt['status'],'contract':receipt.get('contract')}))
if __name__=='__main__':main()

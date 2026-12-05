#!/usr/bin/env python3
"""Validate real guest page permissions and generated stale-code guards."""
import argparse
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'jsnow/Compiler'))
from PreparePE import prepare


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--decoder',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    busy={'clang','clang++','swiftc','swift-frontend','make','cmake','xcodebuild','ld'}
    if any(Path(p.strip()).name in busy for p in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines()):
        raise ValueError('Build lane occupied')
    out=args.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    tracked=['jsnow/Windows/PreparedPE.c','jsnow/Windows/PreparedPE.h','jsnow/Windows/PreparedAddressSpace.h','jsnow/Windows/PreparedCallbacks.h',
        'jsnow/Windows/PreparedWin32.c','jsnow/Windows/PreparedWin32.h','jsnow/Windows/PreparedGDI.c','jsnow/Windows/PreparedGDI.h','jsnow/Windows/PreparedText.m',
        'Tests/PreparedMemoryProtectionChecks.c','Tests/Fixtures/JsnowVirtualProtect.c','Tests/PreparedWin32ServiceChecks.c','Scripts/check_jsnow_memory_protection.py']
    sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    receipt={'status':'INCOMPLETE','startedUTC':datetime.now(timezone.utc).isoformat(),'commands':[],
        'sourceSHA256':{n:sha(ROOT/n) for n in tracked},'decoderSHA256':sha(args.decoder),'phoneUsed':False,'gameplayQualified':False,'cases':[]}
    lane=ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a') as log:log.write('\nJSNOW MEMORY PROTECTION sole sequential clang '+out.name+'\n')
    def run(command,name):
        command=list(map(str,command));receipt['commands'].append(command)
        result=subprocess.run(command,cwd=ROOT,capture_output=True,text=True,timeout=120)
        (out/(name+'.log')).write_text(result.stdout+result.stderr);result.check_returncode();return result.stdout
    try:
        flags=['-std=c11','-O0','-g','-Wall','-Wextra','-Werror','-fsanitize=address,undefined','-I',ROOT/'jsnow/Windows']
        core=out/'core-memory'
        run(['xcrun','clang',*flags,ROOT/'Tests/PreparedMemoryProtectionChecks.c',ROOT/'jsnow/Windows/PreparedPE.c','-o',core],'core-build')
        receipt['core']=json.loads(run([core],'core-run'))
        for name,define in [('bootstrap-import','-DJN_BOOTSTRAP_IMPORT=1'),('bootstrap-tls','-DJN_BOOTSTRAP_TLS_INDEX=4096'),
                            ('unaligned-image-tail','-DJN_MEMORY_IMAGE_BYTES=22528')]:
            binary=out/name
            run(['xcrun','clang',*flags,define,ROOT/'Tests/PreparedMemoryProtectionChecks.c',ROOT/'jsnow/Windows/PreparedPE.c','-o',binary],name+'-build')
            receipt[name]=json.loads(run([binary],name+'-run'))
        cc=ROOT/'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang'
        for name,defines,status in [('unchanged',[],0),('changed-code',['-DJN_MEMORY_CHANGE_CODE=1'],10),('nonexecutable',['-DJN_MEMORY_REMOVE_EXECUTE=1'],3)]:
            pe=out/(name+'.exe')
            run([cc,'-O0','-fno-builtin','-nostdlib','-Wl,--entry,MemoryMain','-Wl,--subsystem,console','-Wl,--no-insert-timestamp',
                 *defines,ROOT/'Tests/Fixtures/JsnowVirtualProtect.c','-lkernel32','-o',pe],name+'-pe')
            folder=out/(name+'-prepared');manifest=prepare(pe,args.decoder.resolve(),folder,backend_imports=True,partial=True)
            receipt['sourceSHA256'].update(manifest['sourceSHA256'])
            text=(folder/'PreparedProgram.c').read_text()
            if text.count('if(!jn_prepared_instruction_guard(')!=manifest['reachableInstructions']:raise ValueError('Unguarded instruction')
            binary=out/(name+'-native')
            run(['xcrun','clang',*flags,folder/'PreparedProgram.c',ROOT/'jsnow/Windows/PreparedPE.c',ROOT/'jsnow/Windows/PreparedWin32.c',
                ROOT/'jsnow/Windows/PreparedGDI.c',ROOT/'jsnow/Windows/PreparedText.m',ROOT/'Tests/PreparedWin32ServiceChecks.c',
                '-framework','CoreGraphics','-framework','CoreText','-framework','CoreFoundation','-pthread','-o',binary],name+'-build')
            result=json.loads(run([binary],name+'-run'))
            if result['status']!=status or result['interpreterInstructions'] or result['missingFunction']:raise ValueError(name+': '+str(result))
            if not status and (not result['exited'] or result['exitCode']):raise ValueError('Original fixture behavior changed: '+str(result))
            if status and result['exited']:raise ValueError('Rejected code executed through exit')
            receipt['cases'].append({'name':name,'inputSHA256':sha(pe),'manifestSHA256':sha(folder/'manifest.json'),**result})
        if any(sha(ROOT/n)!=digest for n,digest in receipt['sourceSHA256'].items()):raise ValueError('Sources changed')
        receipt['status']='REAL_GUEST_PERMISSIONS_AND_GENERATED_STALE_CODE_GUARDS_VERIFIED'
    except BaseException as error:
        receipt['failure']=type(error).__name__+': '+str(error);raise
    finally:
        receipt['finishedUTC']=datetime.now(timezone.utc).isoformat();(out/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
        with lane.open('a') as log:log.write('JSNOW MEMORY PROTECTION DONE '+receipt['status']+' lane released\n')
    print(json.dumps({'status':receipt['status'],'core':receipt['core'],'cases':receipt['cases']}))


if __name__=='__main__':main()

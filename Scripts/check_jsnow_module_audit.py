#!/usr/bin/env python3
"""Record module/import-shim behavior separately from a qualified DLL loader."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--conservative',action='store_true')
    a=p.parse_args()
    busy={'clang','clang++','make','cmake','xcodebuild','swiftc','swift-frontend','ld','owned-startup'}
    if any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines()):
        raise ValueError('Sole build/execution lane occupied')
    out=a.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    names=['Tests/PreparedModuleAudit.c','Scripts/check_jsnow_module_audit.py',
           *['jsnow/Windows/'+n for n in ['PreparedPE.c','PreparedPE.h','PreparedWin32.c','PreparedWin32.h',
               'PreparedAddressSpace.h','PreparedGDI.c','PreparedGDI.h','PreparedText.m']]]
    proof={'status':'INCOMPLETE','sourceSHA256':{n:sha(ROOT/n) for n in names},'commands':[],
           'windowsExecutionOracle':False,'moduleLoaderQualified':False,'gameplayQualified':False,'phoneUsed':False,
           'references':['https://learn.microsoft.com/en-us/windows/win32/api/libloaderapi/nf-libloaderapi-getmodulehandlew',
                         'https://learn.microsoft.com/en-us/windows/win32/api/libloaderapi/nf-libloaderapi-getprocaddress',
                         'https://learn.microsoft.com/en-us/windows/win32/api/sysinfoapi/nf-sysinfoapi-getsysteminfo']}
    lane=ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a') as f:f.write('\nJSNOW MODULE AUDIT sole sequential lane '+out.name+'\n')
    try:
        for n in names:
            t=out/'sources'/n;t.parent.mkdir(parents=True,exist_ok=True);t.write_bytes((ROOT/n).read_bytes())
        flags=['-std=c11','-O1','-Wall','-Wextra','-Werror','-fsanitize=address,undefined','-fno-sanitize-recover=undefined','-I',ROOT/'jsnow/Windows']
        binary=out/'module-audit'
        commands=[['xcrun','clang',*flags,ROOT/'Tests/PreparedModuleAudit.c',
                   *[ROOT/'jsnow/Windows'/n for n in ['PreparedPE.c','PreparedWin32.c','PreparedGDI.c','PreparedText.m']],
                   '-framework','CoreGraphics','-framework','CoreText','-framework','CoreFoundation','-pthread','-o',binary],
                  [binary,*(['--conservative'] if a.conservative else [])]]
        for i,cmd in enumerate(commands):
            cmd=list(map(str,cmd));proof['commands'].append(cmd)
            r=subprocess.run(cmd,cwd=ROOT,capture_output=True,text=True,timeout=90)
            (out/(str(i)+'.log')).write_text(r.stdout+r.stderr);r.check_returncode()
        proof['result']=json.loads(r.stdout)
        if any(sha(ROOT/n)!=h for n,h in proof['sourceSHA256'].items()):raise ValueError('Audit source changed')
        proof['status']='MODULE_IMPORT_SHIM_GAPS_OBSERVED_NOT_A_QUALIFIED_LOADER'
        proof['artifactsSHA256']={str(q.relative_to(out)):sha(q) for q in out.rglob('*') if q.is_file()}
    except BaseException as error:proof['failure']=type(error).__name__+': '+str(error);raise
    finally:
        (out/'receipt.json').write_text(json.dumps(proof,indent=2)+'\n')
        with lane.open('a') as f:f.write('JSNOW MODULE AUDIT DONE '+proof['status']+' lane released\n')
    print(json.dumps({'status':proof['status'],'result':proof['result']}))
if __name__=='__main__':main()

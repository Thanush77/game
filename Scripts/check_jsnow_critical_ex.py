#!/usr/bin/env python3
"""Qualify single-thread no-debug critical-section initialization and rejection."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'jsnow/Compiler'))
from PreparePE import prepare
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ['decoder','prior-run','output']:p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();busy={'clang','clang++','make','cmake','xcodebuild','swiftc','swift-frontend','ld','owned-startup'}
    if any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines()):raise ValueError('Sole lane occupied')
    prior=json.loads((a.prior_run/'receipt.json').read_text());old=a.prior_run/'sources/jsnow/Windows/PreparedWin32.c'
    if prior.get('failure') or sha(old)!=prior['sourceSHA256']['jsnow/Windows/PreparedWin32.c']:raise ValueError('Prior source changed')
    out=a.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    names=['Scripts/check_jsnow_critical_ex.py','Tests/Fixtures/JsnowCriticalEx.c','Tests/PreparedModuleExportChecks.c','jsnow/Compiler/PreparePE.py',
           *['jsnow/Windows/'+n for n in ['PreparedPE.c','PreparedPE.h','PreparedWin32.c','PreparedWin32.h','PreparedAddressSpace.h','PreparedGDI.c','PreparedGDI.h','PreparedText.m']]]
    proof={'status':'INCOMPLETE','sourceSHA256':{n:sha(ROOT/n) for n in names},'commands':[],'cases':[],
           'priorNativeReceiptSHA256':sha(a.prior_run/'receipt.json'),'decoderSHA256':sha(a.decoder),
           'scope':'one serialized thread,32 lock records,NO_DEBUG_INFO only,zero spin,real recursion/owner/free lifecycle; other modes and misuse explicitly stop',
           'windowsInternalDebugOrContentionLayoutClaimed':False,'gameplayQualified':False,'phoneUsed':False,
           'references':['https://learn.microsoft.com/en-us/windows/win32/api/synchapi/nf-synchapi-initializecriticalsectionex']}
    lane=ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a')as f:f.write('\nJSNOW CRITICAL EX sole sequential lane '+out.name+'\n')
    def run(cmd,name):
        cmd=list(map(str,cmd));proof['commands'].append(cmd);r=subprocess.run(cmd,cwd=ROOT,capture_output=True,text=True,timeout=120)
        (out/(name+'.log')).write_text(r.stdout+r.stderr);r.check_returncode();return r.stdout
    try:
        for n in names:
            t=out/'sources'/n;t.parent.mkdir(parents=True,exist_ok=True);t.write_bytes((ROOT/n).read_bytes())
        (out/'PriorPreparedWin32.c').write_bytes(old.read_bytes())
        cc=ROOT/'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang'
        flags=['-std=c11','-O1','-Wall','-Wextra','-Werror','-fsanitize=address,undefined','-fno-sanitize-recover=undefined','-I',ROOT/'jsnow/Windows']
        fw=['-framework','CoreGraphics','-framework','CoreText','-framework','CoreFoundation','-pthread'];objects=[]
        for source in [*[ROOT/'jsnow/Windows'/n for n in ['PreparedPE.c','PreparedGDI.c','PreparedText.m','PreparedWin32.c']],out/'PriorPreparedWin32.c']:
            obj=out/(source.stem+'.o');run(['xcrun','clang',*flags,'-c',source,'-o',obj],source.stem+'-build');objects.append(obj)
        common,current,previous=objects[:3],objects[3],objects[4]
        for mode,name in enumerate(['valid','debug-mode-unsupported','unknown-flags','null-object','reinitialize-live','unowned-leave','delete-owned']):
            pe=out/(name+'.exe');run([cc,'-O0','-fno-builtin','-nostdlib','-Wl,--entry,CriticalExMain','-Wl,--subsystem,console','-Wl,--no-insert-timestamp',
                '-DJN_CRITICAL_EX_MODE='+str(mode),ROOT/'Tests/Fixtures/JsnowCriticalEx.c','-lkernel32','-o',pe],name+'-pe')
            folder=out/(name+'-prepared');prepare(pe,a.decoder.resolve(),folder,backend_imports=True,partial=True)
            # Existing indirect-native dispatch reports a handler rejection as
            # ABI(4), whereas unsupported imported lookups report9. Retain the
            # actual core behavior explicitly; this is not a bad-call oracle.
            expected=0 if not mode else 4 if mode<=4 else 9
            for label,backend,expected in [('current',current,expected),*([('prior',previous,9)] if not mode else [])]:
                binary=out/(name+'-'+label);run(['xcrun','clang',*flags,folder/'PreparedProgram.c',*common,backend,ROOT/'Tests/PreparedModuleExportChecks.c',*fw,'-o',binary],name+'-'+label+'-build')
                result=json.loads(run([binary],name+'-'+label+'-run'))
                for s in result['sessions']:
                    if s['status']!=expected or bool(s['exited'])!=(expected==0) or s['interpreted'] or (not expected and (s['exitCode'] or s['outputBytes']!=4)) or (expected and s['outputBytes']):
                        raise ValueError('Wrong critical Ex result '+name+' '+label+': '+str(s))
                proof['cases'].append({'name':name,'backend':label,'inputSHA256':sha(pe),'manifestSHA256':sha(folder/'manifest.json'),**result})
        if any(sha(ROOT/n)!=h for n,h in proof['sourceSHA256'].items()):raise ValueError('Critical sources changed')
        proof['status']='NO_DEBUG_SINGLE_THREAD_CRITICAL_EX_STATE_RECURSION_CAPACITY_AND_REJECTIONS_VERIFIED_NOT_GAMEPLAY'
        proof['indirectNativeHandlerRejectionStatus']=4
        proof['indirectRejectionClassificationLimitation']='Core conflates rejected native service with ABI failure; no return is fabricated and subsequent guest code is not executed'
        proof['artifactsSHA256']={str(q.relative_to(out)):sha(q) for q in out.rglob('*') if q.is_file()}
    except BaseException as error:proof['failure']=type(error).__name__+': '+str(error);raise
    finally:
        (out/'receipt.json').write_text(json.dumps(proof,indent=2)+'\n')
        with lane.open('a')as f:f.write('JSNOW CRITICAL EX DONE '+proof['status']+' lane released\n')
    print(json.dumps({'status':proof['status'],'cases':len(proof['cases'])}))
if __name__=='__main__':main()

#!/usr/bin/env python3
"""Qualify FlushProcessWriteBuffers for one serialized guest executor, not a host-wide IPI."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'jsnow/Compiler'))
from PreparePE import prepare

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ['decoder','prior-run','output']:p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args()
    busy={'clang','clang++','make','cmake','xcodebuild','swiftc','swift-frontend','ld','owned-startup'}
    if any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines()):raise ValueError('Sole lane occupied')
    old=a.prior_run/'sources/jsnow/Windows/PreparedWin32.c';prior=json.loads((a.prior_run/'receipt.json').read_text())
    if prior.get('failure') or sha(old)!=prior['sourceSHA256']['jsnow/Windows/PreparedWin32.c']:raise ValueError('Prior source changed')
    out=a.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    names=['Scripts/check_jsnow_write_buffer.py','Tests/Fixtures/JsnowWriteBuffer.c','Tests/PreparedWriteBufferChecks.c',
           'Tests/PreparedSemaphorePEChecks.c','jsnow/Compiler/PreparePE.py',
           *['jsnow/Windows/'+n for n in ['PreparedPE.c','PreparedPE.h','PreparedWin32.c','PreparedWin32.h','PreparedAddressSpace.h','PreparedGDI.c','PreparedGDI.h','PreparedText.m']]]
    proof={'status':'INCOMPLETE','sourceSHA256':{n:sha(ROOT/n) for n in names},'commands':[],'cases':[],
           'priorActualReceiptSHA256':sha(a.prior_run/'receipt.json'),'decoderSHA256':sha(a.decoder),
           'scope':'one serialized guest executor per process; current executor compiler/CPU fence, preserved state; host-thread handoff remains serialized by core ownership',
           'singleGuestThreadOnly':True,'concurrentGuestWorkersQualified':False,'hostWideIPIPerformed':False,
           'directWindowsOraclePerformed':False,'gameplayQualified':False,'phoneUsed':False,
           'references':['https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-flushprocesswritebuffers',
                         'https://releases.llvm.org/20.1.0/docs/Atomics.html','https://www.open-std.org/jtc1/sc22/wg14/www/docs/n1570.pdf']}
    lane=ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a') as f:f.write('\nJSNOW SERIALIZED WRITE FENCE sole sequential lane '+out.name+'\n')
    def run(cmd,name):
        cmd=list(map(str,cmd));proof['commands'].append(cmd)
        result=subprocess.run(cmd,cwd=ROOT,capture_output=True,text=True,timeout=120)
        (out/(name+'.log')).write_text(result.stdout+result.stderr);result.check_returncode();return result.stdout
    try:
        for n in names:
            target=out/'sources'/n;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes((ROOT/n).read_bytes())
        (out/'PriorPreparedWin32.c').write_bytes(old.read_bytes())
        flags=['-std=c11','-O1','-Wall','-Wextra','-Werror','-fsanitize=address,undefined','-fno-sanitize-recover=undefined','-I',ROOT/'jsnow/Windows']
        frameworks=['-framework','CoreGraphics','-framework','CoreText','-framework','CoreFoundation','-pthread']
        objects=[]
        for source in [*[ROOT/'jsnow/Windows'/n for n in ['PreparedPE.c','PreparedGDI.c','PreparedText.m','PreparedWin32.c']],out/'PriorPreparedWin32.c']:
            obj=out/(source.stem+'.o');run(['xcrun','clang',*flags,'-c',source,'-o',obj],source.stem+'-build');objects.append(obj)
        common,current,previous=objects[:3],objects[3],objects[4]
        direct=out/'write-buffer-core'
        run(['xcrun','clang',*flags,ROOT/'Tests/PreparedWriteBufferChecks.c',*common,current,*frameworks,'-o',direct],'core-build')
        proof['coreChecks']=json.loads(run([direct],'core-run'))
        compiler=ROOT/'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang'
        for mode,name in [(0,'dynamic-and-imported'),(1,'imported-only')]:
            pe=out/(name+'.exe')
            run([compiler,'-O0','-fno-builtin','-nostdlib','-Wl,--entry,WriteBufferMain','-Wl,--subsystem,console','-Wl,--no-insert-timestamp',
                 '-DJN_BARRIER_MODE='+str(mode),ROOT/'Tests/Fixtures/JsnowWriteBuffer.c','-lkernel32','-o',pe],name+'-pe')
            folder=out/(name+'-prepared');prepare(pe,a.decoder.resolve(),folder,backend_imports=True,partial=True)
            for label,backend,expected in [('current',current,0),('prior',previous,9)]:
                binary=out/(name+'-'+label)
                run(['xcrun','clang',*flags,folder/'PreparedProgram.c',*common,backend,ROOT/'Tests/PreparedSemaphorePEChecks.c',*frameworks,'-o',binary],name+'-'+label+'-build')
                result=json.loads(run([binary],name+'-'+label+'-run'))
                for session in result['sessions']:
                    if session['status']!=expected or bool(session['exited'])!=(expected==0) or session['interpreted'] or (not expected and (session['exitCode'] or session['outputBytes']!=4)) or (expected and session['outputBytes']):raise ValueError('Wrong write-fence result '+name+' '+label+': '+str(session))
                proof['cases'].append({'name':name,'backend':label,'inputSHA256':sha(pe),'manifestSHA256':sha(folder/'manifest.json'),**result})
        sdk=run(['xcrun','--sdk','iphoneos','--show-sdk-path'],'sdk').strip()
        source=ROOT/'jsnow/Windows/PreparedWin32.c';codegen=['-std=c11','-Wall','-Wextra','-Werror','-I',ROOT/'jsnow/Windows']
        proof['compiler']=run(['xcrun','clang','--version'],'compiler-version')
        proof['codeGeneration']=[]
        for level in ['O1','O3']:
            ir=out/('win32-'+level+'.ll');host=out/('win32-'+level+'-x86.s');arm=out/('win32-'+level+'-arm64.s')
            run(['xcrun','clang',*codegen,'-'+level,'-S','-emit-llvm',source,'-o',ir],level+'-ir')
            run(['xcrun','clang',*codegen,'-'+level,'-S',source,'-o',host],level+'-host-assembly')
            run(['xcrun','clang',*codegen,'-'+level,'-target','arm64-apple-ios18.0','-isysroot',sdk,'-S',source,'-o',arm],level+'-arm64-assembly')
            ir_count=len(re.findall(r'^\s*fence seq_cst\s*$',ir.read_text(),re.M))
            host_count=len(re.findall(r'^\s*mfence\b',host.read_text(),re.M));arm_count=len(re.findall(r'^\s*dmb\s+ish\s*$',arm.read_text(),re.M))
            if (ir_count,host_count,arm_count)!=(1,1,1):raise ValueError('Expected actual sequential fence in production backend: '+str((level,ir_count,host_count,arm_count)))
            proof['codeGeneration'].append({'optimization':level,'IRSequentialFences':ir_count,'x86MFences':host_count,'arm64DMBISH':arm_count,
                                           'hostAssemblySHA256':sha(host),'armAssemblySHA256':sha(arm),'IRSHA256':sha(ir)})
        if any(sha(ROOT/n)!=h for n,h in proof['sourceSHA256'].items()):raise ValueError('Write-fence sources changed')
        proof['status']='SERIALIZED_GUEST_PROCESS_WRITE_FENCE_AND_REJECTIONS_VERIFIED_NOT_MULTIPROCESSOR_RENDEZVOUS'
        proof['artifactsSHA256']={str(path.relative_to(out)):sha(path) for path in out.rglob('*') if path.is_file()}
    except BaseException as error:proof['failure']=type(error).__name__+': '+str(error);raise
    finally:
        (out/'receipt.json').write_text(json.dumps(proof,indent=2)+'\n')
        with lane.open('a') as f:f.write('JSNOW SERIALIZED WRITE FENCE DONE '+proof['status']+' lane released\n')
    print(json.dumps({'status':proof['status'],'cases':len(proof['cases']),'coreChecks':proof.get('coreChecks'),'codeGeneration':proof.get('codeGeneration')}))

if __name__=='__main__':main()

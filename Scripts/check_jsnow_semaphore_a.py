#!/usr/bin/env python3
"""Qualify the reached four-argument semaphore API and preserve existing behavior."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import check_jsnow_constructor_batch_model as core
import prepare_jsnow_semaphore_a as recipe

ROOT, BASE, read, sha = core.ROOT, core.BASE, core.read, core.sha
SOURCE = BASE / 'gta-object-init-startup-v2/sources'
CANDIDATE = BASE / 'semaphore-a-runtime-v2'


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    out=a.output.resolve();out.relative_to(BASE);out.mkdir(exist_ok=False)
    candidate=read(CANDIDATE/'receipt.json');core.verify_files(CANDIDATE,candidate)
    assert candidate['candidateSHA256']==sha(CANDIDATE/'PreparedWin32.c')
    assert (CANDIDATE/'PreparedWin32.c').read_text()==recipe.candidate(recipe.ORIGINAL.read_text())
    capture=read(BASE/'gta-object-init-startup-v2/receipt.json')
    for name,digest in capture['compiledRuntimeSourceSHA256'].items():assert sha(SOURCE/name)==digest
    busy={'clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend','owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    names=['Scripts/check_jsnow_semaphore_a.py','Scripts/prepare_jsnow_semaphore_a.py',
           'Tests/PreparedSemaphoreAChecks.c','Tests/PreparedSemaphoreChecks.c',
           'Tests/Fixtures/JsnowSemaphoreA.c','Tests/PreparedSemaphorePEChecks.c',
           'jsnow/Compiler/PreparePE.py']
    r=dict(status='INCOMPLETE',sourceSHA256={n:sha(ROOT/n) for n in names},
        candidateReceiptSHA256=sha(CANDIDATE/'receipt.json'),candidateSHA256=candidate['candidateSHA256'],
        captureReceiptSHA256=sha(BASE/'gta-object-init-startup-v2/receipt.json'),
        compiledRuntimeSourceSHA256=dict(capture['compiledRuntimeSourceSHA256']),
        commands=[],checks=[],peChecks=[],directWindowsOraclePerformed=False,
        actualReachedFourArgumentsTested=True,gameFrameProduced=False,phoneUsed=False)
    lane=ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a') as f:f.write('\nJSNOW CREATE SEMAPHORE A sole qualification '+out.name+'\n')
    def run(command,label,timeout=180):
        cmd=list(map(str,command));r['commands'].append(cmd);r['stage']=label
        (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
        result=subprocess.run(cmd,cwd=ROOT,capture_output=True,text=True,timeout=timeout)
        (out/(label+'.stdout')).write_text(result.stdout);(out/(label+'.stderr')).write_text(result.stderr)
        result.check_returncode();return result.stdout
    try:
        sys.path.insert(0,str(ROOT/'jsnow/Compiler'));from PreparePE import prepare
        decoder=ROOT/'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe'
        compiler=ROOT/'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang'
        r['decoderSHA256']=sha(decoder)
        fixtures=[]
        for mode in range(3):
            pe=out/('fixture-'+str(mode)+'.exe')
            run([compiler,'-O0','-fno-builtin','-nostdlib','-Wl,--entry,SemaphoreAMain','-Wl,--subsystem,console',
                 '-Wl,--no-insert-timestamp','-DJN_SEMAPHORE_A_MODE='+str(mode),ROOT/'Tests/Fixtures/JsnowSemaphoreA.c','-lkernel32','-o',pe],str(mode)+'-pe-build')
            folder=out/('fixture-'+str(mode)+'-prepared');prepare(pe,decoder,folder,backend_imports=True,partial=True)
            fixtures.append(folder)
        for opt in ('O1','O3'):
            flags=['-std=c11','-'+opt,'-Wall','-Wextra','-Werror','-fsanitize=address,undefined',
                   '-fno-sanitize-recover=undefined','-I',SOURCE/'jsnow/Windows']
            frameworks=['-framework','CoreGraphics','-framework','CoreText','-framework','CoreFoundation','-pthread']
            objects=[]
            for name in ('PreparedPE.c','PreparedGDI.c','PreparedText.m'):
                obj=out/(opt+'-'+Path(name).stem+'.o')
                run(['xcrun','clang',*flags,'-c',SOURCE/'jsnow/Windows'/name,'-o',obj],opt+'-'+name+'-build');objects.append(obj)
            obj=out/(opt+'-candidate.o');run(['xcrun','clang',*flags,'-c',CANDIDATE/'PreparedWin32.c','-o',obj],opt+'-candidate-build')
            for name,fixture in [('new-abi','PreparedSemaphoreAChecks.c'),('legacy','PreparedSemaphoreChecks.c')]:
                binary=out/(opt+'-'+name)
                run(['xcrun','clang',*flags,ROOT/'Tests'/fixture,*objects,obj,*frameworks,'-o',binary],opt+'-'+name+'-build')
                result=json.loads(run([binary],opt+'-'+name+'-run'))
                if name=='new-abi':assert result['passedCases']==21 and result['actualReachedArgumentsTested'] and result['fourArgumentABI']
                else:assert result['realCountsAndAccess'] and result['failureAtomicity'] and result['separateProcessObjects']
                r['checks'].append(dict(optimization=opt,fixture=name,result=result))
            for mode,folder in enumerate(fixtures):
                binary=out/(opt+'-pe-'+str(mode))
                run(['xcrun','clang',*flags,folder/'PreparedProgram.c',ROOT/'Tests/PreparedSemaphorePEChecks.c',*objects,obj,*frameworks,'-o',binary],opt+'-pe-'+str(mode)+'-build')
                result=json.loads(run([binary],opt+'-pe-'+str(mode)+'-run'))
                expected=0 if mode==0 else 9
                for session in result['sessions']:
                    assert session['status']==expected and session['exited']==int(mode==0)
                    assert not session['interpreted'] and not session['exitCode'] and not session['outputBytes']
                r['peChecks'].append(dict(optimization=opt,mode=mode,result=result))
        sdk=run(['xcrun','--sdk','iphoneos','--show-sdk-path'],'sdk').strip()
        run(['xcrun','clang','-std=c11','-O2','-Wall','-Wextra','-Werror','-target','arm64-apple-ios18.0','-isysroot',sdk,
             '-I',SOURCE/'jsnow/Windows','-c',CANDIDATE/'PreparedWin32.c','-o',out/'semaphore-a-arm64.o'],'arm64-build')
        r.update(status='REACHED_CREATE_SEMAPHORE_A_ABI_COUNTS_AND_REJECTIONS_QUALIFIED_NOT_GAMEPLAY',arm64CompilationOnly=True,stage='complete')
    except BaseException as error:r['failure']=type(error).__name__+': '+str(error);raise
    finally:
        for name in names:
            target=out/'sources'/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes((ROOT/name).read_bytes())
        r['artifactSHA256']={str(p.relative_to(out)):sha(p) for p in out.rglob('*') if p.is_file() and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
        with lane.open('a') as f:f.write('JSNOW CREATE SEMAPHORE A qualification DONE '+r['status']+' lane released\n')
    print(json.dumps(dict(status=r['status'],checks=r['checks'],peChecks=r['peChecks'])))


if __name__=='__main__':main()

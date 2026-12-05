#!/usr/bin/env python3
"""Check standalone O3 non-LTO backend linkage before retrying the large link."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import check_jsnow_constructor_batch_model as core
ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    busy={'clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend','owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    design=BASE/'critical-registry-growth-design-v2';d=read(design/'receipt.json');core.verify_files(design,d)
    q=BASE/'critical-registry-growth-qualified-v1';proof=read(q/'receipt.json');core.verify_files(q,proof)
    assert proof['candidateRuntimeSHA256']==d['candidateRuntimeSHA256']
    out=a.output.resolve();out.relative_to(BASE);out.mkdir(exist_ok=False)
    names=('Scripts/check_jsnow_critical_registry_object.py','Tests/Fixtures/JsnowCriticalRegistryPublic.c','Tests/PreparedCriticalRegistryPublicChecks.c')
    r=dict(status='INCOMPLETE',sourceSHA256={n:sha(ROOT/n)for n in names},candidateRuntimeSHA256=d['candidateRuntimeSHA256'],
        registryQualificationSHA256=sha(q/'receipt.json'),commands=[],gameFrameProduced=False,phoneUsed=False)
    lane=ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a')as f:f.write('\nJSNOW CRITICAL REGISTRY OBJECT sole build lane '+out.name+'\n')
    def run(cmd,label):
        cmd=list(map(str,cmd));r['commands'].append(cmd)
        with(out/(label+'.stdout')).open('w')as so,(out/(label+'.stderr')).open('w')as se:
            subprocess.run(cmd,cwd=ROOT,stdout=so,stderr=se,check=True,timeout=300)
        return(out/(label+'.stdout')).read_text()
    try:
        for n in names:
            dest=out/'sources'/n;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((ROOT/n).read_bytes())
        cc=ROOT/'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang';exe=out/'growth.exe'
        run([cc,'-O0','-Wall','-Wextra','-Werror','-nostdlib','-fno-builtin','-Wl,--entry,GrowthMain','-Wl,--subsystem,console',
             '-Wl,--no-insert-timestamp',ROOT/'Tests/Fixtures/JsnowCriticalRegistryPublic.c','-lkernel32','-o',exe],'sdk-fixture')
        sys.path.insert(0,str(ROOT/'jsnow/Compiler'));from PreparePE import prepare
        decoder=ROOT/'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe'
        manifest=prepare(exe,decoder,out/'prepared',backend_imports=True,partial=True);assert not manifest['unsupportedInstructions']
        units=[out/'prepared'/n for n in manifest['translationUnits']]or[out/'prepared/PreparedProgram.c']
        windows=design/'runtime-tree/jsnow/Windows';flags=['-std=c11','-O3','-Wall','-Wextra','-Werror',
            '-fsanitize=address,undefined','-fno-sanitize-recover=undefined','-fno-omit-frame-pointer','-I',windows]
        objects=[]
        for name in ('PreparedPE.c','PreparedWin32.c','PreparedGDI.c','PreparedText.m'):
            obj=out/(name+'.o');run(['xcrun','clang',*flags,'-c',windows/name,'-o',obj],name+'-build');objects.append(obj)
        binary=out/'public-check'
        run(['xcrun','clang',*flags,*units,ROOT/'Tests/PreparedCriticalRegistryPublicChecks.c',*objects,
             '-framework','CoreGraphics','-framework','CoreText','-framework','CoreFoundation','-pthread','-o',binary],'link')
        result=json.loads(run([binary],'run'))
        assert result==dict(separateBackendObject=True,sdk193LockLifecycle=True,defaultProfileStillRejectsSpin=True,interpretedInstructions=0,gameplay=False)
        r.update(status='SEPARATE_O3_NON_LTO_BACKEND_PUBLIC_SDK_LIFECYCLE_QUALIFIED_NOT_GAMEPLAY',proof=result,
            optimization='O3',backendLTO=False,compilerChanged=False,activeRuntimeChanged=False,
            candidateRuntimeSHA256=sha(windows/'PreparedWin32.c'),manifestSHA256=sha(out/'prepared/manifest.json'))
    except BaseException as e:r['failure']=type(e).__name__+': '+str(e);raise
    finally:
        r['artifactSHA256']={str(f.relative_to(out)):sha(f)for f in out.rglob('*')if f.is_file()and f.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
        with lane.open('a')as f:f.write('JSNOW CRITICAL REGISTRY OBJECT DONE '+r['status']+' lane released\n')
    print(json.dumps({k:r[k]for k in ('status','proof','backendLTO')}))


if __name__=='__main__':main()

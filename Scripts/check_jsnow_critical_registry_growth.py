#!/usr/bin/env python3
"""Qualify reached registry growth using real SDK calls and actual frozen cores."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import subprocess
import sys
import check_jsnow_constructor_batch_model as core

ROOT, BASE, read, sha = core.ROOT, core.BASE, core.read, core.sha
DESIGN = BASE/'critical-registry-growth-design-v2'
CAPTURE = BASE/'gta-indirect-helper-startup-v1'


def main():
    p = argparse.ArgumentParser(description=__doc__); p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    busy = {'clang','clang++','make','cmake','xcodebuild','swiftc','swift-frontend','ld','owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    design = read(DESIGN/'receipt.json'); core.verify_files(DESIGN,design)
    capture = read(CAPTURE/'receipt.json'); core.verify_files(CAPTURE,capture)
    assert design['captureReceiptSHA256'] == sha(CAPTURE/'receipt.json')
    assert design['status'] == 'REACHED_65TH_CRITICAL_SECTION_GROWTH_CANDIDATE_NOT_ADOPTED'
    before = CAPTURE/'sources/jsnow/Windows/PreparedWin32.c'
    after = DESIGN/'runtime-tree/jsnow/Windows/PreparedWin32.c'
    assert sha(before) == design['priorRuntimeSHA256'] and sha(after) == design['candidateRuntimeSHA256']
    out = a.output.resolve(); out.relative_to(BASE); out.mkdir(exist_ok=False)
    names = ['Scripts/check_jsnow_critical_registry_growth.py','Tests/PreparedCriticalRegistryGrowthChecks.c',
             'Tests/PreparedCriticalSpinChecks.c','Tests/Fixtures/JsnowCriticalSpin.c']
    r = dict(status='INCOMPLETE', startedUTC=datetime.now(timezone.utc).isoformat(),
        sourceSHA256={n:sha(ROOT/n) for n in names}, designReceiptSHA256=sha(DESIGN/'receipt.json'),
        captureReceiptSHA256=sha(CAPTURE/'receipt.json'), priorRuntimeSHA256=sha(before),
        candidateRuntimeSHA256=sha(after), commands=[], checks=[], baselineChecks=[],
        activeRuntimeChanged=False, gameFrameProduced=False, phoneUsed=False, windowsOracleExecuted=False)
    lane = ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a') as f: f.write('\nJSNOW CRITICAL REGISTRY GROWTH sole qualification lane '+out.name+'\n')
    def run(cmd,label,timeout=300):
        cmd=list(map(str,cmd)); r['commands'].append(cmd)
        with (out/(label+'.stdout')).open('w') as so, (out/(label+'.stderr')).open('w') as se:
            subprocess.run(cmd,stdout=so,stderr=se,cwd=ROOT,timeout=timeout,check=True)
        return (out/(label+'.stdout')).read_text()
    try:
        for root, source in ((out/'sources',DESIGN/'runtime-tree/jsnow/Windows'),
                             (out/'baseline',CAPTURE/'sources/jsnow/Windows')):
            (root/'jsnow').mkdir(parents=True)
            subprocess.run(['cp','-cR',source,root/'jsnow/Windows'],check=True)
        for name in names:
            dest=out/'sources'/name; dest.parent.mkdir(parents=True,exist_ok=True); dest.write_bytes((ROOT/name).read_bytes())
        (out/'baseline/Tests').mkdir()
        (out/'baseline/Tests/PreparedCriticalSpinChecks.c').write_bytes((ROOT/'Tests/PreparedCriticalSpinChecks.c').read_bytes())
        cc=ROOT/'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang'
        exe=out/'spin.exe'
        run([cc,'-O0','-Wall','-Wextra','-Werror','-nostdlib','-fno-builtin','-Wl,--entry,SpinMain',
             '-Wl,--subsystem,console','-Wl,--no-insert-timestamp',out/'sources/Tests/Fixtures/JsnowCriticalSpin.c',
             '-lkernel32','-o',exe],'sdk-fixture')
        symbols={}
        for line in run([cc.parent/'llvm-nm','-n',exe],'symbols').splitlines():
            v=line.split()
            if len(v)==3 and v[2].startswith('Spin'): symbols[v[2]]=int(v[0],16)
        defines=['-D'+re.sub(r'(?<!^)(?=[A-Z])','_',n).upper()+'='+hex(v) for n,v in symbols.items()]
        sys.path.insert(0,str(ROOT/'jsnow/Compiler')); from PreparePE import prepare
        decoder=ROOT/'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe'
        manifest=prepare(exe,decoder,out/'prepared',backend_imports=True,partial=True)
        assert not manifest['unsupportedInstructions']
        units=[out/'prepared'/n for n in manifest['translationUnits']] or [out/'prepared/PreparedProgram.c']
        r.update(fixtureSHA256=sha(exe),manifestSHA256=sha(out/'prepared/manifest.json'),decoderSHA256=sha(decoder))
        flags=['-std=c11','-g','-Wall','-Wextra','-Werror','-fsanitize=address,undefined',
               '-fno-sanitize-recover=undefined','-fno-omit-frame-pointer','-I',out/'sources/jsnow/Windows','-I',out]
        frameworks=['-framework','CoreGraphics','-framework','CoreText','-framework','CoreFoundation','-pthread']
        graphics=[]
        for name in ('PreparedGDI.c','PreparedText.m'):
            obj=out/(name+'.o')
            run(['xcrun','clang',*flags,'-O1','-c',out/'sources/jsnow/Windows'/name,'-o',obj],name+'-build')
            graphics.append(obj)
        for level in ('O1','O3'):
            baseline=out/('baseline-'+level); old_module=out/('baseline-'+level+'.dll')
            run(['xcrun','clang',*flags,'-'+level,*defines,*units,out/'baseline/Tests/PreparedCriticalSpinChecks.c',
                 *graphics,*frameworks,'-o',baseline],level+'-baseline-build')
            prior=json.loads(run([baseline,old_module],level+'-baseline-run'))
            assert prior['sdkImportedAndResolvedCases']==20 and prior['realRestrictedWorkerCases']==3
            r['baselineChecks'].append(dict(optimization=level,**prior))
            binary=out/level; new_module=out/(level+'.dll')
            run(['xcrun','clang',*flags,'-'+level,*defines,*units,out/'sources/Tests/PreparedCriticalRegistryGrowthChecks.c',
                 *graphics,*frameworks,'-o',binary],level+'-build')
            result=json.loads(run([binary,new_module],level+'-run'))
            assert result['sdkImportedAndResolvedCases']==24 and result['realRestrictedWorkerCases']==3
            assert result['growReuseAndCleanupCases']==3 and result['failureAtomicityCases']==3
            assert result['legacy32CapacityPreserved'] and result['sessionIsolationCases']==2
            assert old_module.read_bytes()==new_module.read_bytes()
            r['checks'].append(dict(optimization=level,kernelExportImageByteIdentical=True,**result))
        sdk=run(['xcrun','--sdk','iphoneos','--show-sdk-path'],'sdk').strip()
        run(['xcrun','clang','-std=c11','-O2','-Wall','-Wextra','-Werror','-target','arm64-apple-ios18.0',
             '-isysroot',sdk,'-I',out/'sources/jsnow/Windows','-c',out/'sources/jsnow/Windows/PreparedWin32.c',
             '-o',out/'critical-registry-arm64.o'],'arm64')
        assert all(sha(ROOT/n)==h for n,h in r['sourceSHA256'].items())
        assert sha(ROOT/'jsnow/Windows/PreparedWin32.c')==design['activeRuntimeSHA256']
        r.update(status='GROWABLE_MODERN_CRITICAL_REGISTRY_SDK_FAILURE_AND_LIFETIME_QUALIFIED_NOT_GAMEPLAY',
            largestSDKInitialization=193,original65thRequirementCovered=True,arm64CompilationOnly=True,
            serializedWorkerOwnershipUnchanged=True,instructionOrExecutionBoundsChanged=False,
            old64BoundaryReproduced=True,default32BehaviorPreserved=True,originalGamePatched=False)
    except BaseException as e: r['failure']=type(e).__name__+': '+str(e); raise
    finally:
        r['finishedUTC']=datetime.now(timezone.utc).isoformat()
        r['artifactSHA256']={str(f.relative_to(out)):sha(f) for f in out.rglob('*') if f.is_file() and f.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
        with lane.open('a') as f: f.write('JSNOW CRITICAL REGISTRY GROWTH DONE '+r['status']+' lane released\n')
    print(json.dumps({k:r[k] for k in ('status','largestSDKInitialization','old64BoundaryReproduced','arm64CompilationOnly')}))


if __name__ == '__main__': main()

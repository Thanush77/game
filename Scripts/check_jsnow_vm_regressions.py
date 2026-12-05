#!/usr/bin/env python3
"""Rebuild existing heap/query consumers against the qualified new VM core."""
import argparse
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'Reports/local/jsnow-gta-intake-20261109'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_bytes())

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    proof_path=BASE/'virtual-memory-v4/receipt.json';proof=read(proof_path)
    assert proof['status']=='PROCESS_SHARED_DATA_VM_QUALIFIED_WITH_EXACT_GTA_CANDIDATE_SIZE_NOT_GAMEPLAY'
    for n,d in proof['sourceSHA256'].items():assert sha(ROOT/n)==d,n
    parent=ROOT/'Reports/local/jsnow-m6-20261105/win32-query-v4';prior=read(parent/'receipt.json')
    assert prior['status']=='PASS_PREPARED_BACKEND_OWNERSHIP_AND_WIN32_SERVICES'
    busy={'clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend','owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    out=a.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    names=set(proof['sourceSHA256'])|{'Scripts/check_jsnow_vm_regressions.py','Tests/PreparedProcessHeapChecks.c'}
    r=dict(status='INCOMPLETE',startedUTC=datetime.now(timezone.utc).isoformat(),
           vmQualificationSHA256=sha(proof_path),priorQueryProofSHA256=sha(parent/'receipt.json'),
           sourceSHA256={n:sha(ROOT/n)for n in names},commands=[],cases=[],
           gameExecuted=False,phoneUsed=False,windowsOracleUsed=False)
    lane=ROOT/'Reports/local/wine-pipeline.log'
    def run(cmd,label):
        cmd=list(map(str,cmd));r['commands'].append(cmd);r['stage']=label
        with(out/(label+'.stdout')).open('w')as so,(out/(label+'.stderr')).open('w')as se:
            subprocess.run(cmd,cwd=ROOT,stdout=so,stderr=se,check=True,timeout=180)
        return(out/(label+'.stdout')).read_text()
    with lane.open('a')as f:f.write('\nJSNOW VM REGRESSIONS sole sequential build lane '+out.name+'\n')
    try:
        for n in names:
            dest=out/'sources'/n;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((ROOT/n).read_bytes())
        flags=['-std=c11','-O1','-Wall','-Wextra','-Werror','-fsanitize=address,undefined',
               '-fno-sanitize-recover=all','-I',out/'sources/jsnow/Windows']
        objects=[]
        for source in ('PreparedPE.c','PreparedWin32.c','PreparedGDI.c','PreparedText.m'):
            target=out/(source+'.o')
            run(['xcrun','clang',*flags,'-c',out/'sources/jsnow/Windows'/source,'-o',target],source+'-build');objects.append(target)
        frameworks=['-framework','CoreGraphics','-framework','CoreText','-framework','CoreFoundation','-pthread']
        frozen=BASE/'virtual-memory-before-v1';before_manifest=read(frozen/'manifest.json')
        before=out/'before/jsnow/Windows';before.mkdir(parents=True)
        for path in (out/'sources/jsnow/Windows').iterdir():
            if path.is_file():(before/path.name).write_bytes(path.read_bytes())
        for n,d in before_manifest['filesSHA256'].items():
            assert sha(frozen/n)==d,n
            (before/Path(n).name).write_bytes((frozen/n).read_bytes())
        r['beforeManifestSHA256']=sha(frozen/'manifest.json')
        before_objects=[]
        for source in ('PreparedPE.c','PreparedWin32.c'):
            target=out/('before-'+source+'.o')
            run(['xcrun','clang','-I',before,*flags,'-c',before/source,'-o',target],source+'-before-build');before_objects.append(target)
        before_objects.extend(objects[2:]) # Unchanged GDI/text code, same public CPU ABI.
        r['historicalFixtureMismatches']=[]
        for expected in prior['cases']:
            name=expected['name'];folder=parent/(name+'-prepared');m=read(folder/'manifest.json')
            assert sha(folder/'manifest.json')==expected['manifestSHA256']and sha(parent/(name+'.exe'))==expected['inputSHA256']
            source=folder/'PreparedProgram.c';assert sha(source)==m['generatedSourceSHA256']
            r.setdefault('reusedOwnedProgramsSHA256',{})[str(source)]=sha(source)
            binary=out/name
            run(['xcrun','clang',*flags,source,*objects,out/'sources/Tests/PreparedWin32ServiceChecks.c',
                 *frameworks,'-o',binary],name+'-build')
            result=json.loads(run([binary],name+'-run'))
            baseline=out/(name+'-before')
            run(['xcrun','clang','-I',before,*flags,source,*before_objects,out/'sources/Tests/PreparedWin32ServiceChecks.c',
                 *frameworks,'-o',baseline],name+'-before-build')
            baseline_result=json.loads(run([baseline],name+'-before-run'))
            assert result==baseline_result,dict(name=name,before=baseline_result,after=result)
            historical={k:v for k,v in expected.items()if k not in ('name','inputSHA256','manifestSHA256')}
            if result!=historical:r['historicalFixtureMismatches'].append(dict(name=name,historical=historical,beforeAndAfter=result))
            r['cases'].append(dict(name=name,unchangedAgainstFrozenPreVm=True,**result))
        heap=out/'heap'
        run(['xcrun','clang',*flags,out/'sources/Tests/PreparedProcessHeapChecks.c',*objects,*frameworks,'-o',heap],'heap-build')
        r['heap']=json.loads(run([heap],'heap-run'))
        heap_before=out/'heap-before'
        run(['xcrun','clang','-I',before,*flags,out/'sources/Tests/PreparedProcessHeapChecks.c',*before_objects,*frameworks,'-o',heap_before],'heap-before-build')
        r['heapBefore']=json.loads(run([heap_before],'heap-before-run'));assert r['heap']==r['heapBefore']
        assert all(sha(ROOT/n)==d for n,d in r['sourceSHA256'].items())
        r['stage']='complete';r['status']='FROZEN_PRE_VM_AND_CURRENT_HEAP_QUERY_BEHAVIOR_MATCH'
    except BaseException as e:r['failure']=type(e).__name__+': '+str(e);raise
    finally:
        r['finishedUTC']=datetime.now(timezone.utc).isoformat()
        r['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
        with lane.open('a')as f:f.write('JSNOW VM REGRESSIONS DONE '+r['status']+' lane released\n')
    print(json.dumps(dict(status=r['status'],cases=len(r['cases']),heap=r['heap'],historicalFixtureMismatches=r['historicalFixtureMismatches'])))

if __name__=='__main__':main()

#!/usr/bin/env python3
"""Qualify two ordered host observation stops against a real owned prepared PE."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import sys
ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'Reports/local/jsnow-gta-intake-20261109'
sys.path.insert(0,str(ROOT/'jsnow/Compiler'))
from PreparePE import prepare

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    busy={'clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend','owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    out=a.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    names={'Tests/PreparedStartupStages.h','Tests/PreparedStartupStagesChecks.c','Scripts/check_jsnow_startup_stages.py',
           'Tests/PreparedStartupObserverExpanded.h','Tests/PreparedStartupObserverExpanded.c'}
    names|={str(p.relative_to(ROOT))for p in (ROOT/'jsnow/Windows').glob('Prepared*')if p.is_file()}
    names|={str(p.relative_to(ROOT))for p in (ROOT/'jsnow/Compiler').glob('*.py')}
    r=dict(status='INCOMPLETE',commands=[],sourceSHA256={n:sha(ROOT/n)for n in sorted(names)},
           gameExecuted=False,phoneUsed=False,runtimeChanged=False,checks=[])
    lane=ROOT/'Reports/local/wine-pipeline.log'
    def run(c,label):
        c=list(map(str,c));r['commands'].append(c)
        x=subprocess.run(c,cwd=ROOT,capture_output=True,text=True,timeout=180)
        (out/(label+'.stdout')).write_text(x.stdout);(out/(label+'.stderr')).write_text(x.stderr)
        x.check_returncode();return x.stdout
    with lane.open('a')as f:f.write('\nJSNOW TWO STAGE OBSERVATION sole owned-PE build/run lane '+out.name+'\n')
    try:
        for n in names:
            d=out/'sources'/n;d.parent.mkdir(parents=True,exist_ok=True);d.write_bytes((ROOT/n).read_bytes())
        fixture=out/'fixture.c'
        fixture.write_text('__declspec(dllimport) __attribute__((noreturn)) void ExitProcess(unsigned);\n__attribute__((noreturn)) void StageMain(void){__asm__ volatile(".rept 24; nop; .endr");ExitProcess(0);}\n')
        cc=ROOT/'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang'
        exe=out/'fixture.exe';run([cc,'-O1','-nostdlib','-fno-builtin','-Wl,--entry,StageMain','-Wl,--subsystem,console',
                                  '-Wl,--no-insert-timestamp',fixture,'-lkernel32','-o',exe],'fixture-build')
        decoder=ROOT/'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe'
        folder=out/'prepared';m=prepare(exe,decoder,folder,backend_imports=True);assert not m['unsupportedInstructions']
        r['fixtureSHA256']=sha(exe);r['decoderSHA256']=sha(decoder);r['manifestSHA256']=sha(folder/'manifest.json')
        units=[folder/n for n in m['translationUnits']]or[folder/'PreparedProgram.c']
        for level in ('O1','O3'):
            flags=['-std=c11','-'+level,'-Wall','-Wextra','-Werror','-fsanitize=address,undefined','-fno-sanitize-recover=all',
                   '-I',out/'sources/jsnow/Windows','-I',out/'sources/Tests']
            objects=[]
            for i,unit in enumerate(units):
                obj=out/(level+'-'+str(i)+'.o')
                run(['xcrun','clang',*flags,'-Djn_prepared_budget=jn_staged_fixture_budget','-c',unit,'-o',obj],level+'-translation-'+str(i));objects.append(obj)
            binary=out/('stages-'+level)
            run(['xcrun','clang',*flags,out/'sources/Tests/PreparedStartupStagesChecks.c',*objects,
                 out/'sources/jsnow/Windows/PreparedPE.c',out/'sources/Tests/PreparedStartupObserverExpanded.c','-o',binary],level+'-host-build')
            result=json.loads(run([binary],level+'-check'));assert result['ownedPreparedPECases']==8
            assert all(v is True for k,v in result.items()if k not in ('ownedPreparedPECases','gameExecuted'))
            assert result['gameExecuted']is False;r['checks'].append(dict(optimization=level,**result))
        assert all(sha(ROOT/n)==d for n,d in r['sourceSHA256'].items())
        r['status']='TWO_ORDERED_OBSERVATION_STOPS_PRESERVE_OWNED_PREPARED_PE_STATE_AND_LIMITS'
    except BaseException as e:r['failure']=type(e).__name__+': '+str(e);raise
    finally:
        r['finishedUTC']=datetime.now(timezone.utc).isoformat()
        r['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
        with lane.open('a')as f:f.write('JSNOW TWO STAGE OBSERVATION DONE '+r['status']+' lane released\n')
    print(json.dumps(dict(status=r['status'],checks=r['checks'])))
if __name__=='__main__':main()

#!/usr/bin/env python3
"""Qualify checked terminal image reads against the current actual core."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'Reports/local/jsnow-gta-intake-20261109'
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    parent=BASE/'cpuid-v2';proof=read(parent/'receipt.json');manifest=read(parent/'prepared/manifest.json')
    assert proof['status']=='BOUNDED_CPUID_AND_EXPLICIT_MAC_REFERENCE_PROFILE_QUALIFIED_NOT_COMPLETE_ISA_OR_GAMEPLAY'
    for n,d in proof['artifactSHA256'].items():assert sha(parent/n)==d,n
    for n in ('jsnow/Windows/PreparedPE.c','jsnow/Windows/PreparedPE.h'):
        assert sha(ROOT/n)==proof['sourceSHA256'][n],n
    busy={'clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend','owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    out=a.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    names={'Scripts/check_jsnow_terminal_image_observer.py','Tests/PreparedTerminalImageObservation.h',
           'Tests/PreparedTerminalImageObservationChecks.c','jsnow/Windows/PreparedPE.c','jsnow/Windows/PreparedPE.h',
           'jsnow/Windows/PreparedAddressSpace.h'}
    names.update(n for n in proof['sourceSHA256']if n.startswith('jsnow/Windows/')and n.endswith(('.h','.inc')))
    assert all(sha(ROOT/n)==proof['sourceSHA256'][n]for n in names if n.startswith('jsnow/Windows/'))
    r=dict(status='INCOMPLETE',startedUTC=datetime.now(timezone.utc).isoformat(),
        fixtureProofSHA256=sha(parent/'receipt.json'),sourceSHA256={n:sha(ROOT/n)for n in names},
        commands=[],checks=[],guestRuntimeChanged=False,gameExecuted=False,phoneUsed=False)
    lane=ROOT/'Reports/local/wine-pipeline.log'
    def run(cmd,label):
        cmd=list(map(str,cmd));r['commands'].append(cmd)
        with(out/(label+'.stdout')).open('w')as so,(out/(label+'.stderr')).open('w')as se:
            subprocess.run(cmd,cwd=ROOT,stdout=so,stderr=se,check=True,timeout=120)
        return(out/(label+'.stdout')).read_text()
    with lane.open('a')as f:f.write('\nJSNOW TERMINAL IMAGE OBSERVER sole build lane '+out.name+'\n')
    try:
        for n in names:
            dest=out/'sources'/n;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((ROOT/n).read_bytes())
        command=next(c for c in proof['commands']if Path(c[0]).name=='llvm-nm')
        symbols={v[2]:int(v[0],16)for line in run(command,'symbols').splitlines()if len(v:=line.split())==3}
        units=[parent/'prepared'/n for n in manifest['translationUnits']]or[parent/'prepared/PreparedProgram.c']
        for level in ('O1','O3'):
            binary=out/level
            run(['xcrun','clang','-std=c11','-'+level,'-Wall','-Wextra','-Werror','-fsanitize=address,undefined',
                 '-fno-sanitize-recover=all','-I',out/'sources/jsnow/Windows','-I',out/'sources/Tests',
                 '-DTEST_CODE='+hex(symbols['CpuInstruction']),'-DTEST_DATA='+hex(symbols['CpuSystemInfo']),
                 *units,out/'sources/Tests/PreparedTerminalImageObservationChecks.c','-pthread','-o',binary],level+'-build')
            result=[json.loads(line)for line in run([binary],level+'-run').splitlines()]
            assert result[-1]==dict(cases=15,wholeCpuResultAndSnapshotUnchanged=True,gameExecuted=False),result
            assert result[0]['readable']is False and result[0]['hex']==''
            r['checks'].append(dict(optimization=level,**result[-1]))
        assert all(sha(ROOT/n)==d for n,d in r['sourceSHA256'].items())
        r['status']='READ_ONLY_TERMINAL_IMAGE_CAPTURE_QUALIFIED_WITH_CURRENT_CORE_NOT_GAMEPLAY'
    except BaseException as error:r['failure']=type(error).__name__+': '+str(error);raise
    finally:
        r['finishedUTC']=datetime.now(timezone.utc).isoformat()
        r['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
        with lane.open('a')as f:f.write('JSNOW TERMINAL IMAGE OBSERVER DONE '+r['status']+' lane released\n')
    print(json.dumps({k:r[k]for k in ('status','checks')}))

if __name__=='__main__':main()

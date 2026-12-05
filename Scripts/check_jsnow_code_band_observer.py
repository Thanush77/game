#!/usr/bin/env python3
"""Qualify bounded code-band planning and read-only capture with the actual core."""
import argparse
import json
from pathlib import Path
import subprocess
import struct
import check_jsnow_constructor_batch_model as core
from jsnow_code_band_observer import derive,digest,INSERT
ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--capture',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    capture=a.capture.resolve();capture.relative_to(BASE);old=read(capture/'receipt.json');core.verify_files(capture,old)
    assert old['status']=='ORIGINAL_GTA_COMPACT_POOL_INIT_CONTINUATION_OBSERVED_NOT_GAMEPLAY'
    assert old['comparison']['all25795PriorAPIRecordsCompared']
    assert old['result']['resumeAddress']=='0x1400fa564'
    views=old['result']['terminalImageObservation']['windows'];assert views[0]['window']==views[1]['window']
    code=bytes.fromhex(views[0]['window']['hex'])
    dependencies=[]
    for at,n,encoded,target in ((0xfa5a3,7,'4c8d0dee9bf0ff',0x4198),(0xfa5c6,5,'e845440500',0x14ea10)):
        data=code[at-0xfa564:at-0xfa564+n];assert data.hex()==encoded
        assert at+n+struct.unpack_from('<i',data,n-4)[0]==target
        dependencies.append(dict(sourceRVA=at,bytes=encoded,targetRVA=target,pageRVA=target&~4095))
    source=(capture/'OwnedStartupConsumer.c').read_text();assert digest(source)==old['harnessSHA256']
    expected=derive(source)
    out=a.output.resolve();out.relative_to(BASE);out.mkdir(exist_ok=False)
    names=('Scripts/check_jsnow_code_band_observer.py','Scripts/jsnow_code_band_observer.py','Tests/PreparedCodeBandObservation.h','Tests/PreparedCodeBandPlanChecks.inc')
    r=dict(status='INCOMPLETE',captureReceiptSHA256=sha(capture/'receipt.json'),sourceSHA256={n:sha(ROOT/n)for n in names},checks=[],alteredHarnessesRejected=[],
        oldHarnessSHA256=digest(source),expectedHarnessSHA256=digest(expected),explicitOriginalDependencies=dependencies,runtimeChanged=False,gameExecuted=False)
    lane=ROOT/'Reports/local/wine-pipeline.log'
    try:
        for label,changed in {
            'old-argc':expected.replace('argc!=8','argc!=7',1),
            'skip-entry':expected.replace('int main(int argc,char **argv) {','int main(int argc,char **argv) { return 0;',1),
            'skip-postcheck':expected.replace(INSERT,INSERT.replace('return 14;','return 0;'),1),
            'missing-band':expected.replace(INSERT,'',1),
            'extra-write':expected.replace('if(!jn_code_band_print','observer->cpu->reg[0]=0; if(!jn_code_band_print',1),
            'larger-time':expected.replace('value>1500','value>3000',1),
            'larger-window':expected.replace('value>2000000','value>4000000',1),
            'different-stop':expected.replace('last.ip))return 14','last.ip+4096))return 14',1),
        }.items():
            assert changed!=expected
            try:assert changed==derive(source)
            except AssertionError:r['alteredHarnessesRejected'].append(label)
            else:raise AssertionError('Accepted altered derived observer')
        (out/'OwnedStartupConsumer.c').write_text(expected)
        subprocess.run(['cp','-cR',capture/'sources',out/'sources'],check=True)
        for n in names:
            dst=out/'sources'/n;dst.parent.mkdir(parents=True,exist_ok=True);dst.write_bytes((ROOT/n).read_bytes())
        fixture=(ROOT/'Tests/PreparedTerminalImageObservationChecks.c').read_text()
        fixture=fixture.replace('#include "PreparedTerminalImageObservation.h"','#include "PreparedCodeBandObservation.h"')
        fixture=fixture.replace('int main(void) {','#include "PreparedCodeBandPlanChecks.inc"\nint main(void) {',1)
        needle='    jn_prepared_session_destroy(session);';assert fixture.count(needle)==1
        fixture=fixture.replace(needle,'    band_checks(session);\n'+needle,1)
        target=out/'sources/Tests/CodeBandChecks.c';target.write_text(fixture)
        parent=BASE/'cpuid-v2';proof=read(parent/'receipt.json');manifest=read(parent/'prepared/manifest.json')
        command=next(c for c in proof['commands']if Path(c[0]).name=='llvm-nm')
        def run(command,label):
            result=subprocess.run(list(map(str,command)),cwd=ROOT,capture_output=True,text=True,timeout=180)
            (out/(label+'.stdout')).write_text(result.stdout);(out/(label+'.stderr')).write_text(result.stderr);result.check_returncode();return result.stdout
        symbols={v[2]:int(v[0],16)for line in run(command,'symbols').splitlines()if len(v:=line.split())==3}
        units=[parent/'prepared'/n for n in manifest['translationUnits']]or[parent/'prepared/PreparedProgram.c']
        for n,d in old['compiledRuntimeSourceSHA256'].items():assert sha(out/'sources'/n)==d
        busy={'clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend','owned-startup'}
        assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
        with lane.open('a')as f:f.write('\nJSNOW CODE BAND sole qualification lane '+out.name+'\n')
        for opt in ('O1','O3'):
            binary=out/opt
            run(['xcrun','clang','-std=c11','-'+opt,'-Wall','-Wextra','-Werror','-fsanitize=address,undefined','-fno-sanitize-recover=all',
                 '-I',out/'sources/jsnow/Windows','-I',out/'sources/Tests','-DTEST_CODE='+hex(symbols['CpuInstruction']),'-DTEST_DATA='+hex(symbols['CpuSystemInfo']),
                 *units,target,'-pthread','-o',binary],opt+'-build')
            text=run([binary],opt+'-run');rows=[json.loads(line)for line in text.splitlines()if line.startswith('{')]
            assert rows[-1]==dict(cases=15,wholeCpuResultAndSnapshotUnchanged=True,gameExecuted=False)
            plan=next(row for row in rows if 'bandPlanCases'in row);assert plan==dict(bandPlanCases=13,maximumSelectedBytes=131072,copies=2,wholeCpuResultAndSnapshotUnchanged=True)
            r['checks'].append(dict(optimization=opt,**plan,terminalCoreCases=15))
        r['status']='BOUNDED_POST_STOP_CODE_BAND_AND_UNCHANGED_CORE_STATE_QUALIFIED_NOT_GAMEPLAY'
    except BaseException as e:r['failure']=type(e).__name__+': '+str(e);raise
    finally:
        r['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
        with lane.open('a')as f:f.write('JSNOW CODE BAND DONE '+r['status']+' lane released\n')
    print(json.dumps(dict(status=r['status'],checks=r['checks'],rejections=len(r['alteredHarnessesRejected']))))


if __name__=='__main__':main()

#!/usr/bin/env python3
"""Qualify captured bounded copy cases, owned-data behavior and all routes."""
import argparse
import copy
import json
from pathlib import Path
import re
import subprocess
from compare_jsnow_small_copy_progress import ROOT,BASE,read,sha,FOLDER,CAPTURE,load_model,model,compare_tail
import check_jsnow_constructor_batch_model as core


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    out=a.output.resolve();out.relative_to(BASE);out.mkdir(exist_ok=False)
    names=('Scripts/check_jsnow_small_copy.py','Scripts/compare_jsnow_small_copy_progress.py','Scripts/prepare_jsnow_small_copy_cases.py','Tests/PreparedCapturedSmallCopyChecks.c')
    r=dict(status='INCOMPLETE',sourceSHA256={n:sha(ROOT/n)for n in names},checks=[],alteredEvidenceRejected=[],
        originalGameExecuted=False,ownedRoutingStubsOnly=True,phoneUsed=False,gameFrameProduced=False)
    lane=ROOT/'Reports/local/wine-pipeline.log'
    try:
        m=load_model();r.update(proof=model(m),preparationReceiptSHA256=sha(FOLDER/'receipt.json'),captureReceiptSHA256=sha(CAPTURE/'receipt.json'))
        def reject(label,call):
            try:call()
            except (AssertionError,ValueError,KeyError,TypeError)as e:r['alteredEvidenceRejected'].append(dict(case=label,reason=type(e).__name__+': '+str(e)))
            else:raise AssertionError('Altered small-copy evidence accepted:'+label)
        for label,mutate in {
            'table-bound-changed':lambda x:x['ledger'].update(count=18),
            'actual-index-changed':lambda x:x['ledger'].update(actualIndex=12),
            'case-target-changed':lambda x:x['targetRVAs'].__setitem__(13,x['targetRVAs'][13]+1),
            'new-root-missing':lambda x:x['roots'].pop(),
            'old-op-changed':lambda x:x['new']['operations'][str(0x130c)].update(displacement=63),
            'case13-guard-changed':lambda x:x['new']['operations'][str(0x17f8300)].update(guardExpectedBytes='90'*4),
            'window-byte-changed':lambda x:x['windows'][0].update(hex='90'+x['windows'][0]['hex'][2:]),
            'old-scalar-changed':lambda x:x['newFunctions'].__setitem__(next(iter(x['oldFunctions'])),'changed'),
            'compiled-scalar-changed':lambda x:x['unitFunctions'].__setitem__(next(iter(x['newFunctions'])),'changed'),
            'old-group-changed':lambda x:x['groupHashes'].__setitem__(29,'0'*64),
            'gate-denial-hidden':lambda x:x.update(entry=x['entry'].replace('if(!jn_prepared_finish_gate(cpu))return 0;continue;','if(!jn_prepared_finish_gate(cpu))return 1;continue;')),
            'original-image-changed':lambda x:x['new']['binaryAssets'].update({'PreparedImage.bin':'0'*64}),
        }.items():
            bad=copy.deepcopy(m);mutate(bad);reject(label,lambda:model(bad))
        before=read(CAPTURE/'receipt.json')['result'];compare_tail(before,before)
        for label,mutate in {
            'record350-input-changed':lambda x:x['apiTrace'][349]['arguments'].__setitem__(1,'0xe'),
            'record351-return-changed':lambda x:x['apiTrace'][350].update(raxAfter='0x0'),
        }.items():
            bad=copy.deepcopy(before);mutate(bad);reject(label,lambda:compare_tail(before,bad))
        # Reuse the just-completed owned-buffer tests, binding every available
        # recorded artifact and the exact captured code/header during reuse.
        functional=BASE/'small-copy-functional-v2';fr=read(functional/'receipt.json');core.verify_files(functional,fr)
        assert fr['status']=='CAPTURED_SMALL_COPY_CASES_WITH_OWNED_BOUNDS_AND_RETURN_BACKEND_QUALIFIED_NOT_GAMEPLAY'
        assert sha(functional/'copy-checks.c')==sha(ROOT/'Tests/PreparedCapturedSmallCopyChecks.c')
        w=before['terminalImageObservation']['windows'][0]['window'];raw=bytes.fromhex(w['hex'])
        header='#include <stdint.h>\n#define CODE_ADDRESS UINT64_C(0x1417f81e1)\nstatic uint8_t code_bytes[]={'+','.join(map(str,raw))+'};\nstatic const uint64_t targets[]={'+','.join(str(at+0x140000000)+'ULL'for at in m['targetRVAs'])+'};\n'
        assert (functional/'CapturedCopyInputs.h').read_text()==header
        expected=dict(positiveCases=817,overlapCases=561,rejectedCases=131,ownedMemoryAndReturnBackend=True,generatedCapturedCasesExecuted=True,gameplay=False)
        assert len(fr['checks'])==2
        for c in fr['checks']:
            assert c['optimization']in('O1','O3') and c['result']==expected
            assert str((FOLDER/'prepared/PreparedGroup-118.c').relative_to(ROOT))in c['command']
        r.update(functionalEvidenceReusedNotRerun=True,functionalReceiptSHA256=sha(functional/'receipt.json'),
            functionalInputHashesMeasuredDuringReuse={str(p.relative_to(ROOT)):sha(p)for p in(FOLDER/'prepared/PreparedGroup-118.c',ROOT/'Tests/PreparedCapturedSmallCopyChecks.c',functional/'CapturedCopyInputs.h')},
            functionalResults=fr['checks'],functionalScope='Actual generated case bodies; owned bounds and return backend, not the full core or GTA')
        groups=m['groups'];owners={at:g for g,items in enumerate(groups)for at in items};order=sorted(owners)
        template=BASE/'string-duplicate-qualified-v1/DispatchRouting.c';code=template.read_text()
        pattern=r'int prepared_group_\d+\(JNPreparedCPU \*cpu\)\{return group\(cpu,\d+\);\}\n'
        assert len(re.findall(pattern,code))==118;code=re.sub(pattern,'',code);at=code.index('static const uint64_t targets[]=')
        code=code[:at]+''.join(f'int prepared_group_{g}(JNPreparedCPU *cpu){{return group(cpu,{g});}}\n'for g in range(119))+code[at:]
        code,count=re.subn(r'static const uint64_t targets\[\]=\{[^}]+\};','static const uint64_t targets[]={'+','.join(str(at+0x140000000)+'ULL'for at in order)+'};',code);assert count==1
        code,count=re.subn(r'static const unsigned expected\[\]=\{[^}]+\};','static const unsigned expected[]={'+','.join(str(owners[at])for at in order)+'};',code);assert count==1
        assert code.count(r'\"groups\":118')==1;code=code.replace(r'\"groups\":118',r'\"groups\":119')
        fixture=out/'DispatchRouting.c';fixture.write_text(code)
        r['nativeInputSHA256']={str(p.relative_to(ROOT)):sha(p)for p in(FOLDER/'prepared/PreparedEntry.c',ROOT/'jsnow/Windows/PreparedPE.h')}
        busy={'clang','clang++','ld','make','xcodebuild','owned-startup'}
        assert not any(Path(row.strip()).name in busy for row in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
        with lane.open('a')as f:f.write('\nJSNOW SMALL COPY sole routing and compilation qualification lane '+out.name+'\n')
        for opt in('O1','O3'):
            binary=out/('routing-'+opt);cmd=['xcrun','clang','-std=c11','-'+opt,'-g','-fsanitize=address,undefined','-fno-omit-frame-pointer','-Wall','-Wextra','-Werror',
                '-I',str(ROOT/'jsnow/Windows'),str(FOLDER/'prepared/PreparedEntry.c'),str(fixture),'-o',str(binary)]
            with(out/(opt+'-build.stdout')).open('w')as so,(out/(opt+'-build.stderr')).open('w')as se:subprocess.run(cmd,stdout=so,stderr=se,check=True,timeout=180)
            with(out/(opt+'.stdout')).open('w')as so,(out/(opt+'.stderr')).open('w')as se:subprocess.run([binary],stdout=so,stderr=se,check=True,timeout=60)
            result=read(out/(opt+'.stdout'));assert result==dict(routeCases=58571,groups=119,ownedStubsOnly=True)
            r['checks'].append(dict(optimization=opt,result=result,command=cmd))
        sdk=subprocess.check_output(['xcrun','--sdk','iphoneos','--show-sdk-path'],text=True).strip()
        cmd=['xcrun','clang','-std=c11','-O2','-Wall','-Wextra','-Werror','-target','arm64-apple-ios18.0','-isysroot',sdk,
            '-I',str(ROOT/'jsnow/Windows'),'-c',str(FOLDER/'prepared/PreparedGroup-118.c'),'-o',str(out/'copy-arm64.o')]
        with(out/'arm64.stdout').open('w')as so,(out/'arm64.stderr').open('w')as se:subprocess.run(cmd,stdout=so,stderr=se,check=True,timeout=180)
        r.update(arm64CompilationOnlyCommand=cmd,status='BOUNDED_SMALL_COPY_CASES_OWNED_DATA_AND_351_PREFIX_AND_ROUTES_QUALIFIED_NOT_GAMEPLAY')
    except BaseException as error:r['failure']=type(error).__name__+': '+str(error);raise
    finally:
        for name in names:
            dest=out/'sources'/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((ROOT/name).read_bytes())
        r['artifactSHA256']={str(f.relative_to(out)):sha(f)for f in out.rglob('*')if f.is_file()and f.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
        with lane.open('a')as f:f.write('JSNOW SMALL COPY DONE '+r['status']+' lane released\n')
    print(json.dumps(dict(status=r['status'],checks=r['checks'],rejections=len(r['alteredEvidenceRejected']))))


if __name__=='__main__':main()

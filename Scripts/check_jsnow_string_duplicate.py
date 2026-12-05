#!/usr/bin/env python3
"""Qualify exact string-copy coverage, existing code and all generated routes."""
import argparse
import copy
import json
from pathlib import Path
import re
import subprocess
from compare_jsnow_string_duplicate_progress import ROOT,BASE,read,sha,FOLDER,CAPTURE,load_model,model,compare_tail


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    out=a.output.resolve();out.relative_to(BASE);out.mkdir(exist_ok=False)
    names=('Scripts/check_jsnow_string_duplicate.py','Scripts/compare_jsnow_string_duplicate_progress.py','Scripts/prepare_jsnow_string_duplicate.py')
    r=dict(status='INCOMPLETE',sourceSHA256={n:sha(ROOT/n)for n in names},alteredEvidenceRejected=[],checks=[],
        originalGameExecuted=False,ownedRoutingStubsOnly=True,prior345RecordComparisonReusedNotRerun=True,phoneUsed=False,gameFrameProduced=False)
    lane=ROOT/'Reports/local/wine-pipeline.log'
    try:
        m=load_model();r.update(proof=model(m),preparationReceiptSHA256=sha(FOLDER/'receipt.json'),captureReceiptSHA256=sha(CAPTURE/'receipt.json'))
        def reject(label,call):
            try:call()
            except (AssertionError,ValueError,KeyError,TypeError)as error:r['alteredEvidenceRejected'].append(dict(case=label,reason=type(error).__name__+': '+str(error)))
            else:raise AssertionError('Changed string-routine evidence accepted:'+label)
        for label,mutate in {
            'duplicate-capture-missing':lambda x:x['added'].pop(),
            'captured-byte-changed':lambda x:x['added'][0].update(hex='90'+x['added'][0]['hex'][2:]),
            'old-op-changed':lambda x:x['new']['operations'][str(0x130c)].update(displacement=63),
            'new-guard-changed':lambda x:x['new']['operations'][str(0x2b7d18)].update(guardExpectedBytes='90'*5),
            'upgrade-hidden':lambda x:x['recipe'].update(replacedLiveCoverageStops=[]),
            'unexpected-root':lambda x:x['roots'].append(dict(rva=0x2b7d18,provenanceSHA256='0'*64)),
            'old-scalar-changed':lambda x:x['newFunctions'].__setitem__(next(iter(x['oldFunctions'])),'changed'),
            'compiled-scalar-changed':lambda x:x['unitFunctions'].__setitem__(next(iter(x['newFunctions'])),'changed'),
            'hot-group-changed':lambda x:x['groupHashes'].__setitem__(18,'0'*64),
            'gate-error-hidden':lambda x:x.update(entry=x['entry'].replace('if(!jn_prepared_finish_gate(cpu))return 0;continue;','if(!jn_prepared_finish_gate(cpu))return 1;continue;')),
            'old-compiled-section-changed':lambda x:x.update(program=x['program'].replace('prepared_130c: {','prepared_130c: {\n cpu->ip=0;',1)),
            'static-bound-raised':lambda x:x['new'].update(maximumStaticInstructions=65537),
        }.items():
            bad=copy.deepcopy(m);mutate(bad);reject(label,lambda:model(bad))
        before=read(CAPTURE/'receipt.json')['result'];compare_tail(before,before)
        for label,mutate in {
            'record346-input-changed':lambda x:x['apiTrace'][345]['arguments'].__setitem__(0,'0x0'),
            'record347-result-changed':lambda x:x['apiTrace'][346].update(raxAfter='0x0'),
            'record348-unhandled':lambda x:x['apiTrace'][347].update(handled=0),
            'record349-error-changed':lambda x:x['apiTrace'][348].update(lastErrorAfter=1),
        }.items():
            bad=copy.deepcopy(before);mutate(bad);reject(label,lambda:compare_tail(before,bad))
        groups=m['groups'];owner={at:g for g,items in enumerate(groups)for at in items};order=sorted(owner)
        template=BASE/'remaining-initializers-qualified-v1/DispatchRouting.c';code=template.read_text()
        pattern=r'int prepared_group_\d+\(JNPreparedCPU \*cpu\)\{return group\(cpu,\d+\);\}\n'
        assert len(re.findall(pattern,code))==117;code=re.sub(pattern,'',code);at=code.index('static const uint64_t targets[]=')
        code=code[:at]+''.join(f'int prepared_group_{g}(JNPreparedCPU *cpu){{return group(cpu,{g});}}\n'for g in range(118))+code[at:]
        code,count=re.subn(r'static const uint64_t targets\[\]=\{[^}]+\};','static const uint64_t targets[]={'+','.join(str(at+0x140000000)+'ULL'for at in order)+'};',code);assert count==1
        code,count=re.subn(r'static const unsigned expected\[\]=\{[^}]+\};','static const unsigned expected[]={'+','.join(str(owner[at])for at in order)+'};',code);assert count==1
        assert code.count(r'\"groups\":117')==1;code=code.replace(r'\"groups\":117',r'\"groups\":118')
        fixture=out/'DispatchRouting.c';fixture.write_text(code)
        r.update(nativeInputSHA256={str(p.relative_to(ROOT)):sha(p)for p in(FOLDER/'prepared/PreparedEntry.c',ROOT/'jsnow/Windows/PreparedPE.h')},
            inheritedQualifierSHA256=sha(BASE/'remaining-initializers-qualified-v1/receipt.json'))
        busy={'clang','clang++','ld','make','xcodebuild','owned-startup'}
        assert not any(Path(row.strip()).name in busy for row in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
        with lane.open('a')as f:f.write('\nJSNOW STRING DUPLICATION sole qualification lane '+out.name+'\n')
        for opt in('O1','O3'):
            binary=out/('routing-'+opt);cmd=['xcrun','clang','-std=c11','-'+opt,'-g','-fsanitize=address,undefined','-fno-omit-frame-pointer','-Wall','-Wextra','-Werror',
                '-I',str(ROOT/'jsnow/Windows'),str(FOLDER/'prepared/PreparedEntry.c'),str(fixture),'-o',str(binary)]
            with(out/(opt+'-build.stdout')).open('w')as so,(out/(opt+'-build.stderr')).open('w')as se:subprocess.run(cmd,stdout=so,stderr=se,check=True,timeout=180)
            with(out/(opt+'.stdout')).open('w')as so,(out/(opt+'.stderr')).open('w')as se:subprocess.run([binary],stdout=so,stderr=se,check=True,timeout=60)
            result=read(out/(opt+'.stdout'));assert result==dict(routeCases=len(order)+15,groups=118,ownedStubsOnly=True)
            r['checks'].append(dict(optimization=opt,result=result,command=cmd))
        r['status']='CAPTURED_STRING_ROUTINE_AND_349_PREFIX_AND_ALL_ROUTES_QUALIFIED_NOT_GAME_EXECUTION'
    except BaseException as error:r['failure']=type(error).__name__+': '+str(error);raise
    finally:
        for name in names:
            dest=out/'sources'/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((ROOT/name).read_bytes())
        r['artifactSHA256']={str(f.relative_to(out)):sha(f)for f in out.rglob('*')if f.is_file()and f.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
        with lane.open('a')as f:f.write('JSNOW STRING DUPLICATION DONE '+r['status']+' lane released\n')
    print(json.dumps(dict(status=r['status'],checks=r['checks'],rejections=len(r['alteredEvidenceRejected']))))


if __name__=='__main__':main()

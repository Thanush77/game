#!/usr/bin/env python3
"""Qualify the captured list-registration routine with exact object/state cases."""
import argparse
import copy
import json
from pathlib import Path
import re
import subprocess
from check_jsnow_list_registration_model import ROOT, BASE, FOLDER, CAPTURE, read, sha, load_model, model
from prepare_jsnow_compact_state import BLOCK
from compare_jsnow_stable_indexed_progress import sections


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    out=a.output.resolve();out.relative_to(BASE);out.mkdir(exist_ok=False)
    names=('Scripts/check_jsnow_list_registration.py','Scripts/check_jsnow_list_registration_model.py',
           'Scripts/prepare_jsnow_list_registration.py','Tests/PreparedCapturedListRegistrationChecks.c')
    r=dict(status='INCOMPLETE',sourceSHA256={n:sha(ROOT/n)for n in names},checks=[],functionalChecks=[],alteredEvidenceRejected=[],
           originalGameExecuted=False,phoneUsed=False,gameFrameProduced=False)
    lane=ROOT/'Reports/local/wine-pipeline.log'
    try:
        m=load_model();r.update(proof=model(m),preparationReceiptSHA256=sha(FOLDER/'receipt.json'),captureReceiptSHA256=sha(CAPTURE/'receipt.json'))
        def reject(label,fn):
            try:fn()
            except (AssertionError,ValueError,KeyError,TypeError)as e:r['alteredEvidenceRejected'].append(dict(case=label,reason=type(e).__name__+': '+str(e)))
            else:raise AssertionError('Altered evidence accepted: '+label)
        for label,mutate in {
            'capture-byte-changed':lambda x:x['added'][0].update(hex='90'+x['added'][0]['hex'][2:]),
            'extra-root':lambda x:x['roots'].append(dict(rva=1)),
            'old-op-changed':lambda x:x['new']['operations'][str(0x130c)].update(displacement=63),
            'entry-guard-changed':lambda x:x['new']['operations'][str(0x1307a98)].update(guardExpectedBytes='90'*6),
            'window-byte-changed':lambda x:x['windows'][0].update(hex='90'+x['windows'][0]['hex'][2:]),
            'old-scalar-changed':lambda x:x['newFunctions'].__setitem__(next(iter(x['oldFunctions'])),'changed'),
            'compiled-scalar-changed':lambda x:x['unitFunctions'].__setitem__(next(iter(x['newFunctions'])),'changed'),
            'old-group-changed':lambda x:x['groupHashes'].__setitem__(29,'0'*64),
            'gate-denial-hidden':lambda x:x.update(entry=x['entry'].replace('if(!jn_prepared_finish_gate(cpu))return 0;continue;','if(!jn_prepared_finish_gate(cpu))return 1;continue;')),
            'original-image-changed':lambda x:x['new']['binaryAssets'].update({'PreparedImage.bin':'0'*64}),
            'unrelated-upgrade':lambda x:x['recipe']['replacedLiveCoverageStops'].append('1'),
            'permission-bypass-declared':lambda x:x['recipe'].update(liveByteGuardsRequired=False),
        }.items():
            bad=copy.deepcopy(m);mutate(bad);reject(label,lambda:model(bad))
        groups=m['groups'];owners={at:g for g,items in enumerate(groups)for at in items};order=sorted(owners)
        code=(BASE/'name-generator-qualified-v1/DispatchRouting.c').read_text()
        pattern=r'int prepared_group_\d+\(JNPreparedCPU \*cpu\)\{return group\(cpu,\d+\);\}\n'
        assert len(re.findall(pattern,code))==121
        code=re.sub(pattern,'',code);at=code.index('static const uint64_t targets[]=')
        code=code[:at]+''.join(f'int prepared_group_{g}(JNPreparedCPU *cpu){{return group(cpu,{g});}}\n'for g in range(122))+code[at:]
        code,count=re.subn(r'static const uint64_t targets\[\]=\{[^}]+\};','static const uint64_t targets[]={'+','.join(str(at+0x140000000)+'ULL'for at in order)+'};',code);assert count==1
        code,count=re.subn(r'static const unsigned expected\[\]=\{[^}]+\};','static const unsigned expected[]={'+','.join(str(owners[at])for at in order)+'};',code);assert count==1
        assert code.count(r'\"groups\":121')==1;code=code.replace(r'\"groups\":121',r'\"groups\":122')
        fixture=out/'DispatchRouting.c';fixture.write_text(code)
        raw=bytes.fromhex(m['added'][0]['hex'])
        header=out/'CapturedListInputs.h'
        header.write_text('#include <stdint.h>\n#define CODE_ADDRESS UINT64_C(0x141307a98)\nstatic uint8_t code_bytes[]={'+','.join(map(str,raw))+'};\n')
        preamble=m['unitTexts'][-1][:BLOCK.search(m['unitTexts'][-1]).start()]
        entry=out/'CapturedListEntry.c'
        entry.write_text(preamble+m['newFunctions']['block_prepared_1307a98']+'\nint captured_list_entry(JNPreparedCPU *cpu) {\n'+sections(m['program'])[0x1307a98]+'\n')
        r['guardedEntryScalarAndDispatchBodyCopiedLiterally']=True
        r['nativeInputSHA256']={str(p.relative_to(ROOT)):sha(p)for p in(FOLDER/'prepared/PreparedEntry.c',FOLDER/'prepared/PreparedGroup-121.c',ROOT/'jsnow/Windows/PreparedPE.h',ROOT/'Tests/PreparedCapturedListRegistrationChecks.c')}
        busy={'clang','clang++','ld','make','xcodebuild','owned-startup'}
        assert not any(Path(row.strip()).name in busy for row in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
        with lane.open('a')as f:f.write('\nJSNOW LIST REGISTRATION sole qualification lane '+out.name+'\n')
        def run(command,label,timeout):
            with(out/(label+'.stdout')).open('w')as so,(out/(label+'.stderr')).open('w')as se:
                subprocess.run(list(map(str,command)),stdout=so,stderr=se,check=True,timeout=timeout)
        for opt in ('O1','O3'):
            flags=['xcrun','clang','-std=c11','-'+opt,'-g','-fsanitize=address,undefined','-fno-omit-frame-pointer','-Wall','-Wextra','-Werror',
                   '-I',str(ROOT/'jsnow/Windows')]
            binary=out/('routing-'+opt)
            command=[*flags,str(FOLDER/'prepared/PreparedEntry.c'),str(fixture),'-o',str(binary)]
            run(command,opt+'-route-build',180);run([binary],opt+'-route',60)
            result=read(out/(opt+'-route.stdout'));assert result==dict(routeCases=len(order)+15,groups=122,ownedStubsOnly=True)
            r['checks'].append(dict(optimization=opt,result=result,command=command))
            binary=out/('functional-'+opt)
            command=[*flags,'-I',str(out),str(FOLDER/'prepared/PreparedGroup-121.c'),str(entry),str(ROOT/'Tests/PreparedCapturedListRegistrationChecks.c'),'-o',str(binary)]
            run(command,opt+'-functional-build',180);run([binary],opt+'-functional',60)
            result=read(out/(opt+'-functional.stdout'))
            assert result==dict(positiveCases=36,rejectedCases=9,fullGeneratedCapturedRoutineExecuted=True,ownedMemoryBackend=True,gameplay=False)
            r['functionalChecks'].append(dict(optimization=opt,result=result,command=command))
        sdk=subprocess.check_output(['xcrun','--sdk','iphoneos','--show-sdk-path'],text=True).strip()
        command=['xcrun','clang','-std=c11','-O2','-Wall','-Wextra','-Werror','-target','arm64-apple-ios18.0','-isysroot',sdk,
                 '-I',str(ROOT/'jsnow/Windows'),'-c',str(FOLDER/'prepared/PreparedGroup-121.c'),'-o',str(out/'list-registration-arm64.o')]
        run(command,'arm64',180)
        r.update(status='CAPTURED_LIST_REGISTRATION_OWNED_BEHAVIOR_AND_ROUTES_QUALIFIED_NOT_GAMEPLAY',arm64CompilationOnlyCommand=command)
    except BaseException as error:r['failure']=type(error).__name__+': '+str(error);raise
    finally:
        for name in names:
            dest=out/'sources'/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((ROOT/name).read_bytes())
        r['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
        with lane.open('a')as f:f.write('JSNOW LIST REGISTRATION DONE '+r['status']+' lane released\n')
    print(json.dumps(dict(status=r['status'],routeChecks=r['checks'],functionalChecks=r['functionalChecks'],rejections=len(r['alteredEvidenceRejected']))))


if __name__=='__main__':main()

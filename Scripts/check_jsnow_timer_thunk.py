#!/usr/bin/env python3
"""Qualify the exact seven-byte admission and additional pointer comparisons."""
import argparse
import copy
import json
from pathlib import Path
import subprocess
from compare_jsnow_timer_progress import ROOT,BASE,FOLDER,CAPTURE,read,sha,load_model,model,tail


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    out=a.output.resolve();out.relative_to(BASE);out.mkdir(exist_ok=False)
    names=('Scripts/check_jsnow_timer_thunk.py','Scripts/compare_jsnow_timer_progress.py','Scripts/prepare_jsnow_timer_thunk.py')
    r=dict(status='INCOMPLETE',sourceSHA256={n:sha(ROOT/n)for n in names},alteredEvidenceRejected=[],
           gameFrameProduced=False,phoneUsed=False,existingEntryRoutingReusedByExactBytes=True)
    try:
        m=load_model();r['proof']=model(m);r['preparationReceiptSHA256']=sha(FOLDER/'receipt.json')
        def reject(label,fn):
            try:fn()
            except(AssertionError,ValueError,KeyError,TypeError)as error:r['alteredEvidenceRejected'].append(dict(case=label,reason=type(error).__name__+': '+str(error)))
            else:raise AssertionError('Altered timer evidence accepted: '+label)
        for label,mutate in {
            'thunk-guard':lambda x:x['new']['operations'][str(0x12e3ad8)].update(guardExpectedBytes='90'*7),
            'different-import':lambda x:x['new']['operations'][str(0x12e3ad8)].update(importSlot=0x18d4a5c),
            'prior-group':lambda x:x['units'].__setitem__(0,'changed'),
            'global-entry':lambda x:x.update(entry=x['entry']+'changed'),
        }.items():
            bad=copy.deepcopy(m);mutate(bad);reject(label,lambda:model(bad))
        n=read(CAPTURE/'receipt.json')['result'];tail(n,n,m['new'])
        for label,index,field in [('extra-encode',359,'raxAfter'),('extra-decode',356,'arguments'),('ordinary-heap-result',358,'raxAfter')]:
            bad=copy.deepcopy(n)
            if field=='arguments':bad['apiTrace'][index][field][0]='0x1'
            else:bad['apiTrace'][index][field]='0x1'
            reject(label,lambda:tail(n,bad,m['new']))
        busy={'clang','clang++','ld','make','xcodebuild','owned-startup'}
        assert not any(Path(row.strip()).name in busy for row in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
        sdk=subprocess.check_output(['xcrun','--sdk','iphoneos','--show-sdk-path'],text=True).strip()
        command=['xcrun','clang','-std=c11','-O2','-Wall','-Wextra','-Werror','-target','arm64-apple-ios18.0','-isysroot',sdk,
                 '-I',str(ROOT/'jsnow/Windows'),'-c',str(FOLDER/'prepared/PreparedGroup-54.c'),'-o',str(out/'thunk-arm64.o')]
        with(out/'arm64.stdout').open('w')as so,(out/'arm64.stderr').open('w')as se:
            subprocess.run(command,stdout=so,stderr=se,check=True,timeout=180)
        r.update(status='CAPTURED_TIMER_THUNK_AND_529_PREFIX_COMPARISON_QUALIFIED_NOT_GAMEPLAY',arm64CompilationOnlyCommand=command)
    except BaseException as error:r['failure']=type(error).__name__+': '+str(error);raise
    finally:
        for name in names:
            dest=out/'sources'/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((ROOT/name).read_bytes())
        r['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
    print(json.dumps(dict(status=r['status'],rejections=len(r['alteredEvidenceRejected']))))


if __name__=='__main__':main()

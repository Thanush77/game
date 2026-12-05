#!/usr/bin/env python3
"""Narrow the generated lower-bound search above all appended cold targets.

All instructions, targets, groups, guards and gates remain identical. For an
IP greater than the largest cold target, no table entry at or below that target
can match; the usual sorted lower-bound search may start after that prefix.
"""
import argparse
import bisect
import json
from pathlib import Path
import subprocess
import check_jsnow_constructor_batch_model as core

ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha
PARENT=BASE/'gta-remaining-initializers-code-v1'


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    before=read(PARENT/'receipt.json');core.verify_files(PARENT,before)
    manifest=read(PARENT/'prepared/manifest.json');assert sha(PARENT/'prepared/manifest.json')==before['manifestSHA256']
    q=BASE/'remaining-initializers-qualified-v1';qualified=read(q/'receipt.json');core.verify_files(q,qualified)
    assert qualified['preparationReceiptSHA256']==sha(PARENT/'receipt.json') and len(qualified['alteredEvidenceRejected'])==21
    assert len(qualified['checks'])==2 and all(c['result']==dict(routeCases=58443,groups=117,ownedStubsOnly=True)for c in qualified['checks'])
    for name,digest in qualified['nativeInputSHA256'].items():assert sha(ROOT/name)==digest
    addresses=sorted(int(at)+0x140000000 for at in manifest['operations'])
    maximum=manifest['nativeDispatchLayout']['outsideAppendedRangeFastPath']['maximum'];first=bisect.bisect_right(addresses,maximum)
    assert 0<first<len(addresses) and all(at<=maximum for at in addresses[:first]) and all(at>maximum for at in addresses[first:])
    old='        size_t low=0,high=jn_prepared_code_target_count;'
    new=old+f'\n        if(cpu->ip>UINT64_C({maximum}))low={first};'
    out=a.output.resolve();out.relative_to(BASE);out.mkdir(exist_ok=False)
    r=dict(status='INCOMPLETE',parentPreparationReceiptSHA256=sha(PARENT/'receipt.json'),
        parentQualificationSHA256=sha(q/'receipt.json'),change=dict(old=old,new=new,whenIPGreaterThan=maximum,firstPossibleTargetIndex=first),
        activeCompilerChanged=False,runtimeChanged=False,instructionsChanged=False,originalGamePatched=False,
        executionBoundsChanged=False,originalGameExecuted=False,phoneUsed=False,gameFrameProduced=False,
        sourceSHA256={'Scripts/prepare_jsnow_hot_search_range.py':sha(__file__)})
    try:
        for source in PARENT.rglob('*'):
            if not source.is_file():continue
            relative=source.relative_to(PARENT)
            if relative==Path('receipt.json')or relative.parts[0]=='sources':continue
            dest=out/relative;dest.parent.mkdir(parents=True,exist_ok=True);subprocess.run(['cp','-c',source,dest],check=True)
        for name in('PreparedEntry.c','PreparedProgram.c'):
            path=out/'prepared'/name;text=path.read_text();assert text.count(old)==1
            path.write_text(text.replace(old,new))
        changed=read(out/'prepared/manifest.json')
        changed['nativeDispatchLayout']['hotSearchLowerBound']=dict(whenIPGreaterThan=maximum,firstPossibleTargetIndex=first)
        changed['generatedSourceSHA256']=sha(out/'prepared/PreparedProgram.c')
        changed['translationUnits']['PreparedEntry.c']=sha(out/'prepared/PreparedEntry.c')
        (out/'prepared/manifest.json').write_text(json.dumps(changed,indent=2)+'\n')
        r.update(status='SAME_CAPTURED_INITIALIZERS_WITH_PROVEN_HOT_SEARCH_RANGE_PREPARED_NOT_EXECUTED',
            manifestSHA256=sha(out/'prepared/manifest.json'),all117GroupSourcesUnchanged=True,
            firstHotTarget=hex(addresses[first]),excludedTargets=first,remainingHotSearchTargets=len(addresses)-first,
            beforeTargetCount=len(addresses),allOtherManifestFieldsUnchanged=True)
    except BaseException as error:r['failure']=type(error).__name__+': '+str(error);raise
    finally:
        (out/'preparer-source.py').write_bytes(Path(__file__).read_bytes())
        r['artifactSHA256']={str(f.relative_to(out)):sha(f)for f in out.rglob('*')if f.is_file()and f.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
    print(json.dumps({k:r[k]for k in('status','excludedTargets','remainingHotSearchTargets','firstHotTarget')}))


if __name__=='__main__':main()

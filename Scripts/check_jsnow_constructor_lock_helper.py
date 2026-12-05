#!/usr/bin/env python3
"""Qualify captured helper preparation and prefix comparison without a new run."""
import argparse
import copy
import json
from pathlib import Path
from compare_jsnow_constructor_lock_helper_progress import ROOT,BASE,read,sha,load_inputs,preparation_model,compare


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    out=a.output.resolve();out.relative_to(BASE);out.mkdir(parents=True,exist_ok=False)
    names=('Scripts/check_jsnow_constructor_lock_helper.py','Scripts/compare_jsnow_constructor_lock_helper_progress.py',
        'Scripts/prepare_jsnow_constructor_lock_helper.py')
    r=dict(status='INCOMPLETE',sourceSHA256={n:sha(ROOT/n)for n in names},alteredEvidenceRejected=[],
        originalGameExecuted=False,compilerInvoked=False,phoneUsed=False,gameFrameProduced=False,
        positivePrefixFixtureUsesSavedOldResult=True)
    try:
        inputs=load_inputs();e=inputs['evidence'];r.update(preparationReceiptSHA256=e['recipeSHA256'],
            captureReceiptSHA256=e['beforeSHA256'],preparation=e['proof'])
        good=copy.deepcopy(e['before']);good.update(previousStartupReceiptSHA256=e['beforeSHA256'],
            preparedReceiptSHA256=e['recipeSHA256'],manifestSHA256=e['manifestSHA256'],
            constructorBatchPreparationQualificationSHA256=inputs['checksSHA256'],onlyNewEntryRootsAdded=[])
        r['positiveComparison']=compare(inputs,good,e['manifest'],inputs['expectedHarness'])
        def reject(label,call):
            try:call()
            except(AssertionError,ValueError,KeyError,TypeError)as error:r['alteredEvidenceRejected'].append(dict(case=label,reason=type(error).__name__+': '+str(error)))
            else:raise AssertionError('Corrupt evidence accepted:'+label)
        for label,mutate in {
            'capturedHelperByteChanged':lambda m:m['added'][0].update(hex='90'+m['added'][0]['hex'][2:]),
            'priorRuntimeSourceChanged':lambda m:m['new']['sourceSHA256'].update({'jsnow/Windows/PreparedPE.c':'0'*64}),
            'originalAssetChanged':lambda m:m['new']['binaryAssets'].update({'PreparedImage.bin':'0'*64}),
            'helperGuardChanged':lambda m:m['new']['operations'][str(0x18a0070)].update(guardExpectedBytes='90'*3),
            'newRootInjected':lambda m:m['new']['executionEntryRoots'].append(dict(rva=0,provenanceSHA256='0'*64)),
            'scalarBodyDropped':lambda m:m['newFunctions'].pop(next(iter(m['oldFunctions']))),
            'windowByteInvented':lambda m:m['windows'][0].update(hex='ff'+m['windows'][0]['hex'][2:]),
        }.items():
            bad=copy.deepcopy(e['model']);mutate(bad);reject(label,lambda:preparation_model(inputs['parent'],bad))
        for label,mutate in {
            'wrongPreparation':lambda r:r.update(preparedReceiptSHA256='0'*64),
            'wrongParent':lambda r:r.update(previousStartupReceiptSHA256='0'*64),
            'wrongLateDecode':lambda r:r['result']['apiTrace'][284]['arguments'].__setitem__(0,'0x0'),
            'wrongLateEncode':lambda r:r['result']['apiTrace'][287].update(raxAfter='0x0'),
            'wrongLateSize':lambda r:r['result']['apiTrace'][286].update(raxAfter='0x101'),
            'wrongLateCallsite':lambda r:r['result']['apiTrace'][310].update(ip='0x0'),
            'disabledGuard':lambda r:r.update(liveByteGuardsRequired=False),
        }.items():
            bad=copy.deepcopy(good);mutate(bad);reject(label,lambda:compare(inputs,bad,e['manifest'],inputs['expectedHarness']))
        r['status']='REACHED_LIVE_HELPER_AND_311_RECORD_PREFIX_QUALIFIED_NOT_NEW_GAME_EXECUTION'
    except BaseException as error:r['failure']=type(error).__name__+': '+str(error);raise
    finally:
        for n in names:
            target=out/'sources'/n;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes((ROOT/n).read_bytes())
        r['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
    print(json.dumps(dict(status=r['status'],rejected=len(r['alteredEvidenceRejected']),preparation=r['preparation'])))


if __name__=='__main__':main()

#!/usr/bin/env python3
"""Qualify guarded roots and336 prior records; fixtures are not new GTA runs."""
import argparse
import copy
import json
from pathlib import Path
from compare_jsnow_indexed_vtable_progress import ROOT,BASE,read,sha,load_inputs,preparation_model,compare


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    out=a.output.resolve();out.relative_to(BASE);out.mkdir(parents=True,exist_ok=False)
    names=('Scripts/check_jsnow_indexed_vtable.py','Scripts/compare_jsnow_indexed_vtable_progress.py','Scripts/prepare_jsnow_indexed_vtable.py')
    r=dict(status='INCOMPLETE',sourceSHA256={n:sha(ROOT/n)for n in names},alteredEvidenceRejected=[],
        originalGameExecuted=False,compilerInvoked=False,phoneUsed=False,gameFrameProduced=False,
        positivePrefixFixtureUsesSavedOldResult=True,positiveCounterIncrementSynthetic=True,
        priorFailedQualificationSHA256=sha(BASE/'indexed-vtable-qualified-v1/receipt.json'))
    try:
        inputs=load_inputs();e=inputs['evidence'];r.update(preparationReceiptSHA256=e['recipeSHA256'],captureReceiptSHA256=e['beforeSHA256'],preparation=e['proof'])
        good=copy.deepcopy(e['before']);good.update(previousStartupReceiptSHA256=e['beforeSHA256'],preparedReceiptSHA256=e['recipeSHA256'],
            manifestSHA256=e['manifestSHA256'],indexedVtableQualificationSHA256=inputs['checksSHA256'],
            runtimeCSourcesUnchanged=True,preparedDispatchUnchanged=False,onlyNewEntryRootsAdded=e['recipe']['onlyNewEntryRootsAdded'])
        good['result']['nativeInstructions']+=1;good['result']['sliceSamples'][-1]['instructions']+=1
        r['positiveComparison']=compare(inputs,good,e['manifest'],inputs['expectedHarness'])
        def reject(label,call):
            try:call()
            except(AssertionError,ValueError,KeyError,TypeError)as error:r['alteredEvidenceRejected'].append(dict(case=label,reason=type(error).__name__+': '+str(error)))
            else:raise AssertionError('Corrupt evidence accepted:'+label)
        for label,mutate in {
            'actualTargetChanged':lambda m:m['capture']['result'].update(stopTarget='0x1412df685'),
            'liveSlotChanged':lambda m:m['capture']['result']['terminalImageObservation']['windows'][2]['window'].update(hex='00'*512),
            'staticSlotChanged':lambda m:m.update(imageSlotBytes=b'\x00'*8),
            'staticSlotClaimedLive':lambda m:m['recipe']['targetAdmissionEvidence'].update(staticDependentSlotCapturedLive=True),
            'staticCallClaimedObserved':lambda m:m['recipe']['targetAdmissionEvidence'].update(dependentCallObserved=True),
            'ownerPointerClaimedCaptured':lambda m:m['recipe']['targetAdmissionEvidence'].update(currentOwnerPlus8IndependentlyCaptured=True),
            'rootProvenanceChanged':lambda m:m['roots'][-1].update(provenanceSHA256='0'*64),
            'windowByteChanged':lambda m:m['windows'][0].update(hex='90'),
            'originalAssetChanged':lambda m:m['new']['binaryAssets'].update({'PreparedImage.bin':'0'*64}),
            'priorOperationChanged':lambda m:m['new']['operations'][str(0x130c)].update(displacement=65),
            'entryGuardChanged':lambda m:m['new']['operations'][str(0x12df684)].update(guardExpectedBytes='90'*3),
            'priorScalarBodyChanged':lambda m:m['newFunctions'].__setitem__(next(iter(m['oldFunctions'])),'changed'),
            'compiledUnitChanged':lambda m:m['unitFunctions'].__setitem__(next(iter(m['newFunctions'])),'changed'),
        }.items():
            bad=copy.deepcopy(e['model']);mutate(bad);reject(label,lambda:preparation_model(bad))
        for label,mutate in {
            'wrongPreparation':lambda r:r.update(preparedReceiptSHA256='0'*64),
            'wrongParent':lambda r:r.update(previousStartupReceiptSHA256='0'*64),
            'runtimeCandidateChanged':lambda r:r['compiledRuntimeSourceSHA256'].update({'jsnow/Windows/PreparedWin32.c':'0'*64}),
            'wrongLockOutput':lambda r:r['result']['apiTrace'][314]['outputAfter'].update(hex='00'*40),
            'wrongLateDecode':lambda r:r['result']['apiTrace'][316]['arguments'].__setitem__(0,'0x0'),
            'wrongLateEncode':lambda r:r['result']['apiTrace'][319].update(raxAfter='0x0'),
            'wrongFinalCallsite':lambda r:r['result']['apiTrace'][335].update(ip='0x0'),
            'wrongFinalStackSlot':lambda r:r['result']['apiTrace'][335]['stackArgumentSlots'][0].update(value='0x1'),
            'disabledGuards':lambda r:r.update(liveByteGuardsRequired=False),
            'largerNativeCeiling':lambda r:r.update(instructionCeiling=r['instructionCeiling']+1),
            'instructionSkip':lambda r:r.update(originalGuestInstructionsSkipped=1),
        }.items():
            bad=copy.deepcopy(good);mutate(bad);reject(label,lambda:compare(inputs,bad,e['manifest'],inputs['expectedHarness']))
        r['status']='GUARDED_INDEXED_VTABLE_AND_336_RECORD_PREFIX_QUALIFIED_NOT_NEW_GAME_EXECUTION'
    except BaseException as error:r['failure']=type(error).__name__+': '+str(error);raise
    finally:
        for n in names:
            dest=out/'sources'/n;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((ROOT/n).read_bytes())
        r['artifactSHA256']={str(f.relative_to(out)):sha(f)for f in out.rglob('*')if f.is_file()and f.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
    print(json.dumps(dict(status=r['status'],rejected=len(r['alteredEvidenceRejected']),preparation=r['preparation'])))


if __name__=='__main__':main()

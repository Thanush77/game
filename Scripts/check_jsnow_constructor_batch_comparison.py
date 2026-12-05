#!/usr/bin/env python3
"""Qualify prefix comparison with a labelled old-result fixture and corruptions.

The positive fixture is saved prior execution plus candidate metadata. It is
not new execution, a Windows oracle, startup completion or gameplay evidence.
"""
import argparse
import copy
import json
from pathlib import Path
from compare_jsnow_constructor_batch_progress import ROOT, BASE, load_inputs, compare, read, sha


def fixture(inputs):
    e=inputs['evidence']; result=copy.deepcopy(e['before'])
    result.update(previousStartupReceiptSHA256=e['beforeSHA256'], preparedReceiptSHA256=e['recipeSHA256'],
        manifestSHA256=e['manifestSHA256'], constructorBatchPreparationQualificationSHA256=inputs['checksSHA256'],
        harnessUnchanged=True,harnessUnchangedFromPrevious=True,compilerUnchanged=False,activeCompilerUnchanged=True,
        decoderAndInstructionEmittersUnchanged=True,candidateCompilerValidationProfileChanged=True,
        priorSupportedInstructionSemanticsPreserved=True,preparedDispatchUnchanged=False,
        capturedCodeWindowsUnchanged=False,priorSupportedOperationsIdentical=False,
        onlyNewEntryRootsAdded=e['recipe']['onlyNewEntryRootsAdded'])
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);args=p.parse_args()
    out=args.output.resolve();out.relative_to(BASE);out.mkdir(parents=True,exist_ok=False)
    names=('Scripts/check_jsnow_constructor_batch_comparison.py','Scripts/compare_jsnow_constructor_batch_progress.py')
    report=dict(status='INCOMPLETE',sourceSHA256={n:sha(ROOT/n)for n in names},alteredEvidenceRejected=[],
        positiveFixtureUsesSavedPriorResult=True,nativeExecutionPerformed=False,phoneUsed=False,gameFrameProduced=False)
    try:
        inputs=load_inputs(); e=inputs['evidence']; good=fixture(inputs)
        report.update(preparationReceiptSHA256=e['recipeSHA256'],previousCaptureSHA256=e['beforeSHA256'],
            preparationQualificationSHA256=inputs['checksSHA256'], positive=compare(inputs,good,e['manifest'],inputs['expectedHarness']))
        controls={
            'instructionCeilingChanged':lambda r:r.update(instructionCeiling=18000000001),
            'phoneProfileChanged':lambda r:r['guestVMProfile'].update(phoneProfileChanged=True),
            'wrongPreparedManifestBinding':lambda r:r.update(manifestSHA256='0'*64),
            'previousCaptureChanged':lambda r:r.update(previousStartupReceiptSHA256='0'*64),
            'wrongHarness':lambda r:r.update(harnessSHA256='0'*64),
            'staleGuardDisabled':lambda r:r.update(liveByteGuardsRequired=False),
            'unsupportedSkipped':lambda r:r.update(originalGuestInstructionsSkipped=1),
            'checkpointInjected':lambda r:r.update(guestCheckpointRestored=True),
            'candidateCompilerMisreported':lambda r:r.update(compilerUnchanged=True),
            'priorReadChangedCPU':lambda r:r['result'].update(constructorIntakeCPUResultAndSnapshotUnchanged=False),
            'dependencyReadChangedCPU':lambda r:r['result'].update(constructorDependencyIntakeCPUResultAndSnapshotUnchanged=False),
            'lateCallbackWrongArgument':lambda r:r['result']['apiTrace'][277]['arguments'].__setitem__(0,'0x0'),
            'lateCallbackWrongSize':lambda r:r['result']['apiTrace'][279].update(raxAfter='0x101'),
            'lateCallbackWrongEncode':lambda r:r['result']['apiTrace'][280].update(raxAfter='0x0'),
            'lateCallbackWrongCallsite':lambda r:r['result']['apiTrace'][282].update(ip='0x0'),
            'earlyCallWrongArguments':lambda r:r['result']['apiTrace'][2]['arguments'].__setitem__(0,'0xdeadbeef'),
            'earlierCallbackWrongResult':lambda r:r['result']['apiTrace'][273].update(raxAfter='0xdeadbeef'),
            'truncatedTraceAccepted':lambda r:r['result'].update(apiTraceTruncated=True),
        }
        for label,mutate in controls.items():
            bad=copy.deepcopy(good);mutate(bad)
            assert bad!=good, 'ineffective negative control:'+label
            try:compare(inputs,bad,e['manifest'],inputs['expectedHarness'])
            except (AssertionError,ValueError,KeyError,TypeError) as error:
                report['alteredEvidenceRejected'].append(dict(case=label,reason=type(error).__name__+': '+str(error)))
            else:raise AssertionError('Corrupt prefix accepted:'+label)
        report['status']='GUARDED_CONSTRUCTOR_BATCH_AND_283_RECORD_PREFIX_COMPARISON_QUALIFIED_NOT_NEW_EXECUTION'
    except BaseException as error:
        report['failure']=type(error).__name__+': '+str(error);raise
    finally:
        for name in names:
            dest=out/'sources'/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((ROOT/name).read_bytes())
        report['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(status=report['status'],rejected=len(report['alteredEvidenceRejected']))))


if __name__=='__main__':main()

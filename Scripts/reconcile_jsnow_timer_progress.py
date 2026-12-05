#!/usr/bin/env python3
"""Reconcile timer replay metadata without changing its failed raw receipt.

The immediate parent has a stable-layout change relative to its ancestor.
This replay preserves that layout literally, so its flags correctly say no
new layout change. The ancestor comparator needs the parent's historical
flags in a private view after the unchanged dispatcher has been proved.
No guest result, API value, command, or comparison rule is replaced.
"""
import argparse
import copy
import json
from pathlib import Path
import check_jsnow_constructor_batch_model as core
import compare_jsnow_timer_progress as current

ROOT, BASE, read, sha = core.ROOT, core.BASE, core.read, core.sha
CAPTURE = BASE/'gta-timer-startup-v1'


def compare(inputs, receipt):
    parent=inputs['evidence']['before']
    assert receipt['result']==inputs['raw']
    assert receipt['dispatchLayoutChanged'] is False
    assert receipt['candidateCompilerLayoutChanged'] is False
    assert inputs['model']['entry']==inputs['model']['oldEntry']
    assert inputs['model']['new']['nativeDispatchGroups']==inputs['model']['old']['nativeDispatchGroups']==120
    view=copy.deepcopy(receipt)
    for field in ('dispatchLayoutChanged','candidateCompilerLayoutChanged'):
        view[field]=parent[field]
    assert view['result']==receipt['result'] and view['commands']==receipt['commands']
    return current.compare(inputs,view,inputs['evidence']['manifest'],inputs['expectedHarness'])


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();out=args.output.resolve();out.relative_to(BASE);out.mkdir(exist_ok=False)
    receipt=read(CAPTURE/'receipt.json');core.verify_files(CAPTURE,receipt)
    assert receipt['status']=='INCOMPLETE' and receipt['failure']=='AssertionError: '
    assert receipt['result']==read(CAPTURE/'reentry.stdout')
    inputs=dict(current.load_inputs(),raw=receipt['result'])
    r=dict(status='INCOMPLETE',captureReceiptSHA256=sha(CAPTURE/'receipt.json'),
        originalFailurePreserved=True,originalReceiptModified=False,
        sourceSHA256={'Scripts/reconcile_jsnow_timer_progress.py':sha(__file__)},
        alteredEvidenceRejected=[],gameFrameProduced=False,phoneUsed=False)
    try:
        r['comparison']=compare(inputs,receipt)
        cases={
            'incorrect-current-layout-claim':lambda x:x.update(dispatchLayoutChanged=True),
            'incorrect-current-compiler-layout-claim':lambda x:x.update(candidateCompilerLayoutChanged=True),
            'timer-runtime-hash':lambda x:x['compiledRuntimeSourceSHA256'].update({'jsnow/Windows/PreparedWin32.c':'0'*64}),
            'timer-qualification-hash':lambda x:x.update(multimediaClockQualificationSHA256='0'*64),
            'prior-encode-result':lambda x:x['result']['apiTrace'][351].update(raxAfter='0x1'),
            'prior-last-error':lambda x:x['result']['apiTrace'][528].update(lastErrorAfter=1),
            'prior-pointer-argument':lambda x:x['result']['apiTrace'][528]['arguments'].__setitem__(0,'0x1'),
            'native-safety-ceiling':lambda x:x.update(instructionCeiling=x['instructionCeiling']+1),
        }
        for label,mutate in cases.items():
            bad=copy.deepcopy(receipt);mutate(bad)
            test_inputs=dict(inputs,raw=bad['result'])
            try:compare(test_inputs,bad)
            except (AssertionError,ValueError,KeyError,TypeError)as error:
                r['alteredEvidenceRejected'].append(dict(case=label,reason=type(error).__name__+': '+str(error)))
            else:raise AssertionError('Corrupted evidence accepted: '+label)
        result=receipt['result'];before=inputs['evidence']['before']['result']
        assert not result['apiTraceTruncated'] and not result['observationWallLimitReached'] and not result['interpreterInstructions']
        final=result['sliceSamples'][-1]
        r.update(status='ORIGINAL_GTA_TIMER_CONTINUATION_SEMANTICALLY_RECONCILED_NOT_GAMEPLAY',
            reentryElapsedSeconds=receipt['reentryElapsedSeconds'],nativeInstructions=result['nativeInstructions'],
            nativeBudgetDelta=result['nativeInstructions']-before['nativeInstructions'],
            apiDispatches=result['apiCalls'],apiDispatchDelta=result['apiCalls']-before['apiCalls'],
            traceRecords=len(result['apiTrace']),handledRecords=sum(c['handled']==1 for c in result['apiTrace']),
            finalStatus=result['status'],finalAddress=result['resumeAddress'],stopTarget=result['stopTarget'],
            finalRegisters=final['registers'],finalStack=final['stackMemory'],startupComplete=False,
            graphicsInitialized=False,gameplayQualified=False,fps120Qualified=False,
            phone10PercentQualified=False,fiveHourHeatQualified=False)
    except BaseException as error:r['failure']=type(error).__name__+': '+str(error);raise
    finally:
        (out/'reconciler-source.py').write_bytes(Path(__file__).read_bytes())
        r['artifactSHA256']={p.name:sha(p)for p in out.iterdir()if p.is_file()and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
    print(json.dumps({k:r[k]for k in ('status','nativeBudgetDelta','apiDispatchDelta','handledRecords','finalAddress')}))


if __name__=='__main__':main()

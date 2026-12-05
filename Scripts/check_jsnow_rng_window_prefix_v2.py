#!/usr/bin/env python3
"""Qualify policy-only comparison views; the fixture is not a new game run."""
import argparse
import copy
import json
from pathlib import Path
import compare_jsnow_rng_window_progress_v2 as current

ROOT,BASE,read,sha=current.ROOT,current.BASE,current.read,current.sha


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();out=args.output.resolve();out.relative_to(BASE);out.mkdir(exist_ok=False)
    inputs=current.load_inputs();before=inputs['evidence']['before'];q=inputs['windowProof']
    subject=copy.deepcopy(before)
    subject.update(previousStartupReceiptSHA256=inputs['evidence']['beforeSHA256'],
        rngWindowQualificationSHA256=inputs['windowProofSHA256'],checkpointClockQualificationSHA256=inputs['checkpointClockProofSHA256'],targetFollowupInstructions=2000000,
        previousDiagnosticObserverCapacity=32768,harnessSHA256=q['candidateHarnessSHA256'],harnessUnchanged=False,
        candidateStageHeaderSHA256=q['candidateStageHeaderSHA256'],preparedDispatchUnchanged=True,
        priorSupportedOperationsIdentical=True,compilerUnchanged=True,onlyObservedCodeCoverageChanged=False,onlyMissingPlaceholderReplaced=[])
    subject['result']['followupInstructionLimit']=2000000
    # An explicitly synthetic non-budget-stop fixture exercises the adapter.
    # It retains all real prefix API/snapshot data. It is not saved as a GTA run
    # or evidence that the original game reached a different stop.
    subject['result']['status']=10
    next(c for c in subject['commands']if Path(c[0]).name=='caffeinate')[-2]='2000000'
    r=dict(status='INCOMPLETE',preparationReceiptSHA256=inputs['evidence']['recipeSHA256'],captureReceiptSHA256=inputs['evidence']['beforeSHA256'],
        windowQualificationSHA256=inputs['windowProofSHA256'],metadataOnlyOwnedFutureFixture=True,
        actualNewGameExecution=False,gameFrameProduced=False,alteredEvidenceRejected=[],
        sourceSHA256={n:sha(ROOT/n)for n in('Scripts/check_jsnow_rng_window_prefix_v2.py',
            'Scripts/compare_jsnow_rng_window_progress_v2.py','Scripts/compare_jsnow_rng_window_pool.py','Scripts/jsnow_rng_checkpoint_clock.py')})
    try:
        r['comparison']=current.compare(inputs,subject,inputs['evidence']['manifest'],inputs['expectedHarness'])
        for label,mutate in {
            'wrong-window-proof':lambda x:x.update(rngWindowQualificationSHA256='0'*64),
            'wrong-harness':lambda x:x.update(harnessSHA256='0'*64),
            'wrong-native-ceiling':lambda x:x.update(instructionCeiling=19000000000),
            'wrong-command-window':lambda x:next(c for c in x['commands']if Path(c[0]).name=='caffeinate').__setitem__(-2,'1000000'),
            'old-boundary-claimed-as-new-budget':lambda x:x['result'].update(status=5),
            'checkpoint-register-changed':lambda x:x['result']['sliceSamples'][-1]['registers'].__setitem__(0,'0x1'),
            'prior-fls-return-changed':lambda x:x['result']['apiTrace'][990].update(raxAfter='0x0'),
            'checkpoint-missing':lambda x:x['result']['sliceSamples'].pop(),
        }.items():
            bad=copy.deepcopy(subject);mutate(bad)
            try:current.compare(inputs,bad,inputs['evidence']['manifest'],inputs['expectedHarness'])
            except(AssertionError,ValueError,KeyError,TypeError)as error:r['alteredEvidenceRejected'].append(dict(case=label,reason=type(error).__name__+': '+str(error)))
            else:raise AssertionError('Changed policy/state accepted: '+label)
        r['status']='RNG_WINDOW_POLICY_AND_18098_RECORD_COMPARISON_WITH_CHECKPOINT_QUALIFIED_NOT_GAMEPLAY'
    except BaseException as error:r['failure']=type(error).__name__+': '+str(error);raise
    finally:
        for name in r['sourceSHA256']:
            dest=out/'sources'/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((ROOT/name).read_bytes())
        r['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
    print(json.dumps(dict(status=r['status'],rejectedCases=len(r['alteredEvidenceRejected']))))


if __name__=='__main__':main()

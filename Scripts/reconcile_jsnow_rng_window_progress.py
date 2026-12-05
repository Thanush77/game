#!/usr/bin/env python3
"""Preserve a failed raw comparison; verify the actual run's clock interval."""
import argparse
import copy
import json
from pathlib import Path
import compare_jsnow_rng_window_progress_v3 as current

ROOT,BASE,read,sha=current.ROOT,current.BASE,current.read,current.sha
CAPTURE=BASE/'gta-rng-window-startup-v2'


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();out=args.output.resolve();out.relative_to(BASE);out.mkdir(exist_ok=False)
    raw=read(CAPTURE/'receipt.json');current.core.verify_files(CAPTURE,raw)
    assert raw['status']=='INCOMPLETE' and raw['failure']=='AssertionError: '
    assert raw['result']==read(CAPTURE/'reentry.stdout')
    # The source correction is exactly the own-run interval, with no changed
    # guest/API values or relaxed clock, prefix, instruction or safety checks.
    old=(ROOT/'Scripts/compare_jsnow_rng_window_progress_v2.py').read_text()
    expected=old.replace('Compare a qualified window-only harness change without replacing guest data.',
                         'Compare a qualified diagnostic window with its actual run time interval.')
    needle="    view['result']=dict(b,apiTrace=b['apiTrace'][:989],followupInstructionLimit=1000000)"
    expected=expected.replace(needle,"    # API clocks belong to this run, not the historical metadata reference.\n    view['startedUTC']=after['startedUTC'];view['finishedUTC']=after['finishedUTC']\n"+needle)
    assert (ROOT/'Scripts/compare_jsnow_rng_window_progress_v3.py').read_text()==expected
    names=('Scripts/reconcile_jsnow_rng_window_progress.py','Scripts/compare_jsnow_rng_window_progress_v3.py')
    r=dict(status='INCOMPLETE',captureReceiptSHA256=sha(CAPTURE/'receipt.json'),
           sourceSHA256={n:sha(ROOT/n)for n in names},originalFailurePreserved=True,
           originalReceiptModified=False,actualGameRerun=False,alteredEvidenceRejected=[],
           onlyComparisonTimeIntervalCorrected=True,gameFrameProduced=False,phoneUsed=False)
    try:
        inputs=current.load_inputs();manifest=inputs['evidence']['manifest'];source=inputs['expectedHarness']
        r['comparison']=current.compare(inputs,raw,manifest,source)
        cases={
            'historical-run-interval':lambda x:x.update(startedUTC=inputs['evidence']['before']['startedUTC'],finishedUTC=inputs['evidence']['before']['finishedUTC']),
            'wrong-window-proof':lambda x:x.update(rngWindowQualificationSHA256='0'*64),
            'wrong-native-ceiling':lambda x:x.update(instructionCeiling=19000000000),
            'wrong-command-window':lambda x:next(c for c in x['commands']if Path(c[0]).name=='caffeinate').__setitem__(-2,'1000000'),
            'wrong-harness':lambda x:x.update(harnessSHA256='0'*64),
            'checkpoint-register':lambda x:next(s for s in x['result']['sliceSamples']if s['instructions']==inputs['evidence']['before']['result']['nativeInstructions'])['registers'].__setitem__(0,'0x1'),
            'prior-fls-result':lambda x:x['result']['apiTrace'][990].update(raxAfter='0x0'),
            'prior-clock-output':lambda x:x['result']['apiTrace'][28]['outputAfter'].update(hex='00'*8),
            'truncated-trace':lambda x:x['result'].update(apiTraceTruncated=True),
            'changed-runtime':lambda x:x['compiledRuntimeSourceSHA256'].update({'jsnow/Windows/PreparedWin32.c':'0'*64}),
        }
        for label,mutate in cases.items():
            bad=copy.deepcopy(raw);mutate(bad)
            try:current.compare(inputs,bad,manifest,source)
            except(AssertionError,ValueError,KeyError,TypeError)as error:
                r['alteredEvidenceRejected'].append(dict(case=label,reason=type(error).__name__+': '+str(error)))
            else:raise AssertionError('Changed evidence accepted: '+label)
        b=raw['result'];a=inputs['evidence']['before']['result']
        r.update(status='ORIGINAL_GTA_RNG_WINDOW_RUN_INTERVAL_RECONCILED_NOT_GAMEPLAY',
                 nativeInstructions=b['nativeInstructions'],nativeBudgetDelta=b['nativeInstructions']-a['nativeInstructions'],
                 apiDispatches=b['apiCalls'],apiDispatchDelta=b['apiCalls']-a['apiCalls'],
                 traceRecords=len(b['apiTrace']),finalStatus=b['status'],finalAddress=b['resumeAddress'],
                 reentryElapsedSeconds=raw['reentryElapsedSeconds'],startupComplete=False,
                 graphicsInitialized=False,gameplayQualified=False,fps120Qualified=False,
                 phone10PercentQualified=False,fiveHourHeatQualified=False)
    except BaseException as error:r['failure']=type(error).__name__+': '+str(error);raise
    finally:
        for name in names:
            dest=out/'sources'/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((ROOT/name).read_bytes())
        r['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
    print(json.dumps({k:r[k]for k in('status','nativeBudgetDelta','apiDispatchDelta','finalAddress')}))


if __name__=='__main__':main()

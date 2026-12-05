#!/usr/bin/env python3
"""Preserve the selector raw receipt and scope only its earlier checkpoint proof."""
import argparse
import copy
import json
from pathlib import Path
import check_jsnow_constructor_batch_model as core
import compare_jsnow_cutscene_selector_progress as current
import jsnow_rng_checkpoint_clock as historical
import jsnow_prefix_checkpoint_clock as scoped

ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha
CAPTURE=BASE/'gta-cutscene-selector-startup-v2'


def compare(inputs,receipt):
    old=historical.compare
    assert old==scoped.prior_compare
    historical.compare=scoped.compare
    try:return current.compare(inputs,receipt,inputs['manifest'],(CAPTURE/'OwnedStartupConsumer.c').read_text())
    finally:historical.compare=old


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    out=a.output.resolve();out.relative_to(BASE);out.mkdir(exist_ok=False)
    raw=read(CAPTURE/'receipt.json');core.verify_files(CAPTURE,raw)
    assert raw['status']=='INCOMPLETE'and raw['failure']=='AssertionError: '
    assert raw['result']==read(CAPTURE/'reentry.stdout')
    qpath=BASE/'prefix-checkpoint-clock-qualified-v1/receipt.json';q=read(qpath);core.verify_files(qpath.parent,q)
    assert q['status']=='EARLIER_CHECKPOINT_API_PREFIX_WITH_LATER_CLOCKS_SCOPED_AND_QUALIFIED_NOT_GAMEPLAY'
    assert q['afterReceiptSHA256']==sha(CAPTURE/'receipt.json')and len(q['alteredEvidenceRejected'])==10
    names=('Scripts/reconcile_jsnow_selector_progress.py','Scripts/jsnow_prefix_checkpoint_clock.py')
    r=dict(status='INCOMPLETE',captureReceiptSHA256=sha(CAPTURE/'receipt.json'),
        checkpointScopeQualificationSHA256=sha(qpath),sourceSHA256={n:sha(ROOT/n)for n in names},
        rawReceiptModified=False,rawFailurePreserved=True,gameRerun=False,alteredEvidenceRejected=[],
        gameFrameProduced=False,phoneUsed=False)
    try:
        inputs=current.load_inputs();r['comparison']=compare(inputs,raw)
        cases={
            'wrong-preparation':lambda x:x.update(preparedReceiptSHA256='0'*64),
            'wrong-selector-proof':lambda x:x.update(selectorQualificationSHA256='0'*64),
            'wrong-runtime':lambda x:x['compiledRuntimeSourceSHA256'].update({'jsnow/Windows/PreparedWin32.c':'0'*64}),
            'wrong-window-flag':lambda x:x.update(capturedCodeWindowsUnchanged=True),
            'wrong-native-limit':lambda x:x.update(instructionCeiling=19000000000),
            'early-API-result':lambda x:x['result']['apiTrace'][990].update(raxAfter='0x1'),
            'late-required-input':lambda x:x['result']['apiTrace'][25578]['arguments'].__setitem__(1,'0x8'),
            'late-encoded-pointer':lambda x:x['result']['apiTrace'][25579].update(raxAfter='0x1'),
            'retained-checkpoint-register':lambda x:next(s for s in x['result']['sliceSamples']if s['instructions']==14502283610)['registers'].__setitem__(0,'0x1'),
            'truncated-trace':lambda x:x['result'].update(apiTraceTruncated=True),
        }
        for label,mutate in cases.items():
            bad=copy.deepcopy(raw);mutate(bad)
            try:compare(inputs,bad)
            except(AssertionError,ValueError,KeyError,TypeError)as error:r['alteredEvidenceRejected'].append(dict(case=label,reason=type(error).__name__+': '+str(error)))
            else:raise AssertionError('Changed evidence accepted: '+label)
        b=raw['result'];a=inputs['before']['result']
        r.update(status='ORIGINAL_GTA_SELECTOR_CONTINUATION_SCOPED_CHECKPOINT_RECONCILED_NOT_GAMEPLAY',
            nativeInstructions=b['nativeInstructions'],apiDispatches=b['apiCalls'],traceRecords=len(b['apiTrace']),
            nativeBudgetDelta=b['nativeInstructions']-a['nativeInstructions'],apiDispatchDelta=b['apiCalls']-a['apiCalls'],
            finalStatus=b['status'],finalAddress=b['resumeAddress'],reentryElapsedSeconds=raw['reentryElapsedSeconds'],
            completeInitialization=False,graphicsInitialized=False,gameplayQualified=False,
            fps120Qualified=False,phone10PercentQualified=False,fiveHourHeatQualified=False)
    except BaseException as error:r['failure']=type(error).__name__+': '+str(error);raise
    finally:
        for name in names:
            dest=out/'sources'/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((ROOT/name).read_bytes())
        r['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
    print(json.dumps({k:r[k]for k in('status','nativeBudgetDelta','apiDispatchDelta','finalAddress')}))


if __name__=='__main__':main()

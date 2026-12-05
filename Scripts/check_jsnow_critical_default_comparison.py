#!/usr/bin/env python3
"""Qualify the candidate-runtime/API comparison with an explicitly synthetic fixture."""
import argparse
import copy
import json
from pathlib import Path
from compare_jsnow_critical_default_progress import ROOT,BASE,load_inputs,compare,sha


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    out=a.output.resolve();out.relative_to(BASE);out.mkdir(parents=True,exist_ok=False)
    names=('Scripts/check_jsnow_critical_default_comparison.py','Scripts/compare_jsnow_critical_default_progress.py')
    r=dict(status='INCOMPLETE',sourceSHA256={n:sha(ROOT/n)for n in names},alteredEvidenceRejected=[],
        fixtureIsSyntheticAPIOutcomeOverSavedPriorResult=True,nativeGameExecutionPerformed=False,gameFrameProduced=False)
    try:
        inputs=load_inputs();e=inputs['evidence'];good=copy.deepcopy(e['before']);checks=inputs['checks']
        good.update(previousStartupReceiptSHA256=e['beforeSHA256'],runtimeCSourcesUnchanged=False,activeRuntimeChanged=False,
            preparedDispatchUnchanged=True,capturedCodeWindowsUnchanged=True,compilerUnchanged=True,
            candidateCompilerValidationProfileChanged=False,priorSupportedOperationsIdentical=True,
            compiledRuntimeSourceSHA256={'jsnow/Windows/PreparedWin32.c':checks['candidateRuntimeSHA256']},
            runtimeCandidateQualificationSHA256=inputs['checksSHA256'],candidateRuntimeSourceSHA256=checks['candidateRuntimeSHA256'])
        call=good['result']['apiTrace'][311];state=bytearray(40);state[:8]=b'\xff'*8;state[8:12]=b'\xff'*4
        call.update(handled=1,raxAfter='0x1',outputAfter=dict(call['outputBefore'],hex=state.hex()))
        good['result']['nativeInstructions']+=1
        good['result']['sliceSamples'][-1]['instructions']+=1
        r.update(captureReceiptSHA256=e['beforeSHA256'],runtimeQualificationSHA256=inputs['checksSHA256'],
            positive=compare(inputs,good,e['manifest'],inputs['expectedHarness']))
        for label,change in {
            'candidateHashChanged':lambda r:r.update(candidateRuntimeSourceSHA256='0'*64),
            'compiledSourceHashChanged':lambda r:r['compiledRuntimeSourceSHA256'].update({'jsnow/Windows/PreparedWin32.c':'0'*64}),
            'runtimeChangeHidden':lambda r:r.update(runtimeCSourcesUnchanged=True),
            'wrongModeArgument':lambda r:r['result']['apiTrace'][311]['arguments'].__setitem__(2,'0x10000000'),
            'fakeSuccessWithoutObject':lambda r:r['result']['apiTrace'][311]['outputAfter'].update(hex='00'*40),
            'wrongSpinForSingleVCPU':lambda r:r['result']['apiTrace'][311]['outputAfter'].update(hex=state[:32].hex()+'a00f000000000000'),
            'callStillUnhandled':lambda r:r['result']['apiTrace'][311].update(handled=0),
            'wrongReturnedBoolean':lambda r:r['result']['apiTrace'][311].update(raxAfter='0x0'),
            'oldPrefixChanged':lambda r:r['result']['apiTrace'][310].update(ip='0x0'),
            'guardDisabled':lambda r:r.update(liveByteGuardsRequired=False),
        }.items():
            bad=copy.deepcopy(good);change(bad)
            try:compare(inputs,bad,e['manifest'],inputs['expectedHarness'])
            except(AssertionError,ValueError,KeyError,TypeError)as error:r['alteredEvidenceRejected'].append(dict(case=label,reason=type(error).__name__+': '+str(error)))
            else:raise AssertionError('Changed candidate/API evidence accepted:'+label)
        r['status']='ISOLATED_RUNTIME_DELTA_AND_ACTUAL_REACHED_API_OUTCOME_COMPARISON_QUALIFIED_NOT_GAME_EXECUTION'
    except BaseException as error:r['failure']=type(error).__name__+': '+str(error);raise
    finally:
        for name in names:
            dest=out/'sources'/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((ROOT/name).read_bytes())
        r['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
    print(json.dumps(dict(status=r['status'],rejected=len(r['alteredEvidenceRejected']))))


if __name__=='__main__':main()

#!/usr/bin/env python3
"""Qualify the own-run timer/pointer comparison, retaining raw differences."""
import argparse
import copy
import json
from pathlib import Path
import compare_jsnow_name_generator_progress as current

ROOT,BASE,read,sha=current.ROOT,current.BASE,current.read,current.sha


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();out=args.output.resolve();out.relative_to(BASE);out.mkdir(exist_ok=False)
    inputs=current.load_inputs();e=inputs['evidence'];subject=copy.deepcopy(e['before'])
    subject.update(preparedReceiptSHA256=e['recipeSHA256'],manifestSHA256=e['manifestSHA256'],previousStartupReceiptSHA256=e['beforeSHA256'],
        nameGeneratorQualificationSHA256=inputs['checksSHA256'],timerReconciliationSHA256=inputs['timerReconciliationSHA256'],
        runtimeCSourcesUnchanged=True,dispatchLayoutChanged=True,candidateCompilerLayoutChanged=True,
        onlyMissingPlaceholderReplaced=[str(current.START)],onlyNewEntryRootsAdded=[])
    r=dict(status='INCOMPLETE',preparationReceiptSHA256=e['recipeSHA256'],captureReceiptSHA256=e['beforeSHA256'],
        metadataOnlyFutureReceiptUsedForComparisonTest=True,actualNewGameExecution=False,gameFrameProduced=False,
        sourceSHA256={name:sha(ROOT/name)for name in ('Scripts/check_jsnow_name_generator_prefix.py',
            'Scripts/compare_jsnow_name_generator_progress.py','Scripts/check_jsnow_name_generator_model.py')},
        alteredEvidenceRejected=[])
    try:
        proof=current.compare(inputs,subject,e['manifest'],inputs['expectedHarness']);r['selfComparison']=proof
        records=subject['result']['apiTrace']
        index=lambda name:next(i for i in range(529,842)if records[i]['function']==name)
        encode,decode,heap,critical,clock=(index(n)for n in ('EncodePointer','DecodePointer','HeapSize','EnterCriticalSection','timeGetTime'))
        cases={
            'timer-outside-dword':lambda x:x['result']['apiTrace'][clock].update(raxAfter='0x100000000'),
            'encode-result-without-own-secret':lambda x:x['result']['apiTrace'][encode].update(raxAfter='0x1'),
            'decode-result-without-own-secret':lambda x:x['result']['apiTrace'][decode].update(raxAfter='0x1'),
            'required-lock-pointer':lambda x:x['result']['apiTrace'][critical]['arguments'].__setitem__(0,'0x0'),
            'heap-result':lambda x:x['result']['apiTrace'][heap].update(raxAfter='0x0'),
            'last-error':lambda x:x['result']['apiTrace'][841].update(lastErrorAfter=1),
            'runtime-source':lambda x:x['compiledRuntimeSourceSHA256'].update({'jsnow/Windows/PreparedWin32.c':'0'*64}),
            'native-ceiling':lambda x:x.update(instructionCeiling=x['instructionCeiling']+1),
        }
        for label,mutate in cases.items():
            bad=copy.deepcopy(subject);mutate(bad)
            try:current.compare(inputs,bad,e['manifest'],inputs['expectedHarness'])
            except (AssertionError,ValueError,KeyError,TypeError)as error:
                r['alteredEvidenceRejected'].append(dict(case=label,reason=type(error).__name__+': '+str(error)))
            else:raise AssertionError('Corrupted evidence accepted: '+label)
        # A no-argument timer cannot make unused argument registers required.
        # Accept that exact difference and retain it, rather than hiding it.
        altered=copy.deepcopy(subject);altered['result']['apiTrace'][clock]['arguments'][0]='0x12345678'
        accepted=current.compare(inputs,altered,e['manifest'],inputs['expectedHarness'])
        raw=accepted['timerAndFollowing313RecordComparison']['unusedAndVolatileRawDifferences']
        assert len(raw)==1 and raw[0]['call']==records[clock]['call'] and 'arguments'in raw[0]['rawDifferences']
        assert altered['result']['apiTrace'][clock]['arguments'][0]=='0x12345678'
        r.update(status='NAME_GENERATOR_PRIOR_842_API_SIGNATURE_COMPARISON_QUALIFIED_NOT_GAMEPLAY',
            unusedTimerArgumentAcceptedAndRawDifferenceRetained=True,
            rawObservationsModified=False,wholeProgramWindowsOracle=False)
    except BaseException as error:r['failure']=type(error).__name__+': '+str(error);raise
    finally:
        for name in r['sourceSHA256']:
            dest=out/'sources'/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((ROOT/name).read_bytes())
        r['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
    print(json.dumps(dict(status=r['status'],rejectedCases=len(r['alteredEvidenceRejected']))))


if __name__=='__main__':main()

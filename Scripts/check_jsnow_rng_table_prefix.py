#!/usr/bin/env python3
"""Check new receipt bindings and the next 140 observed API calls and original lock bytes."""
import argparse
import copy
import json
from pathlib import Path
import compare_jsnow_rng_table_progress as current

ROOT,BASE,read,sha=current.ROOT,current.BASE,current.read,current.sha


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    out=a.output.resolve();out.relative_to(BASE);out.mkdir(exist_ok=False)
    inputs=current.load_inputs();e=inputs['evidence'];subject=copy.deepcopy(e['before'])
    subject.update(preparedReceiptSHA256=e['recipeSHA256'],manifestSHA256=e['manifestSHA256'],previousStartupReceiptSHA256=e['beforeSHA256'],
        rngTableQualificationSHA256=inputs['checksSHA256'],
        observerCapacityQualificationSHA256=inputs['observerProofSHA256'],diagnosticObserverCapacity=32768,previousDiagnosticObserverCapacity=1024,
        observationLimitsUnchangedFromPrevious=False,nativeExecutionObservationBoundsUnchangedFromPrevious=True,
        compiledObserverSourceSHA256=dict(header=inputs['observerProof']['candidateHeaderSHA256'],source=inputs['observerProof']['candidateSourceSHA256']),
        onlyMissingPlaceholderReplaced=e['recipe']['replacedLiveCoverageStops'])
    r=dict(status='INCOMPLETE',preparationReceiptSHA256=e['recipeSHA256'],captureReceiptSHA256=e['beforeSHA256'],
        metadataOnlyFutureReceiptUsedForComparisonTest=True,actualNewGameExecution=False,gameFrameProduced=False,
        sourceSHA256={n:sha(ROOT/n)for n in ('Scripts/check_jsnow_rng_table_prefix.py',
            'Scripts/compare_jsnow_rng_table_progress.py','Scripts/check_jsnow_rng_table_model.py')},
        alteredEvidenceRejected=[],previousClockPointerAndSignatureRulesReused=True)
    try:
        r['comparison']=current.compare(inputs,subject,e['manifest'],inputs['expectedHarness'])
        for label,mutate in {
            'new-preparation-identity':lambda x:x.update(preparedReceiptSHA256='0'*64),
            'new-qualification-identity':lambda x:x.update(rngTableQualificationSHA256='0'*64),
            'observer-qualification-identity':lambda x:x.update(observerCapacityQualificationSHA256='0'*64),
            'wrong-observer-capacity':lambda x:x.update(diagnosticObserverCapacity=1024),
            'wrong-coverage-upgrade':lambda x:x.update(onlyMissingPlaceholderReplaced=['1']),
            'inherited-page-proof':lambda x:x.update(registrationPagePrefixQualificationSHA256='0'*64),
            'new-encode-result':lambda x:x['result']['apiTrace'][853].update(raxAfter='0x1'),
            'new-heap-result':lambda x:x['result']['apiTrace'][852].update(raxAfter='0x0'),
            'required-heap-flags':lambda x:x['result']['apiTrace'][852]['arguments'].__setitem__(1,'0x1'),
            'lock-spin-argument':lambda x:x['result']['apiTrace'][919]['arguments'].__setitem__(1,'0x1'),
            'lock-output-bytes':lambda x:x['result']['apiTrace'][919]['outputAfter'].update(hex='00'*40),
            'lock-false-result':lambda x:x['result']['apiTrace'][919].update(raxAfter='0x0'),
        }.items():
            bad=copy.deepcopy(subject);mutate(bad)
            try:current.compare(inputs,bad,e['manifest'],inputs['expectedHarness'])
            except (AssertionError,ValueError,KeyError,TypeError)as error:r['alteredEvidenceRejected'].append(dict(case=label,reason=type(error).__name__+': '+str(error)))
            else:raise AssertionError('Corrupted receipt accepted: '+label)
        unused=copy.deepcopy(subject);unused['result']['apiTrace'][850]['arguments'][3]='0xabcde'
        retained=current.compare(inputs,unused,e['manifest'],inputs['expectedHarness'])
        differences=retained['next140RecordComparison']['unusedAndVolatileRawDifferences']
        assert any(d['call']==851 and 'arguments'in d['rawDifferences']for d in differences)
        r['unusedRegisterDifferenceAcceptedAndRetained']=True
        r.update(status='RNG_TABLE_PRIOR_989_API_COMPARISON_QUALIFIED_NOT_GAMEPLAY',rawObservationsModified=False)
    except BaseException as error:r['failure']=type(error).__name__+': '+str(error);raise
    finally:
        for n in r['sourceSHA256']:
            dest=out/'sources'/n;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((ROOT/n).read_bytes())
        r['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
    print(json.dumps(dict(status=r['status'],rejectedCases=len(r['alteredEvidenceRejected']))))


if __name__=='__main__':main()

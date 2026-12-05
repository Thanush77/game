#!/usr/bin/env python3
"""Check new receipt bindings; reuse the unchanged 842-call comparison rules."""
import argparse
import copy
import json
from pathlib import Path
import compare_jsnow_list_registration_progress as current

ROOT,BASE,read,sha=current.ROOT,current.BASE,current.read,current.sha


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    out=a.output.resolve();out.relative_to(BASE);out.mkdir(exist_ok=False)
    inputs=current.load_inputs();e=inputs['evidence'];subject=copy.deepcopy(e['before'])
    subject.update(preparedReceiptSHA256=e['recipeSHA256'],manifestSHA256=e['manifestSHA256'],previousStartupReceiptSHA256=e['beforeSHA256'],
        listRegistrationQualificationSHA256=inputs['checksSHA256'],onlyMissingPlaceholderReplaced=[str(current.START)])
    r=dict(status='INCOMPLETE',preparationReceiptSHA256=e['recipeSHA256'],captureReceiptSHA256=e['beforeSHA256'],
        metadataOnlyFutureReceiptUsedForComparisonTest=True,actualNewGameExecution=False,gameFrameProduced=False,
        sourceSHA256={n:sha(ROOT/n)for n in ('Scripts/check_jsnow_list_registration_prefix.py',
            'Scripts/compare_jsnow_list_registration_progress.py','Scripts/check_jsnow_list_registration_model.py')},
        alteredEvidenceRejected=[],previousClockPointerAndSignatureRulesReused=True)
    try:
        r['comparison']=current.compare(inputs,subject,e['manifest'],inputs['expectedHarness'])
        for label,mutate in {
            'new-preparation-identity':lambda x:x.update(preparedReceiptSHA256='0'*64),
            'new-qualification-identity':lambda x:x.update(listRegistrationQualificationSHA256='0'*64),
            'wrong-coverage-upgrade':lambda x:x.update(onlyMissingPlaceholderReplaced=['1']),
            'inherited-timer-proof':lambda x:x.update(timerReconciliationSHA256='0'*64),
        }.items():
            bad=copy.deepcopy(subject);mutate(bad)
            try:current.compare(inputs,bad,e['manifest'],inputs['expectedHarness'])
            except (AssertionError,ValueError,KeyError,TypeError)as error:r['alteredEvidenceRejected'].append(dict(case=label,reason=type(error).__name__+': '+str(error)))
            else:raise AssertionError('Corrupted receipt accepted: '+label)
        r.update(status='LIST_REGISTRATION_PRIOR_API_COMPARISON_ADAPTER_QUALIFIED_NOT_GAMEPLAY',rawObservationsModified=False)
    except BaseException as error:r['failure']=type(error).__name__+': '+str(error);raise
    finally:
        for n in r['sourceSHA256']:
            dest=out/'sources'/n;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((ROOT/n).read_bytes())
        r['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
    print(json.dumps(dict(status=r['status'],rejectedCases=len(r['alteredEvidenceRejected']))))


if __name__=='__main__':main()

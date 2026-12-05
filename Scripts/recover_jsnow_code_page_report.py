#!/usr/bin/env python3
"""Verify a completed native replay after its exact cookie-comparison error.

The raw INCOMPLETE receipt and native output are retained. Only a new derived
receipt receives completed verification metadata; no execution is repeated.
"""
import argparse
import copy
import hashlib
import json
from pathlib import Path

from compare_jsnow_text_startup import compare_prefix
from inspect_jsnow_text_startup import analyze

ROOT=Path(__file__).resolve().parents[1]
def read(p):return json.loads(Path(p).read_bytes())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for n in ['before','raw','checks','prepared','output']:parser.add_argument('--'+n,type=Path,required=True)
    args=parser.parse_args();before,raw,checks=[read(p)for p in [args.before,args.raw,args.checks]]
    assert raw['status']=='INCOMPLETE' and raw['stage']=='reentry'
    assert raw['failure']=="AssertionError: (114, {'raxBefore'})"
    assert raw['previousStartupReceiptSHA256']==checks['startupReceiptSHA256']==sha(args.before)
    assert raw['runtimeQualificationSHA256']==sha(args.checks)
    assert checks['status']=='WINDOWS1252_AVAILABILITY_QUERY_QUALIFIED_NOT_GAMEPLAY' and not checks.get('failure')
    for path,record in [(args.before,before),(args.raw,raw),(args.checks,checks)]:
        for name,digest in record['artifactSHA256'].items():assert sha(path.parent/name)==digest,name
    for name,digest in raw['sourceSHA256'].items():assert sha(ROOT/name)==sha(args.raw.parent/'sources'/name)==digest,name
    assert read(args.raw.parent/'reentry.stdout')==raw['result']
    assert raw['copiedHarnessSHA256']==before['copiedHarnessSHA256']
    assert raw['optimizedFunctionChecks']==before['optimizedFunctionChecks']
    assert raw['optimizedGuardChecks']==before['optimizedGuardChecks']==checks['coreGuards']
    for path,digest in raw['reusedTranslationObjectsSHA256'].items():assert sha(path)==digest,path
    manifest_path=args.prepared/'prepared/manifest.json';manifest=read(manifest_path)
    recipe=read(args.prepared/'receipt.json')
    assert sha(args.prepared/'receipt.json')==raw['preparedReceiptSHA256']
    assert sha(manifest_path)==raw['manifestSHA256']==recipe['manifestSHA256']
    for name,digest in recipe['artifactSHA256'].items():assert sha(args.prepared/name)==digest,name
    assert sha(raw['localInputBinding']['files'][0]['localPreparationFile'])==raw['gameSHA256']
    verified=copy.deepcopy(raw);result=verified['result']
    assert not result['interpreterInstructions'] and not result['apiTraceTruncated'] and not result['observationWallLimitReached']
    verified.update(compare_prefix(before,verified,manifest))
    verified.update(status='LOCAL_GTA_CURRENT_WINDOW_REPLAY_OBSERVED_NOT_GAMEPLAY',stage='complete',
        nativeBudgetDelta=result['nativeInstructions']-before['result']['nativeInstructions'],
        apiDispatchDelta=result['apiCalls']-before['result']['apiCalls'],
        newBackendRecords=result['apiTrace'][len(before['result']['apiTrace']):],
        previousCodeBoundaryAdvanced=True,actualWindows1252AvailabilityQueryHandled=True,
        rawNativeReceiptSHA256=sha(args.raw),rawNativeReceiptPath=str(args.raw.resolve()),
        reportedComparisonFailureRecovered=raw['failure'],rawReceiptAndNativeOutputModified=False,
        nativeExecutionRepeatedForRecovery=False)
    del verified['failure']
    report=analyze(before,verified,manifest)
    query=next(c for c in report['actualNewBackendRecords']if c['function']=='IsValidCodePage')
    assert query['handled']==1 and query['ip']=='0x1418105b6'
    assert query['arguments'][0]=='0x4e4' and query['raxAfter']=='0x1'
    assert query['lastErrorBefore']==query['lastErrorAfter']==0
    assert report['nextAddress']=='0x1418105cb' and report['nextMissingFunction']=='GetCPInfo'
    rejected=[]
    for label in ['residualRax','savedCookie','clockCookie','priorResult','guard']:
        changed=copy.deepcopy(verified);view=copy.deepcopy(manifest)
        if label=='residualRax':changed['result']['apiTrace'][113]['raxBefore']='0x1'
        elif label=='savedCookie':
            memory=changed['result']['finalCodeObservation']['stackMemory'];i=(0x7000feb8-int(memory['address'],16))*2
            memory['hex']=memory['hex'][:i]+'00'+memory['hex'][i+2:]
        elif label=='clockCookie':
            cell=changed['result']['apiTrace'][25]['outputAfter'];cell['hex']='00'*8
        elif label=='guard':view['operations'][str(0x1810559)]['guardExpectedBytes']='00'
        else:changed['result']['apiTrace'][113]['raxAfter']='0x1'
        try:compare_prefix(before,changed,view)
        except AssertionError:rejected.append(label)
        else:raise AssertionError('Changed residual evidence accepted: '+label)
    recovery_dir=args.raw.parent/'report-recovery-v1';recovery_dir.mkdir(exist_ok=False)
    names=[str(Path(__file__).resolve().relative_to(ROOT)),'Scripts/compare_jsnow_text_startup.py',
        'Scripts/inspect_jsnow_text_startup.py','Scripts/replay_jsnow_startup_window.py',
        'Scripts/analyze_jsnow_spin_transition.py','Scripts/analyze_jsnow_callback_transition.py']
    for name in names:
        dest=recovery_dir/'sources'/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((ROOT/name).read_bytes())
    proof=dict(status='RAW_NATIVE_REPLAY_COOKIE_RESIDUAL_RECOVERED_WITH_EXACT_STACK_PROOF_NOT_GAMEPLAY',
        rawReceiptSHA256=sha(args.raw),beforeReceiptSHA256=sha(args.before),
        sourceSHA256={n:sha(ROOT/n)for n in names},changedEvidenceRejected=rejected,
        checkedCookieResiduals=verified['checkedAdditionalCookieResiduals'],rawEvidenceModified=False,
        nativeExecutionRepeated=False,gameplayQualified=False)
    proof['artifactSHA256']={str(p.relative_to(recovery_dir)):sha(p)for p in recovery_dir.rglob('*')if p.is_file()}
    (recovery_dir/'receipt.json').write_text(json.dumps(proof,indent=2)+'\n')
    verified['reportRecoveryReceiptPath']=str((recovery_dir/'receipt.json').resolve())
    verified['reportRecoveryReceiptSHA256']=sha(recovery_dir/'receipt.json')
    assert sha(args.raw)==verified['rawNativeReceiptSHA256']
    with args.output.open('x')as stream:stream.write(json.dumps(verified,indent=2)+'\n')
    print(json.dumps({k:verified[k]for k in ['status','nativeBudgetDelta','apiDispatchDelta','reportedComparisonFailureRecovered']}))


if __name__=='__main__':main()

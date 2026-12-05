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

from compare_jsnow_nested_text_startup import compare_prefix
from inspect_jsnow_nested_text_startup import analyze

ROOT=Path(__file__).resolve().parents[1]
def read(p):return json.loads(Path(p).read_bytes())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for n in ['before','raw','prepared','output']:parser.add_argument('--'+n,type=Path,required=True)
    args=parser.parse_args();before,raw=[read(p)for p in [args.before,args.raw]]
    assert raw['status']=='INCOMPLETE' and raw['stage']=='reentry'
    assert raw['failure']=="AssertionError: "
    assert raw['previousStartupReceiptSHA256']==sha(args.before)
    for path,record in [(args.before,before),(args.raw,raw)]:
        for name,digest in record['artifactSHA256'].items():assert sha(path.parent/name)==digest,name
    for name,digest in raw['sourceSHA256'].items():assert sha(ROOT/name)==sha(args.raw.parent/'sources'/name)==digest,name
    assert read(args.raw.parent/'reentry.stdout')==raw['result']
    assert raw['copiedHarnessSHA256']==before['copiedHarnessSHA256']
    assert raw['optimizedFunctionChecks']==before['optimizedFunctionChecks']
    assert raw['optimizedGuardChecks']==before['optimizedGuardChecks']
    for key in ['reusedTranslationObjectsSHA256','builtTranslationObjectsSHA256']:
        for path,digest in raw.get(key,{}).items():assert sha(path)==digest,path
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
        previousCodeBoundaryAdvanced=True,actualConnectedCharacterPreparationReached=True,
        rawNativeReceiptSHA256=sha(args.raw),rawNativeReceiptPath=str(args.raw.resolve()),
        reportedComparisonFailureRecovered=raw['failure'],rawReceiptAndNativeOutputModified=False,
        nativeExecutionRepeatedForRecovery=False)
    del verified['failure']
    report=analyze(before,verified,manifest)
    assert report['nextAddress']=='0x14181e102' and report['nextMissingFunction']=='MultiByteToWideChar'
    assert verified['nativeBudgetDelta']==1423 and verified['apiDispatchDelta']==5
    calls=report['actualNewBackendRecords']
    assert [c['function']for c in calls]==['GetCPInfo','GetLastError','FlsGetValue','SetLastError']
    assert calls[0]['arguments'][:2]==['0x4e4','0x7000f940'] and calls[0]['raxAfter']=='0x1'
    assert all(c['handled']==1 and c['lastErrorBefore']==c['lastErrorAfter']==0 for c in calls)
    state=result['sliceSamples'][-1];regs=[int(v,16)for v in state['registers']]
    assert [regs[i]for i in [1,2,8,9]]==[1252,1,0x7000f960,256]
    memory=result['finalCodeObservation']['stackMemory'];data=bytes.fromhex(memory['hex'])
    def word(address):
        i=address-int(memory['address'],16);assert 0<=i<=len(data)-8
        return int.from_bytes(data[i:i+8],'little')
    assert word(regs[4]+0x28)==word(regs[4]+0x30)==0
    rejected=[]
    for label in ['residualRax','nestedCookie','nestedRbp','nestedRax','apiReturn','workerReturn','clockCookie','priorResult','guard','skippedInstructions']:
        changed=copy.deepcopy(verified);view=copy.deepcopy(manifest)
        if label=='residualRax':changed['result']['apiTrace'][113]['raxBefore']='0x1'
        elif label in ['nestedCookie','apiReturn','workerReturn']:
            address={'nestedCookie':0x7000f840,'apiReturn':0x7000f808,'workerReturn':0x7000f878}[label]
            mem=changed['result']['finalCodeObservation']['stackMemory'];i=(address-int(mem['address'],16))*2
            value=int(mem['hex'][i:i+2],16)^1;mem['hex']=mem['hex'][:i]+f'{value:02x}'+mem['hex'][i+2:]
        elif label in ['nestedRbp','nestedRax']:
            changed['result']['sliceSamples'][-1]['registers'][5 if label=='nestedRbp' else 0]='0x1'
        elif label=='clockCookie':changed['result']['apiTrace'][25]['outputAfter']['hex']='00'*8
        elif label=='guard':view['operations'][str(0x181e0ca)]['guardExpectedBytes']='00'
        elif label=='skippedInstructions':changed['originalGuestInstructionsSkipped']=1
        else:changed['result']['apiTrace'][113]['raxAfter']='0x1'
        try:analyze(before,changed,view)
        except AssertionError:rejected.append(label)
        else:raise AssertionError('Changed residual evidence accepted: '+label)
    recovery_dir=args.raw.parent/'report-recovery-v1';recovery_dir.mkdir(exist_ok=False)
    names=[str(Path(__file__).resolve().relative_to(ROOT)),'Scripts/compare_jsnow_nested_text_startup.py',
        'Scripts/inspect_jsnow_nested_text_startup.py','Scripts/replay_jsnow_startup_window.py',
        'Scripts/analyze_jsnow_spin_transition.py','Scripts/analyze_jsnow_callback_transition.py']
    for name in names:
        dest=recovery_dir/'sources'/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((ROOT/name).read_bytes())
    proof=dict(status='RAW_NATIVE_REPLAY_RECOVERED_WITH_EXACT_NESTED_COOKIE_WITNESS_NOT_GAMEPLAY',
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

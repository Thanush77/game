#!/usr/bin/env python3
"""Read-only inventory of actual batch changes; not a runtime qualification."""
import argparse
from bisect import bisect_right
import hashlib
import json
from pathlib import Path
import sys

sys.dont_write_bytecode=True
import check_jsnow_constructor_batch_model as core
ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha


def semantic(op):
    return {k:v for k,v in op.items() if k!='codeWindowSHA256'}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--candidate',type=Path,required=True)
    parser.add_argument('--plan',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    candidate,output,plan_dir=args.candidate.resolve(),args.output.resolve(),args.plan.resolve()
    for p in (candidate,output,plan_dir):p.relative_to(BASE)
    assert not output.exists()
    recipe=read(candidate/'receipt.json')
    assert recipe['status']=='CURRENT_CAPTURED_FRONTIERS_PRODUCTION_GRAPH_PREPARED_NOT_QUALIFIED_OR_EXECUTED'
    plan=read(plan_dir/'receipt.json');core.verify_files(plan_dir,plan)
    parent=Path(plan['planningParentPath'])
    assert recipe['previousPreparationReceiptSHA256']==sha(parent/'receipt.json')
    assert recipe['planningReceiptSHA256']==sha(plan_dir/'receipt.json')
    core.verify_files(candidate,recipe)
    previous=read(parent/'receipt.json');core.verify_files(parent,previous)
    old,new=[read(p/'prepared/manifest.json') for p in (parent,candidate)]
    assert sha(parent/'prepared/manifest.json')==previous['manifestSHA256']
    assert sha(candidate/'prepared/manifest.json')==recipe['manifestSHA256']
    assert new['sourceSHA256']==old['sourceSHA256'] and new['binaryAssets']==old['binaryAssets']
    assert new['executionEntryRoots']==old['executionEntryRoots']
    assert new['maximumStaticInstructions']==old['maximumStaticInstructions']==131072
    assert set(old['operations'])<=set(new['operations'])
    changes=[int(a) for a,op in old['operations'].items() if semantic(op)!=semantic(new['operations'][a])]
    coverage=recipe['replacedCoverageStops']
    admissions=recipe['admittedExistingUnsupportedStops'];assert set(admissions)=={0x196a0a1,0x7d2dbe}
    for address in admissions:
        assert old['operations'][str(address)]['bytes']==new['operations'][str(address)]['bytes']=='0f5bc0'
        assert old['operations'][str(address)]['guardExpectedBytes']=='0f5bc0'
        assert not old['operations'][str(address)].get('preparationScopeStop')
    extension=new['packedIntegerFloatSiteExtension']
    assert recipe['emitterScopesChanged'] and recipe['exactExistingEmitterNewAddressOnly']
    assert recipe['instructionEmittersChanged'] is False and recipe['runtimeChanged'] is False
    assert old['offlineCompilerExtension']==new['offlineCompilerExtension']
    assert extension['admittedAddresses']==[0x140da65bf,0x14196a14d,0x14196a0a1,0x1407d2dbe] and extension['onlyExistingExactForm']
    assert old['packedIntegerFloatSiteExtension']['admittedAddresses']==extension['admittedAddresses'][:2]
    assert extension['sourceSHA256']==sha(ROOT/extension['source'])
    assert extension['qualificationSHA256']==sha(BASE/'packed-int-float-qualified-v2/receipt.json')
    explicit=recipe['priorOriginalGuardsMadeExplicit']
    assert sorted(changes)==sorted(coverage+explicit+admissions)
    assert all(old['operations'][str(a)].get('control')=='unsupported' for a in coverage+admissions)
    for address in explicit:
        before,after=old['operations'][str(address)],new['operations'][str(address)]
        assert 'guardExpectedBytes'not in before and after['guardExpectedBytes']==before['bytes']==after['bytes']
        assert semantic(before)=={k:v for k,v in semantic(after).items()if k!='guardExpectedBytes'}
    changes=coverage+admissions
    inherited=[int(a)for a,op in old['operations'].items()if op.get('preparationScopeStop')]
    assert len(inherited)==10 and sorted(inherited)==recipe['inheritedExplicitStops']
    assert all(semantic(old['operations'][str(a)])==semantic(new['operations'][str(a)]) for a in inherited)
    added=sorted(set(map(int,new['operations']))-set(map(int,old['operations'])))
    assert added==recipe['newOperationRVAs']
    windows=read(candidate/'execution-windows.json')
    starts=[w['rva']for w in windows]
    spans=[bytes.fromhex(w['hex'])for w in windows]
    supported=[];unsupported=[]
    for a in sorted(set(added)|set(changes)):
        op=new['operations'][str(a)]
        if op.get('control')=='unsupported':
            unsupported.append(dict(rva=a,bytes=op['bytes'],
                                    missingCapturedWindow=bool(op.get('codeWindowRequired')),
                                    explicitScopeStop=bool(op.get('preparationScopeStop'))))
            continue
        expected=bytes.fromhex(op['bytes'])
        assert len(expected)==op['length'] and op['guardExpectedBytes']==op['bytes']
        index=bisect_right(starts,a)-1
        assert index>=0 and a+len(expected)<=starts[index]+len(spans[index])
        assert spans[index][a-starts[index]:a-starts[index]+len(expected)]==expected
        assert op['codeWindowSHA256']==hashlib.sha256(spans[index]).hexdigest()
        supported.append(a)
    sources=[Path(__file__),ROOT/'Scripts/check_jsnow_constructor_batch_model.py']
    inputs=[p/'prepared/manifest.json'for p in (parent,candidate)]+[parent/'receipt.json',candidate/'receipt.json',plan_dir/'receipt.json']
    report=dict(status='BATCH_COVERAGE_PRIOR_SEMANTICS_AND_GUARDED_BYTES_AUDITED_NOT_RUNTIME_QUALIFIED',
        sourceSHA256={str(p.relative_to(ROOT)):sha(p)for p in sources},
        evidenceSHA256={str(p.relative_to(ROOT)):sha(p)for p in inputs},
        priorOperations=len(old['operations']),currentOperations=len(new['operations']),
        newOperations=len(added),changedOldUnsupportedStops=len(changes),
        qualifiedExistingEmitterAddressAdmissions=admissions,
        changedStopsNowSupported=sum(new['operations'][str(a)].get('control')!='unsupported'for a in changes),
        priorSupportedOperationSemanticsUnchanged=True,priorOriginalGuardsMadeExplicit=explicit,inheritedExplicitStopsPreserved=len(inherited),
        supportedNewOrChangedInstructions=len(supported),newOrChangedExplicitUnsupported=unsupported,
        formerFrontierCoverage=[dict(rva=row['rva'],supported=new['operations'][str(row['rva'])].get('control')!='unsupported')
                                for row in read(plan_dir/'frontiers.json')],
        oldRootListPreserved=True,maximumStaticInstructions=131072,
        remainingStaticHeadroom=131072-len(new['operations']),
        runtimeChanged=False,guestExecuted=False,compilerInvoked=False,
        newInstructionBehaviorIndependentlyQualified=False,
        wholeWindowsOracle=False,gameFrameProduced=False,phoneUsed=False)
    output.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items()if k not in ('sourceSHA256','evidenceSHA256','newOrChangedExplicitUnsupported')},indent=2))


if __name__=='__main__':main()

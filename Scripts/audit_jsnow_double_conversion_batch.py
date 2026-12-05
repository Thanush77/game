#!/usr/bin/env python3
"""Read-only inventory of actual batch changes; not a runtime qualification."""
import argparse
from bisect import bisect_right
import hashlib
import json
from pathlib import Path
from compare_jsnow_stable_indexed_progress import sections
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
    admissions=recipe['admittedExistingUnsupportedStops'];assert admissions==[0x17fa18b]
    assert old['operations'][str(admissions[0])]['bytes']==new['operations'][str(admissions[0])]['bytes']=='660fe6c2'
    assert old['operations'][str(admissions[0])]['guardExpectedBytes']=='660fe6c2'
    assert not old['operations'][str(admissions[0])].get('preparationScopeStop')
    assert str(0x17fa197)not in old['operations']
    assert recipe['emitterScopesChanged'] and not recipe['exactExistingEmitterNewAddressOnly']
    assert recipe['instructionEmittersChanged'] is True and recipe['runtimeChanged'] is False
    assert recipe['specificNewFloatingConversionsOnly'] is True
    assert old['offlineCompilerExtension']==new['offlineCompilerExtension']
    assert old['packedIntegerFloatSiteExtension']==new['packedIntegerFloatSiteExtension']
    extension=new['packedDoubleIntegerExtension']
    assert extension['admittedAddresses']==[0x1417fa18b,0x1417fa197]
    assert extension['onlyExactCapturedForms'] and extension['defaultMaskedMXCSRSubsetOnly']
    assert extension['originalMXCSRObserved'] is False
    assert extension['supportedForms']=={'0x1417fa18b':'660fe6c2','0x1417fa197':'f30fe6d0'}
    assert extension['sourceSHA256']==sha(ROOT/extension['source'])
    qualification_path=Path(recipe['emitterQualificationPath']);qualification_path.relative_to(BASE)
    qualification=read(qualification_path);core.verify_files(qualification_path.parent,qualification)
    assert qualification['status']=='EXACT_PACKED_DOUBLE_INTEGER_CONVERSIONS_MATCH_INTEL_WITH_EXPLICIT_REJECTIONS_NOT_GAMEPLAY'
    assert extension['qualificationSHA256']==recipe['emitterQualificationSHA256']==sha(qualification_path)
    assert qualification['sourceSHA256'][extension['source']]==extension['sourceSHA256']
    assert qualification['supportedForms']==['660fe6c2','f30fe6d0']
    from jsnow_packed_double_int import emit
    generated_bodies=[];body_controls=[]
    groups=read(candidate/'layout.json')['groups']
    for address,encoded in extension['supportedForms'].items():
        at=int(address,16);operation=new['operations'][str(at-0x140000000)]
        assert operation['bytes']==operation['guardExpectedBytes']==encoded
        assert operation.get('control')!='unsupported' and operation['special']==emit(operation,at)
        lines=emit(operation,at);rva=at-0x140000000
        group=next(i for i,items in enumerate(groups)if rva in items)
        unit=candidate/'prepared'/f'PreparedGroup-{group}.c'
        assert sha(unit)==new['translationUnits'][unit.name]
        body=sections(unit.read_text())[rva]
        expected=['if(!jn_prepared_budget(cpu,1))return 0;',
            'static const uint8_t expected[]={'+','.join(str(v)for v in bytes.fromhex(encoded))+'};',
            f'if(!jn_prepared_instruction_guard_expected(cpu,UINT64_C({at}),4,expected))return 0;',
            *[line.strip()for line in lines], 'if(!jn_prepared_account(cpu,1))return 0;',
            f'cpu->ip=UINT64_C({at+4});']
        def matches(text):
            normalized=[line.strip()for line in text.splitlines()if line.strip()]
            return normalized[:len(expected)]==expected and normalized[len(expected):]in([
                f'if(cpu->ip==UINT64_C({at+4}))goto prepared_{rva+4:x};','return 0;','}'],[
                f'if(cpu->ip==UINT64_C({at+4}))return 2;','return 0;','}'])
        assert matches(body)
        controls={
            'budget':body.replace('if(!jn_prepared_budget(cpu,1))return 0;',''),
            'guard':body.replace(expected[2],''),
            'byte':body.replace(expected[1],expected[1].replace('230','231')),
            'control':body.replace('(cpu->mxcsr&~63U)!=0x1f80U','(cpu->mxcsr&~63U)!=0x3f80U'),
            'account':body.replace('if(!jn_prepared_account(cpu,1))return 0;',''),
            'successor':body.replace(f'cpu->ip=UINT64_C({at+4});',f'cpu->ip=UINT64_C({at+5});')}
        for label,bad in controls.items():
            assert bad!=body and not matches(bad)
            body_controls.append(dict(address=address,mutation=label))
        generated_bodies.append(dict(address=address,bytes=encoded,unit=unit.name,unitSHA256=sha(unit)))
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
    sources=[Path(__file__),ROOT/'Scripts/check_jsnow_constructor_batch_model.py',ROOT/'Scripts/jsnow_packed_double_int.py',ROOT/'Scripts/compare_jsnow_stable_indexed_progress.py']
    inputs=[p/'prepared/manifest.json'for p in (parent,candidate)]+[parent/'receipt.json',candidate/'receipt.json',plan_dir/'receipt.json',qualification_path]
    report=dict(status='BATCH_COVERAGE_PRIOR_SEMANTICS_AND_GUARDED_BYTES_AUDITED_NOT_RUNTIME_QUALIFIED',
        sourceSHA256={str(p.relative_to(ROOT)):sha(p)for p in sources},
        evidenceSHA256={str(p.relative_to(ROOT)):sha(p)for p in inputs},
        priorOperations=len(old['operations']),currentOperations=len(new['operations']),
        newOperations=len(added),changedOldUnsupportedStops=len(changes),
        qualifiedNewFloatingConversionAdmissions=admissions,
        generatedConversionBodies=generated_bodies,generatedBodyCorruptionsRejected=body_controls,
        conversionFormsIndependentlyQualified=True,wholeNewMathTailsQualified=False,
        changedStopsNowSupported=sum(new['operations'][str(a)].get('control')!='unsupported'for a in changes),
        priorSupportedOperationSemanticsUnchanged=True,priorOriginalGuardsMadeExplicit=explicit,inheritedExplicitStopsPreserved=len(inherited),
        supportedNewOrChangedInstructions=len(supported),newOrChangedExplicitUnsupported=unsupported,
        formerFrontierCoverage=[dict(rva=row['rva'],supported=new['operations'][str(row['rva'])].get('control')!='unsupported')
                                for row in read(plan_dir/'frontiers.json')],
        oldRootListPreserved=True,maximumStaticInstructions=131072,
        remainingStaticHeadroom=131072-len(new['operations']),
        runtimeChanged=False,instructionEmitterChanged=True,guestExecuted=False,compilerInvoked=False,
        newInstructionBehaviorIndependentlyQualified=False,
        wholeWindowsOracle=False,gameFrameProduced=False,phoneUsed=False)
    output.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items()if k not in ('sourceSHA256','evidenceSHA256','newOrChangedExplicitUnsupported')},indent=2))


if __name__=='__main__':main()

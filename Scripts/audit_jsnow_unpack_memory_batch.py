#!/usr/bin/env python3
"""Audit one actually reached memory-unpack admission; no runtime execution."""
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
SITES={0x14196aa2f:'0f14154ab50800',0x14196aa57:'0f141522b50800',
       0x14196aa82:'0f1415f7b40800',0x14196aab0:'0f141dc9b40800'}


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
    assert plan['status']=='CURRENT_PARENT_CAPTURED_FRONTIERS_REBASED_NOT_PREPARED_OR_EXECUTED'
    assert plan['schema']=='jsnow.actual-unpack-memory-plan/1'
    assert plan['plannerVersion']==2 and plan['comparisonValidatedAsSerializedJSON']
    assert all(sha(ROOT/name)==digest for name,digest in plan['evidenceSHA256'].items())
    parent=Path(plan['planningParentPath']);parent.relative_to(BASE)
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
    admissions=recipe['admittedExistingUnsupportedStops'];assert admissions==[0x196aa2f]
    assert old['operations'][str(admissions[0])]['bytes']==new['operations'][str(admissions[0])]['bytes']=='0f14154ab50800'
    assert old['operations'][str(admissions[0])]['guardExpectedBytes']=='0f14154ab50800'
    assert not old['operations'][str(admissions[0])].get('preparationScopeStop')
    assert recipe['emitterScopesChanged'] and not recipe['exactExistingEmitterNewAddressOnly']
    assert recipe['instructionEmittersChanged'] is True and recipe['runtimeChanged'] is False
    assert recipe['specificNewMemoryUnpackOnly'] is True
    for name in ('offlineCompilerExtension','unsignedDiv32Extension',
                 'packedIntegerFloatSiteExtension','packedDoubleIntegerExtension'):
        assert old[name]==new[name],name
    parent_qualification=Path(previous['emitterQualificationPath']);parent_qualification.relative_to(BASE)
    parent_proof=read(parent_qualification);core.verify_files(parent_qualification.parent,parent_proof)
    assert parent_proof['status']=='EXACT_PACKED_DOUBLE_INTEGER_CONVERSIONS_MATCH_INTEL_WITH_EXPLICIT_REJECTIONS_NOT_GAMEPLAY'
    assert sha(parent_qualification)==old['packedDoubleIntegerExtension']['qualificationSHA256']==previous['emitterQualificationSHA256']==recipe['parentQualificationSHA256']==plan['qualificationSHA256']
    extension=new['memoryUnpackExtension']
    assert extension['admittedAddresses']==list(SITES)
    assert extension['onlyExactCapturedForms'] and extension['alignedReadableM128SubsetOnly']
    assert extension['alignmentBytes']==extension['operandWidthBytes']==16
    assert extension['interleavedSourceBytes']==8 and extension['alignmentExceptionEmulation'] is False
    assert extension['supportedForms']=={hex(at):form for at,form in SITES.items()}
    assert extension['supportedDestinationRegisters']==[2,3]
    assert extension['source']=='Scripts/jsnow_unpack_memory.py'
    assert extension['sourceSHA256']==sha(ROOT/extension['source'])
    qualification_path=Path(recipe['emitterQualificationPath']);qualification_path.relative_to(BASE)
    qualification=read(qualification_path);core.verify_files(qualification_path.parent,qualification)
    assert qualification['status']=='EXACT_RIP_UNPACK_MEMORY_EFFECT_MATCHES_INTEL_AND_OWNED_CORE_NOT_GAMEPLAY'
    assert extension['qualificationSHA256']==recipe['emitterQualificationSHA256']==sha(qualification_path)
    assert qualification['sourceSHA256'][extension['source']]==extension['sourceSHA256']
    assert qualification['sourceSHA256']['Scripts/jsnow_unpack_low_memory.py']==sha(ROOT/'Scripts/jsnow_unpack_low_memory.py')
    assert qualification['referenceAddress']=='0x14196aa2f' and qualification['referenceForm']=='0f14154ab50800'
    assert qualification['referenceSites']==extension['supportedForms']
    assert qualification['supportedDestinationRegisters']==[2,3]
    assert qualification['referenceBodiesIdenticalWithinDestination'] is True
    assert [row['optimization']for row in qualification['checks']]==['O1','O3']
    assert all(row['intelHardwareOracle'] and row['intelCases']==32768 and
               row['sourceAliasCases']==8192 and row['rejections']==65536 and
               row['destinationRegisters']==[2,3]for row in qualification['checks'])
    assert [row['optimization']for row in qualification['coreChecks']]==['O1','O3']
    assert all(row['realCoreCases']==24 and row['destinationRegisters']==[2,3]and
               row['memoryPermissionsAndInstructionGuards']and row['nondefaultFPControlsPreserved']
               for row in qualification['coreChecks'])
    assert qualification['arm64CompilationOnly'] and qualification['artifactSHA256']
    capture=Path(plan['capturePath']);capture.relative_to(BASE)
    actual=read(capture/'receipt.json');core.verify_files(capture,actual)
    assert actual['stage']=='complete' and 'OBSERVED_NOT_GAMEPLAY'in actual['status']
    assert sha(capture/'receipt.json')==plan['captureReceiptSHA256']==recipe['captureReceiptSHA256']
    assert actual['preparedReceiptSHA256']==sha(parent/'receipt.json') and actual['manifestSHA256']==previous['manifestSHA256']
    assert actual['result']['status']==9 and actual['result']['stopAddress']==actual['result']['resumeAddress']=='0x14196aa2f'
    assert actual['result']['stopTarget']=='0x0'
    assert not actual['result']['interpreterInstructions']
    assert not actual['result']['apiTraceTruncated'] and len(actual['result']['apiTrace'])==34897
    assert actual['apiDispatchDelta']==0 and actual['comparison']['allPriorAPIRecordsCompared']
    assert actual['result']==read(capture/'reentry.stdout')
    ledger=read(plan_dir/'code-provenance.json')
    assert ledger['schema']=='jsnow.actual-unpack-memory-capture/1'
    assert ledger['actualStop']==ledger['memoryUnpackAddress']==plan['memoryUnpackAddress']=='0x14196aa2f'
    assert ledger['memoryUnpackAddresses']==plan['memoryUnpackAddresses']==list(map(hex,SITES))
    captured_sites={row['address']:row for row in ledger['memoryUnpackSites']}
    assert set(captured_sites)==set(map(hex,SITES))
    captured_instructions={row['address']:row for row in ledger['instructions']}
    for at,form in SITES.items():
        row=captured_sites[hex(at)]
        assert row['bytes']==captured_instructions[hex(at)]['bytes']==form
        assert row['provenReached'] is (at==next(iter(SITES)))
        assert captured_instructions[hex(at)]['provenReached'] is (at==next(iter(SITES)))
        assert row['priorUnsupported'] is (at==next(iter(SITES)))
        assert row['priorUndiscovered'] is (at!=next(iter(SITES)))
    assert ledger['memoryOperand']['address']=='0x1419f5f80'
    assert ledger['memoryOperand']['operandWidthBytes']==ledger['memoryOperand']['alignmentBytes']==16
    assert ledger['memoryOperand']['pairedCurrentBytes'] and len(bytes.fromhex(ledger['memoryOperand']['bytes']))==16
    from jsnow_unpack_memory import emit
    generated_bodies=[];body_controls=[]
    groups=read(candidate/'layout.json')['groups']
    for address,encoded in extension['supportedForms'].items():
        at=int(address,16);operation=new['operations'][str(at-0x140000000)]
        assert operation['bytes']==operation['guardExpectedBytes']==encoded
        assert operation.get('control')!='unsupported' and operation['special']==emit(operation,at)
        assert operation['successors']==[at-0x140000000+7]
        lines=emit(operation,at);rva=at-0x140000000
        group=next(i for i,items in enumerate(groups)if rva in items)
        unit=candidate/'prepared'/f'PreparedGroup-{group}.c'
        assert sha(unit)==new['translationUnits'][unit.name]
        body=sections(unit.read_text())[rva]
        expected=['if(!jn_prepared_budget(cpu,1))return 0;',
            'static const uint8_t expected[]={'+','.join(str(v)for v in bytes.fromhex(encoded))+'};',
            f'if(!jn_prepared_instruction_guard_expected(cpu,UINT64_C({at}),7,expected))return 0;',
            *[line.strip()for line in lines], 'if(!jn_prepared_account(cpu,1))return 0;',
            f'cpu->ip=UINT64_C({at+7});']
        def matches(text):
            normalized=[line.strip()for line in text.splitlines()if line.strip()]
            return normalized[:len(expected)]==expected and normalized[len(expected):]in([
                f'if(cpu->ip==UINT64_C({at+7}))goto prepared_{rva+7:x};','return 0;','}'],[
                f'if(cpu->ip==UINT64_C({at+7}))return 2;','return 0;','}'])
        assert matches(body)
        damaged_bytes=list(bytes.fromhex(encoded));damaged_bytes[0]^=1
        damaged_guard='static const uint8_t expected[]={'+','.join(map(str,damaged_bytes))+'};'
        controls={
            'budget':body.replace('if(!jn_prepared_budget(cpu,1))return 0;',''),
            'guard':body.replace(expected[2],''),
            'byte':body.replace(expected[1],damaged_guard),
            'alignment':body.replace('if(unpack_address&15U)return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,0);',''),
            'read-width':body.replace('jn_prepared_memory(cpu,unpack_address,16,0)','jn_prepared_memory(cpu,unpack_address,8,0)'),
            'read-failure':body.replace('if(!unpack_source)return 0;',''),
            'source-order':body.replace('memcpy(unpacked_low+12,unpack_source+4,4);','memcpy(unpacked_low+12,unpack_source,4);'),
            'destination':body.replace(f"memcpy(cpu->xmm[{operation['reg']}],unpacked_low,16);",f"memcpy(cpu->xmm[{operation['reg']^1}],unpacked_low,16);"),
            'account':body.replace('if(!jn_prepared_account(cpu,1))return 0;',''),
            'successor':body.replace(f'cpu->ip=UINT64_C({at+7});',f'cpu->ip=UINT64_C({at+8});')}
        for label,bad in controls.items():
            assert bad!=body and not matches(bad)
            body_controls.append(dict(address=address,mutation=label))
        generated_bodies.append(dict(address=address,bytes=encoded,unit=unit.name,unitSHA256=sha(unit)))
    # No other old or newly discovered memory-unpack form may gain these effects.
    emitted_sites=[]
    for address,operation in new['operations'].items():
        at=int(address)+0x140000000;effect=emit(operation,at)
        if effect is not None and operation.get('special')==effect:
            emitted_sites.append(at)
    assert sorted(emitted_sites)==list(SITES)
    explicit=recipe['priorOriginalGuardsMadeExplicit']
    assert explicit==[]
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
    assert all(str(at-0x140000000)not in old['operations'] and at-0x140000000 in added for at in list(SITES)[1:])
    prior_groups=read(parent/'layout.json')['groups']
    assert groups[:len(prior_groups)]==prior_groups
    old_supported_bodies=0
    for group,addresses in enumerate(prior_groups):
        before_path=parent/'prepared'/f'PreparedGroup-{group}.c'
        after_path=candidate/'prepared'/before_path.name
        assert sha(before_path)==old['translationUnits'][before_path.name]
        assert sha(after_path)==new['translationUnits'][after_path.name]
        before_sections,after_sections=sections(before_path.read_text()),sections(after_path.read_text())
        assert set(before_sections)==set(after_sections)==set(addresses)
        for address in addresses:
            if old['operations'][str(address)].get('control')!='unsupported':
                assert before_sections[address]==after_sections[address],hex(address)
                old_supported_bodies+=1
    old_functions=core.functions((parent/'prepared/PreparedProgram.c').read_text())
    new_functions=core.functions((candidate/'prepared/PreparedProgram.c').read_text())
    assert all(new_functions.get(name)==body for name,body in old_functions.items())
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
    sources=[Path(__file__),ROOT/'Scripts/check_jsnow_constructor_batch_model.py',ROOT/'Scripts/jsnow_unpack_memory.py',ROOT/'Scripts/jsnow_unpack_low_memory.py',ROOT/'Scripts/compare_jsnow_stable_indexed_progress.py']
    inputs=[p/'prepared/manifest.json'for p in (parent,candidate)]+[parent/'receipt.json',candidate/'receipt.json',plan_dir/'receipt.json',plan_dir/'code-provenance.json',qualification_path,parent_qualification,capture/'receipt.json']
    report=dict(status='BATCH_COVERAGE_PRIOR_SEMANTICS_AND_GUARDED_BYTES_AUDITED_NOT_RUNTIME_QUALIFIED',
        sourceSHA256={str(p.relative_to(ROOT)):sha(p)for p in sources},
        evidenceSHA256={str(p.relative_to(ROOT)):sha(p)for p in inputs},
        priorOperations=len(old['operations']),currentOperations=len(new['operations']),
        newOperations=len(added),changedOldUnsupportedStops=len(changes),
        qualifiedNewMemoryUnpackAdmissions=[at-0x140000000 for at in SITES],
        previouslyUnsupportedMemoryUnpackAdmissions=admissions,
        newlyDiscoveredMemoryUnpackAdmissions=[at-0x140000000 for at in list(SITES)[1:]],
        generatedMemoryUnpackBodies=generated_bodies,generatedBodyCorruptionsRejected=body_controls,
        memoryUnpackFormIndependentlyQualified=True,wholeNewCallerBehaviorQualified=False,
        changedStopsNowSupported=sum(new['operations'][str(a)].get('control')!='unsupported'for a in changes),
        priorSupportedOperationSemanticsUnchanged=True,priorOriginalGuardsMadeExplicit=explicit,inheritedExplicitStopsPreserved=len(inherited),
        priorSupportedBodiesByteCompared=old_supported_bodies,priorScalarFunctionsByteCompared=len(old_functions),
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

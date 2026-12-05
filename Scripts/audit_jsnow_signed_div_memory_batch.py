#!/usr/bin/env python3
"""Audit exact signed division plus separately proven captured conversions."""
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
SITES={0x14096240f:'f77b24'}
CONVERSIONS={0x140962454:'0f5bc9',0x140962457:'0f5bc0'}


def signed_proof(proof, path):
    assert proof['status']=='EXACT_SIGNED_DIV_MEMORY32_MATCHES_INTEL_WITH_EXPLICIT_FAULT_REJECTIONS_NOT_GAMEPLAY'
    assert proof['referenceAddress']=='0x14096240f' and proof['referenceForm']=='f77b24'
    helper='Scripts/jsnow_signed_div_memory32.py'
    assert proof['sourceSHA256'][helper]==sha(ROOT/helper)=='69ee976fab15c5f0f8d8de73f24847350df4b2e4996f63edae18c064c126a738'
    assert [row['optimization']for row in proof['checks']]==['O1','O3']
    assert all(row['intelCases']==65536 and row['sourceAliasCases']==4096 and row['faultRejections']==16384
        and row['memoryReadRejections']==65536 and row['fullCPUCompared'] and row['sourceBytesPreserved']
        and row['independentWideIntegerClassification'] and row['intelHardwareOracle']
        and row['undefinedArithmeticFlagsPolicy']=='preserve-not-hardware-equivalence'for row in proof['checks'])
    assert [row['optimization']for row in proof['coreChecks']]==['O1','O3']
    assert all(row['realCoreCases']==21 and row['memoryPermissionsAndInstructionGuards']
        and row['readonlyAndUnalignedOperandReads'] and row['rangeFaultsBudgetCancellationAndTerminalLatching']
        and row['explicitDivideFaultsBeforeMutation'] and row['nondefaultFPControlsPreserved']for row in proof['coreChecks'])
    assert proof['preparePEEmitterBoundAfterInstall'] and proof['ownedEffectIdenticalToReference']
    assert proof['arm64CompilationOnly'] and proof['artifactSHA256']
    assert proof['originalDivisorObserved'] is False and proof['actualGameResultPredicted'] is False
    assert proof['originalGameExecuted'] is False and proof['actualGameSiteAdmitted'] is False
    assert proof['divideExceptionDeliveryImplemented'] is False and proof['wholeCallerBehaviorQualified'] is False
    runtime_path=BASE/'registry-runtime-v2/runtime-manifest.json'
    assert proof['runtimeManifestSHA256']==sha(runtime_path)
    assert proof['runtimeSHA256']==read(runtime_path)['runtimeSHA256']
    assert all(sha(BASE/'registry-runtime-v2'/name)==digest for name,digest in proof['runtimeSHA256'].items())
    compiler=BASE/'constructor-complete-profile-design-v1/compiler-tree/jsnow/Compiler'
    assert all(sha(compiler/name)==digest for name,digest in proof['compilerSourceSHA256'].items())
    from jsnow_post_stop_requests import DECODER
    assert proof['decoderSHA256']==sha(DECODER)
    path.relative_to(BASE)


def conversion_proof(proof, path):
    assert proof['schema']=='jsnow.packed-integer-float-destinations-qualification/1'
    assert proof['status']=='EXACT_CAPTURED_PACKED_INTEGER_FLOAT_DESTINATIONS_MATCH_INTEL_AND_OWNED_CORE_NOT_GAMEPLAY'
    assert proof['referenceSites']=={hex(at):form for at,form in CONVERSIONS.items()}
    assert proof['referenceSiteReached']=={hex(at):False for at in CONVERSIONS}
    assert proof['supportedDestinationRegisters']==[0,1] and proof['bodyDelegatesFrozenEmitter']
    helper='Scripts/jsnow_packed_int_float_destinations.py'
    frozen_helper='Scripts/jsnow_packed_int_float.py'
    assert proof['sourceSHA256'][helper]==sha(ROOT/helper)=='7804ab3556cbd8982b1ea981dcb4173664599ab0f92413a4dcc0951faae6f0e8'
    inherited_path=BASE/'packed-int-float-qualified-v2/receipt.json'
    inherited=read(inherited_path);core.verify_files(inherited_path.parent,inherited)
    assert inherited['status']=='EXACT_PACKED_INTEGER_FLOAT_CONVERSION_MATCHES_INTEL_WITH_EXPLICIT_CONTROL_REJECTIONS_NOT_GAMEPLAY'
    assert proof['inheritedQualificationSHA256']==sha(inherited_path)
    assert proof['sourceSHA256'][frozen_helper]==sha(ROOT/frozen_helper)==inherited['sourceSHA256'][frozen_helper]
    assert [row['optimization']for row in proof['checks']]==['O1','O3']
    assert all(row['stateCases']==65536 and row['controlRejections']==16
        and row['allStickyFlagCombinations']==64 and row['allFourLanes'] and row['hostMxcsrUnchanged']
        and row['intelHardwareOracle'] and row['destinationRegisters']==[0,1]for row in proof['checks'])
    assert [row['optimization']for row in proof['coreChecks']]==['O1','O3']
    assert all(row['realCoreCases']==10 and row['destinationRegisters']==[0,1]
        and row['generatedConversionOneBudgetUnit'] and row['staleCodeRejected']
        and row['nonExecutableRejected'] and row['unsupportedControlRejected'] and row['emptyQuotaRejected']
        and row['failedCoreCPUStateUnchanged'] and row['allUnrelatedXMMRegistersPreserved']for row in proof['coreChecks'])
    assert {(row['optimization'],row['destinationRegister'])for row in proof['registerChecks']}=={(o,d)for o in ('O1','O3')for d in (0,1)}
    assert len(proof['registerChecks'])==len(proof['registerCoreChecks'])==4
    assert all(row['stateCases']==32768 and row['controlRejections']==8 and row['intelHardwareOracle']for row in proof['registerChecks'])
    assert {(row['optimization'],row['destinationRegister'])for row in proof['registerCoreChecks']}=={(o,d)for o in ('O1','O3')for d in (0,1)}
    assert all(row['realCoreCases']==5 for row in proof['registerCoreChecks'])
    assert proof['originalMXCSRObserved'] is False and proof['originalGameExecuted'] is False
    assert proof['actualGameSiteAdmitted'] is False and proof['wholeCallerBehaviorQualified'] is False
    assert proof['arm64CompilationOnly'] and proof['artifactSHA256']
    assert proof['captureReceiptSHA256']==sha(BASE/'gta-unpack-memory-startup-v1/receipt.json')
    assert all(sha(ROOT/name)==digest for name,digest in proof['inputSHA256'].items())
    assert all(sha(ROOT/name)==digest for name,digest in proof['compilerSourceSHA256'].items())
    runtime_path=BASE/'registry-runtime-v2/runtime-manifest.json'
    assert proof['frozenRuntimeManifestSHA256']==sha(runtime_path)
    assert proof['runtimeSHA256']==read(runtime_path)['runtimeSHA256']
    assert all(sha(BASE/'registry-runtime-v2'/name)==digest for name,digest in proof['runtimeSHA256'].items())
    from jsnow_post_stop_requests import DECODER
    assert proof['decoderSHA256']==sha(DECODER)
    path.relative_to(BASE)
    return helper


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
    assert plan['schema']=='jsnow.actual-signed-div-memory-plan/1'
    assert plan['plannerVersion']==1 and plan['comparisonValidatedAsSerializedJSON']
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
    admissions=recipe['admittedExistingUnsupportedStops'];assert admissions==[0x96240f]
    assert old['operations'][str(admissions[0])]['bytes']==new['operations'][str(admissions[0])]['bytes']=='f77b24'
    assert old['operations'][str(admissions[0])]['guardExpectedBytes']=='f77b24'
    assert not old['operations'][str(admissions[0])].get('preparationScopeStop')
    assert recipe['emitterScopesChanged'] and not recipe['exactExistingEmitterNewAddressOnly']
    assert recipe['instructionEmittersChanged'] is True and recipe['runtimeChanged'] is False
    assert recipe['specificNewSignedDivAndCapturedConversionsOnly'] is True
    assert recipe['executionBoundsChanged'] is False and recipe['entryRootsChanged'] is False
    for name in ('offlineCompilerExtension','unsignedDiv32Extension',
                 'packedIntegerFloatSiteExtension','packedDoubleIntegerExtension','memoryUnpackExtension'):
        assert old[name]==new[name],name
    parent_qualification=Path(previous['emitterQualificationPath']);parent_qualification.relative_to(BASE)
    parent_proof=read(parent_qualification);core.verify_files(parent_qualification.parent,parent_proof)
    assert parent_proof['status']=='EXACT_RIP_UNPACK_MEMORY_EFFECT_MATCHES_INTEL_AND_OWNED_CORE_NOT_GAMEPLAY'
    assert sha(parent_qualification)==old['memoryUnpackExtension']['qualificationSHA256']==previous['emitterQualificationSHA256']==recipe['parentQualificationSHA256']==plan['qualificationSHA256']
    signed=new['signedDivMemory32Extension']
    assert signed['source']=='Scripts/jsnow_signed_div_memory32.py'
    assert signed['admittedAddresses']==list(SITES) and signed['supportedForms']=={hex(at):form for at,form in SITES.items()}
    assert signed['onlyExactCapturedForms'] and signed['operandWidthBytes']==4 and signed['permittedMemoryReadRequired']
    assert signed['divideFaultsRejectedBeforeMutation'] and signed['windowsExceptionDeliveryImplemented'] is False
    assert signed['undefinedArithmeticFlagsPolicy']=='preserve-not-hardware-equivalence'
    qualification_path=Path(recipe['emitterQualificationPath']);qualification_path.relative_to(BASE)
    qualification=read(qualification_path);core.verify_files(qualification_path.parent,qualification)
    signed_proof(qualification,qualification_path)
    assert signed['qualificationSHA256']==recipe['emitterQualificationSHA256']==sha(qualification_path)
    assert signed['sourceSHA256']==sha(ROOT/signed['source'])==qualification['sourceSHA256'][signed['source']]
    converted=new['capturedPackedIntFloatExtension']
    conversion_path=Path(recipe['capturedConversionQualificationPath']);conversion_path.relative_to(BASE)
    conversion=read(conversion_path);core.verify_files(conversion_path.parent,conversion)
    conversion_proof(conversion,conversion_path)
    assert converted['source']=='Scripts/jsnow_packed_int_float_destinations.py'
    assert converted['admittedAddresses']==list(CONVERSIONS) and converted['supportedForms']=={hex(at):form for at,form in CONVERSIONS.items()}
    assert converted['supportedDestinationRegisters']==[0,1] and converted['onlyExactCapturedForms']
    assert converted['referenceSiteReached']=={hex(at):False for at in CONVERSIONS}
    assert converted['originalMXCSRObserved'] is False and converted['defaultMaskedMXCSRSubsetOnly']
    assert converted['qualificationSHA256']==recipe['capturedConversionQualificationSHA256']==sha(conversion_path)
    assert converted['sourceSHA256']==sha(ROOT/converted['source'])==conversion['sourceSHA256'][converted['source']]
    capture=Path(plan['capturePath']);capture.relative_to(BASE)
    assert all(output!=protected and protected not in output.parents for protected in
        (candidate,plan_dir,parent,capture,qualification_path.parent,conversion_path.parent,
         parent_qualification.parent,BASE/'registry-runtime-v2'))
    actual=read(capture/'receipt.json');core.verify_files(capture,actual)
    assert actual['stage']=='complete' and 'OBSERVED_NOT_GAMEPLAY'in actual['status']
    assert sha(capture/'receipt.json')==plan['captureReceiptSHA256']==recipe['captureReceiptSHA256']
    assert actual['preparedReceiptSHA256']==sha(parent/'receipt.json') and actual['manifestSHA256']==previous['manifestSHA256']
    assert actual['result']['status']==9 and actual['result']['stopAddress']==actual['result']['resumeAddress']=='0x14096240f'
    assert actual['result']['stopTarget']=='0x0' and not actual['result']['interpreterInstructions']
    assert not actual['result']['apiTraceTruncated'] and len(actual['result']['apiTrace'])==34977
    assert actual['apiDispatchDelta']==80 and actual['comparison']['allPriorAPIRecordsCompared']
    assert actual['result']==read(capture/'reentry.stdout')
    assert plan['retainedPrefixRecordsCompared']==34977
    ledger=read(plan_dir/'code-provenance.json')
    assert ledger['schema']=='jsnow.actual-signed-div-memory-capture/1'
    assert ledger['actualStop']==ledger['divisionAddress']==plan['divisionAddress']=='0x14096240f'
    assert ledger['divisionBytes']==plan['divisionBytes']=='f77b24'
    assert ledger['capturedBodyInstructions']==31 and ledger['capturedBodyBytes']==112 and ledger['capturedBodyEnd']=='return'
    operand=ledger['memoryOperand'];assert operand==plan['memoryOperand']
    assert operand['baseRegister']==3 and operand['displacement']==36 and operand['address']=='0x14261a214'
    assert operand['operandWidthBytes']==4 and operand['pairedCurrentBytes'] is False and operand['bytes'] is None
    assert operand['actualDivisorObserved'] is False and operand['missingCaptureIsNotZero']
    assert operand['runtimePermittedReadRequired'] and operand['originalImageBytesNotUsedAsCurrentOperand']
    assert not ledger['laterPackedIntegerFloatSitesAdmitted'] and not plan['laterPackedIntegerFloatSitesAdmitted']
    captured_instructions={row['address']:row for row in ledger['instructions']}
    assert captured_instructions['0x14096240f']['bytes']=='f77b24' and captured_instructions['0x14096240f']['provenReached']
    later=ledger['laterPackedIntegerFloatCandidates'];assert later==plan['laterPackedIntegerFloatCandidates']
    assert [row['address']for row in later]==list(map(hex,CONVERSIONS))
    for row in later:
        at=int(row['address'],16)
        assert row['bytes']==captured_instructions[row['address']]['bytes']==CONVERSIONS[at]
        assert not row['provenReached'] and not row['admittedByThisPlan'] and row['requiresIndependentAddressAndExactFormAdmission']
        assert not captured_instructions[row['address']]['provenReached'] and row['priorUndiscovered']
        assert str(at-0x140000000)not in old['operations']
    from jsnow_signed_div_memory32 import emit as emit_signed
    from jsnow_packed_int_float_destinations import emit as emit_conversion
    generated_bodies=[];body_controls=[]
    groups=read(candidate/'layout.json')['groups']
    for at,encoded in {**SITES,**CONVERSIONS}.items():
        rva=at-0x140000000;operation=new['operations'][str(rva)]
        emit=emit_signed if at in SITES else emit_conversion
        assert operation['bytes']==operation['guardExpectedBytes']==encoded
        assert operation.get('control')!='unsupported' and operation['special']==emit(operation,at)
        assert operation['length']==3 and operation['successors']==[rva+3]
        lines=emit(operation,at);assert lines
        group=next(i for i,items in enumerate(groups)if rva in items)
        unit=candidate/'prepared'/f'PreparedGroup-{group}.c'
        assert sha(unit)==new['translationUnits'][unit.name]
        body=sections(unit.read_text())[rva]
        expected=['if(!jn_prepared_budget(cpu,1))return 0;',
            'static const uint8_t expected[]={'+','.join(str(v)for v in bytes.fromhex(encoded))+'};',
            f'if(!jn_prepared_instruction_guard_expected(cpu,UINT64_C({at}),3,expected))return 0;',
            *[line.strip()for line in lines], 'if(!jn_prepared_account(cpu,1))return 0;',
            f'cpu->ip=UINT64_C({at+3});']
        def matches(text):
            normalized=[line.strip()for line in text.splitlines()if line.strip()]
            return normalized[:len(expected)]==expected and normalized[len(expected):]in([
                f'if(cpu->ip==UINT64_C({at+3}))goto prepared_{rva+3:x};','return 0;','}'],[
                f'if(cpu->ip==UINT64_C({at+3}))return 2;','return 0;','}'])
        assert matches(body)
        damaged_bytes=list(bytes.fromhex(encoded));damaged_bytes[0]^=1
        controls={
            'budget':body.replace(expected[0],''),
            'guard':body.replace(expected[2],''),
            'byte':body.replace(expected[1],'static const uint8_t expected[]={'+','.join(map(str,damaged_bytes))+'};'),
            'account':body.replace('if(!jn_prepared_account(cpu,1))return 0;',''),
            'successor':body.replace(f'cpu->ip=UINT64_C({at+3});',f'cpu->ip=UINT64_C({at+4});')}
        if at in SITES:
            controls.update({
                'memory-read-width':body.replace('jn_prepared_memory(cpu,signed_div_address,4,0)','jn_prepared_memory(cpu,signed_div_address,8,0)'),
                'memory-read-failure':body.replace('if(!signed_div_source)return 0;',''),
                'zero-divisor-fault':body.replace('if(!signed_divisor)return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,cpu->ip);',''),
                'overflow-fault':body.replace('if(signed_div_quotient>signed_div_limit)return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,cpu->ip);',''),
                'quotient-destination':body.replace('cpu->reg[0]=signed_div_quotient_negative','cpu->reg[1]=signed_div_quotient_negative')})
        else:
            destination=operation['reg']
            controls.update({
                'FP-control':body.replace('(cpu->mxcsr&~63U)!=0x1f80U','(cpu->mxcsr&~63U)!=0x3f80U'),
                'source-register':body.replace(f'memcpy(integers,cpu->xmm[{destination}],sizeof(integers));',f'memcpy(integers,cpu->xmm[{destination^1}],sizeof(integers));'),
                'destination-register':body.replace(f'memcpy(cpu->xmm[{destination}],singles,sizeof(singles));',f'memcpy(cpu->xmm[{destination^1}],singles,sizeof(singles));'),
                'MXCSR-sticky':body.replace('cpu->mxcsr|=precision;','')})
        for label,bad in controls.items():
            assert bad!=body and not matches(bad),(hex(at),label)
            body_controls.append(dict(address=hex(at),mutation=label))
        generated_bodies.append(dict(address=hex(at),bytes=encoded,unit=unit.name,unitSHA256=sha(unit)))
    # The new signed effect must occur nowhere else. The conversion helper also
    # recognizes inherited XMM0 forms; only their unchanged old admission set
    # and these two separately proven captured sites may contain that effect.
    allowed_conversions=set(old['packedIntegerFloatSiteExtension']['admittedAddresses'])|set(CONVERSIONS)
    for address,operation in new['operations'].items():
        at=int(address)+0x140000000
        for emit,allowed in ((emit_signed,set(SITES)),(emit_conversion,allowed_conversions)):
            effect=emit(operation,at)
            if effect is not None and operation.get('special')==effect:
                assert at in allowed,hex(at)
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
    assert all(str(at-0x140000000)not in old['operations'] and at-0x140000000 in added for at in CONVERSIONS)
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
    sources=[Path(__file__),ROOT/'Scripts/check_jsnow_constructor_batch_model.py',ROOT/'Scripts/jsnow_signed_div_memory32.py',ROOT/'Scripts/jsnow_packed_int_float_destinations.py',ROOT/'Scripts/jsnow_packed_int_float.py',ROOT/'Scripts/compare_jsnow_stable_indexed_progress.py']
    inputs=[p/'prepared/manifest.json'for p in (parent,candidate)]+[parent/'receipt.json',candidate/'receipt.json',plan_dir/'receipt.json',plan_dir/'code-provenance.json',qualification_path,conversion_path,parent_qualification,capture/'receipt.json']
    report=dict(status='BATCH_COVERAGE_PRIOR_SEMANTICS_AND_GUARDED_BYTES_AUDITED_NOT_RUNTIME_QUALIFIED',
        sourceSHA256={str(p.relative_to(ROOT)):sha(p)for p in sources},
        evidenceSHA256={str(p.relative_to(ROOT)):sha(p)for p in inputs},
        priorOperations=len(old['operations']),currentOperations=len(new['operations']),
        newOperations=len(added),changedOldUnsupportedStops=len(changes),
        qualifiedNewSignedDivisionAdmissions=[at-0x140000000 for at in SITES],
        qualifiedCapturedConversionAdmissions=[at-0x140000000 for at in CONVERSIONS],
        previouslyUnsupportedSignedDivisionAdmissions=admissions,
        newlyDiscoveredCapturedConversionAdmissions=[at-0x140000000 for at in CONVERSIONS],
        generatedDivisionAndConversionBodies=generated_bodies,generatedBodyCorruptionsRejected=body_controls,
        signedDivisionFormIndependentlyQualified=True,capturedConversionFormsSeparatelyQualified=True,actualDivisorObserved=False,wholeNewCallerBehaviorQualified=False,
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

#!/usr/bin/env python3
"""Independently bind scalar coverage, old bodies and exact inherited scopes.

This is a source/body audit, not an Intel behavior oracle or game execution.
The 68 scalar records are decoded independently by the paired-capture planner;
their operands are checked before unchanged frozen source lowering is compared.
"""
import argparse
import copy
from bisect import bisect_right
import hashlib
import json
from pathlib import Path
import sys

sys.dont_write_bytecode=True
import check_jsnow_constructor_batch_model as core
from compare_jsnow_stable_indexed_progress import sections
from prepare_jsnow_signed_div_memory_batch import signed_proof,conversion_proof

ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha
IMAGE,PC=0x140000000,0x140a52450
EXTENSIONS=('offlineCompilerExtension','unsignedDiv32Extension','packedIntegerFloatSiteExtension',
    'packedDoubleIntegerExtension','memoryUnpackExtension','signedDivMemory32Extension','capturedPackedIntFloatExtension')


def semantic(operation):
    return {key:value for key,value in operation.items()if key!='codeWindowSHA256'}


def normalized(text):
    return [line.strip()for line in text.splitlines()if line.strip()]


def check_original_guard_seam(helper,diagnosis):
    """Pure owned mapping controls invoke the actual pre-emission function.

    Instruction metadata names the four diagnosed sites, but no native code,
    guest instruction or game function is executed. Owned window bytes are
    zero-filled except the exact four retained spans.
    """
    expected={0xa538d5:'488b4510',0xa538d9:'4889c1',0xa538dc:'e89af22800',0xa538e1:'e9474e2b00'}
    data=bytearray(4096);base=0xa53000
    for at,form in expected.items():data[at-base:at-base+len(bytes.fromhex(form))]=bytes.fromhex(form)
    window_digest=hashlib.sha256(data).hexdigest()
    previous={str(row['rva']):copy.deepcopy(row['old'])for row in diagnosis['rows']}
    decoded={row['rva']:copy.deepcopy(row['new'])for row in diagnosis['rows']}
    model=copy.deepcopy(diagnosis)
    for row in model['rows']:
        row['new']['codeWindowSHA256']=window_digest
        decoded[row['rva']]['codeWindowSHA256']=window_digest
    # Two unrelated rows must not be rewritten: one implicit and one explicit.
    previous['1']=dict(bytes='90',length=1,opcode=0x90,allowed=True,successors=[2])
    previous['2']=dict(bytes='90',length=1,opcode=0x90,allowed=True,successors=[3],guardExpectedBytes='90')
    decoded[1]=copy.deepcopy(previous['1']);decoded[2]=copy.deepcopy(previous['2'])
    source={at:bytes.fromhex(form).hex()for at,form in expected.items()}
    windows=[dict(rva=base,hex=data.hex())]
    def encoded(value):return json.dumps(value,sort_keys=True,separators=(',',':'))
    def snapshot(d,p,w,m,original):return encoded([d,p,w,m,original])
    def execute(d,p,w,m,original):
        def original_reader(at,count,permissions):
            assert permissions==5
            result=bytes.fromhex(original[at]);assert len(result)==count
            return result
        return helper(d,p,original_reader,w,m)
    before=snapshot(decoded,previous,windows,model,source)
    restored,records=execute(decoded,previous,windows,model,source)
    assert snapshot(decoded,previous,windows,model,source)==before
    assert restored=={key:copy.deepcopy(previous[str(key)])for key in decoded}
    assert len(records)==4 and {row['rva']for row in records}==set(expected)
    assert all(row['exactOldMetadataRetained']and not row['guardRemoved']for row in records)
    assert restored[1]==decoded[1]and restored[2]==decoded[2]
    controls=[]
    def reject(label,mutate):
        d,p,w,m,original=copy.deepcopy((decoded,previous,windows,model,source))
        mutate(d,p,w,m,original)
        saved=snapshot(d,p,w,m,original)
        try:execute(d,p,w,m,original)
        except (AssertionError,KeyError,ValueError,TypeError):pass
        else:raise AssertionError('guard seam accepted '+label)
        assert snapshot(d,p,w,m,original)==saved,label
        controls.append(dict(mutation=label,allInputsUnchanged=True))
    last=0xa538e1
    def alter_current(d,m,at,key,value):
        d[at][key]=value
        next(row for row in m['rows']if row['rva']==at)['new'][key]=value
    def alter_old(p,m,at,key,value):
        p[str(at)][key]=value
        next(row for row in m['rows']if row['rva']==at)['old'][key]=value
    def remove_current(d,m,at,key):
        d[at].pop(key)
        next(row for row in m['rows']if row['rva']==at)['new'].pop(key)
    reject('current-byte',lambda d,p,w,m,o:alter_current(d,m,last,'bytes','90'*5))
    reject('current-expected-byte',lambda d,p,w,m,o:alter_current(d,m,last,'guardExpectedBytes','90'*5))
    reject('current-missing-expected',lambda d,p,w,m,o:remove_current(d,m,last,'guardExpectedBytes'))
    reject('current-missing-window-digest',lambda d,p,w,m,o:remove_current(d,m,last,'codeWindowSHA256'))
    reject('current-window-digest',lambda d,p,w,m,o:alter_current(d,m,last,'codeWindowSHA256','0'*64))
    reject('current-opcode',lambda d,p,w,m,o:alter_current(d,m,last,'opcode',0x90))
    reject('current-length',lambda d,p,w,m,o:alter_current(d,m,last,'length',4))
    reject('current-control',lambda d,p,w,m,o:alter_current(d,m,last,'control','unsupported'))
    reject('current-successor',lambda d,p,w,m,o:alter_current(d,m,last,'successors',[1]))
    reject('current-call-target',lambda d,p,w,m,o:alter_current(d,m,0xa538dc,'callTarget',1))
    reject('current-extra-metadata',lambda d,p,w,m,o:alter_current(d,m,last,'invented',True))
    reject('original-byte',lambda d,p,w,m,o:o.__setitem__(last,'90'*5))
    def damage_pair(d,p,w,m,o):
        raw=bytearray.fromhex(w[0]['hex']);raw[last-base]^=1;w[0]['hex']=raw.hex()
    reject('paired-byte',damage_pair)
    def damage_digest(d,p,w,m,o):
        raw=bytearray.fromhex(w[0]['hex']);raw[0]^=1;w[0]['hex']=raw.hex()
    reject('paired-window-digest',damage_digest)
    reject('missing-paired-span',lambda d,p,w,m,o:w.clear())
    reject('duplicate-paired-span',lambda d,p,w,m,o:w.append(copy.deepcopy(w[0])))
    reject('old-byte',lambda d,p,w,m,o:alter_old(p,m,last,'bytes','90'*5))
    reject('old-length',lambda d,p,w,m,o:alter_old(p,m,last,'length',4))
    reject('old-successor',lambda d,p,w,m,o:alter_old(p,m,last,'successors',[1]))
    reject('old-call-target',lambda d,p,w,m,o:alter_old(p,m,0xa538dc,'callTarget',1))
    reject('old-opcode',lambda d,p,w,m,o:alter_old(p,m,last,'opcode',0x90))
    reject('old-explicit-guard',lambda d,p,w,m,o:alter_old(p,m,last,'guardExpectedBytes',expected[last]))
    reject('old-unsupported',lambda d,p,w,m,o:alter_old(p,m,last,'control','unsupported'))
    reject('old-scope-stop',lambda d,p,w,m,o:alter_old(p,m,last,'preparationScopeStop',True))
    reject('missing-fourth-site',lambda d,p,w,m,o:d.pop(last))
    def extra_promotion(d,p,w,m,o):
        d[1]['guardExpectedBytes']='90';d[1]['codeWindowSHA256']=window_digest
    reject('extra-fifth-promotion',extra_promotion)
    reject('missing-diagnosis-row',lambda d,p,w,m,o:m['rows'].pop())
    reject('duplicate-diagnosis-site',lambda d,p,w,m,o:m['rows'].__setitem__(3,copy.deepcopy(m['rows'][0])))
    reject('wrong-diagnosis-address',lambda d,p,w,m,o:m['rows'][-1].__setitem__('address','0x140a538e2'))
    return dict(actualBuilderSeamInvoked=True,positiveExactOldFourAndUnrelatedRows=True,
        positiveAllInputsUnchanged=True,globalCapturedWindowProvenanceUnchanged=True,
        rejectionCount=len(controls),rejections=controls,guestExecuted=False,nativeCompilerInvoked=False)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('candidate','plan','output'):parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args()
    candidate,plan_dir,output=[getattr(args,name).resolve()for name in ('candidate','plan','output')]
    for path in (candidate,plan_dir,output):path.relative_to(BASE)
    assert not output.exists()
    recipe,plan=read(candidate/'receipt.json'),read(plan_dir/'receipt.json')
    failure_path=BASE/'object-constructor-audit-v3-failure.json'
    audit_failure=read(failure_path)
    assert audit_failure['status']=='FROZEN_AUDITOR_SUCCESSOR_ASSUMPTION_REJECTED_CANDIDATE_NOT_ADMITTED'
    assert audit_failure['candidateReceiptSHA256']==sha(candidate/'receipt.json')
    failed_auditor=ROOT/'Scripts/audit_jsnow_object_constructor_batch_v3.py'
    assert audit_failure['sourceSHA256']==sha(failed_auditor)=='c4c312d75d80b97672a640c3d2bc18bfdde6ca68f1ce55107a082ddc755829e3'
    assert audit_failure['mismatchedBranchRows']==[dict(address='0x140a53241',bytes='eb02',opcode='0xeb',
        auditExpected=[10826309,10826307],actualSuccessors=[10826309])]
    assert audit_failure['guestExecuted'] is False
    core.verify_files(candidate,recipe);core.verify_files(plan_dir,plan)
    assert recipe['status']=='CURRENT_CAPTURED_FRONTIERS_PRODUCTION_GRAPH_PREPARED_NOT_QUALIFIED_OR_EXECUTED'
    assert plan['status']=='CURRENT_PARENT_CAPTURED_FRONTIERS_REBASED_NOT_PREPARED_OR_EXECUTED'
    assert plan['schema']=='jsnow.actual-object-constructor-plan/1' and plan['plannerVersion']==2
    assert plan['comparisonValidatedAsSerializedJSON'] and plan['selectedCapturedPages']==2 and plan['newCapturedBytes']==8192
    for source in (recipe,plan):assert all(sha(ROOT/name)==digest for name,digest in source['sourceSHA256'].items())
    assert all(sha(ROOT/name)==digest for name,digest in plan['evidenceSHA256'].items())
    parent=Path(plan['planningParentPath']).resolve();parent.relative_to(BASE)
    assert parent==BASE/'gta-observed-array-compactor-code-v1'
    previous=read(parent/'receipt.json');core.verify_files(parent,previous)
    assert recipe['previousPreparationReceiptSHA256']==plan['previousPreparationReceiptSHA256']==sha(parent/'receipt.json')
    assert recipe['planningReceiptSHA256']==sha(plan_dir/'receipt.json')
    old,new=[read(path/'prepared/manifest.json')for path in (parent,candidate)]
    from prepare_jsnow_object_constructor_batch_v3 import preserve_original_guard_metadata,ORIGINAL_GUARD_FORMS,GUARD_DIAGNOSIS
    diagnosis=read(GUARD_DIAGNOSIS)
    assert recipe['guardRepresentationDiagnosisPath']==str(GUARD_DIAGNOSIS)
    assert recipe['guardRepresentationDiagnosisSHA256']==sha(GUARD_DIAGNOSIS)
    assert recipe['exactPriorOriginalGuardsPreservedBeforeEmission']
    failed_path=BASE/'gta-observed-object-constructor-code-v2'
    failed=read(failed_path/'receipt.json');failed_manifest=read(failed_path/'prepared/manifest.json')
    assert failed['status']=='INCOMPLETE' and failed['failure'].startswith('AssertionError')
    assert diagnosis['oldManifestSHA256']==sha(parent/'prepared/manifest.json')
    assert diagnosis['incompleteManifestSHA256']==sha(failed_path/'prepared/manifest.json')==failed['artifactSHA256']['prepared/manifest.json']
    original_path=Path(recipe['originalInputPath']).resolve();original_path.relative_to(BASE)
    assert sha(original_path)==old['inputSHA256']
    from plan_jsnow_captured_frontiers import production_pe_type
    original_pe=production_pe_type()(original_path.read_bytes(),backend_imports=True,large_image=True,allow_exports=False)
    windows_for_guard=read(plan_dir/'execution-windows.json')
    raw_decoded={int(key):value for key,value in failed_manifest['operations'].items()}
    raw_snapshot=json.dumps(raw_decoded,sort_keys=True,separators=(',',':'))
    guard_restored,guard_records=preserve_original_guard_metadata(raw_decoded,old['operations'],original_pe.read,windows_for_guard,diagnosis)
    assert json.dumps(raw_decoded,sort_keys=True,separators=(',',':'))==raw_snapshot
    assert guard_records==recipe['originalGuardRepresentationsRetained']
    for rva in ORIGINAL_GUARD_FORMS:
        assert guard_restored[rva]==new['operations'][str(rva)]==old['operations'][str(rva)]
    guard_controls=check_original_guard_seam(preserve_original_guard_metadata,diagnosis)
    assert sha(parent/'prepared/manifest.json')==previous['manifestSHA256']==plan['manifestSHA256']
    assert sha(candidate/'prepared/manifest.json')==recipe['manifestSHA256']
    assert new['sourceSHA256']==old['sourceSHA256'] and new['binaryAssets']==old['binaryAssets']
    assert new['executionEntryRoots']==old['executionEntryRoots'] and new['maximumStaticInstructions']==old['maximumStaticInstructions']==131072
    assert read(candidate/'execution-entry-roots.json')==read(parent/'execution-entry-roots.json')==new['executionEntryRoots']
    assert set(old['operations'])<=set(new['operations'])
    assert not recipe['instructionEmittersChanged'] and not recipe['emitterScopesChanged'] and not recipe['runtimeChanged']
    assert not recipe['executionBoundsChanged'] and not recipe['entryRootsChanged']
    assert recipe['specificCapturedObjectConstructorOnly'] and recipe['allInheritedExtensionsByteIdentical']
    assert recipe['admittedExistingUnsupportedStops']==[] and recipe['priorOriginalGuardsMadeExplicit']==[]
    assert recipe['inheritedExtensionMetadata']=={name:old[name]for name in EXTENSIONS}
    assert all(new[name]==old[name]for name in EXTENSIONS)
    qualification_path=Path(recipe['emitterQualificationPath']).resolve()
    conversion_path=Path(recipe['capturedConversionQualificationPath']).resolve()
    structural_path=Path(recipe['parentStructuralQualificationPath']).resolve()
    capture=Path(plan['capturePath']).resolve()
    for path in (qualification_path,conversion_path,structural_path,capture):path.relative_to(BASE)
    assert all(output!=protected and protected not in output.parents for protected in
        (candidate,plan_dir,parent,capture,qualification_path.parent,conversion_path.parent,structural_path.parent,BASE/'registry-runtime-v2'))
    qualification,converted,structural=[read(path)for path in (qualification_path,conversion_path,structural_path)]
    for path,proof in ((qualification_path,qualification),(conversion_path,converted),(structural_path,structural)):
        core.verify_files(path.parent,proof)
    signed_proof(qualification,qualification_path);conversion_proof(converted,conversion_path)
    assert sha(qualification_path)==previous['emitterQualificationSHA256']==recipe['emitterQualificationSHA256']==plan['qualificationSHA256']==old['signedDivMemory32Extension']['qualificationSHA256']
    assert sha(conversion_path)==previous['capturedConversionQualificationSHA256']==recipe['capturedConversionQualificationSHA256']==plan['capturedConversionQualificationSHA256']==old['capturedPackedIntFloatExtension']['qualificationSHA256']
    assert sha(structural_path)==recipe['parentStructuralQualificationSHA256']==plan['structuralQualificationSHA256']
    assert structural['status']=='BATCH_ROUTING_AND_ARM64_COMPILE_CHECKED_BODY_BEHAVIOR_UNQUALIFIED'
    assert structural['preparationReceiptSHA256']==sha(parent/'receipt.json')
    actual=read(capture/'receipt.json');core.verify_files(capture,actual)
    assert actual['stage']=='complete' and actual['status']=='BOUNDED_ORIGINAL_GTA_BATCH_OBSERVED_NOT_GAMEPLAY'
    assert sha(capture/'receipt.json')==plan['captureReceiptSHA256']==recipe['captureReceiptSHA256']
    assert actual['preparedReceiptSHA256']==sha(parent/'receipt.json') and actual['manifestSHA256']==previous['manifestSHA256']
    raw=actual['result'];assert raw==read(capture/'reentry.stdout')
    assert raw['status']==10 and raw['stopAddress']==raw['resumeAddress']==raw['stopTarget']==hex(PC)
    assert not raw['interpreterInstructions'] and not raw['apiTraceTruncated'] and len(raw['apiTrace'])==35459
    assert actual['apiDispatchDelta']==7 and actual['comparison']['allPriorAPIRecordsCompared']
    ledger=read(plan_dir/'code-provenance.json')
    assert ledger['schema']=='jsnow.actual-object-constructor-capture/1'
    assert ledger['objectConstructorAddress']==plan['objectConstructorAddress']==hex(PC)
    assert ledger['objectConstructorBytes']==plan['objectConstructorBytes']=='48895c2408'
    assert ledger['capturedBodyInstructions']==plan['capturedBodyInstructions']==30
    assert ledger['capturedBodyBytes']==plan['capturedBodyBytes']==104 and ledger['capturedBodyEnd']=='return'
    assert ledger['directCalleeAddress']==plan['directCalleeAddress']=='0x140a53224'
    assert ledger['capturedCalleeInstructions']==plan['capturedCalleeInstructions']==38
    assert ledger['capturedCalleeBytes']==plan['capturedCalleeBytes']==137 and ledger['capturedCalleeEnd']=='return'
    assert ledger['maximumObjectAccessEndOffsetExclusive']==plan['maximumObjectAccessEndOffsetExclusive']==0x66
    assert len(ledger['memoryAccessCandidates'])==29
    assert {tag:sum(row['body']==tag for row in ledger['memoryAccessCandidates'])for tag in ('constructor','direct-callee')}=={'constructor':18,'direct-callee':11}
    assert ledger['runtimePermittedReadsAndWritesRequired'] and plan['runtimePermittedReadsAndWritesRequired']
    assert ledger['observedObjectFields']==plan['observedObjectFields']
    assert ledger['unobservedDependencies']==plan['unobservedDependencies']==recipe['unobservedDependencies']
    assert ledger['requiredDependencyStops']==plan['requiredDependencyStops']==recipe['requiredDependencyStops']
    assert ledger['missingDependencyValuesInferred'] is False and plan['missingDependencyValuesInferred'] is False
    missing_callee=new['operations'][str(0x1091658)]
    assert missing_callee.get('control')=='unsupported' and missing_callee.get('codeWindowRequired')
    assert not missing_callee.get('special') and not missing_callee['successors']
    assert ledger['inheritedExtensions']=={name:old[name]for name in EXTENSIONS}
    placeholder=old['operations'][str(PC-IMAGE)]
    assert placeholder==ledger['oldUnsupportedPlaceholder']
    assert placeholder==dict(opcode=0,kind=0,length=1,bytes='56',control='unsupported',successors=[],codeWindowRequired=True)
    assert ledger['missingCurrentWindowPlaceholder'] and not ledger['priorSupportedBodyReplaced']
    assert not ledger['callerReturnInferred'] and ledger['callerReturnCorroborated']
    assert ledger['actualCallerReturn']=='0x1405c5ee2' and ledger['callerReturnStackOffset']==0
    caller=ledger['guardedCaller']
    assert caller['address']=='0x1405c5edd' and caller['bytes']=='e86ec54800'
    assert caller['target']==hex(PC) and caller['returnAddress']=='0x1405c5ee2'
    old_call=old['operations'][str(0x5c5edd)]
    assert old_call['control']=='call' and old_call['callTarget']==PC-IMAGE and old_call['length']==5
    assert old_call['bytes']==old_call['guardExpectedBytes']==caller['bytes']
    for tag,count,size in (('constructor',30,104),('direct-callee',38,137)):
        rows=[row for row in ledger['instructions']if row['body']==tag]
        assert len(rows)==count and sum(row['decoded']['length']for row in rows)==size
        assert rows[-1]['bytes']=='c3'
    changes=[int(address)for address,op in old['operations'].items()if semantic(op)!=semantic(new['operations'][address])]
    assert sorted(changes)==sorted(recipe['replacedCoverageStops']) and PC-IMAGE in changes
    assert all(old['operations'][str(address)].get('control')=='unsupported' and
        (old['operations'][str(address)].get('codeWindowRequired')or old['operations'][str(address)].get('codeWindowBoundary'))for address in changes)
    inherited=[int(address)for address,op in old['operations'].items()if op.get('preparationScopeStop')]
    assert len(inherited)==10 and sorted(inherited)==recipe['inheritedExplicitStops']
    assert all(semantic(old['operations'][str(address)])==semantic(new['operations'][str(address)])for address in inherited)
    added=sorted(set(map(int,new['operations']))-set(map(int,old['operations'])))
    assert added==recipe['newOperationRVAs']
    groups,prior_groups=[read(path/'layout.json')['groups']for path in (candidate,parent)]
    assert groups[:len(prior_groups)]==prior_groups
    owners={address:group for group,members in enumerate(groups)for address in members}
    assert len(owners)==sum(map(len,groups))==len(new['operations'])
    old_supported_bodies=0
    for group,addresses in enumerate(prior_groups):
        before_path=parent/'prepared'/f'PreparedGroup-{group}.c';after_path=candidate/'prepared'/before_path.name
        assert sha(before_path)==old['translationUnits'][before_path.name]
        assert sha(after_path)==new['translationUnits'][after_path.name]
        before_sections,after_sections=sections(before_path.read_text()),sections(after_path.read_text())
        assert set(before_sections)==set(after_sections)==set(addresses)
        for address in addresses:
            if old['operations'][str(address)].get('control')!='unsupported':
                assert semantic(old['operations'][str(address)])==semantic(new['operations'][str(address)])
                assert before_sections[address]==after_sections[address],hex(address)
                old_supported_bodies+=1
    old_functions=core.functions((parent/'prepared/PreparedProgram.c').read_text())
    new_functions=core.functions((candidate/'prepared/PreparedProgram.c').read_text())
    assert all(new_functions.get(name)==body for name,body in old_functions.items())
    windows=read(candidate/'execution-windows.json')
    assert windows==read(plan_dir/'execution-windows.json') and len(windows)<=512
    starts=[window['rva']for window in windows];spans=[bytes.fromhex(window['hex'])for window in windows]
    assert sum(map(len,spans))<=2097152
    supported=[];unsupported=[]
    for address in sorted(set(added)|set(changes)):
        operation=new['operations'][str(address)]
        if operation.get('control')=='unsupported':
            unsupported.append(dict(rva=address,bytes=operation['bytes'],missingCapturedWindow=bool(operation.get('codeWindowRequired')),
                explicitScopeStop=bool(operation.get('preparationScopeStop'))));continue
        expected=bytes.fromhex(operation['bytes'])
        assert len(expected)==operation['length'] and operation['guardExpectedBytes']==operation['bytes']
        index=bisect_right(starts,address)-1
        assert index>=0 and address+len(expected)<=starts[index]+len(spans[index])
        assert spans[index][address-starts[index]:address-starts[index]+len(expected)]==expected
        assert operation['codeWindowSHA256']==hashlib.sha256(spans[index]).hexdigest();supported.append(address)

    # Reconstruct the 68 exact instruction sections from independently decoded
    # capture metadata, not candidate-selected operand registers/displacements.
    compiler=BASE/'constructor-complete-profile-design-v1/compiler-tree/jsnow/Compiler'
    assert all(sha(compiler/Path(name).name)==digest for name,digest in old['sourceSHA256'].items()
        if name.startswith('jsnow/Compiler/')and (compiler/Path(name).name).is_file())
    sys.path.insert(0,str(compiler))
    from CompileBlocks import C,compile_block,is_branch
    from PrepareInstructions import special_instruction
    generated_bodies=[];body_controls=[]
    for row in ledger['instructions']:
        at=int(row['address'],16);rva=at-IMAGE;operation=new['operations'][str(rva)]
        decoded=dict(row['decoded'],bytes=row['bytes'])
        assert decoded['bytes']==operation['bytes']==operation['guardExpectedBytes']
        assert all(operation[key]==value for key,value in decoded.items())
        assert operation.get('control')not in ('unsupported','indirect-call','indirect-jump','import-tail')
        assert not row['instructionEffectsProvenExecuted']
        group=owners[rva];unit=candidate/'prepared'/f'PreparedGroup-{group}.c'
        assert sha(unit)==new['translationUnits'][unit.name]
        body=sections(unit.read_text())[rva]
        expected=['if(!jn_prepared_budget(cpu,1))return 0;',
            'static const uint8_t expected[]={'+','.join(map(str,bytes.fromhex(row['bytes'])))+'};',
            f'if(!jn_prepared_instruction_guard_expected(cpu,{C(at)},{decoded["length"]},expected))return 0;']
        effect=special_instruction(decoded,at);helper=None
        assert decoded['allowed']or effect is not None
        if effect is not None:
            assert operation['special']==effect
            expected+=normalized('\n'.join(effect))+['if(!jn_prepared_account(cpu,1))return 0;',f'cpu->ip={C(at+decoded["length"])};']
            successor=[rva+decoded['length']]
        elif decoded['opcode']==0xe8:
            assert operation['control']=='call' and decoded['length']==5
            target=rva+decoded['length']+decoded['displacement']
            assert operation['callTarget']==target
            transfer=f'goto prepared_{target:x};'if owners[target]==group else'return 2;'
            expected += [f'if(!jn_prepared_stack_call(cpu,{C(IMAGE+target)},{C(at+decoded["length"])}))return 0;',
                'if(!jn_prepared_account(cpu,1))return 0;',transfer]
            successor=[target,rva+decoded['length']]
        elif 0x50<=decoded['opcode']<=0x5f:
            control='pop'if decoded['opcode']>=0x58 else'push'
            assert operation['control']==control
            argument=f'cpu->reg[{decoded["reg"]}]'if control=='push'else str(decoded['reg'])
            expected += [f'if(!jn_prepared_stack_{control}(cpu,{argument}) || !jn_prepared_account(cpu,1))return 0;',
                f'cpu->ip={C(at+decoded["length"])};']
            successor=[rva+decoded['length']]
        elif decoded['opcode']==0xc3:
            assert operation['control']=='return'
            expected+=['if(!jn_prepared_stack_return(cpu) || !jn_prepared_account(cpu,1))return 0;','goto prepared_dispatch;'];successor=[]
        else:
            assert 'special'not in operation and 'control'not in operation
            successor=[rva+decoded['length']]
            if is_branch(decoded):
                successor=[rva+decoded['length']+decoded['displacement']]
                if decoded['opcode']not in (0xe9,0xeb):successor.append(rva+decoded['length'])
            name=f'prepared_{rva:x}'
            compiled=compile_block(dict(address=at,code=row['bytes'],operations=[decoded]),name,1)
            compiled=compiled[:compiled.index(f'static unsigned batch_{name}(')].replace('PCAotReplayState','JNPreparedCPU')
            compiled=compiled.split('static inline __attribute__((always_inline)) int fixed_',1)[0]
            compiled=compiled.replace('static inline __attribute__((always_inline)) int block_','static __attribute__((noinline)) int block_')
            helper=core.functions(compiled)[f'block_{name}']
            assert new_functions[f'block_{name}']==helper
            assert core.functions(unit.read_text())[f'block_{name}']==helper
            expected += [f'int accepted=block_{name}(cpu);','if(!jn_prepared_account(cpu,cpu->completed) || !accepted)return 0;']
        assert operation['successors']==successor
        for target in successor:
            transfer=f'goto prepared_{target:x};'if owners[target]==group else'return 2;'
            expected.append(f'if(cpu->ip=={C(IMAGE+target)}){transfer}')
        expected+=['return 0;','}']
        def matches(text):return normalized(text)==expected
        assert matches(body),hex(at)
        controls={'budget':body.replace(expected[0],''),'guard':body.replace(expected[2],''),
            'byte':body.replace(expected[1],expected[1].replace('{','{255,',1)),
            'account':body.replace('jn_prepared_account(cpu,','jn_prepared_rejected_account(cpu,'),
            'effect':body.replace(expected[3],'return 0;')}
        if decoded['opcode']==0xe8:
            controls['call-target']=body.replace(C(IMAGE+operation['callTarget']),C(IMAGE+operation['callTarget']+1))
            controls['call-return']=body.replace(C(at+decoded['length']),C(at+decoded['length']+1))
        if decoded['opcode']in (0xe9,0xeb):
            controls['invented-unconditional-fallthrough']=body.replace('return 0;\n}',f'if(cpu->ip=={C(at+decoded["length"])})return 2;\nreturn 0;\n}}')
        if successor:
            controls['successor']=body.replace(f'if(cpu->ip=={C(IMAGE+successor[0])})',f'if(cpu->ip=={C(IMAGE+successor[0]+1)})')
        else:controls['return-target']=body.replace('goto prepared_dispatch;','return 2;')
        for label,damaged in controls.items():
            assert damaged!=body and not matches(damaged),(hex(at),label)
            body_controls.append(dict(address=hex(at),mutation=label))
        if helper:
            damaged=helper.replace('{','{ return 0;',1)
            assert damaged!=helper and new_functions[f'block_prepared_{rva:x}']!=damaged
            body_controls.append(dict(address=hex(at),mutation='scalar-helper-body'))
        generated_bodies.append(dict(address=hex(at),bytes=row['bytes'],unit=unit.name,unitSHA256=sha(unit),
            body=row['body'],metadataComparedToIndependentCapturedDecode=True,frozenScalarHelperCompared=helper is not None))
    assert len(generated_bodies)==68
    sources=[Path(__file__),ROOT/'Scripts/check_jsnow_constructor_batch_model.py',ROOT/'Scripts/compare_jsnow_stable_indexed_progress.py',
        ROOT/'Scripts/prepare_jsnow_signed_div_memory_batch.py',ROOT/'Scripts/prepare_jsnow_object_constructor_batch_v3.py']
    inputs=[path/'prepared/manifest.json'for path in (parent,candidate)]+[parent/'receipt.json',candidate/'receipt.json',
        plan_dir/'receipt.json',plan_dir/'code-provenance.json',qualification_path,conversion_path,structural_path,capture/'receipt.json',
        GUARD_DIAGNOSIS,failed_path/'receipt.json',failed_path/'prepared/manifest.json',failure_path,failed_auditor]
    report=dict(status='BATCH_COVERAGE_PRIOR_SEMANTICS_AND_GUARDED_BYTES_AUDITED_NOT_RUNTIME_QUALIFIED',
        sourceSHA256={str(path.relative_to(ROOT)):sha(path)for path in sources},evidenceSHA256={str(path.relative_to(ROOT)):sha(path)for path in inputs},
        priorOperations=len(old['operations']),currentOperations=len(new['operations']),newOperations=len(added),changedOldUnsupportedStops=len(changes),
        changedStopsNowSupported=sum(new['operations'][str(address)].get('control')!='unsupported'for address in changes),
        priorSupportedOperationSemanticsUnchanged=True,priorOriginalGuardsMadeExplicit=[],inheritedExplicitStopsPreserved=10,
        priorSupportedBodiesByteCompared=old_supported_bodies,priorScalarFunctionsByteCompared=len(old_functions),
        supportedNewOrChangedInstructions=len(supported),newOrChangedExplicitUnsupported=unsupported,
        inheritedExtensionMetadataByteIdentical=True,inheritedExtensionCount=7,
        originalGuardRepresentationsRetained=guard_records,originalGuardSeamControls=guard_controls,
        exactPriorOriginalGuardsPreservedBeforeEmission=True,guardRepresentationDiagnosisSHA256=sha(GUARD_DIAGNOSIS),
        auditorCorrectionOnly=True,unconditionalBranchHasNoFallthrough=True,
        priorAuditorFailureSHA256=sha(failure_path),candidateRegenerated=False,
        capturedObjectConstructorInstructions=30,capturedObjectConstructorBytes=104,
        capturedDirectCalleeInstructions=38,capturedDirectCalleeBytes=137,
        generatedObjectConstructorBodies=generated_bodies,generatedBodyCorruptionsRejected=body_controls,
        scalarBodyMetadataBoundToIndependentCapturedDecode=True,unchangedFrozenScalarLoweringCompared=True,
        unobservedDependencies=ledger['unobservedDependencies'],requiredDependencyStops=ledger['requiredDependencyStops'],
        missingDependencyValuesInferred=False,existingCheckedFPDataReadUnchanged=True,
        formerFrontierCoverage=[dict(rva=row['rva'],supported=new['operations'][str(row['rva'])].get('control')!='unsupported')for row in read(plan_dir/'frontiers.json')],
        oldRootListPreserved=True,maximumStaticInstructions=131072,remainingStaticHeadroom=131072-len(new['operations']),
        runtimeChanged=False,instructionEmitterChanged=False,guestExecuted=False,compilerInvoked=False,nativeCompilerInvoked=False,
        frozenSourceLoweringInvoked=True,newInstructionBehaviorIndependentlyQualified=False,wholeNewCallerBehaviorQualified=False,
        wholeWindowsOracle=False,gameFrameProduced=False,phoneUsed=False)
    output.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({key:value for key,value in report.items()if key not in
        ('sourceSHA256','evidenceSHA256','newOrChangedExplicitUnsupported','generatedObjectConstructorBodies','generatedBodyCorruptionsRejected')},indent=2))


if __name__=='__main__':main()

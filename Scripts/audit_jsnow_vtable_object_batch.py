#!/usr/bin/env python3
"""Audit exact captured vtable-object coverage, unchanged prior bodies and the qualified offline profile."""
import argparse
from bisect import bisect_right
import hashlib
import json
from pathlib import Path
import sys

sys.dont_write_bytecode=True
import check_jsnow_constructor_batch_model as core
from compare_jsnow_stable_indexed_progress import sections
from prepare_jsnow_signed_div_memory_batch import signed_proof,conversion_proof
from prepare_jsnow_object_constructor_batch_v3 import ORIGINAL_GUARD_FORMS,GUARD_DIAGNOSIS
from plan_jsnow_stopped_vtable_object import inherited_transfer,sqrt_proof,window_profile,validate_windows,PROFILE_METADATA,PROFILE_SOURCE,CAPACITY_SOURCE,ALL_EXTENSIONS,FORMS,ORIGINAL_CONTEXT,ORIGINAL_CAPTURE,SQRT_SOURCE

ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha
IMAGE,PC=0x140000000,0x140bc48a0
CONTINUATIONS=(0x140aa301c,0x140aa3031) # Already inherited; never added by this batch.


def semantic(operation):return {key:value for key,value in operation.items()if key!='codeWindowSHA256'}

def normalized(text):return [line.strip()for line in text.splitlines()if line.strip()]


def return_catalog(previous,current,entry):
    """Bind metadata and the actual compiled entry array to the unchanged inherited catalog."""
    assert previous==sorted(set(previous)) and all(at in previous for at in CONTINUATIONS)
    expected=previous
    assert current==expected and len(current)==len(previous)
    declaration='const uint64_t jn_prepared_return_sites[]={'+','.join(f'UINT64_C({at})'for at in expected)+'};'
    count=f'const size_t jn_prepared_return_site_count={len(expected)};'
    assert entry.count(declaration)==entry.count(count)==1
    return declaration,count


def return_catalog_controls(previous,current,entry):
    declaration,count=return_catalog(previous,current,entry)
    rejected=[]
    cases=[('missing-first-call', [at for at in current if at!=CONTINUATIONS[0]],entry),
        ('missing-second-call',[at for at in current if at!=CONTINUATIONS[1]],entry),
        ('missing-old-return',[at for at in current if at!=previous[0]],entry),
        ('extra-declared-target',sorted(current+[0x1417f80e0]),entry),
        ('duplicate-return',current+[CONTINUATIONS[0]],entry),
        ('reordered-catalog',list(reversed(current)),entry),
        ('compiled-call-continuation',current,entry.replace(f'UINT64_C({CONTINUATIONS[0]})',f'UINT64_C({CONTINUATIONS[0]+1})')),
        ('compiled-count',current,entry.replace(count,f'const size_t jn_prepared_return_site_count={len(current)-1};')),
        ('compiled-array-absent',current,entry.replace(declaration,''))]
    for name,catalog,source in cases:
        assert catalog!=current or source!=entry
        try:return_catalog(previous,catalog,source)
        except (AssertionError,KeyError,ValueError,TypeError):rejected.append(name)
        else:raise AssertionError('corrupt ordinary return catalog accepted: '+name)
    return rejected


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('candidate','plan','output'):parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args()
    candidate,plan_dir,output=[getattr(args,name).resolve()for name in ('candidate','plan','output')]
    for path in (candidate,plan_dir,output):path.relative_to(BASE)
    assert output.parent==BASE and not output.exists()
    protected=(candidate,plan_dir,BASE/'registry-runtime-v2',BASE/'gta-observed-scalar-object-code-v1',
        BASE/'gta-scalar-object-startup-v2',BASE/'declared-ret-transfer-qualified-v1',BASE/'local-source-v1',ORIGINAL_CONTEXT,ORIGINAL_CAPTURE)
    assert all(output!=path and path not in output.parents for path in protected)
    recipe,plan=read(candidate/'receipt.json'),read(plan_dir/'receipt.json')
    core.verify_files(candidate,recipe);core.verify_files(plan_dir,plan)
    assert recipe['status']=='CURRENT_CAPTURED_FRONTIERS_PRODUCTION_GRAPH_PREPARED_NOT_QUALIFIED_OR_EXECUTED'
    assert plan['status']=='CURRENT_PARENT_CAPTURED_FRONTIERS_REBASED_NOT_PREPARED_OR_EXECUTED'
    assert plan['schema']=='jsnow.actual-vtable-object-plan/1' and plan['comparisonValidatedAsSerializedJSON']
    assert plan['selectedCapturedPages']==1 and plan['newCapturedBytes']==26 and plan['priorWindowsByteIdentical'] and not plan['windowsByteIdentical']
    for record in (recipe,plan):
        assert all(sha(ROOT/name)==value for name,value in record['sourceSHA256'].items())
        assert all(sha(ROOT/name)==value for name,value in record['evidenceSHA256'].items())
    parent=Path(plan['planningParentPath']).resolve();parent.relative_to(BASE)
    assert parent==BASE/'gta-observed-scalar-object-code-v1'
    previous=read(parent/'receipt.json');core.verify_files(parent,previous)
    assert recipe['previousPreparationReceiptSHA256']==plan['previousPreparationReceiptSHA256']==sha(parent/'receipt.json')
    assert recipe['planningReceiptSHA256']==sha(plan_dir/'receipt.json')
    assert Path(recipe['planningPath']).resolve()==plan_dir and Path(recipe['preparationParentPath']).resolve()==parent
    old,new=[read(path/'prepared/manifest.json')for path in (parent,candidate)]
    assert sha(parent/'prepared/manifest.json')==previous['manifestSHA256']==plan['manifestSHA256']
    assert sha(candidate/'prepared/manifest.json')==recipe['manifestSHA256']
    profile_path=Path(recipe['windowProfileProofPath']).resolve();profile=read(profile_path)
    assert profile_path.parent not in output.parents and output!=profile_path.parent
    compiler_tree=window_profile(profile,profile_path,old)
    assert sha(profile_path)==recipe['windowProfileProofSHA256']==plan['windowProfileProofSHA256']
    assert Path(recipe['compilerTree']).resolve()==Path(plan['compilerTree']).resolve()==compiler_tree
    assert new['sourceSHA256']==dict(old['sourceSHA256'],**{'jsnow/Compiler/PreparePE.py':sha(compiler_tree/'jsnow/Compiler/PreparePE.py')})
    assert new['binaryAssets']==old['binaryAssets'] and new['boundedInitializerWindowsProfile']==PROFILE_METADATA
    assert new['additionalInitializerWindowProfile']==old['additionalInitializerWindowProfile']
    assert new['constructorIntakeStaticProfile']==dict(old['constructorIntakeStaticProfile'],maximumWindows=1024)
    assert new['inputSHA256']==old['inputSHA256']==plan['originalInputSHA256']
    assert new['executionEntryRoots']==old['executionEntryRoots']==read(plan_dir/'execution-entry-roots.json')
    assert new['returnSites']==old['returnSites']
    entry_path=candidate/'prepared/PreparedEntry.c'
    assert sha(entry_path)==new['translationUnits'][entry_path.name]
    catalog_controls=return_catalog_controls(old['returnSites'],new['returnSites'],entry_path.read_text())
    assert new['maximumStaticInstructions']==old['maximumStaticInstructions']==131072
    assert recipe['specificCapturedVtableObjectOnly'] and recipe['capturedVtableObjectInstructions']==8 and recipe['capturedVtableObjectBytes']==26
    assert recipe['instructionEmittersChanged'] is False and recipe['emitterScopesChanged'] is False
    assert recipe['existingCompilerSourcesChanged'] and recipe['compilerPreparationProfileChanged'] and recipe['onlyPreparePECompilerSourceChanged']
    assert not recipe['runtimeChanged'] and recipe['globalReturnSitesByteIdentical'] is True
    assert recipe['ordinaryCallContinuationsAdded']==[] and recipe['ordinaryReturnCatalogGrowthOnly'] is False
    assert recipe['priorOriginalGuardsMadeExplicit']==[] and recipe['exactPriorOriginalGuardsPreservedBeforeEmission']
    diagnosis=read(GUARD_DIAGNOSIS)
    assert recipe['guardRepresentationDiagnosisSHA256']==sha(GUARD_DIAGNOSIS)
    assert len(recipe['originalGuardRepresentationsRetained'])==4
    for row in diagnosis['rows']:
        key=str(row['rva'])
        assert row['rva']in ORIGINAL_GUARD_FORMS and old['operations'][key]==new['operations'][key]==row['old']
        assert row['old']['bytes']==ORIGINAL_GUARD_FORMS[row['rva']] and 'guardExpectedBytes'not in row['old']
    for name in ALL_EXTENSIONS:assert new[name]==old[name]
    assert recipe['inheritedExtensionMetadata']=={name:old[name]for name in ALL_EXTENSIONS}
    qualification_path=Path(recipe['emitterQualificationPath']).resolve()
    conversion_path=Path(recipe['capturedConversionQualificationPath']).resolve()
    structural_path=Path(recipe['parentStructuralQualificationPath']).resolve()
    transfer_path=Path(recipe['declaredReturnQualificationPath']).resolve()
    sqrt_path=Path(recipe['sqrtQualificationPath']).resolve()
    for path in (qualification_path,conversion_path,structural_path,transfer_path,sqrt_path):path.relative_to(BASE)
    assert all(path.parent not in output.parents for path in (qualification_path,conversion_path,structural_path,transfer_path,sqrt_path))
    qualification,conversion,structural=[read(path)for path in (qualification_path,conversion_path,structural_path)]
    signed_proof(qualification,qualification_path);conversion_proof(conversion,conversion_path)
    core.verify_files(structural_path.parent,structural)
    assert structural['status']=='BATCH_ROUTING_AND_ARM64_COMPILE_CHECKED_BODY_BEHAVIOR_UNQUALIFIED'
    assert structural['preparationReceiptSHA256']==sha(parent/'receipt.json')
    assert recipe['emitterQualificationSHA256']==plan['qualificationSHA256']==sha(qualification_path)
    assert recipe['capturedConversionQualificationSHA256']==plan['capturedConversionQualificationSHA256']==sha(conversion_path)
    assert plan['structuralQualificationSHA256']==sha(structural_path)
    capture=Path(plan['capturePath']).resolve()
    assert capture==BASE/'gta-scalar-object-startup-v2'
    actual=read(capture/'receipt.json');core.verify_files(capture,actual)
    assert actual['stage']=='complete' and actual['status']=='BOUNDED_ORIGINAL_GTA_BATCH_OBSERVED_NOT_GAMEPLAY'
    assert actual['preparedReceiptSHA256']==sha(parent/'receipt.json') and actual['manifestSHA256']==previous['manifestSHA256']
    assert sha(capture/'receipt.json')==plan['captureReceiptSHA256']==recipe['captureReceiptSHA256']
    raw=read(capture/'reentry.stdout');assert raw==actual['result']
    assert len(raw['apiTrace'])==36719 and actual['apiDispatchDelta']==139
    assert raw['status']==10 and raw['stopAddress']==raw['resumeAddress']==raw['stopTarget']==hex(PC)
    assert raw['postStopCodeBandCPUResultAndSnapshotUnchanged']
    responses_path=capture/'post-stop-responses.jsonl'
    requests_path=capture/'post-stop-request-plan.json'
    assert actual['artifactSHA256']['post-stop-responses.jsonl']==sha(responses_path)
    assert actual['artifactSHA256']['post-stop-request-plan.json']==sha(requests_path)
    responses=[json.loads(line)for line in responses_path.read_text().splitlines()]
    requests=read(requests_path)
    assert responses[-1]['closed'] and responses[-1]['cpuResultAndSnapshotUnchanged'] and not responses[-1]['guestExecutionResumed']
    assert requests['actualStop']==PC and not requests['originalGuestResumed'] and not requests['newRuntimePermissionsGranted']
    assert requests['body']['bytes']==26 and requests['body']['end']=='return'
    assert [row['hex']for row in requests['body']['instructions']]==list(FORMS)
    binding=inherited_transfer(old,previous,transfer_path)
    assert binding==recipe['declaredReturnBinding']==plan['declaredReturnBinding']
    assert sha(transfer_path)==recipe['declaredReturnQualificationSHA256']==plan['declaredReturnQualificationSHA256']
    assert new['declaredRetTransferExtension']==recipe['declaredRetTransferExtension']
    assert recipe['inheritedReturnPolicyEvidenceRemainsHistorical'] and plan['inheritedReturnPolicyEvidenceRemainsHistorical']
    sqrt=read(sqrt_path);sqrt_proof(sqrt,sqrt_path)
    assert recipe['sqrtQualificationSHA256']==plan['sqrtQualificationSHA256']==sha(sqrt_path)
    extension=new['capturedSqrtPSExtension']
    assert extension==recipe['capturedSqrtPSExtension']
    assert extension['source']==SQRT_SOURCE and extension['sourceSHA256']==sha(ROOT/SQRT_SOURCE)==sqrt['sourceSHA256'][SQRT_SOURCE]
    assert Path(extension['qualificationPath']).resolve()==sqrt_path and extension['qualificationSHA256']==sha(sqrt_path)
    assert extension==old['capturedSqrtPSExtension']
    ledger=read(plan_dir/'code-provenance.json')
    assert ledger['schema']=='jsnow.actual-vtable-object-capture/1' and ledger['declaredReturnBinding']==binding
    assert ledger['retainedPrefixRecordsCompared']==plan['retainedPrefixRecordsCompared']==36719
    assert ledger['apiDispatchDelta']==plan['apiDispatchDelta']==139
    assert ledger['inheritedExtensions']=={name:old[name]for name in ALL_EXTENSIONS}
    assert [row['bytes']for row in ledger['instructions']]==list(FORMS)
    from jsnow_post_stop_requests import _paired_spans,_captured
    paired=_paired_spans(dict(postStopCodeBand=raw['postStopCodeBand'],responses=responses))
    assert _captured(paired,PC,26).hex()==''.join(FORMS)
    assert ledger['snapshot']==raw['sliceSamples'][-1]
    assert ledger['snapshot']['registers'][1]=='0x142695a10' and ledger['snapshot']['registers'][4]=='0x7000fec8'
    assert ledger['actualCallerReturnObserved'] is True and ledger['actualCallerReturn']=='0x1408158b6'
    assert ledger['callerReturnAlreadyDeclared'] and ledger['callerReturnStackOffset']==64
    stack=ledger['snapshot']['stackMemory'];sp=int(ledger['snapshot']['registers'][4],16);offset=sp-int(stack['address'],16);stack_bytes=bytes.fromhex(stack['hex'])
    assert stack['readable'] and offset==64 and offset<=len(stack_bytes)-8
    assert int.from_bytes(stack_bytes[offset:offset+8],'little')==0x1408158b6 and 0x1408158b6 in old['returnSites']
    caller=old['operations'][str(0x1408158b1-IMAGE)]
    assert caller['control']=='call' and caller['callTarget']==PC-IMAGE and caller['bytes']==caller['guardExpectedBytes']=='e8eaef3a00'
    assert ledger['calculatedResultInvented'] is False
    destination=_captured(paired,0x142695a10,0x24)
    assert len(destination)==0x24 and not any(destination)
    assert ledger['capturedDestination']==dict(address='0x142695a10',bytes=destination.hex(),widthBytes=0x24,pairedCurrentBytes=True)
    assert ledger['addressReference']==dict(source=hex(PC),target='0x141a62080',dereferencedByLEA=False)
    assert ledger['instructions'][0]['address']==hex(PC) and ledger['instructions'][0]['provenReached']
    assert all(not row['provenReached']for row in ledger['instructions'][1:])
    assert ledger['ordinaryReturnCatalogByteIdentical'] and ledger['priorWindowsByteIdentical']
    placeholder=old['operations'][str(PC-IMAGE)]
    assert placeholder==ledger['oldUnsupportedPlaceholder']
    assert placeholder==dict(opcode=0,kind=0,length=1,bytes='c6',control='unsupported',successors=[],codeWindowRequired=True)
    assert placeholder['control']=='unsupported' and not placeholder.get('preparationScopeStop')
    changes=[int(address)for address,operation in old['operations'].items()if semantic(operation)!=semantic(new['operations'][address])]
    added=sorted(set(map(int,new['operations']))-set(map(int,old['operations'])))
    assert changes==recipe['replacedCoverageStops']==[PC-IMAGE]
    assert recipe['admittedExistingUnsupportedStops']==recipe['newlyQualifiedSemanticStops']==[]
    expected_added=sorted(int(row['address'],16)-IMAGE for row in ledger['instructions'][1:])
    assert added==recipe['newOperationRVAs']==expected_added and len(added)==7
    assert len(new['operations'])==len(old['operations'])+7<=131072
    inherited=[int(address)for address,op in old['operations'].items()if op.get('preparationScopeStop')]
    assert len(inherited)==10 and sorted(inherited)==recipe['inheritedExplicitStops']
    assert all(semantic(old['operations'][str(at)])==semantic(new['operations'][str(at)])for at in inherited)
    groups, prior_groups = [read(path / 'layout.json')['groups'] for path in (candidate, parent)]
    assert groups[:len(prior_groups)] == prior_groups
    owners = {at: group for group, members in enumerate(groups) for at in members}
    assert len(owners) == sum(map(len, groups)) == len(new['operations'])
    old_supported = 0
    for group, addresses in enumerate(prior_groups):
        paths = [path / 'prepared' / f'PreparedGroup-{group}.c' for path in (parent, candidate)]
        assert sha(paths[0]) == old['translationUnits'][paths[0].name] and sha(paths[1]) == new['translationUnits'][paths[1].name]
        before, after = [sections(path.read_text()) for path in paths]
        assert set(before) == set(after) == set(addresses)
        for at in addresses:
            if at != PC-IMAGE:
                assert old['operations'][str(at)] == new['operations'][str(at)],hex(at)
                assert before[at] == after[at],hex(at)
                if old['operations'][str(at)].get('control') != 'unsupported':
                    old_supported += 1
    old_functions = core.functions((parent / 'prepared/PreparedProgram.c').read_text())
    new_functions = core.functions((candidate / 'prepared/PreparedProgram.c').read_text())
    assert all(new_functions.get(name) == body for name, body in old_functions.items())
    # Header compatibility is required for reuse of previously compiled objects.
    for path in (parent / 'prepared').glob('*.h'):
        assert (candidate / 'prepared' / path.name).read_bytes() == path.read_bytes()
    windows=read(candidate/'execution-windows.json');prior_windows=read(parent/'execution-windows.json')
    assert windows==read(plan_dir/'execution-windows.json') and len(windows)==514
    assert [row for row in windows if row['rva']!=PC-IMAGE]==prior_windows
    assert windows==sorted(windows,key=lambda row:row['rva'])
    assert len(prior_windows)==513 and sum(len(bytes.fromhex(w['hex']))for w in windows)==1695927
    assert ledger['instructionRows']==[dict(rva=int(row['address'],16)-IMAGE,bytes=row['bytes'])for row in ledger['instructions']]
    compiler=compiler_tree/'jsnow/Compiler'
    assert all(sha(compiler/Path(name).name)==digest for name,digest in old['sourceSHA256'].items() if name.startswith('jsnow/Compiler/') and name!='jsnow/Compiler/PreparePE.py')
    sys.path.insert(0,str(compiler))
    from plan_jsnow_captured_frontiers import production_pe_type
    original=Path(recipe['originalInputPath']).resolve();original.relative_to(BASE)
    assert sha(original)==old['inputSHA256']
    pe=production_pe_type()(original.read_bytes(),backend_imports=True,large_image=True,allow_exports=False)
    sources=[(row['rva'],bytes.fromhex(row['hex']))for row in prior_windows]+[(PC-IMAGE,bytes.fromhex(''.join(FORMS)))]
    geometry=validate_windows(pe,sources,old['operations'],windows,prior_windows,plan['provenanceSHA256'])
    assert geometry==plan['windowGeometry']
    # These shallow controls retain the large operation map and old window hex strings.
    unchanged=core.encoded(windows);window_controls=[]
    new_index=next(i for i,row in enumerate(windows)if row['rva']==PC-IMAGE)
    corruptions={
        'missing-new':windows[:new_index]+windows[new_index+1:],
        'extra-window':windows+[dict(windows[-1],rva=windows[-1]['rva']+4096)],
        'new-byte':windows[:new_index]+[dict(windows[new_index],hex='00'+windows[new_index]['hex'][2:])]+windows[new_index+1:],
        'new-span-cut':windows[:new_index]+[dict(windows[new_index],hex=windows[new_index]['hex'][:-2])]+windows[new_index+1:],
        'new-provenance':windows[:new_index]+[dict(windows[new_index],provenanceSHA256='0'*64)]+windows[new_index+1:],
        'old-provenance':[dict(windows[0],provenanceSHA256='0'*64)]+windows[1:],
        'old-byte':[dict(windows[0],hex='00'+windows[0]['hex'][2:])]+windows[1:],
        'window-order':list(reversed(windows))}
    for label,damaged in corruptions.items():
        assert damaged!=windows
        try:validate_windows(pe,sources,old['operations'],damaged,prior_windows,plan['provenanceSHA256'])
        except (AssertionError,ValueError,KeyError,TypeError):window_controls.append(label)
        else:raise AssertionError('damaged windows accepted: '+label)
        assert core.encoded(windows)==unchanged
    from jsnow_post_stop_requests import _StreamDecoder
    decoder=_StreamDecoder()
    try:
        cursor=PC
        for row,form in zip(ledger['instructions'],FORMS,strict=True):
            decoded=decoder.one(_captured(paired,cursor,15));decoded['bytes']=form
            assert row['address']==hex(cursor) and row['bytes']==form and row['decoded']==decoded
            assert decoded['opcode']in(0x8d,0x89,0x33,0x8b,0xc3) and decoded['ripRelative']==(cursor==PC)
            if cursor==PC:assert cursor+decoded['length']+decoded['displacement']==0x141a62080
            assert (decoded['opcode']==0xc3)==(cursor==PC+25)
            cursor+=decoded['length']
        assert cursor==PC+26
    finally:decoder.close()
    from CompileBlocks import C,compile_block,is_branch
    import PrepareInstructions as pi
    special_instruction=pi.special_instruction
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
    assert len(generated_bodies)==8
    sources=[Path(__file__),ROOT/'Scripts/prepare_jsnow_vtable_object_batch.py',
        ROOT/'Scripts/plan_jsnow_stopped_vtable_object.py',ROOT/SQRT_SOURCE,ROOT/'Scripts/check_jsnow_packed_sqrt.py',
        ROOT/PROFILE_SOURCE,ROOT/CAPACITY_SOURCE,ROOT/'Scripts/check_jsnow_constructor_batch_model.py',ROOT/'Scripts/compare_jsnow_stable_indexed_progress.py',
        ROOT/'Scripts/prepare_jsnow_object_constructor_batch_v3.py',ROOT/'Scripts/jsnow_declared_ret_transfer.py']
    inputs=[path/'prepared/manifest.json'for path in (parent,candidate)]+[parent/'receipt.json',candidate/'receipt.json',
        plan_dir/'receipt.json',plan_dir/'code-provenance.json',plan_dir/'execution-windows.json',qualification_path,conversion_path,
        structural_path,transfer_path,sqrt_path,profile_path,original,capture/'receipt.json',capture/'reentry.stdout',responses_path,requests_path,GUARD_DIAGNOSIS]
    report=dict(status='BATCH_COVERAGE_PRIOR_SEMANTICS_AND_GUARDED_BYTES_AUDITED_NOT_RUNTIME_QUALIFIED',
        sourceSHA256={str(path.relative_to(ROOT)):sha(path)for path in sources},evidenceSHA256={str(path.relative_to(ROOT)):sha(path)for path in inputs},
        priorOperations=len(old['operations']),currentOperations=len(new['operations']),newOperations=7,changedOldUnsupportedStops=1,newlyQualifiedSemanticStops=[],replacedCoverageStops=[PC-IMAGE],
        changedStopsNowSupported=1,priorSupportedOperationSemanticsUnchanged=True,allOtherPriorMetadataAndBodiesByteIdentical=True,priorOriginalGuardsMadeExplicit=[],
        inheritedExplicitStopsPreserved=10,priorSupportedBodiesByteCompared=old_supported,
        priorScalarFunctionsByteCompared=len(old_functions),supportedNewOrChangedInstructions=8,newOrChangedExplicitUnsupported=[],
        inheritedExtensionMetadataByteIdentical=True,inheritedExtensionCount=9,newQualifiedExtensionCount=0,
        exactPriorOriginalGuardsPreservedBeforeEmission=True,ordinaryCallContinuationsAdded=[],
        ordinaryReturnCatalogGrowthOnly=False,globalReturnSitesByteIdentical=True,commonHeadersByteIdentical=True,
        compiledOrdinaryReturnCatalogChecked=True,ordinaryReturnCatalogCorruptionsRejected=catalog_controls,
        inheritedReturnPolicyEvidenceRemainsHistorical=True,declaredReturnQualificationSHA256=sha(transfer_path),
        declaredReturnBindingSHA256=binding['bindingSHA256'],sqrtQualificationSHA256=sha(sqrt_path),
        generatedVtableObjectBodies=generated_bodies,generatedBodyCorruptionsRejected=body_controls,
        capturedVtableObjectInstructions=8,capturedVtableObjectBytes=26,windowsByteIdentical=False,priorWindowsByteIdentical=True,windowGeometry=geometry,windowCorruptionsRejected=window_controls,windowProfileProofSHA256=sha(profile_path),
        formerFrontierCoverage=[dict(rva=PC-IMAGE,supported=True)],oldRootListPreserved=True,
        maximumStaticInstructions=131072,remainingStaticHeadroom=131072-len(new['operations']),
        runtimeChanged=False,instructionEmitterChanged=False,existingCompilerSourcesChanged=True,onlyPreparePECompilerSourceChanged=True,compilerPreparationProfileChanged=True,
        guestExecuted=False,compilerInvoked=False,nativeCompilerInvoked=False,frozenSourceLoweringInvoked=True,
        inheritedExactSqrtInstructionIndependentlyQualified=True,wholeNewCallerBehaviorQualified=False,
        wholeWindowsOracle=False,gameFrameProduced=False,phoneUsed=False)
    window_profile(profile,profile_path,old)
    assert all(sha(ROOT/name)==value for name,value in report['sourceSHA256'].items())
    assert all(sha(ROOT/name)==value for name,value in report['evidenceSHA256'].items())
    output.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(status=report['status'],newOperations=7,generatedBodies=len(generated_bodies),bodyCorruptions=len(body_controls))))


if __name__=='__main__':main()

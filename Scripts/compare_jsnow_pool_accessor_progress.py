"""Bound the actual indexed accessor and preserve all338 earlier API records."""
import copy
from functools import lru_cache
import re
import check_jsnow_constructor_batch_model as core
import compare_jsnow_pool_unlink_progress as parent_module
from compare_jsnow_stable_indexed_progress import sections

ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha


def preparation_model(m):
    old,new,r=m['old'],m['new'],m['recipe'];ledger=m['ledger'];groups=m['groups']
    assert r['status']=='ACTUAL_LIVE_POOL_ACCESSOR_ENTRY_PREPARED_NOT_EXECUTED'and not r.get('failure')
    assert r['captureReceiptSHA256']==m['captureSHA256']and r['previousPreparationReceiptSHA256']==m['priorPreparationSHA256']
    assert r['codeProvenanceSHA256']==m['ledgerSHA256']
    assert ledger==dict(schema='jsnow.original-pool-accessor-captured-code/1',priorPreparationSHA256=m['priorPreparationSHA256'],
        captureSHA256=m['captureSHA256'],addedCheckedCaptures=m['added'],originalInputSHA256=old['inputSHA256'])
    assert old['binaryAssets']==new['binaryAssets']and old['sourceSHA256']==new['sourceSHA256']
    assert new['executionEntryRoots']==m['roots']==old['executionEntryRoots']+m['newRoots']
    assert r['onlyNewEntryRootsAdded']==m['newRoots']
    assert r['liveByteGuardsRequired']and not any(r[k]for k in('activeCompilerChanged','instructionEmittersChanged','runtimeChanged','executionBoundsChanged','originalGamePatched'))
    mutable={'executionEntryRoots','operations','reachableInstructions','unsupportedInstructions','generatedSourceSHA256','executionWindowByteLimit',
        'executionCodeWindows','directFunctionCalls','indirectFunctionCalls','returnSites','nativeDispatchGroups','translationUnits',
        'nativeStateProjection','nativeDispatchLayout'}
    assert set(old)==set(new)
    for key in set(old)-mutable:assert old[key]==new[key],key
    sources=[(w['rva'],bytes.fromhex(w['hex']))for w in m['oldWindows']]+[(w['rva'],bytes.fromhex(w['hex']))for w in m['added']]
    merge=core.validate_merge(sources,old['operations'],m['windows'],m['ledgerSHA256'])
    assert merge['capturedBytes']==r['capturedBytes']==new['executionWindowByteLimit']and merge['windows']==r['windows']
    spans=[(w['rva'],bytes.fromhex(w['hex']))for w in m['windows']]
    assert new['executionCodeWindows']==[dict(rva=at,bytes=len(raw),sha256=core.digest(raw),provenanceSHA256=m['ledgerSHA256'])for at,raw in spans]
    assert all(new['operations'][at]==op for at,op in old['operations'].items())
    changed=[]
    assert r['replacedLiveCoverageStops']==[]
    new_addresses=sorted(set(map(int,new['operations']))-set(map(int,old['operations'])))
    assert new_addresses==r['onlyNewOperationRVAs']==[0x12e1efc,0x12e1eff,0x12e1f04]
    assert [new['operations'][str(at)]['bytes']for at in new_addresses]==['4863c2','488b44c108','c3']
    assert all(m['newFunctions'].get(k)==v for k,v in m['oldFunctions'].items())and m['newFunctions']==m['unitFunctions']
    assert r['priorScalarBodiesPreserved']==len(m['oldFunctions'])
    for at,op in new['operations'].items():
        if 'guardExpectedBytes'not in op:
            assert op==old['operations'].get(at)or op.get('control')=='unsupported';continue
        expected=bytes.fromhex(op['guardExpectedBytes']);address=int(at)
        assert len(expected)==op['length']and core.span_bytes(spans,address,len(expected))==expected
        assert any(lo<=address and address+len(expected)<=lo+len(raw)and core.digest(raw)==op['codeWindowSHA256']for lo,raw in spans)
    fixed=m['fixed'];addresses=sorted(map(int,fixed['operations']));extra=sorted(set(map(int,new['operations']))-set(addresses))
    expected_groups=m['oldGroups']+[new_addresses]
    assert groups==expected_groups and len(groups)==new['nativeDispatchGroups']==27
    assert r['unchangedPriorGroups']==list(range(26))
    assert m['oldGroupHashes']==m['newGroupHashes'][:26]
    assert m['oldGroupHashes'][17:20]==m['newGroupHashes'][17:20]
    owners={at:g for g,items in enumerate(groups)for at in items};order=sorted(owners)
    lo=min(extra)+0x140000000;hi=max(extra)+0x140000000
    assert new['nativeDispatchLayout']==dict(schema='jsnow.appended-accessor-layout/1',layoutSHA256=m['layoutSHA256'],
        basePreparationReceiptSHA256=m['priorPreparationSHA256'],oldGroupsByteIdentical=True,
        unchangedPriorGroups=list(range(26)),newGroup=26,
        outsideAppendedRangeFastPath=dict(minimum=lo,maximum=hi,appendedCount=len(extra)))
    mapping=re.search(r'static const uint16_t jn_prepared_target_groups\[\]=\{([0-9,]+)\};',m['entry']);assert mapping
    assert list(map(int,mapping[1].split(',')))==[owners[at]for at in order]
    key=f'if(cpu->ip>UINT64_C({hi}))group=(low-{len(extra)})/512;'
    assert key in m['entry']and f'else if(cpu->ip<UINT64_C({lo}))group=low/512;'in m['entry']
    assert 'else group=jn_prepared_target_groups[low];'in m['entry']and 'switch(group)'in m['entry']
    for index,at in enumerate(order):
        actual=(index-len(extra))//512 if at+0x140000000>hi else index//512 if at+0x140000000<lo else owners[at]
        assert actual==owners[at]
    targets=re.search(r'const uint64_t jn_prepared_code_targets\[\]=\{([^}]+)\};',m['entry']);assert targets
    assert list(map(int,re.findall(r'UINT64_C\((\d+)\)',targets[1])))==[at+0x140000000 for at in order]
    def execute(text):
        start=text.index('int jn_prepared_execute(JNPreparedCPU *cpu) {');return text[start:text.index('\n}',start)+2]
    prior_bounds=old['nativeDispatchLayout']['outsideAppendedRangeFastPath']
    current_execute=re.sub(r'    static const uint16_t jn_prepared_target_groups\[\]=\{[0-9,]+\};\n','',execute(m['entry']))
    prior_execute=re.sub(r'    static const uint16_t jn_prepared_target_groups\[\]=\{[0-9,]+\};\n','',execute(m['oldEntry']))
    current_execute=current_execute.replace(f'if(cpu->ip>UINT64_C({hi}))group=(low-{len(extra)})/512;',
        f"if(cpu->ip>UINT64_C({prior_bounds['maximum']}))group=(low-{prior_bounds['appendedCount']})/512;")
    current_execute=current_execute.replace(f'else if(cpu->ip<UINT64_C({lo}))group=low/512;',
        f"else if(cpu->ip<UINT64_C({prior_bounds['minimum']}))group=low/512;")
    for g in range(old['nativeDispatchGroups'],new['nativeDispatchGroups']):
        line=f'        case {g}:result=prepared_group_{g}(cpu);break;\n'
        assert current_execute.count(line)==1;current_execute=current_execute.replace(line,'')
    assert current_execute==prior_execute
    allsections=sections(m['program']);assert set(allsections)==set(owners)
    normalize=lambda text:re.sub(r'goto prepared_[0-9a-f]+;','return 2;',text)
    for at,section in sections(m['oldProgram']).items():
        if str(at)not in changed:assert normalize(section)==normalize(allsections[at]),hex(at)

    for g,text in enumerate(m['unitTexts']):
        unit_sections=sections(text);assert set(unit_sections)==set(groups[g])
        for at,section in unit_sections.items():
            assert section==allsections[at]
            for target in re.findall(r'goto prepared_([0-9a-f]+);',section):assert owners[int(target,16)]==g
    assert new['reachableInstructions']==len(new['operations'])<=65536
    return dict(**merge,priorOperationsCompared=len(old['operations']),priorScalarBodiesCompared=len(m['oldFunctions']),
        replacedOnlyActualCoverageStops=changed,unchangedPriorGroups=26,unchangedHotGroups=[17,18,19],
        exactNineByteCaptureBoundToLiveSlot=True,fastLookupRoutesProven=len(order),gameFrameProduced=False)


@lru_cache(maxsize=1)
def load_inputs():
    parent=parent_module.load_inputs();prior=BASE/'gta-pool-unlink-startup-v2';capture=read(prior/'receipt.json');core.verify_files(prior,capture)
    assert capture['status']=='ORIGINAL_GTA_POOL_UNLINK_OBSERVED_NOT_GAMEPLAY'and capture['result']==read(prior/'reentry.stdout')
    assert parent_module.compare(parent,capture,parent['evidence']['manifest'],(prior/'OwnedStartupConsumer.c').read_text())==capture['comparison']
    assert len(capture['result']['apiTrace'])==338 and capture['result']['apiTrace'][-1]['function']=='LeaveCriticalSection'
    result=capture['result'];assert result['status']==6 and result['resumeAddress']=='0x14130621a' and result['stopTarget']=='0x1412e1efc'
    registers=result['sliceSamples'][-1]['registers'];assert registers[:3]==['0x141b4b9f0','0x141f1f4d0','0x4']
    views=result['terminalImageObservation']['windows'];slot=views[2]['window'];target=views[1]['window']
    assert views[2]['requestAdmitted']and slot['readable']and slot['address']=='0x141b4b9f0'
    assert int.from_bytes(bytes.fromhex(slot['hex'])[104:112],'little')==0x1412e1efc
    assert views[1]['requestAdmitted']and target['readable']and target['address']=='0x1412e1efc'and target['bytes']==4096
    assert target['hex'].startswith('4863c2488b44c108c3')
    folder=BASE/'gta-pool-accessor-code-v1';recipe=read(folder/'receipt.json');core.verify_files(folder,recipe)
    new=read(folder/'prepared/manifest.json');assert sha(folder/'prepared/manifest.json')==recipe['manifestSHA256']
    added=[dict(receiptSHA256=sha(prior/'receipt.json'),windowIndex=1,rva=0x12e1efc,hex=target['hex'][:18],capturedBytes=4096,selectedBytes=9)]
    new_roots=[dict(rva=0x12e1efc,provenanceSHA256=sha(prior/'receipt.json'))]
    fixed_folder=BASE/'gta-constructor-lock-helper-code-v2';texts=[(folder/'prepared'/f'PreparedGroup-{g}.c').read_text()for g in range(new['nativeDispatchGroups'])]
    units={}
    for text in texts:
        for k,v in core.functions(text).items():assert k not in units;units[k]=v
    current=BASE/'gta-pool-unlink-code-v2'
    m=dict(old=parent['evidence']['manifest'],new=new,recipe=recipe,ledger=read(folder/'code-provenance.json'),ledgerSHA256=sha(folder/'code-provenance.json'),
        captureSHA256=sha(prior/'receipt.json'),priorPreparationSHA256=parent['evidence']['recipeSHA256'],added=added,
        windows=read(folder/'execution-windows.json'),oldWindows=read(current/'execution-windows.json'),roots=read(folder/'execution-entry-roots.json'),
        oldFunctions=parent['evidence']['model']['newFunctions'],newFunctions=core.functions((folder/'prepared/PreparedProgram.c').read_text()),unitFunctions=units,
        fixed=read(fixed_folder/'prepared/manifest.json'),basePreparationSHA256=sha(fixed_folder/'receipt.json'),groups=read(folder/'layout.json')['groups'],
        layoutSHA256=sha(folder/'layout.json'),entry=(folder/'prepared/PreparedEntry.c').read_text(),program=(folder/'prepared/PreparedProgram.c').read_text(),unitTexts=texts,
        oldEntry=(current/'prepared/PreparedEntry.c').read_text(),oldProgram=(current/'prepared/PreparedProgram.c').read_text(),
        oldGroupHashes=[sha(current/'prepared'/f'PreparedGroup-{g}.c')for g in range(26)],newGroupHashes=[sha(folder/'prepared'/f'PreparedGroup-{g}.c')for g in range(27)],
        oldGroups=read(current/'layout.json')['groups'],newRoots=new_roots)
    proof=preparation_model(m);qualified=BASE/'pool-accessor-qualified-v1/receipt.json'
    evidence=dict(recipe=recipe,recipeSHA256=sha(folder/'receipt.json'),manifest=new,manifestSHA256=recipe['manifestSHA256'],
        before=capture,beforeSHA256=sha(prior/'receipt.json'),model=m,proof=proof)
    return dict(parent=parent,evidence=evidence,checks=parent['checks'],candidate=parent['candidate'],
        checksSHA256=sha(qualified)if qualified.exists()else'unqualified-candidate',expectedHarness=parent['expectedHarness'],
        expectedHarnessSHA256=parent['expectedHarnessSHA256'])


def compare(inputs,after,manifest,source):
    e=inputs['evidence'];parent=inputs['parent'];before=e['before']
    assert after['previousStartupReceiptSHA256']==e['beforeSHA256']and after['preparedReceiptSHA256']==e['recipeSHA256']
    assert after['manifestSHA256']==e['manifestSHA256']and manifest==e['manifest']
    assert after['poolAccessorQualificationSHA256']==inputs['checksSHA256']
    assert after['onlyMissingPlaceholderReplaced']==e['recipe']['replacedLiveCoverageStops']and after['onlyNewEntryRootsAdded']==e['recipe']['onlyNewEntryRootsAdded']
    assert after['capturedCodeWindowsUnchanged']is False and after['compilerUnchanged']is False
    assert after['priorSupportedOperationsIdentical']is True and after['priorSupportedInstructionSemanticsPreserved']is True
    assert after['compiledRuntimeSourceSHA256']==before['compiledRuntimeSourceSHA256']
    view=copy.deepcopy(after);view.update(previousStartupReceiptSHA256=parent['evidence']['beforeSHA256'],
        preparedReceiptSHA256=parent['evidence']['recipeSHA256'],manifestSHA256=parent['evidence']['manifestSHA256'],
        poolUnlinkQualificationSHA256=parent['checksSHA256'],
        onlyMissingPlaceholderReplaced=parent['evidence']['recipe']['replacedLiveCoverageStops'],
        onlyNewEntryRootsAdded=[],capturedCodeWindowsUnchanged=False,priorSupportedOperationsIdentical=False)
    assert view['result']==after['result']and view['commands']==after['commands']
    prefix=parent_module.compare(parent,view,parent['evidence']['manifest'],source)
    assert after['result']['apiTrace'][337]==before['result']['apiTrace'][337]
    assert after['result']['nativeInstructions']>before['result']['nativeInstructions']
    assert after['instructionCeiling']==before['instructionCeiling'] and after['nativeWallSeconds']==before['nativeWallSeconds']
    assert after['processDeadlineSeconds']==before['processDeadlineSeconds']
    return dict(established338RecordComparison=prefix,all338PriorRecordsCompared=True,guardedAccessorCoverage=e['proof'],
        nativeBudgetDelta=after['result']['nativeInstructions']-before['result']['nativeInstructions'],
        apiDispatchDelta=after['result']['apiCalls']-before['result']['apiCalls'],rawEvidenceModified=False,gameFrameProduced=False)

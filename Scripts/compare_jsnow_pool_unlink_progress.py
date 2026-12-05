"""Bound the reached free-list helper capture and preserve every prior operation."""
import copy
from functools import lru_cache
import re
import check_jsnow_constructor_batch_model as core
import compare_jsnow_allocator_progress as parent_module
from compare_jsnow_stable_indexed_progress import sections

ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha


def preparation_model(m):
    old,new,r=m['old'],m['new'],m['recipe'];ledger=m['ledger'];groups=m['groups']
    assert r['status']=='ACTUAL_POOL_UNLINK_CAPTURE_PREPARED_NOT_EXECUTED'and not r.get('failure')
    assert r['captureReceiptSHA256']==m['captureSHA256']and r['previousPreparationReceiptSHA256']==m['priorPreparationSHA256']
    assert r['codeProvenanceSHA256']==m['ledgerSHA256']
    assert ledger==dict(schema='jsnow.original-pool-unlink-captured-code/1',priorPreparationSHA256=m['priorPreparationSHA256'],
        captureSHA256=m['captureSHA256'],addedCheckedCaptures=m['added'],originalInputSHA256=old['inputSHA256'])
    assert old['binaryAssets']==new['binaryAssets']and old['sourceSHA256']==new['sourceSHA256']
    assert old['executionEntryRoots']==new['executionEntryRoots']==m['roots']and r['onlyNewEntryRootsAdded']==[]
    assert r['liveByteGuardsRequired']and not any(r[k]for k in('activeCompilerChanged','instructionEmittersChanged','runtimeChanged','executionBoundsChanged','originalGamePatched'))
    mutable={'operations','reachableInstructions','unsupportedInstructions','generatedSourceSHA256','executionWindowByteLimit',
        'executionCodeWindows','directFunctionCalls','indirectFunctionCalls','returnSites','nativeDispatchGroups','translationUnits',
        'nativeStateProjection','nativeDispatchLayout'}
    assert set(old)==set(new)
    for key in set(old)-mutable:assert old[key]==new[key],key
    sources=[(w['rva'],bytes.fromhex(w['hex']))for w in m['oldWindows']]+[(w['rva'],bytes.fromhex(w['hex']))for w in m['added']]
    merge=core.validate_merge(sources,old['operations'],m['windows'],m['ledgerSHA256'])
    assert merge['capturedBytes']==r['capturedBytes']==new['executionWindowByteLimit']and merge['windows']==r['windows']
    spans=[(w['rva'],bytes.fromhex(w['hex']))for w in m['windows']]
    assert new['executionCodeWindows']==[dict(rva=at,bytes=len(raw),sha256=core.digest(raw),provenanceSHA256=m['ledgerSHA256'])for at,raw in spans]
    semantics=lambda op:{k:v for k,v in op.items()if k!='codeWindowSHA256'};changed=[]
    for at,op in old['operations'].items():
        current=new['operations'][at]
        if semantics(current)==semantics(op):continue
        assert op.get('control')=='unsupported'and op.get('codeWindowRequired')and 'guardExpectedBytes'in current
        changed.append(at)
    assert set(changed)==set(r['replacedLiveCoverageStops'])=={str(0x12e62c8),str(0x12e66b8),str(0x12e6b34)}
    assert all(m['newFunctions'].get(k)==v for k,v in m['oldFunctions'].items())and m['newFunctions']==m['unitFunctions']
    assert r['priorScalarBodiesPreserved']==len(m['oldFunctions'])
    for at,op in new['operations'].items():
        if 'guardExpectedBytes'not in op:
            assert op==old['operations'].get(at)or op.get('control')=='unsupported';continue
        expected=bytes.fromhex(op['guardExpectedBytes']);address=int(at)
        assert len(expected)==op['length']and core.span_bytes(spans,address,len(expected))==expected
        assert any(lo<=address and address+len(expected)<=lo+len(raw)and core.digest(raw)==op['codeWindowSHA256']for lo,raw in spans)
    fixed=m['fixed'];addresses=sorted(map(int,fixed['operations']));extra=sorted(set(map(int,new['operations']))-set(addresses))
    expected_groups=[addresses[i:i+512]for i in range(0,len(addresses),512)]+[extra[i:i+512]for i in range(0,len(extra),512)]
    assert groups==expected_groups and len(groups)==new['nativeDispatchGroups']
    assert r['changedBaseGroups']==[1]and r['onlyChangedBaseOperations']==[0x12e0254]
    assert r['unchangedBaseGroups']==[g for g in range(20)if g!=1]
    for g in range(20):
        if g!=1:assert m['baseGroupHashes'][g]==m['newGroupHashes'][g]
        left,right=sections(m['baseGroupTexts'][g]),sections(m['unitTexts'][g]);assert set(left)==set(right)
        assert {at for at in left if left[at]!=right[at]}==({0x12e0254}if g==1 else set())
    assert m['baseGroupHashes'][17:20]==m['newGroupHashes'][17:20]
    owners={at:g for g,items in enumerate(groups)for at in items};order=sorted(owners)
    lo=min(extra)+0x140000000;hi=max(extra)+0x140000000
    assert new['nativeDispatchLayout']==dict(schema='jsnow.stable-prepared-layout/1',layoutSHA256=m['layoutSHA256'],
        basePreparationReceiptSHA256=m['basePreparationSHA256'],oldGroupsByteIdentical=False,unchangedBaseGroups=r['unchangedBaseGroups'],
        changedBaseGroups=[1],onlyChangedBaseOperations=[0x12e0254],outsideAppendedRangeFastPath=dict(minimum=lo,maximum=hi,appendedCount=len(extra)))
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
        replacedOnlyActualCoverageStops=changed,unchangedBaseGroups=19,unchangedHotGroups=[17,18,19],
        bothDuplicateCurrentCapturesCompared=True,fastLookupRoutesProven=len(order),gameFrameProduced=False)


@lru_cache(maxsize=1)
def load_inputs():
    parent=parent_module.load_inputs();prior=BASE/'gta-allocator-continuation-startup-v1';capture=read(prior/'receipt.json');core.verify_files(prior,capture)
    assert capture['status']=='ORIGINAL_GTA_ALLOCATOR_CONTINUATION_OBSERVED_NOT_GAMEPLAY'and capture['result']==read(prior/'reentry.stdout')
    assert parent_module.compare(parent,capture,parent['evidence']['manifest'],(prior/'OwnedStartupConsumer.c').read_text())==capture['comparison']
    assert len(capture['result']['apiTrace'])==337 and capture['result']['apiTrace'][-1]['function']=='EnterCriticalSection'
    assert capture['result']['resumeAddress']==capture['result']['stopTarget']=='0x1412e62c8'
    folder=BASE/'gta-pool-unlink-code-v2';recipe=read(folder/'receipt.json');core.verify_files(folder,recipe)
    new=read(folder/'prepared/manifest.json');assert sha(folder/'prepared/manifest.json')==recipe['manifestSHA256']
    added=[]
    for i,view in enumerate(capture['result']['terminalImageObservation']['windows']):
        w=view['window']
        if w['address']!='0x1412e62c8':continue
        assert view['requestAdmitted']and w['readable']and w['bytes']==4096
        added.append(dict(receiptSHA256=sha(prior/'receipt.json'),windowIndex=i,rva=0x12e62c8,hex=w['hex'],capturedInCurrentRun=True))
    assert len(added)==2 and added[0]['hex']==added[1]['hex']
    fixed_folder=BASE/'gta-constructor-lock-helper-code-v2';texts=[(folder/'prepared'/f'PreparedGroup-{g}.c').read_text()for g in range(new['nativeDispatchGroups'])]
    units={}
    for text in texts:
        for k,v in core.functions(text).items():assert k not in units;units[k]=v
    current=BASE/'gta-allocator-continuation-code-v3'
    m=dict(old=parent['evidence']['manifest'],new=new,recipe=recipe,ledger=read(folder/'code-provenance.json'),ledgerSHA256=sha(folder/'code-provenance.json'),
        captureSHA256=sha(prior/'receipt.json'),priorPreparationSHA256=parent['evidence']['recipeSHA256'],added=added,
        windows=read(folder/'execution-windows.json'),oldWindows=read(current/'execution-windows.json'),roots=read(folder/'execution-entry-roots.json'),
        oldFunctions=parent['evidence']['model']['newFunctions'],newFunctions=core.functions((folder/'prepared/PreparedProgram.c').read_text()),unitFunctions=units,
        fixed=read(fixed_folder/'prepared/manifest.json'),basePreparationSHA256=sha(fixed_folder/'receipt.json'),groups=read(folder/'layout.json')['groups'],
        layoutSHA256=sha(folder/'layout.json'),entry=(folder/'prepared/PreparedEntry.c').read_text(),program=(folder/'prepared/PreparedProgram.c').read_text(),unitTexts=texts,
        oldEntry=(current/'prepared/PreparedEntry.c').read_text(),oldProgram=(current/'prepared/PreparedProgram.c').read_text(),
        baseGroupHashes=[sha(fixed_folder/'prepared'/f'PreparedGroup-{g}.c')for g in range(20)],newGroupHashes=[sha(folder/'prepared'/f'PreparedGroup-{g}.c')for g in range(20)],
        baseGroupTexts=[(fixed_folder/'prepared'/f'PreparedGroup-{g}.c').read_text()for g in range(20)])
    proof=preparation_model(m);qualified=BASE/'pool-unlink-qualified-v2/receipt.json'
    evidence=dict(recipe=recipe,recipeSHA256=sha(folder/'receipt.json'),manifest=new,manifestSHA256=recipe['manifestSHA256'],
        before=capture,beforeSHA256=sha(prior/'receipt.json'),model=m,proof=proof)
    return dict(parent=parent,evidence=evidence,checks=parent['checks'],candidate=parent['candidate'],
        checksSHA256=sha(qualified)if qualified.exists()else'unqualified-candidate',expectedHarness=parent['expectedHarness'],
        expectedHarnessSHA256=parent['expectedHarnessSHA256'])


def compare(inputs,after,manifest,source):
    e=inputs['evidence'];parent=inputs['parent'];before=e['before']
    assert after['previousStartupReceiptSHA256']==e['beforeSHA256']and after['preparedReceiptSHA256']==e['recipeSHA256']
    assert after['manifestSHA256']==e['manifestSHA256']and manifest==e['manifest']
    assert after['poolUnlinkQualificationSHA256']==inputs['checksSHA256']
    assert after['onlyMissingPlaceholderReplaced']==e['recipe']['replacedLiveCoverageStops']and after['onlyNewEntryRootsAdded']==[]
    assert after['capturedCodeWindowsUnchanged']is False and after['compilerUnchanged']is False
    assert after['priorSupportedOperationsIdentical']is False and after['priorSupportedInstructionSemanticsPreserved']is True
    assert after['compiledRuntimeSourceSHA256']==before['compiledRuntimeSourceSHA256']
    view=copy.deepcopy(after);view.update(previousStartupReceiptSHA256=parent['evidence']['beforeSHA256'],
        preparedReceiptSHA256=parent['evidence']['recipeSHA256'],manifestSHA256=parent['evidence']['manifestSHA256'],
        allocatorContinuationQualificationSHA256=parent['checksSHA256'],
        onlyMissingPlaceholderReplaced=parent['evidence']['recipe']['replacedLiveCoverageStops'],
        onlyNewEntryRootsAdded=[],capturedCodeWindowsUnchanged=False,priorSupportedOperationsIdentical=False)
    assert view['result']==after['result']and view['commands']==after['commands']
    prefix=parent_module.compare(parent,view,parent['evidence']['manifest'],source)
    assert after['result']['apiTrace'][336]==before['result']['apiTrace'][336]
    assert after['result']['nativeInstructions']>before['result']['nativeInstructions']
    assert after['instructionCeiling']==before['instructionCeiling'] and after['nativeWallSeconds']==before['nativeWallSeconds']
    assert after['processDeadlineSeconds']==before['processDeadlineSeconds']
    return dict(established337RecordComparison=prefix,all337PriorRecordsCompared=True,guardedAllocatorCoverage=e['proof'],
        nativeBudgetDelta=after['result']['nativeInstructions']-before['result']['nativeInstructions'],
        apiDispatchDelta=after['result']['apiCalls']-before['result']['apiCalls'],rawEvidenceModified=False,gameFrameProduced=False)

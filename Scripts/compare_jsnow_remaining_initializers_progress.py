"""Check the ordered live initializer batch and all345 established API records."""
import bisect
import copy
from functools import lru_cache
import re

import check_jsnow_constructor_batch_model as core
import compare_jsnow_pool_accessor_progress as parent_module
from compare_jsnow_pointer_encoding import rol17
from compare_jsnow_stable_indexed_progress import sections

ROOT, BASE, read, sha=core.ROOT,core.BASE,core.read,core.sha
FOLDER=BASE/'gta-remaining-initializers-code-v1'


def preparation_model(m):
    old,new,r,plan=m['old'],m['new'],m['recipe'],m['plan']
    assert r['status']=='CAPTURED_ORDERED_INITIALIZER_BATCH_PREPARED_NOT_EXECUTED' and not r.get('failure')
    assert r['planReceiptSHA256']==m['planSHA256'] and r['captureReceiptSHA256']==plan['captureReceiptSHA256']==m['captureSHA256']
    assert r['previousPreparationReceiptSHA256']==plan['priorPreparationReceiptSHA256']==m['priorPreparationSHA256']
    assert not any(r[k]for k in('activeCompilerChanged','instructionEmittersChanged','runtimeChanged','executionBoundsChanged','originalGamePatched'))
    assert r['liveByteGuardsRequired'] and old['sourceSHA256']==new['sourceSHA256'] and old['binaryAssets']==new['binaryAssets']
    assert new['operations']==m['plannedOperations']
    roots=m['roots'];added=r['onlyNewEntryRootsAdded'];count=plan['selectedRemainingEntries']
    assert count==r['selectedRemainingEntries']==4096 and roots==new['executionEntryRoots']==old['executionEntryRoots']+added
    assert len(roots)==r['rootCount']==4234
    assert [r['rva']for r in added]==[int(row['target'],16)-0x140000000 for row in plan['table'][:count]]
    assert all(r['provenanceSHA256']==m['captureSHA256']for r in added)
    sources=[(w['rva'],bytes.fromhex(w['hex']))for w in m['oldWindows']]
    merge=core.validate_merge(sources,old['operations'],m['windows'],m['captureSHA256'])
    assert merge['capturedBytes']==new['executionWindowByteLimit']==r['capturedBytes']==1284836
    spans=[(w['rva'],bytes.fromhex(w['hex']))for w in m['windows']];starts=[lo for lo,_ in spans]
    hashes=[core.digest(raw)for _,raw in spans]
    assert new['executionCodeWindows']==[dict(rva=lo,bytes=len(raw),sha256=h,provenanceSHA256=m['captureSHA256'])for (lo,raw),h in zip(spans,hashes)]
    mutable={'operations','reachableInstructions','unsupportedInstructions','generatedSourceSHA256','executionWindowByteLimit',
        'executionCodeWindows','executionEntryRoots','directFunctionCalls','indirectFunctionCalls','returnSites','nativeDispatchGroups',
        'translationUnits','nativeStateProjection','nativeDispatchLayout'}
    assert set(old)==set(new)
    for key in set(old)-mutable:assert old[key]==new[key],key
    semantic=lambda op:{k:v for k,v in op.items()if k!='codeWindowSHA256'}
    assert r['replacedLiveCoverageStops']==[]
    hash_changes=[]
    for at,op in old['operations'].items():
        assert semantic(op)==semantic(new['operations'][at]),at
        if op!=new['operations'][at]:hash_changes.append(at)
    assert hash_changes==r['oldWindowHashOnlyChanges']
    for at,op in new['operations'].items():
        if 'guardExpectedBytes'not in op:
            assert op==old['operations'].get(at)or op.get('control')=='unsupported';continue
        at=int(at);i=bisect.bisect_right(starts,at)-1;assert i>=0
        lo,raw=spans[i];expected=bytes.fromhex(op['guardExpectedBytes'])
        assert len(expected)==op['length'] and lo<=at and at+len(expected)<=lo+len(raw)
        assert raw[at-lo:at-lo+len(expected)]==expected and op['codeWindowSHA256']==hashes[i]
    assert all(m['newFunctions'].get(k)==v for k,v in m['oldFunctions'].items())
    assert m['newFunctions']==m['unitFunctions'] and len(m['oldFunctions'])==r['priorScalarBodiesPreserved']
    assert m['oldGroupHashes']==m['newGroupHashes'][:27] and r['unchangedPriorGroups']==list(range(27))
    extra_addresses=sorted(set(map(int,new['operations']))-set(map(int,old['operations'])))
    assert extra_addresses==r['newOperationRVAs']
    groups=m['oldGroups']+[extra_addresses[i:i+512]for i in range(0,len(extra_addresses),512)]
    assert m['groups']==groups and new['nativeDispatchGroups']==len(groups)
    owners={at:g for g,items in enumerate(groups)for at in items};order=sorted(owners)
    assert len(order)==new['reachableInstructions']==len(new['operations'])==58428<=65536
    layout=new['nativeDispatchLayout'];bounds=layout['outsideAppendedRangeFastPath']
    assert layout==dict(schema='jsnow.appended-initializer-layout/1',layoutSHA256=m['layoutSHA256'],
        basePreparationReceiptSHA256=m['priorPreparationSHA256'],oldGroupsByteIdentical=True,
        unchangedPriorGroups=list(range(27)),firstNewGroup=27,outsideAppendedRangeFastPath=bounds)
    cold=set(order)-set(map(int,m['fixed']['operations']));lo=min(cold)+0x140000000;hi=max(cold)+0x140000000
    assert bounds==dict(minimum=lo,maximum=hi,appendedCount=len(cold))
    entry=m['entry'];mapping=re.search(r'static const uint16_t jn_prepared_target_groups\[\]=\{([0-9,]+)\};',entry);assert mapping
    assert list(map(int,mapping[1].split(',')))==[owners[at]for at in order]
    assert f'if(cpu->ip>UINT64_C({hi}))group=(low-{len(cold)})/512;'in entry
    assert f'else if(cpu->ip<UINT64_C({lo}))group=low/512;'in entry and 'else group=jn_prepared_target_groups[low];'in entry
    for index,at in enumerate(order):
        selected=(index-len(cold))//512 if at+0x140000000>hi else index//512 if at+0x140000000<lo else owners[at]
        assert selected==owners[at]
    targets=re.search(r'const uint64_t jn_prepared_code_targets\[\]=\{([^}]+)\};',entry);assert targets
    assert list(map(int,re.findall(r'UINT64_C\((\d+)\)',targets[1])))==[at+0x140000000 for at in order]
    def execute(text):
        at=text.index('int jn_prepared_execute(JNPreparedCPU *cpu) {');return text[at:text.index('\n}',at)+2]
    strip=lambda text:re.sub(r'    static const uint16_t jn_prepared_target_groups\[\]=\{[0-9,]+\};\n','',execute(text))
    current,prior=strip(entry),strip(m['oldEntry']);old_bounds=old['nativeDispatchLayout']['outsideAppendedRangeFastPath']
    current=current.replace(f'if(cpu->ip>UINT64_C({hi}))group=(low-{len(cold)})/512;',
        f"if(cpu->ip>UINT64_C({old_bounds['maximum']}))group=(low-{old_bounds['appendedCount']})/512;")
    current=current.replace(f'else if(cpu->ip<UINT64_C({lo}))group=low/512;',f"else if(cpu->ip<UINT64_C({old_bounds['minimum']}))group=low/512;")
    for g in range(27,len(groups)):
        line=f'        case {g}:result=prepared_group_{g}(cpu);break;\n';assert current.count(line)==1;current=current.replace(line,'')
    assert current==prior,'Global gate/search/stop/return behavior changed'
    compiled=sections(m['program']);assert set(compiled)==set(owners)
    for at,body in sections(m['oldProgram']).items():assert compiled[at]==body,hex(at)
    for g,text in enumerate(m['unitTexts']):
        unit=sections(text);assert set(unit)==set(groups[g])
        for at,section in unit.items():
            assert section==compiled[at]
            for target in re.findall(r'goto prepared_([0-9a-f]+);',section):assert owners[int(target,16)]==g
    return dict(**merge,guardedOperations=len(new['operations']),priorOperationsCompared=len(old['operations']),
        priorScalarBodiesCompared=len(m['oldFunctions']),unchangedPriorGroups=27,
        originalOrderedRootsAdded=count,allInstructionRoutesProven=len(order),unsupportedStopsRetained=len(new['unsupportedInstructions']),gameFrameProduced=False)


@lru_cache(maxsize=1)
def load_inputs():
    parent=parent_module.load_inputs();prior=BASE/'gta-pool-accessor-startup-v1';before=read(prior/'receipt.json');core.verify_files(prior,before)
    assert before['status']=='ORIGINAL_GTA_POOL_ACCESSOR_OBSERVED_NOT_GAMEPLAY' and before['result']==read(prior/'reentry.stdout')
    assert parent_module.compare(parent,before,parent['evidence']['manifest'],(prior/'OwnedStartupConsumer.c').read_text())==before['comparison']
    r=read(FOLDER/'receipt.json');core.verify_files(FOLDER,r)
    new=read(FOLDER/'prepared/manifest.json');assert sha(FOLDER/'prepared/manifest.json')==r['manifestSHA256']
    plan_folder=core.Path(r['planPath']);plan=read(plan_folder/'receipt.json');core.verify_files(plan_folder,plan)
    current=BASE/'gta-pool-accessor-code-v1';texts=[(FOLDER/'prepared'/f'PreparedGroup-{g}.c').read_text()for g in range(new['nativeDispatchGroups'])]
    units={}
    for text in texts:
        for k,v in core.functions(text).items():assert k not in units;units[k]=v
    m=dict(old=parent['evidence']['manifest'],new=new,recipe=r,plan=plan,planSHA256=sha(plan_folder/'receipt.json'),
        plannedOperations=read(plan_folder/'discovered-operations.json'),captureSHA256=sha(prior/'receipt.json'),
        priorPreparationSHA256=sha(current/'receipt.json'),windows=read(FOLDER/'execution-windows.json'),oldWindows=read(current/'execution-windows.json'),
        roots=read(FOLDER/'execution-entry-roots.json'),oldFunctions=parent['evidence']['model']['newFunctions'],
        newFunctions=core.functions((FOLDER/'prepared/PreparedProgram.c').read_text()),unitFunctions=units,
        oldGroups=read(current/'layout.json')['groups'],groups=read(FOLDER/'layout.json')['groups'],layoutSHA256=sha(FOLDER/'layout.json'),
        fixed=read(BASE/'gta-constructor-lock-helper-code-v2/prepared/manifest.json'),entry=(FOLDER/'prepared/PreparedEntry.c').read_text(),
        program=(FOLDER/'prepared/PreparedProgram.c').read_text(),unitTexts=texts,oldEntry=(current/'prepared/PreparedEntry.c').read_text(),
        oldProgram=(current/'prepared/PreparedProgram.c').read_text(),oldGroupHashes=[sha(current/'prepared'/f'PreparedGroup-{g}.c')for g in range(27)],
        newGroupHashes=[sha(FOLDER/'prepared'/f'PreparedGroup-{g}.c')for g in range(new['nativeDispatchGroups'])])
    proof=preparation_model(m);qualified=BASE/'remaining-initializers-qualified-v1/receipt.json'
    evidence=dict(recipe=r,recipeSHA256=sha(FOLDER/'receipt.json'),manifest=new,manifestSHA256=r['manifestSHA256'],before=before,
        beforeSHA256=sha(prior/'receipt.json'),model=m,proof=proof)
    return dict(parent=parent,evidence=evidence,checksSHA256=sha(qualified)if qualified.exists()else'unqualified-candidate',
        candidate=parent['candidate'],expectedHarness=parent['expectedHarness'],expectedHarnessSHA256=parent['expectedHarnessSHA256'])


def compare(inputs,after,manifest,source):
    e=inputs['evidence'];before=e['before'];parent=inputs['parent']
    assert after['previousStartupReceiptSHA256']==e['beforeSHA256'] and after['preparedReceiptSHA256']==e['recipeSHA256']
    assert after['manifestSHA256']==e['manifestSHA256'] and manifest==e['manifest']
    assert after['remainingInitializersQualificationSHA256']==inputs['checksSHA256']
    assert after['onlyNewEntryRootsAdded']==e['recipe']['onlyNewEntryRootsAdded'] and after['onlyMissingPlaceholderReplaced']==[]
    assert after['compiledRuntimeSourceSHA256']==before['compiledRuntimeSourceSHA256']
    assert after['capturedCodeWindowsUnchanged']is False and after['compilerUnchanged']is False
    assert after['priorSupportedInstructionSemanticsPreserved'] and after['priorSupportedOperationsIdentical']==e['recipe']['priorSupportedOperationsIdentical']
    view=copy.deepcopy(after);view.update(previousStartupReceiptSHA256=parent['evidence']['beforeSHA256'],
        preparedReceiptSHA256=parent['evidence']['recipeSHA256'],manifestSHA256=parent['evidence']['manifestSHA256'],
        poolAccessorQualificationSHA256=parent['checksSHA256'],onlyMissingPlaceholderReplaced=[],
        onlyNewEntryRootsAdded=parent['evidence']['recipe']['onlyNewEntryRootsAdded'],priorSupportedOperationsIdentical=True)
    assert view['result']==after['result'] and view['commands']==after['commands']
    prefix=parent_module.compare(parent,view,parent['evidence']['manifest'],source)
    left=copy.deepcopy(before['result']['apiTrace'][338:345]);right=copy.deepcopy(after['result']['apiTrace'][338:345])
    assert len(left)==len(right)==7
    for record in(before,after):
        trace=record['result']['apiTrace'];calls=trace[338:345];seed=int(trace[30]['raxAfter'],16)
        assert [c['function']for c in calls]==['EnterCriticalSection','DecodePointer','DecodePointer','HeapSize','EncodePointer','EncodePointer','LeaveCriticalSection']
        assert all(c['handled']==1 for c in calls) and calls[3]['raxAfter']=='0x100'
        for i in(1,2):assert int(calls[i]['arguments'][0],16)==seed^rol17(int(calls[i]['raxAfter'],16))
        for i in(4,5):assert int(calls[i]['raxAfter'],16)==seed^rol17(int(calls[i]['arguments'][0],16))
        assert calls[5]['raxBefore']==calls[4]['raxAfter']
    for i in(1,2):right[i]['arguments'][0]=left[i]['arguments'][0]
    for i in(4,5):right[i]['raxAfter']=left[i]['raxAfter']
    right[5]['raxBefore']=left[5]['raxBefore'];assert left==right
    for key in('instructionCeiling','nativeWallSeconds','processDeadlineSeconds','targetFollowupInstructions'):assert after[key]==before[key]
    assert after['result']['nativeInstructions']>before['result']['nativeInstructions']
    return dict(established338RecordComparison=prefix,all345PriorAPIRecordsCompared=True,orderedInitializerPreparation=e['proof'],
        verifiedOwnRunPointerEncodingOnly=True,nativeBudgetDelta=after['result']['nativeInstructions']-before['result']['nativeInstructions'],
        apiDispatchDelta=after['result']['apiCalls']-before['result']['apiCalls'],rawEvidenceModified=False,gameFrameProduced=False)

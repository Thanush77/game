"""Verify exact guarded entry admission and the established336-record API prefix."""
import copy
from functools import lru_cache
import struct
import check_jsnow_constructor_batch_model as core
import compare_jsnow_critical_default_progress as previous
from compare_jsnow_pointer_encoding import rol17

ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha


def preparation_model(model):
    old,new,r=model['old'],model['new'],model['recipe']
    assert r['status']=='REACHED_INDEXED_VTABLE_AND_STATIC_DEPENDENCY_PREPARED_NOT_EXECUTED'and not r.get('failure')
    assert r['previousPreparationReceiptSHA256']==model['parentSHA256'] and r['captureReceiptSHA256']==model['captureSHA256']
    assert r['priorSupportedOperationsIdentical'] and r['existingEntryRootsPreserved'] and r['executionWindowsUnchanged']
    assert not any(r[k]for k in('activeCompilerChanged','candidateCompilerValidationProfileChanged','runtimeChanged','executionBoundsChanged','originalGamePatched'))
    assert r['liveByteGuardsRequired']
    assert new['sourceSHA256']==old['sourceSHA256'] and new['binaryAssets']==old['binaryAssets']
    assert model['windows']==model['oldWindows'] and new['executionCodeWindows']==old['executionCodeWindows']
    assert new['executionWindowByteLimit']==old['executionWindowByteLimit']==r['capturedBytes']
    added=[dict(rva=v,provenanceSHA256=model['captureSHA256'])for v in(0x12df684,0x12df7f0)]
    assert r['onlyNewEntryRootsAdded']==added and new['executionEntryRoots']==model['roots']==old['executionEntryRoots']+added
    changing={'operations','reachableInstructions','unsupportedInstructions','executionEntryRoots','generatedSourceSHA256',
        'directFunctionCalls','indirectFunctionCalls','returnSites','nativeDispatchGroups','translationUnits','nativeStateProjection'}
    assert set(new)==set(old)
    for key in set(old)-changing:assert old[key]==new[key],key
    assert all(new['operations'][at]==op for at,op in old['operations'].items())
    assert new['reachableInstructions']==len(new['operations'])<=65536
    assert r['newOperationRVAs']==sorted(set(new['operations'])-set(old['operations']),key=int)
    spans=[(w['rva'],bytes.fromhex(w['hex']))for w in model['windows']]
    for at,op in new['operations'].items():
        if 'guardExpectedBytes'not in op:
            # Existing immutable-image operations retain their qualified original
            # semantics; every newly admitted executable operation needs a guard.
            assert op==old['operations'].get(at) or op.get('control')=='unsupported';continue
        expected=bytes.fromhex(op['guardExpectedBytes']);offset=int(at)
        assert len(expected)==op['length']and core.span_bytes(spans,offset,len(expected))==expected
        assert any(lo<=offset and offset+len(expected)<=lo+len(raw)and core.digest(raw)==op['codeWindowSHA256']for lo,raw in spans)
    result=model['capture']['result'];views=result['terminalImageObservation']['windows'];final=result['sliceSamples'][-1]
    assert result['status']==6 and result['stopTarget']=='0x1412df684' and final['ip']=='0x14000130c'
    assert final['registers'][0:2]==['0x141b4b9f0','0x141f1f4d0'] and final['registers'][9]=='0x0'
    table=views[2];assert table['requestAdmitted']and table['window']['readable']and table['window']['address']==final['registers'][0]
    assert bytes.fromhex(table['window']['hex'])[64:72]==(0x1412df684).to_bytes(8,'little')
    assert model['imageSlotBytes']==bytes.fromhex('f0f72d4101000000')
    observed=views[1];assert observed['requestAdmitted']and observed['window']['readable']and observed['window']['address']==result['stopTarget']
    live=bytes.fromhex(observed['window']['hex']);w=next(w for w in model['windows']if w['rva']<=0x12df684<w['rva']+len(bytes.fromhex(w['hex'])))
    count=min(len(live),w['rva']+len(bytes.fromhex(w['hex']))-0x12df684)
    assert core.span_bytes(spans,0x12df684,count)==live[:count]
    proof=r['targetAdmissionEvidence']
    assert proof==dict(actualCallsite='0x14000130c',actualTarget='0x1412df684',actualLiveSlot='0x141b4ba30',
        actualTargetPrefix='4963c1488b4cc108488b0148ff6040',actualCapturedTargetBytesCompared=count,
        currentOwnerRegister='0x141f1f4d0',currentIndexRegister='0x0',currentOwnerPlus8IndependentlyCaptured=False,
        observedDescriptor='0x141f19190',observedDescriptorVtable='0x141b4b1e0',staticDependentSlot='0x141b4b220',
        staticDependentSlotBytes=model['imageSlotBytes'].hex(),staticDependentTarget='0x1412df7f0',staticDependentSlotCapturedLive=False,
        dependentCallObserved=False,livePointerAndTargetAndByteGuardsRetained=True)
    for at,encoding in((0x12df684,'4963c1'),(0x12df687,'488b4cc108'),(0x12df68c,'488b01'),(0x12df68f,'48ff6040')):
        assert new['operations'][str(at)]['bytes']==new['operations'][str(at)]['guardExpectedBytes']==encoding
    tail=new['operations'][str(0x12df68f)]
    assert tail['control']=='indirect-jump'and tail['displacement']==64 and tail['base']==0
    assert all(model['newFunctions'].get(k)==v for k,v in model['oldFunctions'].items())
    assert model['newFunctions']==model['unitFunctions']
    assert r['allPriorScalarBodiesByteIdentical']==len(model['oldFunctions'])
    projection=new['nativeStateProjection'];assert projection['parentReceiptSHA256']==model['parentSHA256']
    assert projection['inheritedByteIdenticalFunctions']
    for k,v in old['nativeStateProjection'].items():
        if k not in('parentReceiptSHA256','newFunctionBodiesUseOriginalFullStateCopy'):assert projection[k]==v
    return dict(priorOperationsCompared=len(old['operations']),priorScalarBodiesCompared=len(model['oldFunctions']),
        newInstructions=new['reachableInstructions']-old['reachableInstructions'],capturedWindowsUnchanged=True,
        actualReachedRootBoundToLiveSlot=True,staticDependencyNotClaimedLive=True,allInstructionGuardsRetained=True,
        physicalGameExecutionProven=False)


@lru_cache(maxsize=1)
def load_inputs():
    parent=previous.load_inputs();folder=BASE/'gta-critical-default-startup-v2';before=read(folder/'receipt.json');core.verify_files(folder,before)
    assert before['result']==read(folder/'reentry.stdout')
    assert previous.compare(parent,before,parent['evidence']['manifest'],(folder/'OwnedStartupConsumer.c').read_text())==before['comparison']
    assert len(before['result']['apiTrace'])==336 and all(c['handled']==1 for c in before['result']['apiTrace'])
    prepared=BASE/'gta-indexed-vtable-code-v2';recipe=read(prepared/'receipt.json');core.verify_files(prepared,recipe)
    old_folder=BASE/'gta-constructor-lock-helper-code-v2';old=parent['evidence']['manifest'];new=read(prepared/'prepared/manifest.json')
    assert sha(prepared/'prepared/manifest.json')==recipe['manifestSHA256']
    units={}
    for name,digest in new['translationUnits'].items():
        assert sha(prepared/'prepared'/name)==digest
        for key,value in core.functions((prepared/'prepared'/name).read_text()).items():assert key not in units;units[key]=value
    assert sha(prepared/'prepared/PreparedProgram.c')==new['generatedSourceSHA256']
    with(old_folder/'prepared/PreparedImage.bin').open('rb')as f:f.seek(0x1b4b220);slot=f.read(8)
    model=dict(old=old,new=new,recipe=recipe,parentSHA256=parent['evidence']['recipeSHA256'],capture=before,captureSHA256=sha(folder/'receipt.json'),
        windows=read(prepared/'execution-windows.json'),oldWindows=read(old_folder/'execution-windows.json'),roots=read(prepared/'execution-entry-roots.json'),
        imageSlotBytes=slot,oldFunctions=core.functions((old_folder/'prepared/PreparedProgram.c').read_text()),
        newFunctions=core.functions((prepared/'prepared/PreparedProgram.c').read_text()),unitFunctions=units)
    proof=preparation_model(model);qualified=BASE/'indexed-vtable-qualified-v2/receipt.json'
    return dict(parent=parent,evidence=dict(recipe=recipe,manifest=new,recipeSHA256=sha(prepared/'receipt.json'),manifestSHA256=recipe['manifestSHA256'],
        before=before,beforeSHA256=sha(folder/'receipt.json'),model=model,proof=proof),checksSHA256=sha(qualified)if qualified.exists()else'unqualified-candidate',
        candidate=parent['candidate'],checks=parent['checks'],expectedHarness=parent['expectedHarness'],expectedHarnessSHA256=before['harnessSHA256'])


def compare(inputs,after,manifest,source):
    e=inputs['evidence'];before=e['before'];parent=inputs['parent']
    assert after['previousStartupReceiptSHA256']==e['beforeSHA256'] and after['preparedReceiptSHA256']==e['recipeSHA256']
    assert after['manifestSHA256']==e['manifestSHA256'] and manifest==e['manifest']
    assert after['indexedVtableQualificationSHA256']==inputs['checksSHA256']
    assert after['compiledRuntimeSourceSHA256']==before['compiledRuntimeSourceSHA256']
    assert after['runtimeCandidateQualificationSHA256']==before['runtimeCandidateQualificationSHA256']
    assert after['runtimeCSourcesUnchanged']is True and after['activeRuntimeChanged']is False
    assert after['preparedDispatchUnchanged']is False and after['priorSupportedOperationsIdentical']is True
    assert after['capturedCodeWindowsUnchanged']is True
    assert after['onlyNewEntryRootsAdded']==e['recipe']['onlyNewEntryRootsAdded']
    assert source==inputs['expectedHarness']
    view=copy.deepcopy(after)
    view.update(previousStartupReceiptSHA256=parent['evidence']['beforeSHA256'],preparedReceiptSHA256=before['preparedReceiptSHA256'],
        manifestSHA256=before['manifestSHA256'],runtimeCSourcesUnchanged=False,preparedDispatchUnchanged=True,
        onlyNewEntryRootsAdded=before['onlyNewEntryRootsAdded'])
    assert view['result']==after['result']and view['commands']==after['commands']
    prefix=previous.compare(parent,view,parent['evidence']['manifest'],source)
    left,right=copy.deepcopy(before['result']['apiTrace'][312:336]),copy.deepcopy(after['result']['apiTrace'][312:336])
    assert len(left)==len(right)==24
    for record in(before,after):
        trace=record['result']['apiTrace'];seed=int(trace[30]['raxAfter'],16)
        for start in(315,322,329):
            calls=trace[start:start+7]
            assert [c['function']for c in calls]==['EnterCriticalSection','DecodePointer','DecodePointer','HeapSize','EncodePointer','EncodePointer','LeaveCriticalSection']
            assert all(c['handled']==1 for c in calls)
            for index in(1,2):assert int(calls[index]['arguments'][0],16)==seed^rol17(int(calls[index]['raxAfter'],16))
            for index in(4,5):assert int(calls[index]['raxAfter'],16)==seed^rol17(int(calls[index]['arguments'][0],16))
            assert calls[5]['raxBefore']==calls[4]['raxAfter'] and calls[3]['raxAfter']=='0x100'
    for start in(3,10,17):
        for index in(1,2):right[start+index]['arguments'][0]=left[start+index]['arguments'][0]
        for index in(4,5):right[start+index]['raxAfter']=left[start+index]['raxAfter']
        right[start+5]['raxBefore']=left[start+5]['raxBefore']
    assert left==right
    assert after['result']['nativeInstructions']>before['result']['nativeInstructions']
    return dict(established312RecordPrefix=prefix,all336PriorAPIRecordsCompared=True,guardedPreparation=e['proof'],
        runtimeCandidateUnchangedFromPreviousRun=True,onlyVerifiedOwnRunPointerEncodingNormalized=True,
        nativeBudgetDelta=after['result']['nativeInstructions']-before['result']['nativeInstructions'],
        apiDispatchDelta=after['result']['apiCalls']-before['result']['apiCalls'],rawEvidenceModified=False,gameFrameProduced=False)

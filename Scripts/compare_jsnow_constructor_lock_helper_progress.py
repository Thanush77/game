"""Verify the reached helper's live bytes and retain all 311 prior API records."""
import copy
from functools import lru_cache
from pathlib import Path
import check_jsnow_constructor_batch_model as core
import compare_jsnow_constructor_batch_progress as batch
from compare_jsnow_pointer_encoding import rol17

ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha


def preparation_model(parent,model):
    old,new,recipe=model['old'],model['new'],model['recipe']
    assert recipe['status']=='ACTUAL_REACHED_CONSTRUCTOR_LOCK_HELPER_PREPARED_NOT_EXECUTED'and not recipe.get('failure')
    assert recipe['previousPreparationReceiptSHA256']==parent['evidence']['recipeSHA256']
    assert recipe['captureReceiptSHA256']==model['captureSHA256']
    assert model['ledger']==dict(schema='jsnow.reached-constructor-lock-helper/1',
        priorPreparationReceiptSHA256=parent['evidence']['recipeSHA256'],captureReceiptSHA256=model['captureSHA256'],
        investigationSHA256=model['inspectionSHA256'],originalInputSHA256=old['inputSHA256'],
        priorWindowsSHA256=model['priorWindowsSHA256'],addedActualCheckedCodeReads=model['added'],originalEncryptedCodeSubstituted=False)
    assert recipe['codeProvenanceSHA256']==model['ledgerSHA256']
    assert old['binaryAssets']==new['binaryAssets']and old['sourceSHA256']==new['sourceSHA256']
    assert old['executionEntryRoots']==new['executionEntryRoots']==model['roots']
    assert recipe['sameEntryRoots']is True and recipe['onlyNewEntryRootsAdded']==[]
    assert recipe['runtimeChanged']is False and recipe['nativeExecutionBoundsChanged']is False
    assert recipe['decoderAndInstructionEmittersUnchanged']is True and recipe['liveByteGuardsRequired']is True
    changed={'reachableInstructions','operations','generatedSourceSHA256','executionWindowByteLimit','executionCodeWindows',
        'directFunctionCalls','indirectFunctionCalls','returnSites','nativeDispatchGroups','translationUnits',
        'unsupportedInstructions','nativeStateProjection'}
    assert set(old)==set(new)
    for key in set(old)-changed:assert old[key]==new[key],key
    merge=core.validate_merge(model['sources'],old['operations'],model['windows'],model['ledgerSHA256'])
    assert recipe['capturedBytes']==merge['capturedBytes']and recipe['windows']==merge['windows']
    spans=[(w['rva'],bytes.fromhex(w['hex']))for w in model['windows']]
    assert new['executionCodeWindows']==[dict(rva=lo,bytes=len(raw),sha256=core.digest(raw),provenanceSHA256=model['ledgerSHA256'])for lo,raw in spans]
    assert new['executionWindowByteLimit']==merge['capturedBytes']
    assert new['reachableInstructions']==len(new['operations'])<=65536
    semantic=lambda op:{k:v for k,v in op.items()if k!='codeWindowSHA256'}
    replaced=[]
    for address,op in old['operations'].items():
        current=new['operations'][address]
        if semantic(op)==semantic(current):continue
        assert op.get('control')=='unsupported'and(op.get('codeWindowRequired')or op.get('codeWindowBoundary')),address
        assert 'guardExpectedBytes'in current and 'codeWindowSHA256'in current
        if op.get('codeWindowBoundary'):assert current['guardExpectedBytes'].startswith(op['guardExpectedBytes'])
        replaced.append(address)
    assert replaced==recipe['replacedLiveCoverageStops']and str(0x18a0070)in replaced
    for address,op in new['operations'].items():
        if 'guardExpectedBytes'not in op:continue
        at=int(address);expected=bytes.fromhex(op['guardExpectedBytes'])
        assert len(expected)==op['length']and core.span_bytes(spans,at,len(expected))==expected
        assert sum(lo<=at and at+len(expected)<=lo+len(raw)and op['codeWindowSHA256']==core.digest(raw)for lo,raw in spans)==1
    for at,encoding in [(0x18a0070,'4533c0'),(0x18a0073,'baa00f0000'),(0x18a0078,'e95369f7ff')]:
        assert new['operations'][str(at)]['bytes']==encoding
    assert new['operations'][str(0x18a0078)]['successors']==[0x18169d0]
    assert all(model['newFunctions'].get(k)==v for k,v in model['oldFunctions'].items())
    assert model['newFunctions']==model['unitFunctions']
    assert recipe['allPriorScalarBodiesByteIdentical']==len(model['oldFunctions'])==7332
    return dict(**merge,oldOperationsCompared=len(old['operations']),oldScalarBodiesCompared=len(model['oldFunctions']),
        onlyCoverageStopsReplaced=replaced,newPartialInstructions=new['reachableInstructions'],
        unchangedRuntimeAndEmitters=True,physicalGameExecutionProven=False)


@lru_cache(maxsize=1)
def load_inputs():
    parent=batch.load_inputs();e=parent['evidence'];capture_folder=BASE/'gta-constructor-batch-startup-v1'
    capture=read(capture_folder/'receipt.json');core.verify_files(capture_folder,capture)
    assert capture['result']==read(capture_folder/'reentry.stdout')
    assert batch.compare(parent,capture,e['manifest'],(capture_folder/'OwnedStartupConsumer.c').read_text())==capture['comparison']
    inspection_path=BASE/'constructor-batch-progress-investigation-v1.json';inspection=read(inspection_path);core.verify_files(BASE,inspection)
    assert inspection['captureReceiptSHA256']==sha(capture_folder/'receipt.json')and inspection['findings']['nativeBudgetDelta']==454
    folder=BASE/'gta-constructor-lock-helper-code-v2';recipe=read(folder/'receipt.json');core.verify_files(folder,recipe)
    old,new=e['manifest'],read(folder/'prepared/manifest.json');assert sha(folder/'prepared/manifest.json')==recipe['manifestSHA256']
    prior_windows=read(BASE/'gta-constructor-batch-code-v3/execution-windows.json')
    sources=[(w['rva'],bytes.fromhex(w['hex']))for w in prior_windows];added=[]
    for index,view in enumerate(capture['result']['terminalImageObservation']['windows']):
        w=view['window']
        if int(w['address'],16)!=0x1418a0070:continue
        assert view['requestAdmitted']and w['readable']and w['bytes']==4096
        raw=bytes.fromhex(w['hex']);assert len(raw)==4096 and raw[:13].hex()=='4533c0baa00f0000e95369f7ff'
        sources.append((0x18a0070,raw));added.append(dict(observationIndex=index,rva=0x18a0070,bytes=len(raw),hex=raw.hex(),sha256=core.digest(raw)))
    assert len(added)==2 and added[0]['hex']==added[1]['hex']
    # Independently read original section headers for the newly captured RX range.
    original=Path(capture['localInputBinding']['files'][0]['localPreparationFile'])
    with original.open('rb')as source:
        source.seek(0x3c);source.seek(int.from_bytes(source.read(4),'little'));header=source.read(24)
        count=int.from_bytes(header[6:8],'little');source.read(int.from_bytes(header[20:22],'little'));sections=source.read(count*40)
    admitted=False
    for index in range(count):
        section=sections[index*40:(index+1)*40];lo=int.from_bytes(section[12:16],'little');size=max(int.from_bytes(section[8:12],'little'),int.from_bytes(section[16:20],'little'))
        flags=int.from_bytes(section[36:40],'little');admitted|=flags&0x60000000==0x60000000 and lo<=0x18a0070 and 0x18a1070<=lo+size
    assert admitted and sha(original)==old['inputSHA256']
    unit_functions={}
    for name,digest in new['translationUnits'].items():
        assert sha(folder/'prepared'/name)==digest
        for name,body in core.functions((folder/'prepared'/name).read_text()).items():assert name not in unit_functions;unit_functions[name]=body
    assert sha(folder/'prepared/PreparedProgram.c')==new['generatedSourceSHA256']
    model=dict(old=old,new=new,recipe=recipe,ledger=read(folder/'code-provenance.json'),ledgerSHA256=sha(folder/'code-provenance.json'),
        captureSHA256=sha(capture_folder/'receipt.json'),inspectionSHA256=sha(inspection_path),
        priorWindowsSHA256=sha(BASE/'gta-constructor-batch-code-v3/execution-windows.json'),added=added,sources=sources,
        roots=read(folder/'execution-entry-roots.json'),windows=read(folder/'execution-windows.json'),
        oldFunctions=e['model']['newFunctions'],newFunctions=core.functions((folder/'prepared/PreparedProgram.c').read_text()),unitFunctions=unit_functions)
    proof=preparation_model(parent,model)
    evidence=dict(recipe=recipe,manifest=new,before=capture,beforeSHA256=model['captureSHA256'],
        recipeSHA256=sha(folder/'receipt.json'),manifestSHA256=sha(folder/'prepared/manifest.json'),proof=proof,model=model)
    qualified=BASE/'constructor-lock-helper-qualified-v1/receipt.json'
    return dict(parent=parent,evidence=evidence,expectedHarness=parent['expectedHarness'],
        expectedHarnessSHA256=capture['harnessSHA256'],checksSHA256=sha(qualified) if qualified.exists() else 'unqualified-candidate')


def compare(inputs,after,manifest,source):
    e=inputs['evidence'];parent=inputs['parent'];old=e['before']
    assert manifest==e['manifest']and source==inputs['expectedHarness']
    assert after['previousStartupReceiptSHA256']==e['beforeSHA256']and after['preparedReceiptSHA256']==e['recipeSHA256']
    assert after['manifestSHA256']==e['manifestSHA256']and after['constructorBatchPreparationQualificationSHA256']==inputs['checksSHA256']
    assert after['onlyNewEntryRootsAdded']==[]
    view=copy.deepcopy(after)
    view.update(previousStartupReceiptSHA256=parent['evidence']['beforeSHA256'],preparedReceiptSHA256=parent['evidence']['recipeSHA256'],
        manifestSHA256=parent['evidence']['manifestSHA256'],constructorBatchPreparationQualificationSHA256=parent['checksSHA256'],
        onlyNewEntryRootsAdded=parent['evidence']['recipe']['onlyNewEntryRootsAdded'])
    assert view['result']==after['result']and view['commands']==after['commands']
    prefix=batch.compare(parent,view,parent['evidence']['manifest'],source)
    left,right=copy.deepcopy(old['result']['apiTrace'][283:311]),copy.deepcopy(after['result']['apiTrace'][283:311])
    assert len(left)==len(right)==28
    for record in(old,after):
        trace=record['result']['apiTrace'];seed=int(trace[30]['raxAfter'],16)
        for start in range(283,311,7):
            calls=trace[start:start+7]
            assert [c['function']for c in calls]==['EnterCriticalSection','DecodePointer','DecodePointer','HeapSize','EncodePointer','EncodePointer','LeaveCriticalSection']
            assert all(c['handled']==1 for c in calls)
            for index in(1,2):assert int(calls[index]['arguments'][0],16)==seed^rol17(int(calls[index]['raxAfter'],16))
            for index in(4,5):assert int(calls[index]['raxAfter'],16)==seed^rol17(int(calls[index]['arguments'][0],16))
            assert calls[5]['raxBefore']==calls[4]['raxAfter']and calls[3]['raxAfter']=='0x100'
    for start in range(0,28,7):
        for index in(1,2):right[start+index]['arguments'][0]=left[start+index]['arguments'][0]
        for index in(4,5):right[start+index]['raxAfter']=left[start+index]['raxAfter']
        right[start+5]['raxBefore']=left[start+5]['raxBefore']
    assert left==right
    return dict(established283RecordPrefix=prefix,all311PriorAPIRecordsCompared=True,guardedHelperPreparation=e['proof'],
        additionalAPIsStrictExceptVerifiedOwnRunPointerEncoding=True,rawEvidenceModified=False,
        nativeBudgetDelta=after['result']['nativeInstructions']-old['result']['nativeInstructions'],
        apiDispatchDelta=after['result']['apiCalls']-old['result']['apiCalls'],gameFrameProduced=False)

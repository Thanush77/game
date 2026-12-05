"""Bind the exact timer thunk/service and compare prior529 API records."""
import copy
from functools import lru_cache
import check_jsnow_constructor_batch_model as core
from compare_jsnow_stable_indexed_progress import sections
from compare_jsnow_pointer_encoding import rol17
import compare_jsnow_small_copy_progress as ancestor
import reconcile_jsnow_pointer_array_progress as reconciliation

ROOT, BASE, read, sha = core.ROOT, core.BASE, core.read, core.sha
PARENT=BASE/'gta-pointer-array-code-v1';FOLDER=BASE/'gta-timer-thunk-code-v1';CAPTURE=BASE/'gta-pointer-array-startup-v1'
CHECKS=BASE/'multimedia-clock-qualified-v1'


def load_model():
    before=read(CAPTURE/'receipt.json');core.verify_files(CAPTURE,before)
    reconciled=BASE/'pointer-array-semantic-reconciliation-v1';rr=read(reconciled/'receipt.json');core.verify_files(reconciled,rr)
    assert rr['status']=='ORIGINAL_GTA_POINTER_ARRAY_CONTINUATION_SEMANTICALLY_RECONCILED_NOT_GAMEPLAY' and rr['captureReceiptSHA256']==sha(CAPTURE/'receipt.json')
    r=read(FOLDER/'receipt.json');core.verify_files(FOLDER,r)
    assert r['actualParentInvestigationSHA256']==sha(reconciled/'receipt.json')
    parent=read(PARENT/'receipt.json');core.verify_files(PARENT,parent)
    old=read(PARENT/'prepared/manifest.json');new=read(FOLDER/'prepared/manifest.json')
    q=read(CHECKS/'receipt.json');core.verify_files(CHECKS,q)
    assert q['status']=='ISOLATED_BOOT_MILLISECOND_TIMER_SDK_WRAP_AND_STATE_QUALIFIED_NOT_GTA_EXECUTION'
    return dict(before=before,recipe=r,old=old,new=new,ledger=read(FOLDER/'code-provenance.json'),ledgerSHA256=sha(FOLDER/'code-provenance.json'),
        windows=read(FOLDER/'execution-windows.json'),oldWindows=read(PARENT/'execution-windows.json'),
        oldProgram=(PARENT/'prepared/PreparedProgram.c').read_text(),program=(FOLDER/'prepared/PreparedProgram.c').read_text(),
        oldEntry=(PARENT/'prepared/PreparedEntry.c').read_text(),entry=(FOLDER/'prepared/PreparedEntry.c').read_text(),
        oldUnits=[(PARENT/'prepared'/f'PreparedGroup-{g}.c').read_text()for g in range(120)],
        units=[(FOLDER/'prepared'/f'PreparedGroup-{g}.c').read_text()for g in range(120)],clockChecks=q)


def model(m):
    old,new,r=m['old'],m['new'],m['recipe'];start=0x12e3ad8
    assert r['status']=='ACTUAL_CAPTURED_TIMER_THUNK_PREPARED_NOT_EXECUTED' and not r.get('failure')
    assert r['manifestSHA256']==sha(FOLDER/'prepared/manifest.json')
    assert r['previousPreparationReceiptSHA256']==sha(PARENT/'receipt.json') and r['captureReceiptSHA256']==sha(CAPTURE/'receipt.json')
    assert r['codeProvenanceSHA256']==m['ledgerSHA256']
    capture=m['before']['result'];views=capture['terminalImageObservation']['windows']
    assert capture['resumeAddress']=='0x1412e3ad8' and views[0]['window']==views[1]['window']
    raw=bytes.fromhex(views[0]['window']['hex'])[:7];assert raw.hex()=='48ff25750f5f00'
    assert m['ledger']==dict(schema='jsnow.original-timer-thunk-captured-code/1',priorPreparationSHA256=sha(PARENT/'receipt.json'),
        captureSHA256=sha(CAPTURE/'receipt.json'),originalInputSHA256=old['inputSHA256'],
        addedCheckedCaptures=[dict(receiptSHA256=sha(CAPTURE/'receipt.json'),windowIndex=i,rva=start,hex=raw.hex(),capturedBytes=4096,selectedBytes=7)for i in(0,1)])
    merged=core.validate_merge([(w['rva'],bytes.fromhex(w['hex']))for w in m['oldWindows']]+[(start,raw)],old['operations'],m['windows'],m['ledgerSHA256'])
    assert merged['capturedBytes']==new['executionWindowByteLimit']==1285057 and merged['windows']==362
    assert r['onlyNewEntryRootsAdded']==[] and r['onlyNewOperationRVAs']==[]
    assert new['executionEntryRoots']==old['executionEntryRoots'] and new['reachableInstructions']==old['reachableInstructions']==58590
    assert set(new['operations'])==set(old['operations'])
    changed=[k for k,v in old['operations'].items()if new['operations'][k]!=v]
    assert changed==r['replacedLiveCoverageStops']==[str(start)] and old['operations'][str(start)].get('codeWindowRequired')
    op=new['operations'][str(start)]
    assert op['bytes']==op['guardExpectedBytes']=='48ff25750f5f00' and op['control']=='import-tail' and op['importSlot']==0x18d4a54
    assert new['imports']==old['imports'] and new['imports'][str(op['importSlot'])]==dict(name='timeGetTime',library='winmm.dll',function=4395)
    assert old['sourceSHA256']==new['sourceSHA256'] and old['binaryAssets']==new['binaryAssets']
    assert m['entry']==m['oldEntry'] and new['nativeDispatchGroups']==old['nativeDispatchGroups']==120
    assert read(FOLDER/'layout.json')==read(PARENT/'layout.json')
    previous,compiled=sections(m['oldProgram']),sections(m['program']);assert set(previous)==set(compiled)
    for at,body in previous.items():
        if at!=start:assert compiled[at]==body
    assert compiled[start]==('    if(!jn_prepared_budget(cpu,1))return 0;\n'
        '    static const uint8_t expected[]={72,255,37,117,15,95,0};\n'
        '    if(!jn_prepared_instruction_guard_expected(cpu,UINT64_C(5388516056),7,expected))return 0;\n'
        '    int dispatch=jn_prepared_import_tail_call(cpu,UINT64_C(5394745940));\n'
        '    if(!dispatch || !jn_prepared_account(cpu,1))return 0;\n'
        '    if(dispatch==3)return 1;\n    goto prepared_dispatch;\n    return 0;\n}\n')
    assert [g for g in range(120)if m['units'][g]!=m['oldUnits'][g]]==[54]
    for g in range(120):
        part=sections(m['units'][g]);previous_part=sections(m['oldUnits'][g]);assert set(part)==set(previous_part)
        for at,body in part.items():assert body==compiled[at]
    functions=core.functions(m['program']);old_functions=core.functions(m['oldProgram'])
    assert all(functions.get(k)==v for k,v in old_functions.items())
    q=m['clockChecks'];candidate=CHECKS/'sources/jsnow/Windows/PreparedWin32.c'
    text=candidate.read_text();a=q['exactAdditions']
    assert text.replace(a['conversion'],'').replace(a['admission']+'\n','').replace(a['invoke'],'')==(CAPTURE/'sources/jsnow/Windows/PreparedWin32.c').read_text()
    assert q['candidateRuntimeSHA256']==sha(candidate) and q['previousRuntimeSourceSHA256']==m['before']['compiledRuntimeSourceSHA256']['jsnow/Windows/PreparedWin32.c']
    assert len(q['checks'])==2 and all(c['result']['sdkImportedSessions']==2 for c in q['checks'])
    return dict(**merged,onlyCoverageUpgrade=hex(start+0x140000000),all58590RoutesUnchanged=True,
        prior119GroupsIdentical=True,changedGroup=54,runtimeAddsOnlyQualifiedClock=True,gameFrameProduced=False)


def tail(before,after,manifest):
    left=copy.deepcopy(before['apiTrace'][351:529]);right=copy.deepcopy(after['apiTrace'][351:529]);assert len(left)==len(right)==178
    for result in (before,after):
        seed=int(result['apiTrace'][30]['raxAfter'],16)
        for i,call in enumerate(result['apiTrace'][351:529],351):
            name=call['function']
            if name not in ('EncodePointer','DecodePointer'):continue
            op=manifest['operations'][str(int(call['ip'],16)-0x140000000)]
            assert op['bytes']==op['guardExpectedBytes'] and manifest['imports'][str(op['importSlot'])]['name']==name
            assert call['library']=='kernel32.dll' and call['handled']==1 and call['lastErrorBefore']==call['lastErrorAfter']
            arg=int(call['arguments'][0],16);ret=int(call['raxAfter'],16)
            assert (ret==seed^rol17(arg))if name=='EncodePointer'else(arg==seed^rol17(ret))
            if name=='EncodePointer' and result['apiTrace'][i-1]['function']=='EncodePointer':
                assert call['raxBefore']==result['apiTrace'][i-1]['raxAfter']
    for i,(a,b)in enumerate(zip(left,right)):
        assert a['function']==b['function'] and a['call']==b['call']
        if a['function']=='EncodePointer':
            b['raxAfter']=a['raxAfter']
            if i and left[i-1]['function']=='EncodePointer':b['raxBefore']=a['raxBefore']
        elif a['function']=='DecodePointer':b['arguments'][0]=a['arguments'][0]
    assert left==right


@lru_cache(maxsize=1)
def load_inputs():
    m=load_model();proof=model(m)
    return dict(evidence=dict(before=m['before'],beforeSHA256=sha(CAPTURE/'receipt.json'),recipe=m['recipe'],recipeSHA256=sha(FOLDER/'receipt.json'),
        manifest=m['new'],manifestSHA256=sha(FOLDER/'prepared/manifest.json'),proof=proof),model=m,parent=ancestor.load_inputs(),
        checksSHA256=sha(CHECKS/'receipt.json'),candidate=CHECKS/'sources/jsnow/Windows/PreparedWin32.c',
        expectedHarness=(CAPTURE/'OwnedStartupConsumer.c').read_text(),expectedHarnessSHA256=m['before']['harnessSHA256'])


def compare(inputs,after,manifest,source):
    e=inputs['evidence'];before=e['before']
    assert after['preparedReceiptSHA256']==e['recipeSHA256'] and after['manifestSHA256']==e['manifestSHA256'] and manifest==e['manifest']
    assert after['previousStartupReceiptSHA256']==e['beforeSHA256'] and after['multimediaClockQualificationSHA256']==inputs['checksSHA256']
    runtime=dict(before['compiledRuntimeSourceSHA256']);runtime['jsnow/Windows/PreparedWin32.c']=inputs['model']['clockChecks']['candidateRuntimeSHA256']
    assert after['compiledRuntimeSourceSHA256']==runtime and source==inputs['expectedHarness']
    view=copy.deepcopy(after);view.update(preparedReceiptSHA256=before['preparedReceiptSHA256'],manifestSHA256=before['manifestSHA256'],
        previousStartupReceiptSHA256=before['previousStartupReceiptSHA256'],pointerArrayQualificationSHA256=before['pointerArrayQualificationSHA256'],
        compiledRuntimeSourceSHA256=before['compiledRuntimeSourceSHA256'],onlyMissingPlaceholderReplaced=[str(0x61ffe4)])
    for key in ('runtimeCSourcesUnchanged','candidateRuntimeSourceSHA256','runtimeCandidateQualificationSHA256','runtimeCandidateComparisonSHA256'):
        view[key]=before[key]
    subject=dict(folder=CAPTURE,before=read(BASE/'gta-small-copy-startup-v2/receipt.json'),raw=view['result'],proof=e['proof'],parent=inputs['parent'])
    # The old prefix contains no winmm invocation; the added service cannot be
    # used to condition or alter earlier API values. All observations stay raw.
    assert all(c['library']!='winmm.dll' for c in before['result']['apiTrace'])
    proof=reconciliation.compare(subject,view)
    tail(before['result'],after['result'],manifest)
    return dict(established351=proof,all529PriorAPIRecordsSemanticallyCompared=True,
        additionalPointerRelationsProved=True,newPreparation=e['proof'],rawEvidenceModified=False,gameFrameProduced=False)

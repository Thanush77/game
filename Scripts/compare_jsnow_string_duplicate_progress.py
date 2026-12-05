"""Bind the reached94-byte routine and compare all349 prior backend records."""
import bisect
import copy
from functools import lru_cache
import re
import check_jsnow_constructor_batch_model as core
import compare_jsnow_remaining_initializers_progress as parent_module
from compare_jsnow_stable_indexed_progress import sections

ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha
PARENT=BASE/'gta-remaining-initializers-code-v1'
FOLDER=BASE/'gta-string-duplicate-code-v2'
CAPTURE=BASE/'gta-remaining-initializers-startup-v3'


def model(m):
    old,new,r=m['old'],m['new'],m['recipe'];ledger=m['ledger']
    assert r['status']=='ACTUAL_CAPTURED_STRING_DUPLICATION_PREPARED_NOT_EXECUTED' and not r.get('failure')
    assert r['captureReceiptSHA256']==m['captureSHA256'] and r['previousPreparationReceiptSHA256']==m['priorSHA256']
    assert r['codeProvenanceSHA256']==m['ledgerSHA256'] and ledger==dict(schema='jsnow.original-string-duplication-captured-code/1',
        priorPreparationSHA256=m['priorSHA256'],captureSHA256=m['captureSHA256'],addedCheckedCaptures=m['added'],originalInputSHA256=old['inputSHA256'])
    assert not any(r[k]for k in('activeCompilerChanged','instructionEmittersChanged','runtimeChanged','executionBoundsChanged','originalGamePatched'))
    assert r['liveByteGuardsRequired'] and r['onlyNewEntryRootsAdded']==[]
    assert new['executionEntryRoots']==old['executionEntryRoots']==m['roots'] and len(m['roots'])==4234
    assert old['binaryAssets']==new['binaryAssets'] and old['sourceSHA256']==new['sourceSHA256']
    mutable={'operations','reachableInstructions','unsupportedInstructions','generatedSourceSHA256','executionWindowByteLimit','executionCodeWindows',
        'directFunctionCalls','indirectFunctionCalls','returnSites','nativeDispatchGroups','translationUnits','nativeStateProjection','nativeDispatchLayout'}
    assert set(old)==set(new)
    for k in set(old)-mutable:assert old[k]==new[k],k
    assert len(m['added'])==2 and m['added'][0]['hex']==m['added'][1]['hex']
    raw=bytes.fromhex(m['added'][0]['hex']);assert len(raw)==94 and raw[:15].hex()=='48895c24084889742410574883ec20' and raw[-1:]==b'\xc3'
    sources=[(w['rva'],bytes.fromhex(w['hex']))for w in m['oldWindows']]+[(0x2b7d18,raw)]
    merged=core.validate_merge(sources,old['operations'],m['windows'],m['ledgerSHA256'])
    assert merged['capturedBytes']==r['capturedBytes']==new['executionWindowByteLimit']==1284930 and merged['windows']==360
    replaced=[at for at,op in old['operations'].items()if op!=new['operations'][at]]
    assert replaced==r['replacedLiveCoverageStops']==[str(0x2b7d18)] and old['operations'][str(0x2b7d18)].get('codeWindowRequired')
    assert new['operations'][str(0x2b7d18)]['guardExpectedBytes']=='48895c2408'
    extra=sorted(set(map(int,new['operations']))-set(map(int,old['operations'])))
    assert extra==r['onlyNewOperationRVAs'] and len(extra)==28 and all(0x2b7d18<at<0x2b7d18+94 for at in extra)
    spans=[(w['rva'],bytes.fromhex(w['hex']))for w in m['windows']];starts=[lo for lo,_ in spans];hashes=[core.digest(raw)for _,raw in spans]
    assert new['executionCodeWindows']==[dict(rva=lo,bytes=len(raw),sha256=h,provenanceSHA256=m['ledgerSHA256'])for(lo,raw),h in zip(spans,hashes)]
    for at,op in new['operations'].items():
        if 'guardExpectedBytes'not in op:
            assert op==old['operations'].get(at)or op.get('control')=='unsupported';continue
        at=int(at);i=bisect.bisect_right(starts,at)-1;assert i>=0;lo,data=spans[i];guard=bytes.fromhex(op['guardExpectedBytes'])
        assert len(guard)==op['length'] and at+len(guard)<=lo+len(data) and data[at-lo:at-lo+len(guard)]==guard and op['codeWindowSHA256']==hashes[i]
    assert all(m['newFunctions'].get(k)==v for k,v in m['oldFunctions'].items()) and m['newFunctions']==m['unitFunctions']
    assert r['priorScalarBodiesPreserved']==len(m['oldFunctions'])
    groups=m['oldGroups']+[extra];assert groups==m['groups'] and len(groups)==new['nativeDispatchGroups']==118
    owner={at:g for g,items in enumerate(groups)for at in items};order=sorted(owner)
    changed=[g for g in range(117)if m['oldGroupHashes'][g]!=m['groupHashes'][g]]
    assert changed==r['changedPriorGroups']==[owner[0x2b7d18]]
    assert r['unchangedPriorGroups']==[g for g in range(117)if g not in changed] and m['oldGroupHashes'][17:20]==m['groupHashes'][17:20]
    compiled=sections(m['program']);previous=sections(m['oldProgram']);assert set(compiled)==set(owner)
    for at,text in previous.items():
        if at!=0x2b7d18:assert compiled[at]==text,hex(at)
    for g,text in enumerate(m['unitTexts']):
        part=sections(text);assert set(part)==set(groups[g])
        for at,body in part.items():
            assert body==compiled[at]
            for target in re.findall(r'goto prepared_([0-9a-f]+);',body):assert owner[int(target,16)]==g
    cold=set(order)-set(map(int,m['fixed']['operations']));lo=min(cold)+0x140000000;hi=max(cold)+0x140000000
    layout=new['nativeDispatchLayout'];assert layout==dict(schema='jsnow.appended-string-duplicate-layout/1',layoutSHA256=m['layoutSHA256'],
        basePreparationReceiptSHA256=m['priorSHA256'],oldGroupsByteIdentical=False,unchangedPriorGroups=r['unchangedPriorGroups'],
        changedPriorGroups=changed,newGroup=117,outsideAppendedRangeFastPath=dict(minimum=lo,maximum=hi,appendedCount=len(cold)))
    entry=m['entry'];match=re.search(r'static const uint16_t jn_prepared_target_groups\[\]=\{([0-9,]+)\};',entry);assert match
    assert list(map(int,match[1].split(',')))==[owner[at]for at in order]
    assert f'if(cpu->ip>UINT64_C({hi}))group=(low-{len(cold)})/512;'in entry
    assert f'else if(cpu->ip<UINT64_C({lo}))group=low/512;'in entry
    for i,at in enumerate(order):assert ((i-len(cold))//512 if at+0x140000000>hi else i//512 if at+0x140000000<lo else owner[at])==owner[at]
    targets=re.search(r'const uint64_t jn_prepared_code_targets\[\]=\{([^}]+)\};',entry);assert targets
    assert list(map(int,re.findall(r'UINT64_C\((\d+)\)',targets[1])))==[at+0x140000000 for at in order]
    def execute(text):
        at=text.index('int jn_prepared_execute(JNPreparedCPU *cpu) {');return text[at:text.index('\n}',at)+2]
    strip=lambda text:re.sub(r'    static const uint16_t jn_prepared_target_groups\[\]=\{[0-9,]+\};\n','',execute(text))
    current=strip(entry);before=strip(m['oldEntry']);bounds=old['nativeDispatchLayout']['outsideAppendedRangeFastPath']
    current=current.replace(f'if(cpu->ip>UINT64_C({hi}))group=(low-{len(cold)})/512;',f"if(cpu->ip>UINT64_C({bounds['maximum']}))group=(low-{bounds['appendedCount']})/512;")
    current=current.replace(f'else if(cpu->ip<UINT64_C({lo}))group=low/512;',f"else if(cpu->ip<UINT64_C({bounds['minimum']}))group=low/512;")
    line='        case 117:result=prepared_group_117(cpu);break;\n';assert current.count(line)==1
    assert current.replace(line,'')==before
    assert len(new['operations'])==new['reachableInstructions']==58456
    return dict(**merged,priorOperationsCompared=len(old['operations']),onlyCoverageUpgrade=hex(0x1402b7d18),
        priorScalarBodiesCompared=len(m['oldFunctions']),changedPriorGroups=changed,allRoutesProven=len(order),noNewRoots=True,gameFrameProduced=False)


def load_model():
    r=read(FOLDER/'receipt.json');core.verify_files(FOLDER,r);before=read(CAPTURE/'receipt.json');core.verify_files(CAPTURE,before)
    assert before['status']=='ORIGINAL_GTA_REMAINING_INITIALIZERS_OBSERVED_NOT_GAMEPLAY' and before['result']==read(CAPTURE/'reentry.stdout')
    old=read(PARENT/'prepared/manifest.json');oldr=read(PARENT/'receipt.json');core.verify_files(PARENT,oldr)
    analysis=BASE/'remaining-initializers-progress-investigation-v1.json';proof=read(analysis);core.verify_files(BASE,proof)
    assert proof['captureReceiptSHA256']==sha(CAPTURE/'receipt.json') and proof['findings']['all345PriorAPIRecordsCompared']
    assert proof['findings']['actuallyHandledRecords']==349
    added=[]
    for i in(0,1):
        item=before['result']['terminalImageObservation']['windows'][i];w=item['window']
        assert item['requestAdmitted'] and w['readable'] and w['address']=='0x1402b7d18' and w['bytes']==4096
        added.append(dict(receiptSHA256=sha(CAPTURE/'receipt.json'),windowIndex=i,rva=0x2b7d18,hex=w['hex'][:188],capturedBytes=4096,selectedBytes=94))
    new=read(FOLDER/'prepared/manifest.json');assert r['manifestSHA256']==sha(FOLDER/'prepared/manifest.json')
    texts=[(FOLDER/'prepared'/f'PreparedGroup-{g}.c').read_text()for g in range(118)];units={}
    for text in texts:
        for k,v in core.functions(text).items():assert k not in units;units[k]=v
    return dict(old=old,new=new,recipe=r,captureSHA256=sha(CAPTURE/'receipt.json'),priorSHA256=sha(PARENT/'receipt.json'),added=added,
        ledger=read(FOLDER/'code-provenance.json'),ledgerSHA256=sha(FOLDER/'code-provenance.json'),
        windows=read(FOLDER/'execution-windows.json'),oldWindows=read(PARENT/'execution-windows.json'),roots=read(FOLDER/'execution-entry-roots.json'),
        oldFunctions=core.functions((PARENT/'prepared/PreparedProgram.c').read_text()),newFunctions=core.functions((FOLDER/'prepared/PreparedProgram.c').read_text()),unitFunctions=units,
        groups=read(FOLDER/'layout.json')['groups'],oldGroups=read(PARENT/'layout.json')['groups'],layoutSHA256=sha(FOLDER/'layout.json'),
        fixed=read(BASE/'gta-constructor-lock-helper-code-v2/prepared/manifest.json'),entry=(FOLDER/'prepared/PreparedEntry.c').read_text(),
        oldEntry=(PARENT/'prepared/PreparedEntry.c').read_text(),program=(FOLDER/'prepared/PreparedProgram.c').read_text(),
        oldProgram=(PARENT/'prepared/PreparedProgram.c').read_text(),unitTexts=texts,
        groupHashes=[sha(FOLDER/'prepared'/f'PreparedGroup-{g}.c')for g in range(118)],oldGroupHashes=[sha(PARENT/'prepared'/f'PreparedGroup-{g}.c')for g in range(117)])


def compare_tail(before,after):
    assert len(before['apiTrace'])==349 and len(after['apiTrace'])>=349
    assert before['apiTrace'][345:349]==after['apiTrace'][345:349]
    assert all(c['handled']==1 for c in after['apiTrace'][345:349])


@lru_cache(maxsize=1)
def load_inputs():
    parent=parent_module.load_inputs();before=read(CAPTURE/'receipt.json')
    assert parent_module.compare(parent,before,parent['evidence']['manifest'],(CAPTURE/'OwnedStartupConsumer.c').read_text())==before['comparison']
    m=load_model();proof=model(m);q=BASE/'string-duplicate-qualified-v1/receipt.json'
    e=dict(recipe=m['recipe'],recipeSHA256=sha(FOLDER/'receipt.json'),manifest=m['new'],manifestSHA256=m['recipe']['manifestSHA256'],
        before=before,beforeSHA256=sha(CAPTURE/'receipt.json'),model=m,proof=proof)
    return dict(parent=parent,evidence=e,checksSHA256=sha(q)if q.exists()else'unqualified-candidate',candidate=parent['candidate'],
        expectedHarness=parent['expectedHarness'],expectedHarnessSHA256=parent['expectedHarnessSHA256'])


def compare(inputs,after,manifest,source):
    e=inputs['evidence'];parent=inputs['parent'];before=e['before']
    assert after['previousStartupReceiptSHA256']==e['beforeSHA256'] and after['preparedReceiptSHA256']==e['recipeSHA256']
    assert manifest==e['manifest'] and after['manifestSHA256']==e['manifestSHA256']
    assert after['stringDuplicateQualificationSHA256']==inputs['checksSHA256']
    assert after['onlyNewEntryRootsAdded']==[] and after['onlyMissingPlaceholderReplaced']==[str(0x2b7d18)]
    assert after['compiledRuntimeSourceSHA256']==before['compiledRuntimeSourceSHA256']
    view=copy.deepcopy(after);view.update(previousStartupReceiptSHA256=parent['evidence']['beforeSHA256'],preparedReceiptSHA256=parent['evidence']['recipeSHA256'],
        manifestSHA256=parent['evidence']['manifestSHA256'],remainingInitializersQualificationSHA256=parent['checksSHA256'],
        onlyNewEntryRootsAdded=parent['evidence']['recipe']['onlyNewEntryRootsAdded'],onlyMissingPlaceholderReplaced=[],priorSupportedOperationsIdentical=False)
    assert view['result']==after['result'] and view['commands']==after['commands']
    prefix=parent_module.compare(parent,view,parent['evidence']['manifest'],source);compare_tail(before['result'],after['result'])
    for k in('instructionCeiling','nativeWallSeconds','processDeadlineSeconds','targetFollowupInstructions'):assert after[k]==before[k]
    assert after['result']['nativeInstructions']>before['result']['nativeInstructions']
    return dict(established345RecordComparison=prefix,all349PriorAPIRecordsCompared=True,guardedStringRoutine=e['proof'],
        nativeBudgetDelta=after['result']['nativeInstructions']-before['result']['nativeInstructions'],
        apiDispatchDelta=after['result']['apiCalls']-before['result']['apiCalls'],rawEvidenceModified=False,gameFrameProduced=False)

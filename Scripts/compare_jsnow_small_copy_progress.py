"""Bind17 captured small-copy targets and all351 preceding backend records."""
import bisect
import copy
from functools import lru_cache
import re
import struct
import check_jsnow_constructor_batch_model as core
import compare_jsnow_string_duplicate_progress as parent_module
from compare_jsnow_stable_indexed_progress import sections

ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha
PARENT=BASE/'gta-string-duplicate-code-v2';FOLDER=BASE/'gta-small-copy-code-v1';CAPTURE=BASE/'gta-string-duplicate-startup-v2'


def model(m):
    old,new,r,ledger=m['old'],m['new'],m['recipe'],m['ledger']
    assert r['status']=='ACTUAL_BOUNDED_SMALL_COPY_CASES_PREPARED_NOT_EXECUTED' and not r.get('failure')
    assert r['captureReceiptSHA256']==ledger['captureSHA256']==m['captureSHA256'] and r['previousPreparationReceiptSHA256']==ledger['priorPreparationSHA256']==m['priorSHA256']
    assert r['codeProvenanceSHA256']==m['ledgerSHA256'] and ledger['schema']=='jsnow.original-bounded-small-copy-table/1'
    assert ledger['originalInputSHA256']==old['inputSHA256'] and ledger['newCodeBytesCaptured']is False
    assert (ledger['boundInstructionRVA'],ledger['boundInstructionBytes'],ledger['unsignedBranchRVA'],ledger['indexedLoadRVA'],ledger['tableRVA'],ledger['entryBytes'],ledger['count'],ledger['relativeBase'])==(0x17f8116,'4983f810',0x17f811a,0x17f81d6,0x17f81e3,4,17,0x140000000)
    assert old['operations'][str(0x17f811a)]['bytes']=='0f86a9000000' and old['operations'][str(0x17f811a)]['opcode']==0x186
    assert old['operations'][str(0x17f81d6)]['bytes']=='438b8481e3817f01' and old['operations'][str(0x17f81e1)]['bytes']=='ffe0'
    assert not any(r[k]for k in('activeCompilerChanged','instructionEmittersChanged','runtimeChanged','executionBoundsChanged','originalGamePatched'))
    assert r['liveByteGuardsRequired'] and old['sourceSHA256']==new['sourceSHA256'] and old['binaryAssets']==new['binaryAssets']
    table=bytes.fromhex(ledger['tableHex']);targets=list(struct.unpack('<17I',table))
    assert targets==ledger['targetRVAs']==m['targetRVAs'] and len(set(targets))==17 and targets[13]+0x140000000==ledger['actualTarget']==0x1417f8300 and ledger['actualIndex']==13
    spans=[(w['rva'],bytes.fromhex(w['hex']))for w in m['windows']]
    assert core.span_bytes(spans,0x17f81e3,68)==table and m['windows']==m['oldWindows'] and new['executionCodeWindows']==old['executionCodeWindows']
    added=[dict(rva=at,provenanceSHA256=m['ledgerSHA256'])for at in targets]
    assert r['onlyNewEntryRootsAdded']==added and new['executionEntryRoots']==m['roots']==old['executionEntryRoots']+added and len(m['roots'])==4251
    assert r['replacedLiveCoverageStops']==[] and all(new['operations'][at]==op for at,op in old['operations'].items())
    mutable={'operations','reachableInstructions','unsupportedInstructions','generatedSourceSHA256','executionEntryRoots','directFunctionCalls','indirectFunctionCalls','returnSites',
        'nativeDispatchGroups','translationUnits','nativeStateProjection','nativeDispatchLayout'}
    assert set(old)==set(new)
    for k in set(old)-mutable:assert old[k]==new[k],k
    extra=sorted(set(map(int,new['operations']))-set(map(int,old['operations'])))
    assert extra==r['onlyNewOperationRVAs'] and len(extra)==100 and all(0x17f8227<=at<0x17f8380 for at in extra)
    starts=[a for a,_ in spans];hashes=[core.digest(raw)for _,raw in spans]
    for at in extra:
        op=new['operations'][str(at)];i=bisect.bisect_right(starts,at)-1;lo,raw=spans[i];guard=bytes.fromhex(op['guardExpectedBytes'])
        assert len(guard)==op['length'] and at+len(guard)<=lo+len(raw) and raw[at-lo:at-lo+len(guard)]==guard and op['codeWindowSHA256']==hashes[i]
        assert op.get('control')!='unsupported'
    assert all(m['newFunctions'].get(k)==v for k,v in m['oldFunctions'].items()) and m['newFunctions']==m['unitFunctions']
    groups=m['oldGroups']+[extra];assert groups==m['groups'] and len(groups)==new['nativeDispatchGroups']==119
    assert m['oldGroupHashes']==m['groupHashes'][:118] and r['unchangedPriorGroups']==list(range(118))
    owner={at:g for g,items in enumerate(groups)for at in items};order=sorted(owner);compiled=sections(m['program'])
    assert set(compiled)==set(owner) and len(order)==new['reachableInstructions']==58556
    for at,body in sections(m['oldProgram']).items():assert compiled[at]==body,hex(at)
    for g,text in enumerate(m['unitTexts']):
        part=sections(text);assert set(part)==set(groups[g])
        for at,body in part.items():
            assert body==compiled[at]
            for target in re.findall(r'goto prepared_([0-9a-f]+);',body):assert owner[int(target,16)]==g
    cold=set(order)-set(map(int,m['fixed']['operations']));lo=min(cold)+0x140000000;hi=max(cold)+0x140000000
    assert new['nativeDispatchLayout']==dict(schema='jsnow.appended-small-copy-layout/1',layoutSHA256=m['layoutSHA256'],basePreparationReceiptSHA256=m['priorSHA256'],
        oldGroupsByteIdentical=True,unchangedPriorGroups=list(range(118)),newGroup=118,outsideAppendedRangeFastPath=dict(minimum=lo,maximum=hi,appendedCount=len(cold)))
    entry=m['entry'];mapping=re.search(r'static const uint16_t jn_prepared_target_groups\[\]=\{([0-9,]+)\};',entry);assert mapping
    assert list(map(int,mapping[1].split(',')))==[owner[at]for at in order]
    assert f'if(cpu->ip>UINT64_C({hi}))group=(low-{len(cold)})/512;'in entry and f'else if(cpu->ip<UINT64_C({lo}))group=low/512;'in entry
    for i,at in enumerate(order):assert ((i-len(cold))//512 if at+0x140000000>hi else i//512 if at+0x140000000<lo else owner[at])==owner[at]
    target_text=re.search(r'const uint64_t jn_prepared_code_targets\[\]=\{([^}]+)\};',entry);assert target_text
    assert list(map(int,re.findall(r'UINT64_C\((\d+)\)',target_text[1])))==[at+0x140000000 for at in order]
    def execute(text):
        at=text.index('int jn_prepared_execute(JNPreparedCPU *cpu) {');return text[at:text.index('\n}',at)+2]
    strip=lambda text:re.sub(r'    static const uint16_t jn_prepared_target_groups\[\]=\{[0-9,]+\};\n','',execute(text))
    current=strip(entry);before=strip(m['oldEntry']);bounds=old['nativeDispatchLayout']['outsideAppendedRangeFastPath']
    current=current.replace(f'if(cpu->ip>UINT64_C({hi}))group=(low-{len(cold)})/512;',f"if(cpu->ip>UINT64_C({bounds['maximum']}))group=(low-{bounds['appendedCount']})/512;")
    current=current.replace(f'else if(cpu->ip<UINT64_C({lo}))group=low/512;',f"else if(cpu->ip<UINT64_C({bounds['minimum']}))group=low/512;")
    line='        case 118:result=prepared_group_118(cpu);break;\n';assert current.count(line)==1 and current.replace(line,'')==before
    return dict(all17TargetsBoundedByCapturedUnsignedComparison=True,all58456PriorOperationsIdentical=True,
        all118PriorGroupsIdentical=True,allRoutesProven=len(order),newInstructionAddresses=100,codeWindowsUnchanged=True,gameFrameProduced=False)


def load_model():
    r=read(FOLDER/'receipt.json');core.verify_files(FOLDER,r);oldr=read(PARENT/'receipt.json');core.verify_files(PARENT,oldr)
    before=read(CAPTURE/'receipt.json');core.verify_files(CAPTURE,before)
    assert before['status']=='ORIGINAL_GTA_STRING_DUPLICATION_OBSERVED_NOT_GAMEPLAY' and before['result']==read(CAPTURE/'reentry.stdout')
    analysis=read(BASE/'string-duplicate-progress-investigation-v1.json');core.verify_files(BASE,analysis)
    assert analysis['captureReceiptSHA256']==sha(CAPTURE/'receipt.json') and analysis['findings']['all349PriorAPIRecordsCompared'] and analysis['findings']['actuallyHandledRecords']==351
    w=before['result']['terminalImageObservation']['windows'][0];assert w['requestAdmitted'] and w['window']['readable'] and w['window']['address']=='0x1417f81e1'
    targets=list(struct.unpack('<17I',bytes.fromhex(w['window']['hex'])[2:70]));new=read(FOLDER/'prepared/manifest.json')
    assert r['manifestSHA256']==sha(FOLDER/'prepared/manifest.json') and oldr['manifestSHA256']==sha(PARENT/'prepared/manifest.json')
    texts=[(FOLDER/'prepared'/f'PreparedGroup-{g}.c').read_text()for g in range(119)];units={}
    for text in texts:
        for k,v in core.functions(text).items():assert k not in units;units[k]=v
    return dict(old=read(PARENT/'prepared/manifest.json'),new=new,recipe=r,ledger=read(FOLDER/'code-provenance.json'),ledgerSHA256=sha(FOLDER/'code-provenance.json'),
        captureSHA256=sha(CAPTURE/'receipt.json'),priorSHA256=sha(PARENT/'receipt.json'),targetRVAs=targets,windows=read(FOLDER/'execution-windows.json'),
        oldWindows=read(PARENT/'execution-windows.json'),roots=read(FOLDER/'execution-entry-roots.json'),groups=read(FOLDER/'layout.json')['groups'],
        oldGroups=read(PARENT/'layout.json')['groups'],layoutSHA256=sha(FOLDER/'layout.json'),fixed=read(BASE/'gta-constructor-lock-helper-code-v2/prepared/manifest.json'),
        oldFunctions=core.functions((PARENT/'prepared/PreparedProgram.c').read_text()),newFunctions=core.functions((FOLDER/'prepared/PreparedProgram.c').read_text()),unitFunctions=units,
        program=(FOLDER/'prepared/PreparedProgram.c').read_text(),oldProgram=(PARENT/'prepared/PreparedProgram.c').read_text(),entry=(FOLDER/'prepared/PreparedEntry.c').read_text(),
        oldEntry=(PARENT/'prepared/PreparedEntry.c').read_text(),unitTexts=texts,groupHashes=[sha(FOLDER/'prepared'/f'PreparedGroup-{g}.c')for g in range(119)],
        oldGroupHashes=[sha(PARENT/'prepared'/f'PreparedGroup-{g}.c')for g in range(118)])


def compare_tail(before,after):
    assert len(before['apiTrace'])==351 and len(after['apiTrace'])>=351 and before['apiTrace'][349:351]==after['apiTrace'][349:351]


@lru_cache(maxsize=1)
def load_inputs():
    parent=parent_module.load_inputs();before=read(CAPTURE/'receipt.json')
    assert parent_module.compare(parent,before,parent['evidence']['manifest'],(CAPTURE/'OwnedStartupConsumer.c').read_text())==before['comparison']
    m=load_model();proof=model(m);q=BASE/'small-copy-qualified-v1/receipt.json'
    e=dict(recipe=m['recipe'],recipeSHA256=sha(FOLDER/'receipt.json'),manifest=m['new'],manifestSHA256=m['recipe']['manifestSHA256'],
        before=before,beforeSHA256=sha(CAPTURE/'receipt.json'),model=m,proof=proof)
    return dict(parent=parent,evidence=e,checksSHA256=sha(q)if q.exists()else'unqualified-candidate',candidate=parent['candidate'],
        expectedHarness=parent['expectedHarness'],expectedHarnessSHA256=parent['expectedHarnessSHA256'])


def compare(inputs,after,manifest,source):
    e=inputs['evidence'];parent=inputs['parent'];before=e['before']
    assert after['previousStartupReceiptSHA256']==e['beforeSHA256'] and after['preparedReceiptSHA256']==e['recipeSHA256']
    assert manifest==e['manifest'] and after['manifestSHA256']==e['manifestSHA256'] and after['smallCopyQualificationSHA256']==inputs['checksSHA256']
    assert after['onlyNewEntryRootsAdded']==e['recipe']['onlyNewEntryRootsAdded'] and after['onlyMissingPlaceholderReplaced']==[]
    assert after['capturedCodeWindowsUnchanged'] and after['priorSupportedOperationsIdentical']
    assert after['compiledRuntimeSourceSHA256']==before['compiledRuntimeSourceSHA256']
    view=copy.deepcopy(after);view.update(previousStartupReceiptSHA256=parent['evidence']['beforeSHA256'],preparedReceiptSHA256=parent['evidence']['recipeSHA256'],
        manifestSHA256=parent['evidence']['manifestSHA256'],stringDuplicateQualificationSHA256=parent['checksSHA256'],capturedCodeWindowsUnchanged=False,
        onlyNewEntryRootsAdded=[],onlyMissingPlaceholderReplaced=[str(0x2b7d18)],priorSupportedOperationsIdentical=False)
    assert view['result']==after['result'] and view['commands']==after['commands']
    prefix=parent_module.compare(parent,view,parent['evidence']['manifest'],source);compare_tail(before['result'],after['result'])
    for k in('instructionCeiling','nativeWallSeconds','processDeadlineSeconds','targetFollowupInstructions'):assert after[k]==before[k]
    assert after['result']['nativeInstructions']>before['result']['nativeInstructions']
    return dict(established349RecordComparison=prefix,all351PriorAPIRecordsCompared=True,boundedCopyPreparation=e['proof'],
        nativeBudgetDelta=after['result']['nativeInstructions']-before['result']['nativeInstructions'],
        apiDispatchDelta=after['result']['apiCalls']-before['result']['apiCalls'],rawEvidenceModified=False,gameFrameProduced=False)
